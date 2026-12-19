"""Private photos must still be available when released or retried."""

from datetime import timedelta

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from test_retention_recovery import upload
from test_tutoring import install_tutor
from test_workflows import adult as adult
from test_workflows import anyio_backend as anyio_backend
from test_workflows import engine as engine
from test_workflows import start
from test_workflows import student as student

from math_tutor import retention, worker
from math_tutor.adapters.db.models import DeviceSession, Job, ModelCall, Submission
from math_tutor.adapters.db.types import utcnow
from math_tutor.adapters.images import read_image
from math_tutor.adapters.providers.contracts import ProviderError
from math_tutor.api import photos


@pytest.mark.anyio
@pytest.mark.parametrize("change", ["expiry", "completion", "logout"])
async def test_download_rechecks_after_read(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    _, problem = await start(student)
    operation = await upload(student, problem["id"])

    def read_then_change(key: str) -> bytes:
        data = read_image(key)
        if change == "expiry":
            monkeypatch.setattr(retention, "utcnow", lambda: utcnow() + timedelta(hours=24))
        else:
            with Session(engine) as db:
                row = db.get(Submission, operation)
                assert row is not None
                if change == "completion":
                    row.status = "completed"
                else:
                    session = db.scalar(
                        select(DeviceSession).where(DeviceSession.learner_id == row.learner_id)
                    )
                    assert session is not None
                    session.revoked_at = utcnow()
                db.commit()
        return data

    monkeypatch.setattr(photos, "read_image", read_then_change)
    response = await student.get(f"/api/v1/submissions/{operation}/image")
    assert response.status_code == (401 if change == "logout" else 404)


@pytest.mark.anyio
async def test_photo_expiring_during_preparation_never_reaches_provider(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, problem = await start(student)
    operation = await upload(student, problem["id"])

    def read_then_expire(key: str) -> bytes:
        data = read_image(key)
        monkeypatch.setattr(retention, "utcnow", lambda: utcnow() + timedelta(hours=24))
        return data

    monkeypatch.setattr(worker, "read_image", read_then_expire)
    requests = install_tutor(monkeypatch)
    assert worker.run_once(engine)
    assert not requests
    result = (await student.get(f"/api/v1/operations/{operation}")).json()
    assert result["status"] == "failed" and not result["retryable"]
    assert result["safe_error"].startswith("Photo expired.")
    with Session(engine) as db:
        job = db.scalar(select(Job).where(Job.submission_id == operation))
        assert job is not None and job.call_count == 0
        assert db.scalar(select(ModelCall)) is None


@pytest.mark.anyio
@pytest.mark.parametrize("already_read", [False, True])
async def test_expiry_blocks_vision_retries_but_not_retries_from_saved_readings(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch, already_read: bool
) -> None:
    _, problem = await start(student)
    operation = await upload(student, problem["id"])
    path = f"/api/v1/operations/{operation}"
    if already_read:
        install_tutor(monkeypatch)
        assert worker.run_once(engine)

    def timeout(*_args: object) -> None:
        raise ProviderError("timeout", retryable=True)

    monkeypatch.setattr(worker, "complete", timeout)
    assert worker.run_once(engine)
    assert (await student.get(path)).json()["retryable"] is True
    with Session(engine) as db:
        row = db.get(Submission, operation)
        assert row is not None
        row.created_at = utcnow() - timedelta(hours=25)
        db.commit()

    for swept in (False, True):
        if swept:
            retention.sweep(engine)
        result = (await student.get(path)).json()
        assert result["retryable"] is already_read
        if not already_read:
            assert result["safe_error"].startswith("Photo expired.")
            assert (await student.post(path + "/retry")).status_code == 409
    if already_read:
        assert (await student.post(path + "/retry")).status_code == 202
