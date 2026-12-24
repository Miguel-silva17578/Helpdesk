from fastapi import APIRouter, Depends, Response, status

from app.api.deps import (
    SESSION_COOKIE,
    Client,
    CurrentSession,
    DbSession,
    require_csrf_header,
)
from app.core.config import settings
from app.models import User
from app.schemas.auth import (
    BrowserLoginResponse,
    LoginRequest,
    LoginResponse,
    PasswordChange,
)
from app.schemas.user import UserRead
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(data: LoginRequest, db: DbSession, client: Client) -> LoginResponse:
    token, session = auth_service.login(
        db,
        email=data.email,
        password=data.password.get_secret_value(),
        client=client,
    )
    return LoginResponse(
        access_token=token,
        expires_at=session.expires_at,
        user=UserRead.model_validate(session.user),
    )


@router.post("/browser-login", dependencies=[Depends(require_csrf_header)])
def browser_login(
    data: LoginRequest, db: DbSession, client: Client, response: Response
) -> BrowserLoginResponse:
    """Login das telas web: o token vai em um cookie que a página não lê."""
    token, session = auth_service.login(
        db,
        email=data.email,
        password=data.password.get_secret_value(),
        client=client,
    )
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_hours * 3600,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )
    return BrowserLoginResponse(
        expires_at=session.expires_at,
        user=UserRead.model_validate(session.user),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(db: DbSession, session: CurrentSession, response: Response) -> None:
    auth_service.logout(db, session)
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )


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
