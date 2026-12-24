from fastapi import APIRouter, Response, status

from app.api.deps import Client, CurrentSession, DbSession
from app.models import User
from app.schemas.auth import LoginRequest, LoginResponse, PasswordChange
from app.schemas.user import UserRead
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(
    data: LoginRequest, db: DbSession, client: Client, response: Response
) -> LoginResponse:
    token, session = auth_service.login(
        db,
        email=data.email,
        password=data.password.get_secret_value(),
        client=client,
    )
    response.headers["Cache-Control"] = "no-store"
    return LoginResponse(
        access_token=token,
        expires_at=session.expires_at,
        user=UserRead.model_validate(session.user),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(db: DbSession, session: CurrentSession) -> None:
    auth_service.logout(db, session)


@router.get("/me", response_model=UserRead)
def read_me(session: CurrentSession) -> User:
    return session.user


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    data: PasswordChange, db: DbSession, session: CurrentSession, client: Client
) -> None:
    auth_service.change_password(
        db,
        session,
        current_password=data.current_password.get_secret_value(),
        new_password=data.new_password.get_secret_value(),
        client=client,
    )
