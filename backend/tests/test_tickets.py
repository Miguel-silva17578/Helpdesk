import threading

import pytest
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models import RoleName, Ticket, TicketComment, TicketStatus, User
from app.services import ticket_service
from app.services.errors import ConflictError

TICKETS = "/api/v1/tickets"
USERS = "/api/v1/users"


def new_ticket(**changes):
    return {
        "title": "Impressora parada",
        "description": "Não imprime desde ontem.\nJá reiniciei.",
        **changes,
    }


@pytest.fixture
def customer(make_user, login):
    make_user("cliente@example.com")
    return login("cliente@example.com")


@pytest.fixture
def other_customer(make_user, login):
    make_user("outro@example.com")
    return login("outro@example.com")


@pytest.fixture
def technician(make_user, login):
    make_user("tecnico@example.com", RoleName.TECHNICIAN)
    return login("tecnico@example.com")


@pytest.fixture
def other_technician(make_user, login):
    make_user("tecnica@example.com", RoleName.TECHNICIAN)
    return login("tecnica@example.com")


@pytest.fixture
def ticket(client, customer):
    """Endereço de um chamado aberto pelo cliente."""
    response = client.post(TICKETS, headers=customer, json=new_ticket())
    assert response.status_code == 201, response.text
    return f"{TICKETS}/{response.json()['id']}"


@pytest.fixture
def claimed(client, ticket, technician):
    assert client.post(f"{ticket}/claim", headers=technician).status_code == 200
    return ticket


def my_id(client, headers):
    return client.get("/api/v1/auth/me", headers=headers).json()["id"]


def test_full_flow(client, customer, technician, ticket):
    opened = client.get(ticket, headers=customer).json()
    assert (opened["status"], opened["priority"]) == ("open", "medium")
    assert opened["assignee"] is None
    assert opened["requester"]["id"] == my_id(client, customer)

    claimed = client.post(f"{ticket}/claim", headers=technician).json()
    assert claimed["status"] == "in_progress"
    assert claimed["assignee"]["id"] == my_id(client, technician)

    question = client.post(
        f"{ticket}/comments", headers=technician, json={"body": "Qual o modelo?"}
    )
    assert question.status_code == 201
    waiting = client.patch(
        ticket, headers=technician, json={"status": "waiting_customer"}
    )
    assert waiting.json()["status"] == "waiting_customer"

    client.post(f"{ticket}/comments", headers=customer, json={"body": "HP 107"})
    answered = client.get(ticket, headers=technician).json()
    assert answered["status"] == "in_progress"
    assert answered["updated_at"] > waiting.json()["updated_at"]

    comments = client.get(f"{ticket}/comments", headers=customer).json()
    assert comments["total"] == 2
    assert [c["body"] for c in comments["items"]] == ["Qual o modelo?", "HP 107"]
    assert [c["author"]["role"] for c in comments["items"]] == [
        "technician",
        "customer",
    ]

    closed = client.patch(ticket, headers=technician, json={"status": "closed"})
    assert closed.json()["status"] == "closed"
    assert closed.json()["closed_at"] is not None


ROUTES = [
    ("GET", TICKETS, None),
    ("POST", TICKETS, new_ticket()),
    ("GET", f"{TICKETS}/1", None),
    ("PATCH", f"{TICKETS}/1", {"status": "closed"}),
    ("POST", f"{TICKETS}/1/claim", None),
    ("PUT", f"{TICKETS}/1/assignee", {"assignee_id": 1}),
    ("GET", f"{TICKETS}/1/comments", None),
    ("POST", f"{TICKETS}/1/comments", {"body": "oi"}),
]


@pytest.mark.parametrize(("method", "url", "body"), ROUTES)
def test_routes_require_login_and_own_password(
    client, make_user, login, method, url, body
):
    assert client.request(method, url, json=body).status_code == 401
    make_user("novo@example.com", RoleName.ADMIN, must_change_password=True)
    response = client.request(
        method, url, json=body, headers=login("novo@example.com")
    )
    assert response.status_code == 403


