import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.models import RoleName, User
from app.repositories import auth_repository, user_repository
from app.schemas.user import UserUpdate
from app.services.errors import ConflictError, NotFoundError
from app.services.password_policy import validate_new_password

logger = logging.getLogger("helpdesk.security")


def list_users(
    db: Session, *, assignable: bool, limit: int, offset: int
) -> tuple[list[User], int]:
    return user_repository.list_page(
        db, assignable=assignable, limit=limit, offset=offset
    )


def get_user(db: Session, user_id: int) -> User:
    user = user_repository.get_by_id(db, user_id)
    if user is None:
        raise NotFoundError("Usuário não encontrado.")
    return user


def create_user(
    db: Session,
    *,
    name: str,
    email: str,
    password: str,
    role: RoleName,
    must_change_password: bool,
    actor_id: int | None = None,
) -> User:
    """Cria um usuário. actor_id é None quando a criação vem do terminal."""
    validate_new_password(password, email=email)
    user = User(
        name=name,
        email=email,
        password_hash=security.hash_password(password),
        role=user_repository.get_role(db, role),
        must_change_password=must_change_password,
    )
    db.add(user)
    _flush_unique_email(db)
    db.commit()
    logger.info(
        "user_created user_id=%s role=%s actor_id=%s", user.id, role, actor_id
    )
    return user


def update_user(
    db: Session, user_id: int, changes: UserUpdate, *, actor_id: int
) -> User:
    """Altera só os campos enviados e protege o último administrador."""
    fields = changes.model_dump(exclude_unset=True)
    changes_access = "role" in fields or "is_active" in fields
    if changes_access:
        user_repository.lock_admin_role(db)

    user = get_user(db, user_id)
    user_repository.lock(db, user)

    if changes_access:
        role = fields.get("role", user.role.name)
        is_active = fields.get("is_active", user.is_active)
        was_admin = user.is_active and user.role.name == RoleName.ADMIN
        stays_admin = is_active and role == RoleName.ADMIN
        if (
            was_admin
            and not stays_admin
            and not user_repository.count_other_active_admins(db, user.id)
        ):
            raise ConflictError("O sistema precisa de um administrador ativo.")

        if role != user.role.name or is_active != user.is_active:
            # Quem teve o acesso alterado precisa entrar de novo.
            auth_repository.delete_user_sessions(db, user.id)
        user.role = user_repository.get_role(db, RoleName(role))
        user.is_active = is_active

    if "name" in fields:
        user.name = fields["name"]
    if "email" in fields:
        user.email = fields["email"]

    _flush_unique_email(db)
    db.commit()
    logger.info(
        "user_updated user_id=%s fields=%s actor_id=%s",
        user.id,
        ",".join(sorted(fields)),
        actor_id,
    )
    return user


def reset_password(
    db: Session, user_id: int, *, new_password: str, actor_id: int
) -> None:
    """Define uma senha provisória e encerra as sessões do usuário."""
    if user_id == actor_id:
        raise ConflictError("Use a troca de senha para alterar a própria senha.")

    user = get_user(db, user_id)
    validate_new_password(new_password, email=user.email)
    user.password_hash = security.hash_password(new_password)
    user.must_change_password = True
    db.flush()
    auth_repository.delete_user_sessions(db, user.id)
    db.commit()
    logger.info("password_reset user_id=%s actor_id=%s", user.id, actor_id)


def _flush_unique_email(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        constraint = getattr(error.orig, "diag", None)
        if constraint and constraint.constraint_name == "ix_users_email":
            raise ConflictError("Já existe um usuário com este e-mail.") from None
        raise
