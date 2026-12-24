from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query, status

from app.api.deps import AdminUser, CurrentUser, DbSession, StaffUser
from app.models import (
    Ticket,
    TicketCategory,
    TicketComment,
    TicketPriority,
    TicketStatus,
)
from app.schemas.ticket import (
    CommentCreate,
    CommentPage,
    CommentRead,
    TicketAssign,
    TicketCreate,
    TicketPage,
    TicketRead,
    TicketUpdate,
)
from app.services import ticket_service

# Nas rotas abertas a clientes, o serviço só encontra os chamados deles.
router = APIRouter(prefix="/tickets", tags=["tickets"])

TicketId = Annotated[int, Path(ge=1, le=2_147_483_647)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=1_000_000)]


@router.get("")
def list_tickets(
    db: DbSession,
    user: CurrentUser,
    status: TicketStatus | None = None,
    priority: TicketPriority | None = None,
    category: TicketCategory | None = None,
    assignee: Literal["me", "none"] | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> TicketPage:
    tickets, total = ticket_service.list_tickets(
        db,
        user,
        status=status,
        priority=priority,
        category=category,
        assignee=assignee,
        limit=limit,
        offset=offset,
    )
    return TicketPage(
        items=[TicketRead.model_validate(ticket) for ticket in tickets],
        total=total,
    )


@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
def create_ticket(data: TicketCreate, db: DbSession, user: CurrentUser) -> Ticket:
    return ticket_service.create_ticket(
        db,
        user,
        title=data.title,
        description=data.description,
        category=data.category,
    )


@router.get("/{ticket_id}", response_model=TicketRead)
def read_ticket(ticket_id: TicketId, db: DbSession, user: CurrentUser) -> Ticket:
    return ticket_service.get_ticket(db, ticket_id, user)


@router.patch("/{ticket_id}", response_model=TicketRead)
def update_ticket(
    ticket_id: TicketId, data: TicketUpdate, db: DbSession, user: StaffUser
) -> Ticket:
    return ticket_service.update_ticket(db, ticket_id, data, actor=user)


@router.post("/{ticket_id}/claim", response_model=TicketRead)
def claim_ticket(ticket_id: TicketId, db: DbSession, user: StaffUser) -> Ticket:
    return ticket_service.claim_ticket(db, ticket_id, user)


@router.put("/{ticket_id}/assignee", response_model=TicketRead)
def assign_ticket(
    ticket_id: TicketId, data: TicketAssign, db: DbSession, admin: AdminUser
) -> Ticket:
    return ticket_service.assign_ticket(
        db, ticket_id, data.assignee_id, actor=admin
    )


@router.get("/{ticket_id}/comments")
def list_comments(
    ticket_id: TicketId,
    db: DbSession,
    user: CurrentUser,
    limit: Limit = 50,
    offset: Offset = 0,
) -> CommentPage:
    comments, total = ticket_service.list_comments(
        db, ticket_id, user, limit=limit, offset=offset
    )
    return CommentPage(
        items=[CommentRead.model_validate(comment) for comment in comments],
        total=total,
    )


@router.post(
    "/{ticket_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
)
def add_comment(
    ticket_id: TicketId, data: CommentCreate, db: DbSession, user: CurrentUser
) -> TicketComment:
    return ticket_service.add_comment(db, ticket_id, user, body=data.body)
