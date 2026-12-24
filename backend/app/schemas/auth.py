from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import Email, Password, UserRead
from app.services.password_policy import MAX_LENGTH


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: Password = Field(max_length=MAX_LENGTH)


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
    user: UserRead


class BrowserLoginResponse(BaseModel):
    """Não inclui o token, que vai só no cookie, fora do alcance da página."""

    expires_at: datetime
    user: UserRead


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: Password = Field(max_length=MAX_LENGTH)
    new_password: Password
