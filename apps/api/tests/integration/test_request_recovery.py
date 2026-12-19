"""Lost acknowledgements recover owned receipts; resolution excludes late acceptance."""

import json
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from fastapi import Request
from httpx2 import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from test_tutoring import activity, install_tutor, latest, tutor_session
from test_workflows import adult as adult
from test_workflows import anyio_backend as anyio_backend
from test_workflows import client, learner_ids, photo_bytes, sign_in_learner, signed_in_id
from test_workflows import engine as engine
from test_workflows import student as student

from math_tutor import worker
from math_tutor.adapters.db.models import CancelledTutorRequest, Job, PracticeSession, Submission
from math_tutor.api import photos


@pytest.mark.anyio
async def test_owned_session_receipt_survives_lost_response(
    student: AsyncClient, engine: Engine
) -> None:
    learner = await signed_in_id(student)
    key = str(uuid4())
    body = {
        "learner_id": learner,
        "topic": "Synthetic source recovery",
        "initial_activity": {"source": "topic"},
    }
    accepted = await student.post(
        "/api/v1/tutor/sessions", json=body, headers={"Idempotency-Key": key}
    )
    assert accepted.status_code == 201
    receipt = await student.get(f"/api/v1/tutor/request-receipts/{key}?learner_id={learner}")
    assert receipt.status_code == 200
    assert receipt.json() == {
        "kind": "session",
        "session_id": accepted.json()["id"],
        "activity_id": None,
        "submission_id": None,
    }
    resolution = await student.post(
        f"/api/v1/tutor/request-receipts/{key}/resolve", json={"learner_id": learner}
    )
    assert resolution.json() == {"status": "accepted", "receipt": receipt.json()}
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(PracticeSession)) == 1
        assert db.scalar(select(func.count()).select_from(Job)) == 1
        assert db.scalar(select(func.count()).select_from(CancelledTutorRequest)) == 0


@pytest.mark.anyio
async def test_receipts_do_not_authorize_another_learner(
    adult: AsyncClient, student: AsyncClient, engine: Engine
) -> None:
    owner, outsider = (await learner_ids(adult))[:2]
    key = str(uuid4())
    response = await student.post(
        "/api/v1/tutor/sessions",
        json={"learner_id": owner, "topic": "Private synthetic session"},
        headers={"Idempotency-Key": key},
    )
    assert response.status_code == 201
    async with client(engine) as learner:
        await sign_in_learner(adult, learner, outsider)
        for requested_owner in (owner, outsider):
            response = await learner.get(
                f"/api/v1/tutor/request-receipts/{key}?learner_id={requested_owner}"
            )
            assert response.status_code == 404
        response = await learner.post(
            f"/api/v1/tutor/request-receipts/{key}/resolve", json={"learner_id": owner}
        )
        assert response.status_code == 404
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(CancelledTutorRequest)) == 0


@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["session", "activity", "submission"])
async def test_resolution_blocks_a_delayed_command(
    student: AsyncClient, engine: Engine, kind: str
) -> None:
    learner = await signed_in_id(student)
    key = str(uuid4())
    if kind == "session":
        path = "/api/v1/tutor/sessions"
        body = {"learner_id": learner, "topic": "Delayed session"}
    else:
        session = await tutor_session(student)
        if kind == "activity":
            path = f"/api/v1/tutor/sessions/{session['id']}/activities"
            body = {"source": "topic"}
        else:
            problem = await activity(student, session)
            assert worker.run_once(engine)
            problem = await latest(student, session)
            path = f"/api/v1/problems/{problem['id']}/submissions"
            body = {"version": problem["version"], "text": "Synthetic delayed work"}
    missing = await student.get(f"/api/v1/tutor/request-receipts/{key}?learner_id={learner}")
    assert missing.status_code == 404
    for _ in range(2):
        resolved = await student.post(
            f"/api/v1/tutor/request-receipts/{key}/resolve", json={"learner_id": learner}
        )
        assert resolved.json() == {"status": "not_accepted", "receipt": None}
    late = await student.post(path, json=body, headers={"Idempotency-Key": key})
    assert late.status_code == 409
    assert "closed during recovery" in late.text
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(CancelledTutorRequest)) == 1
        assert db.scalar(select(Submission).where(Submission.request_key == key)) is None


