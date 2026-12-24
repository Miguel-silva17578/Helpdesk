import unicodedata
from datetime import datetime
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models import Role, RoleName


def _reject_unprintable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("O nome contém caracteres inválidos.")
    return value


def _normalize_password(value: SecretStr) -> SecretStr:
    """Unifica letras acentuadas, que cada sistema pode codificar de um jeito."""
    password = unicodedata.normalize("NFC", value.get_secret_value())
    try:
        password.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("A senha contém caracteres inválidos.") from None
    return SecretStr(password)


Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    AfterValidator(_reject_unprintable),
]
# E-mails são sempre guardados e comparados em minúsculas.
Email = Annotated[EmailStr, AfterValidator(str.lower), Field(max_length=255)]
Password = Annotated[SecretStr, AfterValidator(_normalize_password)]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    email: Email
    password: Password
    role: RoleName = RoleName.CUSTOMER


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    email: Email | None = None
    role: RoleName | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def reject_null(self) -> "UserUpdate":
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Os campos enviados não podem ser nulos.")
        return self


class PasswordReset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_password: Password


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: RoleName
    is_active: bool
    must_change_password: bool
    created_at: datetime
    updated_at: datetime

    @field_validator("role", mode="before")
    @classmethod
    def read_role_name(cls, value: Any) -> Any:
        return value.name if isinstance(value, Role) else value


class UserPage(BaseModel):
    items: list[UserRead]
    total: int
