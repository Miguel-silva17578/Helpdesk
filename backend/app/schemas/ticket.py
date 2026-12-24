import unicodedata
from datetime import datetime
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models import (
    Role,
    RoleName,
    TicketCategory,
    TicketPriority,
    TicketStatus,
)


def _reject_unprintable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("O título contém caracteres inválidos.")
    return value


def _clean_text(value: str) -> str:
    """Aceita quebras de linha e tabulações, mas não outros controles."""
    value = value.replace("\r\n", "\n")
    if any(
        unicodedata.category(char) in ("Cc", "Cs") and char not in "\n\t"
        for char in value
    ):
        raise ValueError("O texto contém caracteres inválidos.")
    return value


Title = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=150),
    AfterValidator(_reject_unprintable),
]
LongText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000),
    AfterValidator(_clean_text),
]


class TicketCreate(BaseModel):
    # A prioridade não é aceita aqui: quem define é a equipe de suporte.
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: LongText
    category: TicketCategory = TicketCategory.OTHER


class TicketUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    category: TicketCategory | None = None

    @model_validator(mode="after")
    def reject_null(self) -> "TicketUpdate":
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Os campos enviados não podem ser nulos.")
        return self


class TicketAssign(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assignee_id: int = Field(ge=1, le=2_147_483_647)


class CommentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: LongText


class PersonRead(BaseModel):
    """Dados de outra pessoa que o cliente pode ver. Não inclui o e-mail."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    role: RoleName

    @field_validator("role", mode="before")
    @classmethod
    def read_role_name(cls, value: Any) -> Any:
        return value.name if isinstance(value, Role) else value


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    status: TicketStatus
    priority: TicketPriority
    category: TicketCategory
    requester: PersonRead
    assignee: PersonRead | None
    claimable: bool
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None


class TicketPage(BaseModel):
    items: list[TicketRead]
    total: int


class CommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    author: PersonRead
    body: str
    created_at: datetime


class CommentPage(BaseModel):
    items: list[CommentRead]
    total: int
