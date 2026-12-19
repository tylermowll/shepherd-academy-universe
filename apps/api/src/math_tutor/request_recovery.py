"""Server-owned exclusion of delayed tutor commands after explicit resolution."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from math_tutor.adapters.db.models import (
    CancelledTutorRequest,
    PracticeSession,
    ProblemInstance,
    Submission,
)


def require_uncancelled(db: Session, learner_id: UUID, key: str) -> None:
    # Mutations hold BEGIN IMMEDIATE, so resolution and acceptance are serialized.
    if db.get(CancelledTutorRequest, (learner_id, key)) is not None:
        raise HTTPException(409, "This request was closed during recovery. Start a new request.")


def accepted_request(
    db: Session, learner_id: UUID, key: str
) -> PracticeSession | ProblemInstance | Submission | None:
    """Acceptance and recovery share one key space per learner.

    An atomic session start owns the receipt for its initial activity too.
    Check the session first, before looking for a standalone activity.
    """
    session = db.scalar(
        select(PracticeSession).where(
            PracticeSession.learner_id == learner_id, PracticeSession.request_key == key
        )
    )
    if session is not None:
        return session
    problem = db.scalar(
        select(ProblemInstance)
        .join(PracticeSession)
        .where(
            PracticeSession.learner_id == learner_id,
            PracticeSession.mode == "ai_tutor",
            ProblemInstance.request_key == key,
        )
    )
    if problem is not None:
        return problem
    return db.scalar(
        select(Submission).where(Submission.learner_id == learner_id, Submission.request_key == key)
    )