def test_customer_cannot_reach_tickets_of_others(
    client, db, claimed, other_customer
):
    page = client.get(TICKETS, headers=other_customer).json()
    assert page == {"items": [], "total": 0}

    missing = f"{TICKETS}/2147483647"
    for path in ("", "/comments"):
        hidden = client.get(claimed + path, headers=other_customer)
        assert hidden.status_code == 404
        # A resposta não revela que o chamado existe.
        unknown = client.get(missing + path, headers=other_customer)
        assert hidden.json() == unknown.json()

    comment = client.post(
        f"{claimed}/comments", headers=other_customer, json={"body": "oi"}
    )
    assert comment.status_code == 404
    assert db.scalar(select(func.count()).select_from(TicketComment)) == 0


def test_customer_cannot_manage_own_ticket(client, customer, claimed):
    before = client.get(claimed, headers=customer).json()
    for method, path, body in (
        ("PATCH", "", {"status": "closed"}),
        ("PATCH", "", {"priority": "urgent"}),
        ("POST", "/claim", None),
        ("PUT", "/assignee", {"assignee_id": before["requester"]["id"]}),
    ):
        response = client.request(
            method, claimed + path, json=body, headers=customer
        )
        assert response.status_code == 403
    assert client.get(claimed, headers=customer).json() == before


def test_customer_does_not_see_emails(client, customer, technician, claimed):
    client.post(f"{claimed}/comments", headers=technician, json={"body": "Olá"})
    for url in (TICKETS, claimed, f"{claimed}/comments"):
        assert "@example.com" not in client.get(url, headers=customer).text


@pytest.mark.parametrize(
    "changes",
    [
        {"title": "  a  "},
        {"title": "x" * 151},
        {"title": "duas\nlinhas"},
        {"description": " \n "},
        {"description": "x" * 10_001},
        {"description": "a\x00b"},
        {"category": "outra"},
        # Campos que o cliente não pode definir.
        {"priority": "urgent"},
        {"status": "closed"},
        {"requester_id": 1},
        {"assignee_id": 1},
    ],
)
def test_invalid_tickets_are_rejected(client, customer, changes):
    response = client.post(TICKETS, headers=customer, json=new_ticket(**changes))
    assert response.status_code == 422


@pytest.mark.parametrize("escaped", [r"\ud800", r"\u0000", r"\u001b[2J"])
def test_invalid_characters_in_comment(client, customer, ticket, escaped):
    response = client.post(
        f"{ticket}/comments",
        headers={**customer, "Content-Type": "application/json"},
        content='{"body": "a%sb"}' % escaped,
    )
    assert response.status_code == 422


def test_text_is_stored_as_typed(client, customer, ticket):
    body = "<script>alert(1)</script>\r\n\t'; DROP TABLE tickets; -- ção 🙂"
    response = client.post(
        f"{ticket}/comments", headers=customer, json={"body": body}
    )
    assert response.json()["body"] == body.replace("\r\n", "\n")


def test_claimed_ticket_cannot_be_taken(
    client, claimed, technician, other_technician
):
    owner = my_id(client, technician)
    assert client.post(f"{claimed}/claim", headers=other_technician).status_code == 409
    for change in ({"status": "closed"}, {"status": "open"}, {"priority": "low"}):
        response = client.patch(claimed, headers=other_technician, json=change)
        assert response.status_code == 403
    assert client.get(claimed, headers=technician).json()["assignee"]["id"] == owner


def test_technician_must_claim_before_changing(client, ticket, technician):
    response = client.patch(ticket, headers=technician, json={"status": "closed"})
    assert response.status_code == 403


@pytest.mark.parametrize("change", [{"is_active": False}, {"role": "customer"}])
def test_ticket_of_former_technician_can_be_claimed(
    client, admin, claimed, technician, other_technician, change
):
    user_id = my_id(client, technician)
    client.patch(f"{USERS}/{user_id}", headers=admin, json=change)
    response = client.post(f"{claimed}/claim", headers=other_technician)
    assert response.status_code == 200
    assert response.json()["assignee"]["id"] == my_id(client, other_technician)


def test_former_technician_loses_access(client, admin, claimed, technician, login):
    user_id = my_id(client, technician)
    client.patch(f"{USERS}/{user_id}", headers=admin, json={"role": "customer"})
    headers = login("tecnico@example.com")
    assert client.get(claimed, headers=headers).status_code == 404
    assert client.get(TICKETS, headers=headers).json()["total"] == 0


