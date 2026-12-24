from typing import Literal

from sqlalchemy import ColumnElement, func, select, true
from sqlalchemy.orm import Session, joinedload

from app.models import (
    RoleName,
    Ticket,
    TicketCategory,
    TicketComment,
    TicketPriority,
    TicketStatus,
    User,
)

STAFF_ROLES = (RoleName.TECHNICIAN, RoleName.ADMIN)


def is_staff(user: User) -> bool:
    return user.role.name in STAFF_ROLES


def _visible_to(user: User) -> ColumnElement[bool]:
    """Técnicos e administradores veem tudo; os demais, só o que abriram."""
    return true() if is_staff(user) else Ticket.requester_id == user.id


def get_visible(
    db: Session, ticket_id: int, viewer: User, *, lock: bool = False
) -> Ticket | None:
    """Busca um chamado que a pessoa pode ver, ou None.

    Com lock, trava a linha até o fim da transação e relê os dados atuais.
    """
    query = select(Ticket).where(Ticket.id == ticket_id, _visible_to(viewer))
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return db.scalar(query)


def list_visible(
    db: Session,
    viewer: User,
    *,
    status: TicketStatus | None,
    priority: TicketPriority | None,
    category: TicketCategory | None,
    assignee: Literal["me", "none"] | None,
    limit: int,
    offset: int,
) -> tuple[list[Ticket], int]:
    conditions = [_visible_to(viewer)]
    if status is not None:
        conditions.append(Ticket.status == status)
    if priority is not None:
        conditions.append(Ticket.priority == priority)
    if category is not None:
        conditions.append(Ticket.category == category)
    if assignee == "me":
        conditions.append(Ticket.assignee_id == viewer.id)
    elif assignee == "none":
        conditions.append(Ticket.assignee_id.is_(None))

    total = db.scalar(select(func.count()).select_from(Ticket).where(*conditions))
    tickets = db.scalars(
        select(Ticket)
        .options(
            joinedload(Ticket.requester).joinedload(User.role),
            joinedload(Ticket.assignee).joinedload(User.role),
        )
        .where(*conditions)
        .order_by(Ticket.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(tickets), total or 0


def list_comments(
    db: Session, ticket_id: int, *, limit: int, offset: int
) -> tuple[list[TicketComment], int]:
    condition = TicketComment.ticket_id == ticket_id
    total = db.scalar(
        select(func.count()).select_from(TicketComment).where(condition)
    )
    comments = db.scalars(
        select(TicketComment)
        .options(joinedload(TicketComment.author).joinedload(User.role))
        .where(condition)
        .order_by(TicketComment.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return list(comments), total or 0
