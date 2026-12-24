from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from app.core import security
from app.main import app
from app.models import LoginAttempt, User, UserSession
from app.services import auth_service
from tests.conftest import PASSWORD

LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
CHANGE = "/api/v1/auth/change-password"
NEW_PASSWORD = "nuvem verde sobre o rio"


def attempt(client, email="ana@example.com", password="senha errada"):
    return client.post(LOGIN, json={"email": email, "password": password})


def test_login_returns_working_token(client, make_user):
    make_user("ana@example.com")
    response = attempt(client, " Ana@Example.com ".strip(), PASSWORD)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "password_hash" not in response.text
    token = response.json()["access_token"]
    me = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "ana@example.com"
    assert me.json()["role"] == "customer"


def test_secrets_are_not_stored_in_plain_text(client, make_user, login, db):
    make_user("ana@example.com")
    token = login("ana@example.com")["Authorization"].removeprefix("Bearer ")

    assert db.scalar(select(UserSession.token_hash)) != token
    assert db.scalar(select(User.password_hash)).startswith("$argon2id$")


def test_login_failures_are_indistinguishable(client, make_user, db):
    make_user("ana@example.com")
    inactive = make_user("inativa@example.com")
    db.execute(update(User).where(User.id == inactive).values(is_active=False))
    db.commit()

    wrong = attempt(client)
    unknown = attempt(client, "ninguem@example.com", PASSWORD)
    disabled = attempt(client, "inativa@example.com", PASSWORD)

    assert wrong.status_code == unknown.status_code == disabled.status_code == 401
    assert wrong.json() == unknown.json() == disabled.json()


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalido"},
        {"Authorization": "Bearer "},
        {"Authorization": "Basic YTpi"},
    ],
)
def test_requests_without_valid_token_are_rejected(client, headers):
    assert client.get(ME, headers=headers).status_code == 401


def test_expired_session_is_rejected(client, make_user, login, db):
    make_user("ana@example.com")
    headers = login("ana@example.com")
    past = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.execute(update(UserSession).values(expires_at=past))
    db.commit()

    assert client.get(ME, headers=headers).status_code == 401


def test_logout_revokes_only_that_session(client, make_user, login):
    make_user("ana@example.com")
    first, second = login("ana@example.com"), login("ana@example.com")

    assert client.post("/api/v1/auth/logout", headers=first).status_code == 204
    assert client.get(ME, headers=first).status_code == 401
    assert client.get(ME, headers=second).status_code == 200


def test_account_is_throttled_per_client(client, make_user):
    make_user("ana@example.com")
    for _ in range(auth_service.MAX_ATTEMPTS_PER_ACCOUNT):
        assert attempt(client).status_code == 401

    blocked = attempt(client, password=PASSWORD)
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0

    # Quem ataca de um endereço não bloqueia a pessoa em outro.
    with TestClient(app, client=("198.51.100.7", 50000)) as other:
        assert attempt(other, password=PASSWORD).status_code == 200


def test_throttle_expires(client, make_user, db):
    make_user("ana@example.com")
    for _ in range(auth_service.MAX_ATTEMPTS_PER_ACCOUNT):
        attempt(client)
    old = datetime.now(timezone.utc) - auth_service.ATTEMPT_WINDOW
    db.execute(update(LoginAttempt).values(created_at=old))
    db.commit()

    assert attempt(client, password=PASSWORD).status_code == 200
    assert db.scalar(select(func.count()).select_from(LoginAttempt)) == 0


def test_client_is_throttled_across_accounts(client):
    for number in range(auth_service.MAX_ATTEMPTS_PER_CLIENT):
        assert attempt(client, f"p{number}@example.com").status_code == 401
    assert attempt(client, "outra@example.com").status_code == 429


def test_parallel_attempts_do_not_bypass_throttle(client, make_user):
    make_user("ana@example.com")
    with ThreadPoolExecutor(12) as pool:
        codes = list(pool.map(lambda _: attempt(client).status_code, range(12)))

    assert set(codes) <= {401, 429}
    assert codes.count(401) <= auth_service.MAX_ATTEMPTS_PER_ACCOUNT


def test_login_loses_to_simultaneous_password_change(
    client, make_user, db, monkeypatch
):
    user_id = make_user("ana@example.com")
    original = security.verify_password

    def change_during_check(password, password_hash):
        result = original(password, password_hash)
        db.execute(
            update(User)
            .where(User.id == user_id)
            .values(password_hash=security.hash_password(NEW_PASSWORD))
        )
        db.commit()
        return result

    monkeypatch.setattr(security, "verify_password", change_during_check)
    assert attempt(client, password=PASSWORD).status_code == 401


def test_change_password_revokes_other_sessions(client, make_user, login):
    make_user("ana@example.com")
    current, other = login("ana@example.com"), login("ana@example.com")

    response = client.post(
        CHANGE,
        headers=current,
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 204
    assert client.get(ME, headers=current).status_code == 200
    assert client.get(ME, headers=other).status_code == 401
    assert attempt(client, password=PASSWORD).status_code == 401
    login("ana@example.com", NEW_PASSWORD)


def test_change_password_limits_guesses(client, make_user, login):
    make_user("ana@example.com")
    headers = login("ana@example.com")
    body = {"current_password": "chute", "new_password": NEW_PASSWORD}

    for _ in range(auth_service.MAX_ATTEMPTS_PER_ACCOUNT):
        assert client.post(CHANGE, headers=headers, json=body).status_code == 409
    assert client.post(CHANGE, headers=headers, json=body).status_code == 429


@pytest.mark.parametrize(
    "password",
    [
        "curta",
        "aaaaaaaaaaaaaaaa",
        "Senha123456789",
        "ana.souza@example.com",
        "x9" * 65,
    ],
)
def test_weak_passwords_are_rejected(client, make_user, login, password):
    make_user("ana.souza@example.com")
    response = client.post(
        CHANGE,
        headers=login("ana.souza@example.com"),
        json={"current_password": PASSWORD, "new_password": password},
    )
    assert response.status_code == 422


def test_validation_errors_do_not_echo_password(client):
    response = client.post(
        LOGIN, json={"email": "invalido", "password": "segredo-digitado" * 20}
    )
    assert response.status_code == 422
    assert "segredo-digitado" not in response.text


@pytest.mark.parametrize("raw", ['"\\ud800"', '"\\u0000"', "null", "[]"])
def test_malformed_password_never_breaks_login(client, raw):
    response = client.post(
        LOGIN,
        content=f'{{"email": "ana@example.com", "password": {raw}}}',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code in (401, 422)


def test_accented_password_works_from_any_system(client, make_user, login):
    make_user("ana@example.com")
    composed, decomposed = "avi\u00e3o sobre a montanha", "avia\u0303o sobre a montanha"
    client.post(
        CHANGE,
        headers=login("ana@example.com"),
        json={"current_password": PASSWORD, "new_password": composed},
    )
    login("ana@example.com", decomposed)
