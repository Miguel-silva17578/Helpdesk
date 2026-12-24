import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.models import LoginAttempt, User, UserSession
from app.repositories import auth_repository, user_repository
from app.services.errors import (
    ConflictError,
    InvalidCredentialsError,
    TooManyAttemptsError,
)
from app.services.password_policy import validate_new_password

logger = logging.getLogger("helpdesk.security")

ATTEMPT_WINDOW = timedelta(minutes=15)
MAX_ATTEMPTS_PER_ACCOUNT = 5
MAX_ATTEMPTS_PER_CLIENT = 30


def login(
    db: Session, *, email: str, password: str, client: str
) -> tuple[str, UserSession]:
    """Confere a senha e abre uma sessão. Devolve o token e a sessão."""
    _register_attempt(db, email=email, client=client)

    user = user_repository.get_by_email(db, email)
    password_hash = user.password_hash if user else None
    valid = security.verify_password(password, password_hash)

    if valid and user is not None:
        # Trava o usuário e relê os dados: se a senha mudou ou a conta foi
        # desativada durante a verificação, este login não pode valer.
        user_repository.lock(db, user)
        valid = user.is_active and user.password_hash == password_hash

    if not valid or user is None:
        db.rollback()
        logger.warning("login_failed client=%s", client)
        raise InvalidCredentialsError("E-mail ou senha inválidos.")

    now = datetime.now(timezone.utc)
    if security.password_needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(password)

    token = security.generate_token()
    session = UserSession(
        user=user,
        token_hash=security.hash_token(token),
        created_at=now,
        expires_at=now + timedelta(hours=settings.session_hours),
    )
    db.add(session)
    auth_repository.delete_expired_sessions(db, user.id, now)
    auth_repository.delete_attempts(db, client=client, email=email)
    db.commit()

    logger.info("login_succeeded user_id=%s client=%s", user.id, client)
    return token, session


def authenticate(db: Session, token: str) -> UserSession | None:
    return auth_repository.get_valid_session(
        db, security.hash_token(token), datetime.now(timezone.utc)
    )


def logout(db: Session, session: UserSession) -> None:
    auth_repository.delete_session(db, session.id)
    db.commit()


def change_password(
    db: Session,
    session: UserSession,
    *,
    current_password: str,
    new_password: str,
    client: str,
) -> None:
    """Troca a própria senha e encerra as outras sessões do usuário."""
    user = session.user
    session_id = session.id
    # Um token roubado não pode servir para adivinhar a senha atual.
    _register_attempt(db, email=user.email, client=client)

    user_repository.lock(db, user)
    if not security.verify_password(current_password, user.password_hash):
        db.rollback()
        logger.warning("password_change_failed user_id=%s", user.id)
        raise ConflictError("A senha atual está incorreta.")

    validate_new_password(new_password, email=user.email)
    if new_password == current_password:
        raise ConflictError("A nova senha deve ser diferente da atual.")

    user.password_hash = security.hash_password(new_password)
    user.must_change_password = False
    db.flush()
    auth_repository.delete_user_sessions(db, user.id, keep_session_id=session_id)
    auth_repository.delete_attempts(db, client=client, email=user.email)
    db.commit()
    logger.info("password_changed user_id=%s", user.id)


def _register_attempt(db: Session, *, email: str, client: str) -> None:
    """Registra a tentativa e a recusa se o limite foi atingido.

    O registro é gravado antes da contagem e da verificação da senha, para que
    requisições simultâneas não consigam passar juntas pelo limite.
    """
    since = datetime.now(timezone.utc) - ATTEMPT_WINDOW
    auth_repository.delete_attempts_before(db, since)
    attempt = LoginAttempt(email=email, client=client)
    db.add(attempt)
    db.flush()
    attempt_id = attempt.id
    db.commit()

    by_account = auth_repository.count_attempts(
        db, client=client, since=since, email=email
    )
    by_client = auth_repository.count_attempts(db, client=client, since=since)
    if (
        by_account > MAX_ATTEMPTS_PER_ACCOUNT
        or by_client > MAX_ATTEMPTS_PER_CLIENT
    ):
        # Tentativas recusadas não prolongam o bloqueio.
        auth_repository.delete_attempt(db, attempt_id)
        db.commit()
        logger.warning("login_throttled client=%s", client)
        raise TooManyAttemptsError(
            "Muitas tentativas. Aguarde alguns minutos e tente de novo.",
            headers={"Retry-After": str(int(ATTEMPT_WINDOW.total_seconds()))},
        )
