from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.role import STAFF_ROLES
from app.models.user import User


class TicketStatus(StrEnum):
    OPEN = "open"  # Na fila, sem responsável.
    IN_PROGRESS = "in_progress"
    WAITING_CUSTOMER = "waiting_customer"
    CLOSED = "closed"


class TicketPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TicketCategory(StrEnum):
    HARDWARE = "hardware"
    SOFTWARE = "software"
    NETWORK = "network"
    ACCESS = "access"
    OTHER = "other"


def _enum_column(enum: type[StrEnum]) -> Enum:
    """Guarda o valor do enum como texto."""
    return Enum(
        enum,
        native_enum=False,
        length=20,
        values_callable=lambda members: [member.value for member in members],
    )


def _enum_check(column: str, enum: type[StrEnum]) -> CheckConstraint:
    # Declarada à parte porque o Alembic não reconhece a restrição criada pelo
    # tipo Enum e a removeria na próxima migration gerada.
    values = ", ".join(f"'{member.value}'" for member in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"ck_tickets_{column}")


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        _enum_check("status", TicketStatus),
        _enum_check("priority", TicketPriority),
        _enum_check("category", TicketCategory),
        CheckConstraint(
            "status = 'closed' OR (status = 'open') = (assignee_id IS NULL)",
            name="ck_tickets_assignee_matches_status",
        ),
        CheckConstraint(
            "(status = 'closed') = (closed_at IS NOT NULL)",
            name="ck_tickets_closed_at_matches_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    title: Mapped[str] = mapped_column(String(150), nullable=False)

    description: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[TicketStatus] = mapped_column(
        _enum_column(TicketStatus),
        default=TicketStatus.OPEN,
        nullable=False,
        index=True,
    )

    priority: Mapped[TicketPriority] = mapped_column(
        _enum_column(TicketPriority),
        default=TicketPriority.MEDIUM,
        nullable=False,
    )

    category: Mapped[TicketCategory] = mapped_column(
        _enum_column(TicketCategory),
        default=TicketCategory.OTHER,
        nullable=False,
    )

    requester_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Também muda quando o chamado recebe um comentário.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    requester: Mapped[User] = relationship(foreign_keys=[requester_id])

    assignee: Mapped[User | None] = relationship(foreign_keys=[assignee_id])

    @property
    def claimable(self) -> bool:
        """Está sem ninguém que possa atender, então a equipe pode assumir."""
        if self.status == TicketStatus.CLOSED:
            return False
        return (
            self.assignee is None
            or not self.assignee.is_active
            or self.assignee.role.name not in STAFF_ROLES
        )


class TicketComment(Base):
    """Comentário de um chamado. Não é editado nem apagado."""

    __tablename__ = "ticket_comments"

    id: Mapped[int] = mapped_column(primary_key=True)

    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id"),
        nullable=False,
        index=True,
    )

    author_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    body: Mapped[str] = mapped_column(Text, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    author: Mapped[User] = relationship()
