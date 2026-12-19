"""Photo preflight, serialized retries, and cleanup on transaction failure."""

import asyncio
from uuid import uuid4

import pytest
from fastapi import Request
from httpx2 import AsyncClient, Response
from sqlalchemy import event, func, select
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session
from test_workflows import adult as adult
from test_workflows import anyio_backend as anyio_backend
from test_workflows import engine as engine
from test_workflows import phone_link, photo_bytes, start
from test_workflows import student as student

from math_tutor.adapters.db.models import Job, Submission
from math_tutor.adapters.images import object_root
from math_tutor.api import photos


@pytest.mark.anyio
async def test_concurrent_direct_photo_retries(
    student: AsyncClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, problem = await start(student)
    path = f"/api/v1/problems/{problem['id']}/photos?version={problem['version']}"
    headers = {"Idempotency-Key": str(uuid4())}
    image = photo_bytes()

    async def upload(kind: str = "answer") -> Response:
        return await student.post(f"{path}&kind={kind}", content=image, headers=headers)

    first = await upload()
    assert first.status_code == 202
    # Release both retries on the same event loop turn, after actual decoding
    # but before either has reacquired the SQLite write lock.
    decode = photos.receive_image
    ready = asyncio.Barrier(2)

    async def together(request: Request) -> tuple[bytes, str]:
        result = await decode(request)
        await asyncio.wait_for(ready.wait(), timeout=10)
        return result

    monkeypatch.setattr(photos, "receive_image", together)
    retries = await asyncio.gather(upload(), upload())
    for retry in retries:
        assert retry.status_code == 202, retry.text
        assert retry.json() == first.json()
    conflicts = await asyncio.gather(upload("question"), upload("question"))
    assert [r.status_code for r in conflicts] == [409, 409]
    assert len(list(object_root().iterdir())) == 1
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Submission)) == 1
        assert db.scalar(select(func.count()).select_from(Job)) == 1


@pytest.mark.anyio
async def test_preview_and_decode_do_not_need_the_writer(
    student: AsyncClient, engine: Engine
) -> None:
    _, problem = await start(student)
    link = await phone_link(student, problem)
    with Session(engine) as writer:
        writer.connection(execution_options={"sqlite_begin_immediate": True})
        for preview, path, headers in [
            ("images/preview", f"problems/{problem['id']}/photos?version=1", {}),
            (
                "phone-upload/preview",
                "phone-upload/photos",
                {"X-Photo-Token": link["url"].split("#capture=")[1]},
            ),
        ]:
            response = await student.post(
                f"/api/v1/{preview}", content=photo_bytes(), headers=headers
            )
            assert response.status_code == 200
            # Invalid bytes stop at decode, before the write transaction.
            rejected = await student.post(
                f"/api/v1/{path}",
                content=b"invalid",
                headers={**headers, "Idempotency-Key": str(uuid4())},
            )
            assert rejected.status_code == 422


@pytest.mark.anyio
async def test_failed_photo_commit_discards_file_and_job(
    student: AsyncClient, engine: Engine
) -> None:
    _, problem = await start(student)
    objects = object_root()

    @event.listens_for(engine, "commit")
    def fail_after_store(_connection: Connection) -> None:
        if any(objects.iterdir()):
            raise RuntimeError("synthetic photo commit failure")

    with pytest.raises(RuntimeError, match="synthetic photo commit failure"):
        await student.post(
            f"/api/v1/problems/{problem['id']}/photos?version=1",
            content=photo_bytes(),
            headers={"Idempotency-Key": str(uuid4())},
        )
    assert not any(objects.iterdir())
    with Session(engine) as db:
        assert db.scalar(select(Submission)) is None
        assert db.scalar(select(Job)) is None
