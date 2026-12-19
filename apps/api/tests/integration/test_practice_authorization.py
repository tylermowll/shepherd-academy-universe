"""Account management never confers a learner's practice permissions."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import Request
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from test_workflows import adult as adult
from test_workflows import anyio_backend as anyio_backend
from test_workflows import client, phone_link, photo_bytes, signed_in_id, start
from test_workflows import engine as engine
from test_workflows import other_student as other_student
from test_workflows import student as student

from math_tutor.adapters.db.models import (
    AuditEvent,
    CancelledTutorRequest,
    DeviceSession,
    Job,
    Learner,
    PhoneUpload,
    Submission,
)
from math_tutor.api import photos


@pytest.mark.anyio
async def test_practice_requires_the_owning_learner_even_with_valid_csrf_and_known_ids(
    adult: AsyncClient,
    student: AsyncClient,
    other_student: AsyncClient,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = await signed_in_id(student)
    session, ready = await start(student)
    problem = f"/problems/{ready['id']}"
    link = await phone_link(student, ready)
    # Separately preserve an active submission, a readable image and an accepted receipt.
    _, pending = await start(student)
    key = str(uuid4())
    uploaded = await student.post(
        f"/api/v1/problems/{pending['id']}/photos?version=1",
        content=photo_bytes(),
        headers={"Idempotency-Key": key},
    )
    assert uploaded.status_code == 202
    operation = uploaded.json()["id"]
    receipt = f"/tutor/request-receipts/{key}?learner_id={owner}"
    image = f"/submissions/{operation}/image"
    assert (await student.get("/api/v1" + receipt)).json()["submission_id"] == operation
    assert (await student.get("/api/v1" + image)).status_code == 200
    export = f"/api/v1/admin/learners/{owner}/export"
    before = await adult.post(export)
    assert before.status_code == 200 and len(before.json()["sessions"]) == 2
    assert (await student.post(export)).status_code == 403

    def forbidden_work(*args: object) -> None:
        pytest.fail("Unauthorized requests must fail before photo decoding or source retrieval")

    monkeypatch.setattr(photos, "normalize", forbidden_work)
    monkeypatch.setattr("math_tutor.api.reading.import_source", forbidden_work)
    async with client(engine) as guest:

        async def denied(
            method: str,
            path: str,
            body: dict[str, Any] | None = None,
            *,
            content: bytes | None = None,
        ) -> None:
            for browser, status in [(guest, 401), (adult, 403), (other_student, 404)]:
                response = await browser.request(
                    method,
                    "/api/v1" + path,
                    json=body,
                    content=content,
                    headers={"Idempotency-Key": str(uuid4())},
                )
                assert response.status_code == status, (method, path, response.text)
                assert owner not in response.text and session not in response.text

        await denied("GET", f"/learners/{owner}/features")
        await denied("POST", "/reading/import", {"learner_id": owner, "source_id": "nasa_news"})
        await denied("POST", "/tutor/sessions", {"learner_id": owner, "topic": "New practice"})
        await denied("GET", f"/tutor/sessions/{session}")
        await denied("POST", f"/tutor/sessions/{session}/settings", {"initiative": "tutor_led"})
        await denied("POST", f"/tutor/sessions/{session}/activities", {"source": "topic"})
        await denied("POST", f"/sessions/{session}/finish")
        await denied("POST", problem + "/submissions", {"version": 1, "text": "Synthetic answer"})
        await denied("POST", problem + "/photos?version=1", content=photo_bytes())
        await denied("GET", image)
        await denied("POST", problem + "/phone-uploads", {"version": 1})
        await denied("DELETE", f"/phone-uploads/{link['id']}")
        await denied("DELETE", f"/phone-uploads/{uuid4()}")
        await denied("GET", f"/operations/{operation}")
        await denied("POST", f"/operations/{operation}/cancel")
        await denied("POST", f"/operations/{operation}/retry")
        await denied("GET", receipt)
        await denied("POST", f"/tutor/request-receipts/{uuid4()}/resolve", {"learner_id": owner})
        # These two routes have no target account. Any active learner can use them.
        for browser, status in [(guest, 401), (adult, 403)]:
            assert (await browser.get("/api/v1/tutor/sessions")).status_code == status
            assert (
                await browser.post("/api/v1/images/preview", content=photo_bytes())
            ).status_code == status
    assert (await other_student.get("/api/v1/tutor/sessions")).json() == []
    # Wrong-role responses must also hide whether the object exists.
    assert (await adult.get(f"/api/v1/tutor/sessions/{uuid4()}")).status_code == 403
    assert (await adult.post(export)).json() == before.json()
    with Session(engine) as db:
        assert db.scalar(select(CancelledTutorRequest)) is None
        assert list(db.scalars(select(Submission.id))) == [UUID(operation)]
        assert list(db.scalars(select(Job.state))) == ["queued"]
        grant = db.scalars(select(PhoneUpload)).one()
        assert str(grant.id) == link["id"] and grant.revoked_at is None
        assert list(db.scalars(select(AuditEvent.action))) == ["learner_export", "learner_export"]
    for _ in range(2):
        assert (await student.delete(f"/api/v1/phone-uploads/{link['id']}")).status_code == 200


@pytest.mark.anyio
@pytest.mark.parametrize("issuer", ["administrator", "disabled_learner"])
async def test_old_phone_links_require_an_active_learner_issuer(
    student: AsyncClient,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    issuer: str,
) -> None:
    _, ready = await start(student)
    link = await phone_link(student, ready)
    with Session(engine) as db:
        grant = db.get(PhoneUpload, UUID(link["id"]))
        assert grant is not None
        if issuer == "administrator":
            # Before learner-only issuance an administrator could create this grant.
            grant.issuer_id = db.scalars(
                select(DeviceSession.id).where(DeviceSession.role == "adult")
            ).one()
        else:
            device = db.get(DeviceSession, grant.issuer_id)
            assert device is not None
            learner = db.get(Learner, device.learner_id)
            assert learner is not None
            learner.enabled = False
        db.commit()
    monkeypatch.setattr(photos, "normalize", lambda _: pytest.fail("Unexpected decode"))
    async with client(engine) as phone:
        phone.headers["X-Photo-Token"] = link["url"].split("#capture=")[1]
        assert (await phone.get("/api/v1/phone-upload")).status_code == 410
        for action in ("preview", "photos"):
            response = await phone.post(
                f"/api/v1/phone-upload/{action}",
                content=photo_bytes(),
                headers={"Idempotency-Key": str(uuid4())},
            )
            assert response.status_code == 410
    with Session(engine) as db:
        assert db.scalar(select(Submission)) is None
        assert db.scalar(select(Job)) is None


@pytest.mark.anyio
@pytest.mark.parametrize("preview", [False, True])
async def test_revocation_during_decode_blocks_photo_and_preview(
    adult: AsyncClient,
    student: AsyncClient,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    preview: bool,
) -> None:
    owner = await signed_in_id(student)
    _, ready = await start(student)
    receive = photos.receive_image

    async def revoke_after_decode(request: Request) -> tuple[bytes, str]:
        image = await receive(request)
        assert (await adult.post(f"/api/v1/admin/learners/{owner}/revoke")).status_code == 200
        return image

    monkeypatch.setattr(photos, "receive_image", revoke_after_decode)
    path = "/images/preview" if preview else f"/problems/{ready['id']}/photos?version=1"
    response = await student.post(
        "/api/v1" + path,
        content=photo_bytes(),
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 401
    with Session(engine) as db:
        assert db.scalar(select(Submission)) is None
        assert db.scalar(select(Job)) is None
