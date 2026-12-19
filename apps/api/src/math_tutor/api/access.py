"""Shared transaction, role, ownership and CSRF boundary."""

from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from math_tutor.adapters.db.models import DeviceSession, Learner
from math_tutor.api.auth import CSRF_HEADER, SESSION_COOKIE, csrf_matches, engine_for
from math_tutor.auth import get_valid_session, register_login_attempt


def transaction(request: Request) -> Iterator[Session]:
    with Session(engine_for(request), expire_on_commit=False) as db:
        # Image previews and upload preflight only read. Uploads explicitly
        # acquire the write lock and revalidate after decoding.
        image_request = request.method == "POST" and request.scope["route"].path in {
            "/api/v1/problems/{problem_id}/photos",
            "/api/v1/images/preview",
            "/api/v1/phone-upload/photos",
            "/api/v1/phone-upload/preview",
        }
        if request.method not in {"GET", "HEAD", "OPTIONS"} and not image_request:
            db.connection(execution_options={"sqlite_begin_immediate": True})
        yield db
        db.commit()


# Commit before sending success: the browser may immediately request the new state.
Database = Annotated[Session, Depends(transaction, scope="function")]


def _authenticated(request: Request, db: Session) -> DeviceSession:
    row = get_valid_session(db, request.cookies.get(SESSION_COOKIE, ""))
    if row is None:
        raise HTTPException(401, "Sign in to continue.")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and not csrf_matches(
        request.headers.get(CSRF_HEADER), row.csrf_token
    ):
        raise HTTPException(403, "CSRF validation failed.")
    return row


def principal(request: Request, db: Database) -> DeviceSession:
    row = _authenticated(request, db)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        wait = register_login_attempt("mutation:" + str(row.id), limit=60)
        if wait is not None:
            raise HTTPException(
                429, "Too many operations. Try again shortly.", headers={"Retry-After": "60"}
            )
    return row


Principal = Annotated[DeviceSession, Depends(principal)]


def adult(actor: Principal) -> DeviceSession:
    if actor.role != "adult":
        raise HTTPException(403, "Adult access required.")
    return actor


Adult = Annotated[DeviceSession, Depends(adult)]


def managed_learner(db: Session, actor: Adult, learner_id: UUID) -> Learner:
    """Account administration, export and deletion only."""
    adult(actor)
    row = db.get(Learner, learner_id)
    if row is None or not row.enabled or row.deleted_at is not None:
        raise HTTPException(404, "Not found.")
    return row


def learner(actor: Principal) -> DeviceSession:
    if actor.role != "learner" or actor.learner_id is None:
        raise HTTPException(403, "Sign in with a learner account to continue.")
    return actor


LearnerSession = Annotated[DeviceSession, Depends(learner)]


def require_owner(actor: DeviceSession, learner_id: UUID) -> None:
    """Check the authenticated learner against the requested or persisted owner."""
    if learner(actor).learner_id != learner_id:
        raise HTTPException(404, "Not found.")


def revalidate_learner(request: Request, db: Session) -> DeviceSession:
    # Transactions retain ORM objects across commit. Check revocation after
    # network I/O or decoding without charging a second request to the quota.
    db.expire_all()
    return learner(_authenticated(request, db))
