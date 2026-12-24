import logging
from datetime import datetime, timezone
from typing import Literal

from sqlalchemy.orm import Session

from app.models import (
    RoleName,
    Ticket,
    TicketCategory,
    TicketComment,
    TicketPriority,
    TicketStatus,
    User,
)
from app.repositories import ticket_repository, user_repository
from app.repositories.ticket_repository import is_staff
from app.schemas.ticket import TicketUpdate
from app.services.errors import ConflictError, ForbiddenError, NotFoundError

logger = logging.getLogger("helpdesk.tickets")


def list_tickets(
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
    return ticket_repository.list_visible(
        db,
        viewer,
        status=status,
        priority=priority,
        category=category,
        assignee=assignee,
        limit=limit,
        offset=offset,
    )


def get_ticket(
    db: Session, ticket_id: int, viewer: User, *, lock: bool = False
) -> Ticket:
    ticket = ticket_repository.get_visible(db, ticket_id, viewer, lock=lock)
    if ticket is None:
        # Igual para chamado inexistente e de outra pessoa, para não revelar
        # quais chamados existem.
        raise NotFoundError("Chamado não encontrado.")
    return ticket


def create_ticket(
    db: Session,
    requester: User,
    *,
    title: str,
    description: str,
    category: TicketCategory,
) -> Ticket:
    ticket = Ticket(
        title=title,
        description=description,
        category=category,
        requester_id=requester.id,
    )
    db.add(ticket)
    db.commit()
    logger.info("ticket_created ticket_id=%s actor_id=%s", ticket.id, requester.id)
    return ticket


def claim_ticket(db: Session, ticket_id: int, technician: User) -> Ticket:
    """Assume um chamado da fila, ou de quem não pode mais atender."""
    ticket = get_ticket(db, ticket_id, technician, lock=True)
    current = ticket.assignee
    if current is not None and current.is_active and is_staff(current):
        raise ConflictError("Este chamado já tem um responsável.")
    return _assign(db, ticket, technician, actor=technician)


def assign_ticket(
    db: Session, ticket_id: int, assignee_id: int, *, actor: User
) -> Ticket:
    """Define ou troca o responsável."""
    ticket = get_ticket(db, ticket_id, actor, lock=True)
    assignee = user_repository.get_by_id(db, assignee_id)
    if assignee is None or not assignee.is_active or not is_staff(assignee):
        raise ConflictError(
            "O responsável precisa ser um técnico ou administrador ativo."
        )
    return _assign(db, ticket, assignee, actor=actor)


def _assign(db: Session, ticket: Ticket, assignee: User, *, actor: User) -> Ticket:
    if ticket.status == TicketStatus.CLOSED:
        raise ConflictError("Reabra o chamado antes de definir o responsável.")
    ticket.assignee_id = assignee.id
    if ticket.status == TicketStatus.OPEN:
        ticket.status = TicketStatus.IN_PROGRESS
    db.commit()
    logger.info(
        "ticket_assigned ticket_id=%s assignee_id=%s actor_id=%s",
        ticket.id,
        assignee.id,
        actor.id,
    )
    return ticket


def update_ticket(
    db: Session, ticket_id: int, changes: TicketUpdate, *, actor: User
) -> Ticket:
    """Altera só os campos enviados. Exige ser o responsável ou administrador."""
    fields = changes.model_dump(exclude_unset=True)
    ticket = get_ticket(db, ticket_id, actor, lock=True)
    if ticket.assignee_id != actor.id and actor.role.name != RoleName.ADMIN:
        raise ForbiddenError("Assuma o chamado antes de alterá-lo.")

    status = fields.get("status", ticket.status)
    if ticket.status == TicketStatus.CLOSED and status == TicketStatus.CLOSED:
        raise ConflictError("O chamado está fechado. Reabra antes de alterar.")

    if status == TicketStatus.OPEN:
        # Voltar para a fila deixa o chamado sem responsável.
        ticket.assignee_id = None
    elif status != TicketStatus.CLOSED and ticket.assignee_id is None:
        raise ConflictError("Defina um responsável antes de iniciar o atendimento.")

    previous_status = ticket.status
    ticket.status = status
    ticket.closed_at = (
        datetime.now(timezone.utc) if status == TicketStatus.CLOSED else None
    )
    ticket.priority = fields.get("priority", ticket.priority)
    ticket.category = fields.get("category", ticket.category)
    db.commit()
    logger.info(
        "ticket_updated ticket_id=%s fields=%s status=%s->%s actor_id=%s",
        ticket.id,
        ",".join(sorted(fields)),
        previous_status,
        status,
        actor.id,
    )
    return ticket


def list_comments(
    db: Session, ticket_id: int, viewer: User, *, limit: int, offset: int
) -> tuple[list[TicketComment], int]:
    ticket = get_ticket(db, ticket_id, viewer)
    return ticket_repository.list_comments(db, ticket.id, limit=limit, offset=offset)


def add_comment(
    db: Session, ticket_id: int, author: User, *, body: str
) -> TicketComment:
    # A trava impede que um comentário entre enquanto o chamado é fechado.
    ticket = get_ticket(db, ticket_id, author, lock=True)
    if ticket.status == TicketStatus.CLOSED:
        raise ConflictError("O chamado está fechado e não aceita comentários.")

    comment = TicketComment(ticket_id=ticket.id, author_id=author.id, body=body)
    db.add(comment)
    ticket.updated_at = datetime.now(timezone.utc)
    if (
        ticket.status == TicketStatus.WAITING_CUSTOMER
        and author.id == ticket.requester_id
    ):
        ticket.status = TicketStatus.IN_PROGRESS
    db.commit()
    logger.info(
        "comment_added ticket_id=%s comment_id=%s actor_id=%s",
        ticket.id,
        comment.id,
        author.id,
    )
    return comment