def test_only_admin_assigns(
    client, admin, customer, claimed, technician, other_technician
):
    url = f"{claimed}/assignee"
    target = {"assignee_id": my_id(client, other_technician)}
    assert client.put(url, headers=technician, json=target).status_code == 403

    assigned = client.put(url, headers=admin, json=target)
    assert assigned.json()["assignee"]["id"] == target["assignee_id"]

    for invalid in (my_id(client, customer), 2_147_483_647):
        response = client.put(url, headers=admin, json={"assignee_id": invalid})
        assert response.status_code == 409


def test_closed_ticket_is_frozen_until_reopened(
    client, admin, customer, claimed, technician
):
    client.patch(claimed, headers=technician, json={"status": "closed"})

    comment = client.post(
        f"{claimed}/comments", headers=customer, json={"body": "oi"}
    )
    assert comment.status_code == 409
    for change in ({"priority": "low"}, {"status": "closed"}, {}):
        response = client.patch(claimed, headers=technician, json=change)
        assert response.status_code == 409
    target = {"assignee_id": my_id(client, admin)}
    response = client.put(f"{claimed}/assignee", headers=admin, json=target)
    assert response.status_code == 409

    reopened = client.patch(
        claimed, headers=technician, json={"status": "in_progress"}
    ).json()
    assert (reopened["status"], reopened["closed_at"]) == ("in_progress", None)


def test_returning_to_queue_removes_assignee(client, claimed, technician):
    response = client.patch(claimed, headers=technician, json={"status": "open"})
    assert response.json()["status"] == "open"
    assert response.json()["assignee"] is None
    assert client.post(f"{claimed}/claim", headers=technician).status_code == 200


def test_admin_closes_and_reopens_unassigned_ticket(client, admin, ticket):
    for status in ("in_progress", "waiting_customer"):
        response = client.patch(ticket, headers=admin, json={"status": status})
        assert response.status_code == 409
    closed = client.patch(ticket, headers=admin, json={"status": "closed"})
    assert closed.status_code == 200
    assert client.post(f"{ticket}/claim", headers=admin).status_code == 409
    reopened = client.patch(ticket, headers=admin, json={"status": "open"})
    assert reopened.json()["closed_at"] is None


def test_update_rejects_null_and_unknown_fields(client, claimed, technician):
    for change in ({"status": None}, {"title": "Outro"}, {"assignee_id": 1}):
        response = client.patch(claimed, headers=technician, json=change)
        assert response.status_code == 422


def test_filters_and_pagination(client, customer, technician, claimed):
    client.post(TICKETS, headers=customer, json=new_ticket(category="network"))
    client.post(TICKETS, headers=customer, json=new_ticket())

    def total(**params):
        response = client.get(TICKETS, headers=technician, params=params)
        assert response.status_code == 200
        return response.json()["total"]

    assert total() == 3
    assert total(status="open") == 2
    assert total(assignee="me") == 1
    assert total(assignee="none") == 2
    assert total(category="network", status="open") == 1
    assert total(priority="urgent") == 0

    page = client.get(
        TICKETS, headers=technician, params={"limit": 1, "offset": 2}
    ).json()
    assert page["total"] == 3
    assert claimed.endswith(f"/{page['items'][0]['id']}")
    for params in ({"limit": 101}, {"status": "x"}, {"assignee": "1"}):
        response = client.get(TICKETS, headers=technician, params=params)
        assert response.status_code == 422


def test_filters_never_widen_customer_access(client, claimed, other_customer):
    for params in ({"status": "in_progress"}, {"category": "other"}):
        page = client.get(TICKETS, headers=other_customer, params=params).json()
        assert page["total"] == 0


def test_simultaneous_claims_have_one_winner(client, db, ticket, make_user):
    ticket_id = int(ticket.rsplit("/", 1)[1])
    ids = [
        make_user(f"t{number}@example.com", RoleName.TECHNICIAN)
        for number in range(4)
    ]
    barrier = threading.Barrier(len(ids))
    winners, conflicts = [], []

    def claim(user_id):
        with SessionLocal() as session:
            user = session.get(User, user_id)
            barrier.wait()
            try:
                ticket_service.claim_ticket(session, ticket_id, user)
                winners.append(user_id)
            except ConflictError:
                conflicts.append(user_id)

    threads = [threading.Thread(target=claim, args=(user_id,)) for user_id in ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert (len(winners), len(conflicts)) == (1, 3)
    saved = db.get(Ticket, ticket_id)
    assert (saved.assignee_id, saved.status) == (
        winners[0],
        TicketStatus.IN_PROGRESS,
    )