@pytest.mark.anyio
async def test_learner_key_cannot_identify_another_session_activity_or_submission(
    student: AsyncClient, engine: Engine
) -> None:
    learner = await signed_in_id(student)
    sessions = "/api/v1/tutor/sessions"
    body = {"learner_id": learner, "topic": "First topic"}
    session_key = {"Idempotency-Key": str(uuid4())}
    first = (await student.post(sessions, json=body, headers=session_key)).json()
    second = await tutor_session(student)
    activity_key = {"Idempotency-Key": str(uuid4())}
    start = f"{sessions}/{first['id']}/activities"
    another = f"{sessions}/{second['id']}/activities"
    created = await student.post(start, json={"source": "topic"}, headers=activity_key)
    assert created.status_code == 201
    assert worker.run_once(engine)
    problem = await latest(student, first)
    submit = f"/api/v1/problems/{problem['id']}/submissions"
    answer = {"version": problem["version"], "text": "Compare the observations."}
    for key in (session_key, activity_key):
        assert (await student.post(submit, json=answer, headers=key)).status_code == 409
        assert (
            await student.post(another, json={"source": "topic"}, headers=key)
        ).status_code == 409
    assert (await student.post(sessions, json=body, headers=activity_key)).status_code == 409
    photo = f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}"
    assert (
        await student.post(photo, content=photo_bytes(), headers=activity_key)
    ).status_code == 409
    work_key = {"Idempotency-Key": str(uuid4())}
    assert (await student.post(submit, json=answer, headers=work_key)).status_code == 202
    assert (await student.post(sessions, json=body, headers=work_key)).status_code == 409
    assert (
        await student.post(another, json={"source": "topic"}, headers=work_key)
    ).status_code == 409
    assert (await student.post(start, json={"source": "topic"}, headers=activity_key)).json()[
        "id"
    ] == problem["id"]


