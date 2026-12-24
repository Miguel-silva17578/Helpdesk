"""Login por cookie, proteção contra CSRF e entrega das telas."""

import importlib

import pytest
from fastapi.testclient import TestClient

import app.main
from app.api.deps import CSRF_HEADER, SESSION_COOKIE
from app.core.config import settings
from app.models import RoleName
from tests.conftest import PASSWORD

LOGIN = "/api/v1/auth/browser-login"
LOGOUT = "/api/v1/auth/logout"
ME = "/api/v1/auth/me"
TICKETS = "/api/v1/tickets"
CSRF = {CSRF_HEADER: "web"}
TICKET = {"title": "Impressora parada", "description": "Não imprime."}


@pytest.fixture
def browser():
    # O cookie é Secure, então o cliente de teste precisa usar HTTPS.
    with TestClient(app.main.app, base_url="https://testserver") as client:
        yield client


def sign_in(browser, email="ana@example.com"):
    return browser.post(
        LOGIN, headers=CSRF, json={"email": email, "password": PASSWORD}
    )


def test_login_keeps_token_out_of_the_page(browser, make_user):
    make_user("ana@example.com")
    response = sign_in(browser)

    assert response.status_code == 200
    assert browser.cookies[SESSION_COOKIE] not in response.text
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("__Host-")
    for attribute in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"):
        assert attribute in cookie
    assert "Domain" not in cookie
    assert browser.get(ME).json()["email"] == "ana@example.com"


def test_login_requires_csrf_header(browser, make_user):
    make_user("ana@example.com")
    response = browser.post(
        LOGIN, json={"email": "ana@example.com", "password": PASSWORD}
    )
    assert response.status_code == 403
    assert "set-cookie" not in response.headers


def test_cookie_alone_cannot_change_data(browser, make_user):
    make_user("ana@example.com")
    sign_in(browser)

    assert browser.post(TICKETS, json=TICKET).status_code == 403
    assert browser.post(LOGOUT).status_code == 403
    assert browser.get(TICKETS).json()["total"] == 0
    assert browser.post(TICKETS, json=TICKET, headers=CSRF).status_code == 201


def test_bearer_token_does_not_need_csrf_header(client, make_user, login):
    make_user("ana@example.com")
    headers = login("ana@example.com")
    assert client.post(TICKETS, json=TICKET, headers=headers).status_code == 201


def test_invalid_bearer_does_not_fall_back_to_cookie(browser, make_user):
    make_user("ana@example.com")
    sign_in(browser)
    headers = {"Authorization": "Bearer invalido"}
    assert browser.get(ME, headers=headers).status_code == 401


def test_logout_ends_session_and_clears_cookie(browser, make_user):
    make_user("ana@example.com")
    sign_in(browser)
    token = browser.cookies[SESSION_COOKIE]

    assert browser.post(LOGOUT, headers=CSRF).status_code == 204
    assert SESSION_COOKIE not in browser.cookies
    headers = {"Cookie": f"{SESSION_COOKIE}={token}"}
    assert browser.get(ME, headers=headers).status_code == 401


def test_other_sites_are_not_allowed_by_cors(browser):
    response = browser.options(
        TICKETS,
        headers={
            "Origin": "https://malicioso.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": CSRF_HEADER,
        },
    )
    assert "access-control-allow-origin" not in response.headers


def test_claimable_follows_the_assignee(client, admin, make_user, login):
    technician_id = make_user("tecnico@example.com", RoleName.TECHNICIAN)
    technician = login("tecnico@example.com")
    created = client.post(TICKETS, json=TICKET, headers=technician).json()
    ticket = f"{TICKETS}/{created['id']}"
    assert created["claimable"] is True

    claimed = client.post(f"{ticket}/claim", headers=technician).json()
    assert claimed["claimable"] is False

    client.patch(
        f"/api/v1/users/{technician_id}", headers=admin, json={"is_active": False}
    )
    assert client.get(ticket, headers=admin).json()["claimable"] is True

    closed = client.patch(ticket, headers=admin, json={"status": "closed"}).json()
    assert closed["claimable"] is False


def test_assignable_lists_only_active_staff(client, admin, make_user):
    make_user("cliente@example.com")
    make_user("tecnico@example.com", RoleName.TECHNICIAN)
    inactive = make_user("saiu@example.com", RoleName.TECHNICIAN)
    client.patch(
        f"/api/v1/users/{inactive}", headers=admin, json={"is_active": False}
    )

    page = client.get("/api/v1/users?assignable=true", headers=admin).json()
    emails = [user["email"] for user in page["items"]]
    assert emails == ["admin@example.com", "tecnico@example.com"]
    assert page["total"] == 2


@pytest.fixture
def site(tmp_path, monkeypatch):
    """Aplicação servindo uma versão mínima das telas."""
    (tmp_path / "index.html").write_text("<p>telas</p>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app-abc.js").write_text("1")
    (tmp_path.parent / "segredo.txt").write_text("segredo")
    monkeypatch.setattr(settings, "frontend_dist", tmp_path)
    try:
        yield TestClient(importlib.reload(app.main).app)
    finally:
        monkeypatch.undo()
        importlib.reload(app.main)


def test_pages_are_served_with_strict_policy(site):
    html = {"Accept": "text/html"}
    for path in ("/", "/chamados/1", "/docs-falsa"):
        response = site.get(path, headers=html)
        assert response.status_code == 200
        assert "telas" in response.text
        assert response.headers["cache-control"] == "no-cache"
        policy = response.headers["content-security-policy"]
        assert "script-src 'self';" in policy
        assert "frame-ancestors 'none'" in policy
        assert "unsafe" not in policy

    assert site.get("/assets/app-abc.js").text == "1"
    assert site.get("/assets/nao-existe.js").status_code == 404


def test_pages_do_not_hide_api_or_other_files(site):
    html = {"Accept": "text/html"}
    api = site.get(TICKETS, headers=html)
    assert api.status_code == 401
    assert api.headers["cache-control"] == "no-store"
    assert site.get("/api/v1/nada").status_code == 404
    assert "segredo" not in site.get("/%2e%2e/segredo.txt", headers=html).text
