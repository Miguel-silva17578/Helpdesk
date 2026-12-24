from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.models import LoginAttempt, User, UserSession


def get_valid_session(
    db: Session, token_hash: str, now: datetime
) -> UserSession | None:
    return db.scalar(
        select(UserSession)
        .join(UserSession.user)
        .options(joinedload(UserSession.user).joinedload(User.role))
        .where(
            UserSession.token_hash == token_hash,
            UserSession.expires_at > now,
            User.is_active.is_(True),
        )
    )


def delete_session(db: Session, session_id: int) -> None:
    db.execute(delete(UserSession).where(UserSession.id == session_id))


def delete_user_sessions(
    db: Session, user_id: int, *, keep_session_id: int | None = None
) -> None:
    query = delete(UserSession).where(UserSession.user_id == user_id)
    if keep_session_id is not None:
        query = query.where(UserSession.id != keep_session_id)
    db.execute(query)


def delete_expired_sessions(db: Session, user_id: int, now: datetime) -> None:
    db.execute(
        delete(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.expires_at <= now,
        )
    )


def count_attempts(
    db: Session, *, client: str, since: datetime, email: str | None = None
) -> int:
    query = (
        select(func.count())
        .select_from(LoginAttempt)
        .where(LoginAttempt.client == client, LoginAttempt.created_at > since)
    )
    if email is not None:
        query = query.where(LoginAttempt.email == email)
    return db.scalar(query) or 0


def delete_attempt(db: Session, attempt_id: int) -> None:
    db.execute(delete(LoginAttempt).where(LoginAttempt.id == attempt_id))


def delete_attempts(db: Session, *, client: str, email: str) -> None:
    db.execute(
        delete(LoginAttempt).where(
            LoginAttempt.client == client,
            LoginAttempt.email == email,
        )
    )


def delete_attempts_before(db: Session, moment: datetime) -> None:
    db.execute(delete(LoginAttempt).where(LoginAttempt.created_at <= moment))
