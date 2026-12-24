from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import STAFF_ROLES, Role, RoleName, User


def get_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def lock(db: Session, user: User) -> None:
    """Trava a linha do usuário e relê os dados atuais do banco."""
    db.scalars(
        select(User)
        .where(User.id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def list_page(
    db: Session, *, assignable: bool, limit: int, offset: int
) -> tuple[list[User], int]:
    """Com assignable, lista só quem pode ser responsável por um chamado."""
    conditions = (
        [User.is_active.is_(True), User.role.has(Role.name.in_(STAFF_ROLES))]
        if assignable
        else []
    )
    total = (
        db.scalar(select(func.count()).select_from(User).where(*conditions)) or 0
    )
    users = db.scalars(
        select(User)
        .options(joinedload(User.role))
        .where(*conditions)
        .order_by(User.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return list(users), total


def get_role(db: Session, name: RoleName) -> Role:
    return db.scalars(select(Role).where(Role.name == name.value)).one()


def lock_admin_role(db: Session) -> None:
    """Serializa mudanças que podem reduzir o número de administradores."""
    db.execute(
        select(Role.id)
        .where(Role.name == RoleName.ADMIN.value)
        .with_for_update(key_share=True)
    )


def count_other_active_admins(db: Session, user_id: int) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(User)
            .join(Role)
            .where(
                Role.name == RoleName.ADMIN.value,
                User.is_active.is_(True),
                User.id != user_id,
            )
        )
        or 0
    )