@pytest.mark.anyio
@pytest.mark.parametrize("source", ["topic", "reference_photo"])
async def test_activity_prefix_does_not_hide_learner_work_from_recovery_or_discussion(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    requests = install_tutor(monkeypatch)
    session = await tutor_session(student)
    problem = await activity(student, session, source=source)
    if source == "reference_photo":
        photo = await student.post(
            f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
            content=photo_bytes(),
            headers={"Idempotency-Key": str(uuid4())},
        )
        assert photo.status_code == 202
        assert worker.run_once(engine)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    path = f"/api/v1/problems/{problem['id']}/submissions"
    # Photo-based activities have no separate internal generation key.
    key = f"activity:{problem['id']}" if source == "reference_photo" else "activity:my-first-draft"
    text = "I would record changes in leaf color."
    sent = await student.post(
        path,
        json={"version": problem["version"], "kind": "hint", "text": text},
        headers={"Idempotency-Key": key},
    )
    assert sent.status_code == 202
    assert sent.json()["kind"] == "hint"
    receipt = await student.post(
        f"/api/v1/tutor/request-receipts/{key}/resolve", json={"learner_id": session["learner_id"]}
    )
    assert receipt.json()["status"] == "accepted"
    assert receipt.json()["receipt"]["submission_id"] == sent.json()["id"]
    assert worker.run_once(engine)
    problem = await latest(student, session)
    follow_up = await student.post(
        path,
        json={"version": problem["version"], "text": "What else would help?"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert follow_up.status_code == 202
    assert worker.run_once(engine)
    assert any(text in message.content for message in requests[-1].ordered_messages)


@pytest.mark.anyio
async def test_activity_and_submission_receipts(student: AsyncClient, engine: Engine) -> None:
    session = await tutor_session(student)
    learner = session["learner_id"]
    activity_key = str(uuid4())
    response = await student.post(
        f"/api/v1/tutor/sessions/{session['id']}/activities",
        json={"source": "topic"},
        headers={"Idempotency-Key": activity_key},
    )
    problem = response.json()
    receipt = await student.get(
        f"/api/v1/tutor/request-receipts/{activity_key}?learner_id={learner}"
    )
    assert receipt.json()["activity_id"] == problem["id"]
    assert receipt.json()["kind"] == "activity"
    assert worker.run_once(engine)
    problem = await latest(student, session)
    submission_key = str(uuid4())
    response = await student.post(
        f"/api/v1/problems/{problem['id']}/submissions",
        json={"version": problem["version"], "kind": "question", "text": "Explain the concept."},
        headers={"Idempotency-Key": submission_key},
    )
    assert response.status_code == 202
    receipt = await student.get(
        f"/api/v1/tutor/request-receipts/{submission_key}?learner_id={learner}"
    )
    assert receipt.json()["submission_id"] == response.json()["id"]
    assert receipt.json()["kind"] == "submission"
    assert "text" not in receipt.json()
    assert "Explain" not in receipt.text


@pytest.mark.anyio
async def test_photo_receipt_and_resolved_photo_cannot_arrive_later(
    student: AsyncClient, engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MATH_TUTOR_DATA_DIR", str(tmp_path))
    session = await tutor_session(student)
    await activity(student, session)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    key = str(uuid4())
    path = f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}"
    response = await student.post(
        path, content=photo_bytes(), headers={"Idempotency-Key": key, "Content-Type": "image/png"}
    )
    assert response.status_code == 202, response.text
    receipt = await student.get(
        f"/api/v1/tutor/request-receipts/{key}?learner_id={session['learner_id']}"
    )
    assert receipt.json()["submission_id"] == response.json()["id"]
    late_key = str(uuid4())
    resolution = await student.post(
        f"/api/v1/tutor/request-receipts/{late_key}/resolve",
        json={"learner_id": session["learner_id"]},
    )
    assert resolution.json()["status"] == "not_accepted"
    late = await student.post(
        path,
        content=photo_bytes(),
        headers={"Idempotency-Key": late_key, "Content-Type": "image/png"},
    )
    assert late.status_code == 409
    assert "closed during recovery" in late.text


@pytest.mark.anyio
async def test_resolution_during_photo_decoding_excludes_late_acceptance(
    student: AsyncClient, engine: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MATH_TUTOR_DATA_DIR", str(tmp_path))
    session = await tutor_session(student)
    await activity(student, session)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    key = str(uuid4())
    receive = photos.receive_image

    async def resolve_before_accepting(request: Request) -> tuple[bytes, str]:
        image = await receive(request)
        resolution = await student.post(
            f"/api/v1/tutor/request-receipts/{key}/resolve",
            json={"learner_id": session["learner_id"]},
        )
        assert resolution.json()["status"] == "not_accepted"
        return image

    monkeypatch.setattr(photos, "receive_image", resolve_before_accepting)
    response = await student.post(
        f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
        content=photo_bytes(),
        headers={"Idempotency-Key": key, "Content-Type": "image/png"},
    )
    assert response.status_code == 409
    assert "closed during recovery" in response.text
    with Session(engine) as db:
        assert db.scalar(select(Submission).where(Submission.request_key == key)) is None


@pytest.mark.anyio
@pytest.mark.parametrize("character,escaped", [("a", False), ("漢", False), ("🌱", True)])
async def test_submission_byte_budget_accepts_full_unicode_schema(
    student: AsyncClient, engine: Engine, character: str, escaped: bool
) -> None:
    session = await tutor_session(student)
    await activity(student, session)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    text = character * 8000
    encoded = json.dumps(
        {"version": problem["version"], "text": text, "work_text": text}, ensure_ascii=escaped
    ).encode()
    response = await student.post(
        f"/api/v1/problems/{problem['id']}/submissions",
        content=encoded,
        headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 202, response.text
    assert response.json()["text"] == text
    assert response.json()["work_text"] == text


def test_recovery_migration_rolls_back_without_changing_saved_work(engine: Engine) -> None:
    from test_db_foundation import alembic_config

    url = str(engine.url)
    with Session(engine) as db, db.begin():
        learner = db.scalar(select(PracticeSession.learner_id))
        if learner is None:
            from math_tutor.adapters.db.models import Learner

            learner = db.scalar(select(Learner.id))
        assert learner is not None
        db.add(CancelledTutorRequest(learner_id=learner, request_key=str(uuid4())))
    command.downgrade(alembic_config(url), "0019_teaching_observations")
    command.upgrade(alembic_config(url), "head")
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(CancelledTutorRequest)) == 0
