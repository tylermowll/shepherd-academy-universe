"""AI tutoring is the primary workflow; synthetic providers, real on-disk SQLite."""

from datetime import timedelta
from typing import Any, Literal, cast
from uuid import UUID, uuid4

import pytest
from httpx2 import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_workflows import adult as adult
from test_workflows import anyio_backend as anyio_backend
from test_workflows import (
    client,
    learner_ids,
    phone_link,
    photo_bytes,
    sign_in_learner,
    signed_in_id,
)
from test_workflows import engine as engine
from test_workflows import student as student

from math_tutor import worker
from math_tutor.adapters.db.models import (
    Evaluation,
    Interpretation,
    Job,
    PracticeSession,
    ProblemInstance,
    ProgressEvent,
    Submission,
    TutorTurn,
)
from math_tutor.adapters.db.types import utcnow
from math_tutor.adapters.providers.config import ProviderConfig
from math_tutor.adapters.providers.contracts import (
    ActivityPayload,
    FeedbackPayload,
    LearningObservation,
    ModelRequest,
    ModelResult,
    ProviderError,
    ReadingPayload,
)


async def tutor_session(
    student: AsyncClient,
    topic: str = "Scientific evidence",
    *,
    initiative: Literal["balanced", "tutor_led", "learner_led"] = "balanced",
) -> dict[str, Any]:
    response = await student.post(
        "/api/v1/tutor/sessions",
        json={
            "learner_id": await signed_in_id(student),
            "topic": topic,
            "initiative": initiative,
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 201, response.text
    return cast(dict[str, Any], response.json())


async def activity(student: AsyncClient, session: dict[str, Any], **body: Any) -> dict[str, Any]:
    response = await student.post(
        f"/api/v1/tutor/sessions/{session['id']}/activities",
        json=body or {"source": "topic"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 201, response.text
    return cast(dict[str, Any], response.json())


async def latest(student: AsyncClient, session: dict[str, Any]) -> dict[str, Any]:
    response = await student.get(f"/api/v1/tutor/sessions/{session['id']}")
    assert response.status_code == 200, response.text
    return cast(dict[str, Any], response.json()["problems"][-1])


def install_tutor(
    monkeypatch: pytest.MonkeyPatch,
    *,
    quality: Literal["clear", "uncertain", "unreadable"] = "clear",
    reference: str | None = None,
    ambiguities: list[str] | None = None,
) -> list[ModelRequest]:
    requests: list[ModelRequest] = []

    def respond(_provider: ProviderConfig, request: ModelRequest) -> ModelResult:
        requests.append(request)
        result: ActivityPayload | ReadingPayload | FeedbackPayload
        if request.purpose == "generate":
            result = ActivityPayload(
                problem_text="Compare two seedlings grown with different amounts of light. Explain what evidence you would collect.",
                concept_focus="Using evidence to support a claim",
                success_criteria=["Name one observation and explain the comparison it supports."],
            )
        elif request.purpose == "read":
            result = ReadingPayload(
                transcription=reference
                or "1. I measured each seedling.\n2. I think the taller one had more light.",
                quality=quality,
                confidence=0.95 if quality == "clear" else 0.5,
                ambiguities=ambiguities
                if ambiguities is not None
                else ([] if quality == "clear" else ["The second line overlaps the first."]),
                organization_feedback=[
                    "Leave a blank line between numbered observations and your conclusion."
                ],
                rejection_reason=None
                if quality == "clear"
                else "Rewrite the overlapping lines with more space and retake the photo.",
            )
        else:
            result = FeedbackPayload(
                teaching_action="coach",
                learning_observation=LearningObservation(
                    assessment="developing",
                    evidence="The learner names a measurement but has not linked it to the claim.",
                    resolved_points=["Names a measurement"],
                    open_points=["Connect evidence to the claim"],
                ),
                strengths=["You recorded a measurement before making a claim."],
                guidance=[
                    "Explain how your measurement supports the claim, and consider what else you would keep the same."
                ],
                next_step="Add one sentence connecting the observation to your claim.",
                concepts=["Evidence", "Fair comparisons"],
            )
        return ModelResult(model_id=request.model_id, validated_payload=result)

    monkeypatch.setattr(worker, "complete", respond)
    return requests


@pytest.mark.anyio
@pytest.mark.parametrize(
    "topic",
    [
        "Writing a persuasive paragraph",
        "Reading an excerpt",
        "History: interpreting primary sources",
        "Social studies: local government",
        "Science: photosynthesis",
        "Calculus and handwritten proofs",
    ],
)
async def test_any_topic_generates_without_level_or_answer_key(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch, topic: str
) -> None:
    requests = install_tutor(monkeypatch)
    session = await tutor_session(student, topic)
    pending = await activity(student, session)
    assert pending["activity_state"] == "generating"
    assert pending["operations"][0]["status"] == "queued"
    assert pending["operations"][0]["kind"] == "generation"
    assert worker.run_once(engine)
    ready = await latest(student, session)
    assert ready["activity_state"] == "ready"
    assert ready["concept_focus"] == "Using evidence to support a claim"
    assert topic in requests[0].ordered_messages[-1].content
    assert requests[0].purpose == "generate"
    assert "expected_result" not in str(ready)
    with Session(engine) as db:
        problem = db.get(ProblemInstance, UUID(ready["id"]))
        assert problem is not None and problem.expected_result == {}
        assert db.scalar(select(func.count()).select_from(Evaluation)) == 0
    assert (
        await student.post(
            f"/api/v1/sessions/{session['id']}/problems",
            json={"skill_id": "fractions.add"},
            headers={"Idempotency-Key": str(uuid4())},
        )
    ).status_code == 404


@pytest.mark.anyio
async def test_next_activity_saves_difficulty_atomically_and_deduplicates(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests = install_tutor(monkeypatch)
    session = await tutor_session(student)
    path = f"/api/v1/tutor/sessions/{session['id']}/activities"
    body = {"source": "topic", "difficulty": "introductory"}
    headers = {"Idempotency-Key": str(uuid4())}
    first = await student.post(path, json=body, headers=headers)
    assert first.status_code == 201
    duplicate = await student.post(path, json=body, headers=headers)
    assert duplicate.status_code == 201 and duplicate.json()["id"] == first.json()["id"]
    blocked = await student.post(
        path,
        json={"source": "topic", "difficulty": "challenge"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert blocked.status_code == 409
    saved = (await student.get(f"/api/v1/tutor/sessions/{session['id']}")).json()
    assert saved["difficulty"] == "introductory" and len(saved["problems"]) == 1
    assert worker.run_once(engine)
    assert "Difficulty: easier" in requests[-1].system_instruction
    await activity(student, session, source="topic", difficulty="challenge")
    assert worker.run_once(engine)
    assert "Difficulty: harder" in requests[-1].system_instruction


@pytest.mark.anyio
async def test_photo_guidance_revision_context_and_next_activity(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests = install_tutor(monkeypatch)
    session = await tutor_session(student)
    await activity(student, session)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    link = await phone_link(student, problem)
    async with client(engine) as phone:
        phone.headers["X-Photo-Token"] = link["url"].split("#capture=")[1]
        assert (
            await phone.post(
                "/api/v1/phone-upload/photos",
                content=photo_bytes(),
                headers={"Idempotency-Key": str(uuid4())},
            )
        ).status_code == 202
        assert (await phone.get(f"/api/v1/tutor/sessions/{session['id']}")).status_code == 401
    assert worker.run_once(engine)
    reading = (await latest(student, session))["operations"][-1]
    assert reading["status"] == "queued"  # a persisted reading, no approval
    assert reading["interpretation"].startswith("1. I measured")
    assert reading["reading"]["can_continue"] is True
    assert reading["reading"]["organization_feedback"]
    assert reading["feedback"] is None and reading["verdict"] is None
    read_request = requests[-1]
    assert read_request.purpose == "read"
    assert read_request.max_output_tokens == 16384
    assert (
        await student.post(
            f"/api/v1/submissions/{reading['id']}/confirm-interpretation",
            json={"version": 1, "transcription": "altered"},
        )
    ).status_code == 404
    assert worker.run_once(engine)
    problem = await latest(student, session)
    review = problem["operations"][-1]
    assert review["status"] == "completed" and review["feedback"]["guidance"]
    assert review["verdict"] is None and problem["status"] == "assigned"
    assert (
        requests[-1].purpose == "review"
        and "1. I measured" in requests[-1].ordered_messages[-1].content
    )
    revision = {
        "version": problem["version"],
        "kind": "answer",
        "text": "The measured growth supports my claim because I compared the change over one week.",
    }
    headers = {"Idempotency-Key": str(uuid4())}
    first = await student.post(
        f"/api/v1/problems/{problem['id']}/submissions", json=revision, headers=headers
    )
    duplicate = await student.post(
        f"/api/v1/problems/{problem['id']}/submissions", json=revision, headers=headers
    )
    assert first.status_code == 202 and duplicate.json()["id"] == first.json()["id"]
    assert worker.run_once(engine)
    assert any(
        "Add one sentence" in message.content
        for message in requests[-1].ordered_messages
        if message.role == "assistant"
    )
    assert any(
        "1. I measured" in message.content
        for message in requests[-1].ordered_messages
        if message.role == "user"
    )
    await activity(student, session)
    assert worker.run_once(engine)
    assert "measured growth supports" in str(requests[-1].ordered_messages)
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Evaluation)) == 0
        assert db.scalar(select(func.count()).select_from(ProgressEvent)) == 0
        row = db.get(Submission, UUID(review["id"]))
        assert row is not None and row.image_key is None


@pytest.mark.anyio
@pytest.mark.parametrize("quality", ["uncertain", "unreadable"])
async def test_unclear_reading_rejects_without_tutoring_or_approval(
    student: AsyncClient,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    quality: Literal["uncertain", "unreadable"],
) -> None:
    requests = install_tutor(monkeypatch, quality=quality)
    session = await tutor_session(student)
    await activity(student, session)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    uploaded = await student.post(
        f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
        content=photo_bytes(),
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert uploaded.status_code == 202
    assert worker.run_once(engine)
    result = (await latest(student, session))["operations"][-1]
    assert result["status"] == "failed" and result["reading"]["can_continue"] is False
    assert "overlapping" in result["safe_error"]
    assert not worker.run_once(engine)
    assert all(request.purpose != "review" for request in requests)
    assert (await student.post(f"/api/v1/operations/{result['id']}/retry")).status_code == 409
    assert (
        await student.post(
            f"/api/v1/problems/{problem['id']}/submissions",
            json={"version": problem["version"], "text": "I rewrote the observation clearly."},
            headers={"Idempotency-Key": str(uuid4())},
        )
    ).status_code == 202
    assert worker.run_once(engine)


@pytest.mark.anyio
async def test_photo_provider_failure_exposes_safe_diagnostic_and_retryability(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    install_tutor(monkeypatch)
    session = await tutor_session(student)
    await activity(student, session)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    uploaded = await student.post(
        f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
        content=photo_bytes(),
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert uploaded.status_code == 202

    def reject(_provider: ProviderConfig, _request: ModelRequest) -> ModelResult:
        raise ProviderError("invalid_request")

    monkeypatch.setattr(worker, "complete", reject)
    assert worker.run_once(engine)
    result = (await latest(student, session))["operations"][-1]
    assert result["status"] == "failed"
    assert result["error_code"] == "invalid_request"
    assert result["retryable"] is False
    assert result["safe_error"] == (
        "The photo reader rejected the request. Ask an adult to check the model and "
        "connection settings. Your work is saved."
    )
    assert (await student.post(f"/api/v1/operations/{result['id']}/retry")).status_code == 409


@pytest.mark.anyio
@pytest.mark.parametrize("source", ["reference_text", "reference_photo"])
async def test_reference_is_only_for_distinct_generation_never_review(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    original = "ORIGINAL HOMEWORK: Explain why the twelve original plants lost mass."
    requests = install_tutor(monkeypatch, reference=original)
    session = await tutor_session(student)
    problem = await activity(
        student,
        session,
        source=source,
        **({"reference_text": original} if source == "reference_text" else {}),
    )
    if source == "reference_photo":
        assert problem["activity_state"] == "reference_capture"
        link = await phone_link(student, problem)
        async with client(engine) as phone:
            assert (
                await phone.post(
                    "/api/v1/phone-upload/photos",
                    content=photo_bytes(),
                    headers={
                        "X-Photo-Token": link["url"].split("#capture=")[1],
                        "Idempotency-Key": str(uuid4()),
                    },
                )
            ).status_code == 202
        assert worker.run_once(engine)
        assert (await latest(student, session))["operations"][-1]["status"] == "queued"
    assert worker.run_once(engine)
    generation_request = requests[-1]
    assert generation_request.purpose == "generate" and original in str(
        generation_request.ordered_messages
    )
    problem = await latest(student, session)
    assert original not in problem["problem_text"]
    result = await student.post(
        f"/api/v1/problems/{problem['id']}/submissions",
        json={"version": problem["version"], "text": "I compare the seedlings."},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert result.status_code == 202
    assert worker.run_once(engine)
    assert requests[-1].purpose == "review"
    assert original not in str(requests[-1].ordered_messages)
    assert "NEVER" in requests[-2].system_instruction


@pytest.mark.anyio
async def test_settings_export_ownership_and_demo_boundaries(
    adult: AsyncClient, student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests = install_tutor(monkeypatch)
    session = await tutor_session(student)
    await activity(student, session)
    assert worker.run_once(engine)
    settings = await student.post(
        f"/api/v1/tutor/sessions/{session['id']}/settings",
        json={"initiative": "learner_led", "difficulty": "introductory"},
    )
    assert settings.status_code == 200
    assert settings.json()["initiative"] == "learner_led"
    assert settings.json()["difficulty"] == "introductory"
    assert (
        await student.post(
            f"/api/v1/tutor/sessions/{session['id']}/settings",
            json={"initiative": "solve_everything"},
        )
    ).status_code == 422
    problem = await latest(student, session)
    assert (
        await student.post(
            f"/api/v1/problems/{problem['id']}/submissions",
            json={"version": problem["version"], "kind": "hint", "help_level": 4},
            headers={"Idempotency-Key": str(uuid4())},
        )
    ).status_code == 403
    assert (
        await student.post(
            f"/api/v1/problems/{problem['id']}/submissions",
            json={"version": problem["version"], "kind": "hint", "help_level": 2},
            headers={"Idempotency-Key": str(uuid4())},
        )
    ).status_code == 202
    assert worker.run_once(engine)
    assert "unsolicited" in requests[-1].system_instruction
    assert "Difficulty: easier" in requests[-1].system_instruction
    exported = await adult.post(f"/api/v1/admin/learners/{session['learner_id']}/export")
    assert exported.status_code == 200
    assert exported.json()["sessions"][-1]["topic"] == session["topic"]
    async with client(engine) as stranger:
        assert (await stranger.get(f"/api/v1/tutor/sessions/{session['id']}")).status_code == 401
        assert (
            await stranger.post(
                f"/api/v1/tutor/sessions/{session['id']}/settings", json={"initiative": "balanced"}
            )
        ).status_code == 401
    assert (await student.get("/api/v1/sessions")).status_code == 404
    monkeypatch.setenv("APP_MODE", "demo")
    features = (await student.get(f"/api/v1/learners/{session['learner_id']}/features")).json()
    assert features["tutoring_available"] is False
    assert (
        await student.post(
            "/api/v1/tutor/sessions",
            json={"learner_id": session["learner_id"], "topic": "History"},
            headers={"Idempotency-Key": str(uuid4())},
        )
    ).status_code == 403


@pytest.mark.anyio
async def test_canceled_photo_stage_and_expired_worker_do_not_resume(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    install_tutor(monkeypatch)
    session = await tutor_session(student)
    await activity(student, session)
    work = worker.claim(engine)
    assert work is not None
    prepared = worker.prepare(engine, work)
    assert prepared is not None
    with Session(engine) as db:
        job = db.get(Job, work.job_id)
        assert job is not None
        job.lease_expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    result = ModelResult(
        model_id="fixture-v1",
        validated_payload=ActivityPayload(
            problem_text="This expired worker must not assign this activity.",
            concept_focus="Stale work",
            success_criteria=["Explain one observation."],
        ),
    )
    assert worker.finish(engine, work, result) is False
    assert (
        await student.post(f"/api/v1/operations/{work.submission_id}/cancel")
    ).status_code == 200
    assert not worker.run_once(engine)
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(TutorTurn)) == 0
        saved = db.get(PracticeSession, UUID(session["id"]))
        assert saved is not None and saved.status == "open"


@pytest.mark.anyio
async def test_legacy_external_api_cannot_put_homework_in_tutor_session(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ENABLE_EXTERNAL_PROBLEMS", "true")
    session = await tutor_session(student)
    response = await student.post(
        f"/api/v1/sessions/{session['id']}/external-problem",
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert response.status_code == 404
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ProblemInstance)) == 0


@pytest.mark.anyio
async def test_copied_assignment_is_not_accepted_as_generated_practice(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = "Explain the exact sequence of events in this supplied homework assignment."
    session = await tutor_session(student)
    await activity(student, session, source="reference_text", reference_text=original)

    def copy(_provider: ProviderConfig, request: ModelRequest) -> ModelResult:
        return ModelResult(
            model_id=request.model_id,
            validated_payload=ActivityPayload(
                problem_text=original,
                concept_focus="Copied homework",
                success_criteria=["Explain one observation."],
            ),
        )

    monkeypatch.setattr(worker, "complete", copy)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    assert problem["activity_state"] == "generating"
    assert problem["operations"][-1]["status"] == "failed"
    assert "repeated" in problem["operations"][-1]["safe_error"]
    assert original != problem["problem_text"]


@pytest.mark.anyio
@pytest.mark.parametrize("column,value", [("mode", "anything"), ("initiative", "solve")])
async def test_tutoring_session_database_enforces_allowed_modes(
    student: AsyncClient, engine: Engine, column: str, value: str
) -> None:
    session = await tutor_session(student)
    with Session(engine) as db:
        row = db.get(PracticeSession, UUID(session["id"]))
        assert row is not None
        setattr(row, column, value)
        with pytest.raises(IntegrityError):
            db.commit()


@pytest.mark.anyio
@pytest.mark.parametrize(
    "photo_boundary,text_boundary", [("local_network", "cloud"), ("cloud", "local_network")]
)
async def test_photo_and_text_processing_boundaries_are_separately_visible(
    student: AsyncClient,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    photo_boundary: str,
    text_boundary: str,
) -> None:
    from math_tutor import providers

    def route(
        _db: Session, _config: object, stage: str, _learner_id: UUID
    ) -> tuple[str, ProviderConfig]:
        return "synthetic", ProviderConfig.model_validate(
            {
                "adapter": "compatible",
                "model": "synthetic-boundary-test",
                "data_boundary": photo_boundary if stage == "vision" else text_boundary,
            }
        )

    monkeypatch.setattr(providers, "authorize_route", route)
    learner = await signed_in_id(student)
    features = (await student.get(f"/api/v1/learners/{learner}/features")).json()
    assert features["text_processing"] == text_boundary
    assert ("cloud provider" if photo_boundary == "cloud" else "private network") in features[
        "photo_status"
    ]
    assert "automatically" in features["photo_status"]


@pytest.mark.anyio
@pytest.mark.parametrize("source", ["reference_text", "reference_photo"])
async def test_reference_export_is_typed_complete_and_adult_only(
    adult: AsyncClient,
    student: AsyncClient,
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
    source: str,
) -> None:
    original = (
        "Synthetic original homework reference retained for the learner's authenticated export."
    )
    install_tutor(monkeypatch, reference=original)
    session = await tutor_session(student)
    problem = await activity(
        student,
        session,
        source=source,
        **({"reference_text": original} if source == "reference_text" else {}),
    )
    if source == "reference_photo":
        assert (
            await student.post(
                f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
                content=photo_bytes(),
                headers={"Idempotency-Key": str(uuid4())},
            )
        ).status_code == 202
        assert worker.run_once(engine)
    assert worker.run_once(engine)
    url = f"/api/v1/admin/learners/{session['learner_id']}/export"
    response = await adult.post(url)
    assert response.status_code == 200
    assert response.json()["reference_material"] == [
        {"problem_id": problem["id"], "source": source, "text": original}
    ]
    assert all(
        private not in response.json()["reference_material"][0]
        for private in ["parameters", "expected_result", "seed", "request_digest"]
    )
    assert response.headers["Cache-Control"] == "no-store"
    other = (await learner_ids(adult))[1]
    assert (await adult.post(f"/api/v1/admin/learners/{other}/export")).json()[
        "reference_material"
    ] == []
    async with client(engine) as stranger:
        assert (await stranger.post(url)).status_code == 401
        await sign_in_learner(adult, stranger, session["learner_id"])
        assert (await stranger.post(url)).status_code == 403


@pytest.mark.anyio
async def test_usable_reading_with_local_uncertainty_continues_with_qualified_evidence(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    note = "The secondary sketch's exact shaded-region count is uncertain; the written equation is legible."
    requests = install_tutor(monkeypatch, ambiguities=[note])
    session = await tutor_session(student)
    await activity(student, session)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    uploaded = await student.post(
        f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
        content=photo_bytes(),
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert uploaded.status_code == 202
    assert worker.run_once(engine)
    result = (await latest(student, session))["operations"][-1]
    assert result["reading"]["can_continue"] is True
    assert result["ambiguities"] == [note]
    assert result["feedback"] is None
    assert worker.run_once(engine)
    assert note in requests[-1].ordered_messages[-1].content
    assert "not the original image" in requests[-1].ordered_messages[-1].content
    assert requests[-1].private_image_bytes is None
    assert (await latest(student, session))["operations"][-1]["feedback"] is not None
    with Session(engine) as db:
        turn = db.scalar(select(TutorTurn).where(TutorTurn.submission_id == UUID(result["id"])))
        assert turn and turn.feedback
        assert turn.feedback["evidence_link"]["support"] == "uncertain"


@pytest.mark.anyio
@pytest.mark.parametrize("cancel", [False, True])
async def test_followup_receives_rejected_reading_and_specific_reason_without_regrading(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch, cancel: bool
) -> None:
    requests = install_tutor(monkeypatch, quality="uncertain")
    session = await tutor_session(student)
    await activity(student, session)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    uploaded = await student.post(
        f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
        content=photo_bytes(),
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert uploaded.status_code == 202 and worker.run_once(engine)
    rejected = (await latest(student, session))["operations"][-1]
    if cancel:
        assert (
            await student.post(f"/api/v1/operations/{rejected['id']}/cancel")
        ).status_code == 200
    assert not worker.run_once(engine)
    sent = await student.post(
        f"/api/v1/problems/{problem['id']}/submissions",
        json={"version": problem["version"], "text": "Which part of my photo needs clarification?"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert sent.status_code == 202 and worker.run_once(engine)
    request = requests[-1]
    assert request.purpose == "review" and request.private_image_bytes is None
    messages = "\n".join(message.content for message in request.ordered_messages)
    assert "REJECTED/UNCERTAIN" in messages
    assert "I measured each seedling" in messages
    assert "The second line overlaps the first" in messages
    assert "Rewrite the overlapping lines" in messages
    assert "Which part of my photo" in request.ordered_messages[-1].content
    assert (
        "Do not turn a readability question into an unrelated lesson" in request.system_instruction
    )
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Evaluation)) == 0
        row = db.get(Submission, UUID(rejected["id"]))
        assert row is not None and row.status == ("canceled" if cancel else "failed")


@pytest.mark.anyio
@pytest.mark.parametrize("source", ["reference_photo", "reading_photo"])
async def test_rejected_reference_discussion_preserves_uncertainty_through_retry_and_history(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    reference = "UNCERTAIN ORIGINAL: Explain why the twelve plants lost mass."
    requests = install_tutor(monkeypatch, quality="uncertain", reference=reference)
    session = await tutor_session(student)
    problem = await activity(student, session, source=source)
    path = f"/api/v1/problems/{problem['id']}/submissions"
    body = {"version": problem["version"], "kind": "question", "text": "Which line is unclear?"}
    assert (
        await student.post(path, json=body, headers={"Idempotency-Key": str(uuid4())})
    ).status_code == 409
    uploaded = await student.post(
        f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
        content=photo_bytes(),
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert uploaded.status_code == 202 and worker.run_once(engine)
    report = (await latest(student, session))["operations"][-1]
    assert report["reading"]["can_continue"] is False
    headers = {"Idempotency-Key": str(uuid4())}
    first = await student.post(path, json=body, headers=headers)
    duplicate = await student.post(path, json=body, headers=headers)
    assert first.status_code == 202 and duplicate.json()["id"] == first.json()["id"]
    assert (
        await student.post(path, json=body, headers={"Idempotency-Key": str(uuid4())})
    ).status_code == 409

    def unavailable(*_args: object) -> ModelResult:
        raise ProviderError("timeout", True)

    with monkeypatch.context() as outage:
        outage.setattr(worker, "complete", unavailable)
        assert worker.run_once(engine)
    failed = (await student.get(f"/api/v1/operations/{first.json()['id']}")).json()
    assert failed["retryable"] is True
    assert (await student.post(f"/api/v1/operations/{failed['id']}/retry")).status_code == 202
    with Session(engine) as db:
        job = db.scalar(select(Job).where(Job.submission_id == UUID(failed["id"])))
        assert job is not None
        job.available_at = utcnow() - timedelta(seconds=1)
        db.commit()
    assert worker.run_once(engine)
    duplicate = await student.post(path, json=body, headers=headers)
    assert duplicate.status_code == 202 and duplicate.json()["id"] == failed["id"]
    assert duplicate.json()["feedback"]["learning_observation"]["assessment"] == "not_assessed"
    changed = await student.post(path, json={**body, "text": "Changed request"}, headers=headers)
    assert changed.status_code == 409
    assert (
        await student.post(path, json=body, headers={"Idempotency-Key": str(uuid4())})
    ).status_code == 409

    # The source report must survive after it falls outside the 12-turn history.
    for index in range(13):
        current = await latest(student, session)
        sent = await student.post(
            path,
            json={
                "version": current["version"],
                "kind": "question",
                "text": f"Clarify line {index}.",
            },
            headers={"Idempotency-Key": str(uuid4())},
        )
        assert sent.status_code == 202 and worker.run_once(engine)
    request = requests[-1]
    assert request.purpose == "review" and request.private_image_bytes is None
    assert reference in request.ordered_messages[-1].content
    assert "REJECTED/UNCERTAIN" in request.ordered_messages[-1].content
    assert "overlapping lines" in request.ordered_messages[-1].content
    assert "no assigned practice task" in request.system_instruction
    assert "without solving" in request.system_instruction
    current = await latest(student, session)
    assert current["activity_state"] == "reference_capture" and current["passage"] is None
    assert current["operations"][0]["status"] == "failed"
    assert all(
        operation["feedback"]["learning_observation"]["assessment"] == "not_assessed"
        for operation in current["operations"][1:]
    )
    with Session(engine) as db:
        row = db.get(ProblemInstance, UUID(problem["id"]))
        assert row is not None and row.parameters.get("reference", "") == ""
        assert row.expected_result == {}
        assert db.scalar(select(func.count()).select_from(Evaluation)) == 0
        assert db.scalar(select(func.count()).select_from(ProgressEvent)) == 0


@pytest.mark.anyio
async def test_reference_discussion_rejects_work_and_other_learners(
    adult: AsyncClient, student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    install_tutor(monkeypatch, quality="uncertain")
    session = await tutor_session(student)
    problem = await activity(student, session, source="reference_photo")
    uploaded = await student.post(
        f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
        content=photo_bytes(),
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert uploaded.status_code == 202 and worker.run_once(engine)
    path = f"/api/v1/problems/{problem['id']}/submissions"
    body = {"version": problem["version"], "kind": "question", "text": "Explain the uncertainty."}
    for invalid in (
        {"kind": "answer"},
        {"kind": "hint"},
        {"text": " "},
        {"work_text": "This is my answer."},
        {"help_level": 1},
    ):
        rejected = await student.post(
            path, json={**body, **invalid}, headers={"Idempotency-Key": str(uuid4())}
        )
        assert rejected.status_code == 409
    async with client(engine) as other:
        await sign_in_learner(adult, other, (await learner_ids(adult))[1])
        rejected = await other.post(path, json=body, headers={"Idempotency-Key": str(uuid4())})
        assert rejected.status_code == 404
        assert (await other.get(f"/api/v1/operations/{uploaded.json()['id']}")).status_code == 404
    assert (await student.post(f"/api/v1/sessions/{session['id']}/finish")).status_code == 200
    assert (
        await student.post(path, json=body, headers={"Idempotency-Key": str(uuid4())})
    ).status_code == 409


@pytest.mark.anyio
@pytest.mark.parametrize("stage", ["interpreting_reference", "reference_discussion"])
async def test_source_retry_closes_when_clear_retake_advances_to_failed_generation(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    install_tutor(monkeypatch, quality="uncertain")
    session = await tutor_session(student)
    problem = await activity(student, session, source="reference_photo")
    photo_path = f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}"
    uploaded = await student.post(
        photo_path, content=photo_bytes(), headers={"Idempotency-Key": str(uuid4())}
    )
    assert uploaded.status_code == 202

    def unavailable(*_args: object) -> ModelResult:
        raise ProviderError("timeout", True)

    if stage == "reference_discussion":
        assert worker.run_once(engine)
        discussion = await student.post(
            f"/api/v1/problems/{problem['id']}/submissions",
            json={
                "version": problem["version"],
                "kind": "question",
                "text": "Which line is unclear?",
            },
            headers={"Idempotency-Key": str(uuid4())},
        )
        assert discussion.status_code == 202
        original = discussion.json()
    else:
        original = uploaded.json()
    with monkeypatch.context() as outage:
        outage.setattr(worker, "complete", unavailable)
        assert worker.run_once(engine)
    original_path = f"/api/v1/operations/{original['id']}"
    assert (await student.get(original_path)).json()["retryable"] is True
    install_tutor(monkeypatch, quality="clear")
    retake = await student.post(
        photo_path, content=photo_bytes(), headers={"Idempotency-Key": str(uuid4())}
    )
    assert retake.status_code == 202 and worker.run_once(engine)
    generating = await latest(student, session)
    assert generating["activity_state"] == "generating"
    assert generating["version"] == problem["version"]
    with monkeypatch.context() as outage:
        outage.setattr(worker, "complete", unavailable)
        assert worker.run_once(engine)
    generation = (await student.get(f"/api/v1/operations/{retake.json()['id']}")).json()
    assert generation["status"] == "failed" and generation["retryable"] is True
    assert (await student.get(original_path)).json()["retryable"] is False
    assert (await student.post(original_path + "/retry")).status_code == 409


@pytest.mark.anyio
async def test_reference_discussion_retry_requires_retained_rejected_report(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    install_tutor(monkeypatch, quality="uncertain")
    session = await tutor_session(student)
    problem = await activity(student, session, source="reference_photo")
    uploaded = await student.post(
        f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
        content=photo_bytes(),
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert uploaded.status_code == 202 and worker.run_once(engine)
    sent = await student.post(
        f"/api/v1/problems/{problem['id']}/submissions",
        json={"version": problem["version"], "kind": "question", "text": "Which line is unclear?"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert sent.status_code == 202

    def unavailable(*_args: object) -> ModelResult:
        raise ProviderError("timeout", True)

    monkeypatch.setattr(worker, "complete", unavailable)
    assert worker.run_once(engine)
    path = f"/api/v1/operations/{sent.json()['id']}"
    assert (await student.get(path)).json()["retryable"] is True
    with Session(engine) as db:
        report = db.scalar(
            select(Interpretation).where(
                Interpretation.submission_id == UUID(uploaded.json()["id"])
            )
        )
        assert report is not None
        db.delete(report)
        db.commit()
    assert (await student.get(path)).json()["retryable"] is False
    assert (await student.post(path + "/retry")).status_code == 409


@pytest.mark.anyio
@pytest.mark.parametrize("repair", ["typed", "retake"])
async def test_source_discussion_never_enters_later_practice_review(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch, repair: str
) -> None:
    reference = "ORIGINAL SOURCE ASSIGNMENT: Explain why the twelve plants lost mass."
    install_tutor(monkeypatch, quality="uncertain", reference=reference)
    session = await tutor_session(student)
    problem = await activity(student, session, source="reference_photo")
    uploaded = await student.post(
        f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}",
        content=photo_bytes(),
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert uploaded.status_code == 202 and worker.run_once(engine)

    def unavailable(*_args: object) -> ModelResult:
        raise ProviderError("timeout", True)

    for outcome in ("completed", "failed", "canceled"):
        current = await latest(student, session)
        discussion = await student.post(
            f"/api/v1/problems/{problem['id']}/submissions",
            json={
                "version": current["version"],
                "kind": "question",
                "text": f"SOURCE CORRECTION {outcome}: the assignment actually says fourteen plants.",
            },
            headers={"Idempotency-Key": str(uuid4())},
        )
        assert discussion.status_code == 202
        if outcome == "canceled":
            assert (
                await student.post(f"/api/v1/operations/{discussion.json()['id']}/cancel")
            ).status_code == 200
        elif outcome == "failed":
            with monkeypatch.context() as outage:
                outage.setattr(worker, "complete", unavailable)
                assert worker.run_once(engine)
        else:
            assert worker.run_once(engine)
        assert (await latest(student, session))["operations"][-1]["status"] == outcome
    requests = install_tutor(monkeypatch, quality="clear", reference=reference)
    if repair == "typed":
        await activity(student, session, source="reference_text", reference_text=reference)
    else:
        current = await latest(student, session)
        retake = await student.post(
            f"/api/v1/problems/{problem['id']}/photos?version={current['version']}",
            content=photo_bytes(),
            headers={"Idempotency-Key": str(uuid4())},
        )
        assert retake.status_code == 202 and worker.run_once(engine)
        assert (await latest(student, session))["activity_state"] == "generating"
    assert worker.run_once(engine)
    current = await latest(student, session)
    assert current["activity_state"] == "ready"
    work = await student.post(
        f"/api/v1/problems/{current['id']}/submissions",
        json={
            "version": current["version"],
            "text": "CURRENT LEARNER WORK: I record equal-time observations.",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert work.status_code == 202 and worker.run_once(engine)
    request = requests[-1]
    assert request.purpose == "review"
    context = "\n".join(message.content for message in request.ordered_messages)
    assert "CURRENT LEARNER WORK" in context
    assert "SOURCE CORRECTION" not in context and reference not in context
    assert all(
        turn["feedback"]["learning_observation"]["assessment"] == "not_assessed"
        for turn in (await latest(student, session))["operations"]
        if turn["feedback"] and turn["text"].startswith("SOURCE CORRECTION")
    )


@pytest.mark.anyio
async def test_conversation_spans_activities_and_more_than_four_exchanges_but_not_other_sessions(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests = install_tutor(monkeypatch)
    session = await tutor_session(student)
    other = await tutor_session(student, "Separate synthetic session")
    for target, count, marker in [
        (other, 1, "OTHER_SESSION_CONTENT"),
        (session, 6, "EARLIER_REASONING"),
    ]:
        await activity(student, target)
        assert worker.run_once(engine)
        problem = await latest(student, target)
        for index in range(count):
            result = await student.post(
                f"/api/v1/problems/{problem['id']}/submissions",
                json={
                    "version": problem["version"],
                    "text": f"{marker}_{index}: I compared observations.",
                },
                headers={"Idempotency-Key": str(uuid4())},
            )
            assert result.status_code == 202, result.text
            assert worker.run_once(engine)
            checked = await latest(student, target)
            assert checked["operations"][-1]["status"] == "completed", checked["operations"][-1]
            problem = checked
    await activity(student, session)
    assert worker.run_once(engine)
    problem = await latest(student, session)
    result = await student.post(
        f"/api/v1/problems/{problem['id']}/submissions",
        json={
            "version": problem["version"],
            "text": "How does this connect to my earlier reasoning?",
        },
        headers={"Idempotency-Key": str(uuid4())},
    )
    assert result.status_code == 202 and worker.run_once(engine)
    request = requests[-1]
    context = "\n".join(message.content for message in request.ordered_messages)
    assert "EARLIER_REASONING_0" in context and "EARLIER_REASONING_5" in context
    assert "OTHER_SESSION_CONTENT" not in context
    assert len(request.ordered_messages) == 14
    assert request.ordered_messages[-2].content.startswith("Saved learning evidence")
    assert request.ordered_messages[0].role == "user"
    assert request.ordered_messages[-1].role == "user"


@pytest.mark.anyio
@pytest.mark.parametrize("source", ["topic", "reference_text", "reference_photo"])
async def test_session_and_first_activity_start_atomically_and_retry_once(
    student: AsyncClient, engine: Engine, source: str
) -> None:
    key = str(uuid4())
    body = {
        "learner_id": await signed_in_id(student),
        "topic": "Synthetic first activity",
        "initial_activity": {
            "source": source,
            **(
                {"reference_text": "Synthetic passage for related practice."}
                if source == "reference_text"
                else {}
            ),
        },
    }
    response = await student.post(
        "/api/v1/tutor/sessions", json=body, headers={"Idempotency-Key": key}
    )
    assert response.status_code == 201, response.text
    session = response.json()
    assert len(session["problems"]) == 1
    problem = session["problems"][0]
    assert problem["reference_source"] == source
    assert problem["activity_state"] == (
        "reference_capture" if source == "reference_photo" else "generating"
    )
    repeated = await student.post(
        "/api/v1/tutor/sessions", json=body, headers={"Idempotency-Key": key}
    )
    assert repeated.status_code == 201
    assert repeated.json() == session
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ProblemInstance)) == 1
        assert db.scalar(select(func.count()).select_from(Job)) == (
            0 if source == "reference_photo" else 1
        )
    conflict = await student.post(
        "/api/v1/tutor/sessions",
        json={**body, "topic": "Changed"},
        headers={"Idempotency-Key": key},
    )
    assert conflict.status_code == 409
