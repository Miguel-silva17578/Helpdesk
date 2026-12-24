from typing import Annotated

from fastapi import APIRouter, Path, Query, status

from app.api.deps import AdminUser, DbSession
from app.models import User
from app.schemas.user import (
    PasswordReset,
    UserCreate,
    UserPage,
    UserRead,
    UserUpdate,
)
from app.services import user_service

# Todas as rotas deste arquivo exigem o perfil de administrador.
router = APIRouter(prefix="/users", tags=["users"])

UserId = Annotated[int, Path(ge=1, le=2_147_483_647)]


@router.get("")
def list_users(
    db: DbSession,
    _admin: AdminUser,
    assignable: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> UserPage:
    users, total = user_service.list_users(
        db, assignable=assignable, limit=limit, offset=offset
    )
    return UserPage(
        items=[UserRead.model_validate(user) for user in users], total=total
    )


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, db: DbSession, admin: AdminUser) -> User:
    return user_service.create_user(
        db,
        name=data.name,
        email=data.email,
        password=data.password.get_secret_value(),
        role=data.role,
        must_change_password=True,
        actor_id=admin.id,
    )


@router.get("/{user_id}", response_model=UserRead)
def read_user(user_id: UserId, db: DbSession, _admin: AdminUser) -> User:
    return user_service.get_user(db, user_id)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: UserId, data: UserUpdate, db: DbSession, admin: AdminUser
) -> User:
    return user_service.update_user(db, user_id, data, actor_id=admin.id)


@router.post("/{user_id}/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    user_id: UserId, data: PasswordReset, db: DbSession, admin: AdminUser
) -> None:
    user_service.reset_password(
        db,
        user_id,
        new_password=data.new_password.get_secret_value(),
        actor_id=admin.id,
    )
