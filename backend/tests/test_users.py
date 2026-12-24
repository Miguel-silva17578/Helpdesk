import threading

import pytest
from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models import Role, RoleName, User
from app.schemas.user import UserUpdate
from app.services import user_service
from app.services.errors import ConflictError
from tests.conftest import PASSWORD

USERS = "/api/v1/users"
ME = "/api/v1/auth/me"


def new_user(**changes):
    return {
        "name": "Bruno",
        "email": "bruno@example.com",
        "password": PASSWORD,
        **changes,
    }


def test_roles_are_seeded(db):
    assert set(db.scalars(select(Role.name))) == set(RoleName)


ADMIN_ROUTES = [
    ("GET", USERS, None),
    ("POST", USERS, new_user()),
    ("GET", f"{USERS}/1", None),
    ("PATCH", f"{USERS}/1", {"role": "admin"}),
    ("POST", f"{USERS}/1/reset-password", {"new_password": PASSWORD}),
]


@pytest.mark.parametrize(("method", "url", "body"), ADMIN_ROUTES)
def test_user_routes_require_admin(client, make_user, login, method, url, body):
    assert client.request(method, url, json=body).status_code == 401
    for role in (RoleName.CUSTOMER, RoleName.TECHNICIAN):
        make_user(f"{role}@example.com", role)
        response = client.request(
            method, url, json=body, headers=login(f"{role}@example.com")
        )
        assert response.status_code == 403


def test_created_user_must_change_password_first(client, admin, login):
    created = client.post(USERS, headers=admin, json=new_user(role="admin"))
    assert created.status_code == 201
    assert created.json()["must_change_password"] is True
    assert "password_hash" not in created.text

    headers = login("bruno@example.com")
    assert client.get(ME, headers=headers).status_code == 200
    assert client.get(USERS, headers=headers).status_code == 403

    changed = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": PASSWORD,
            "new_password": "nuvem verde sobre o rio",
        },
    )
    assert changed.status_code == 204
    assert client.get(USERS, headers=headers).status_code == 200


def test_new_user_defaults_to_least_privilege(client, admin):
    response = client.post(USERS, headers=admin, json=new_user())
    assert response.json()["role"] == "customer"


def test_email_is_unique_ignoring_case(client, admin):
    assert client.post(USERS, headers=admin, json=new_user()).status_code == 201
    duplicate = new_user(email="BRUNO@example.com")
    assert client.post(USERS, headers=admin, json=duplicate).status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"role": "root"},
        {"email": "invalido"},
        {"name": "   "},
        {"name": "a\x00b"},
        {"password": "curta"},
        {"is_active": False},
    ],
)
def test_invalid_users_are_rejected(client, admin, changes):
    response = client.post(USERS, headers=admin, json=new_user(**changes))
    assert response.status_code == 422


def test_list_is_paginated(client, admin, make_user):
    make_user("ana@example.com")
    page = client.get(USERS, headers=admin, params={"limit": 1, "offset": 1})
    assert page.json()["total"] == 2
    assert [u["email"] for u in page.json()["items"]] == ["ana@example.com"]
    too_many = client.get(USERS, headers=admin, params={"limit": 1000})
    assert too_many.status_code == 422


@pytest.mark.parametrize("change", [{"is_active": False}, {"role": "technician"}])
def test_access_change_ends_sessions(client, admin, make_user, login, change):
    user_id = make_user("ana@example.com")
    headers = login("ana@example.com")

    response = client.patch(f"{USERS}/{user_id}", headers=admin, json=change)
    assert response.status_code == 200
    assert client.get(ME, headers=headers).status_code == 401


def test_profile_change_keeps_session(client, admin, make_user, login):
    user_id = make_user("ana@example.com")
    headers = login("ana@example.com")
    client.patch(f"{USERS}/{user_id}", headers=admin, json={"name": "Ana"})
    assert client.get(ME, headers=headers).json()["name"] == "Ana"


def test_update_rejects_null_and_unknown_user(client, admin, make_user):
    user_id = make_user("ana@example.com")
    null = client.patch(f"{USERS}/{user_id}", headers=admin, json={"name": None})
    assert null.status_code == 422
    missing = client.patch(f"{USERS}/2147483647", headers=admin, json={"name": "A"})
    assert missing.status_code == 404
    assert client.get(f"{USERS}/99999999999", headers=admin).status_code == 422


@pytest.mark.parametrize("change", [{"is_active": False}, {"role": "customer"}])
def test_last_admin_is_protected(client, admin, change):
    user_id = client.get(ME, headers=admin).json()["id"]
    response = client.patch(f"{USERS}/{user_id}", headers=admin, json=change)
    assert response.status_code == 409
    assert client.get(USERS, headers=admin).status_code == 200


def test_admins_cannot_remove_each_other_at_the_same_time(make_user, db):
    first = make_user("a1@example.com", RoleName.ADMIN)
    second = make_user("a2@example.com", RoleName.ADMIN)
    barrier = threading.Barrier(2)
    results = []

    def demote(target, actor):
        with SessionLocal() as session:
            barrier.wait()
            try:
                user_service.update_user(
                    session, target, UserUpdate(is_active=False), actor_id=actor
                )
                results.append("ok")
            except ConflictError:
                results.append("conflict")

    threads = [
        threading.Thread(target=demote, args=pair)
        for pair in ((first, second), (second, first))
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["conflict", "ok"]
    active = select(func.count()).select_from(User).where(User.is_active)
    assert db.scalar(active) == 1


def test_reset_password(client, admin, make_user, login):
    user_id = make_user("ana@example.com")
    headers = login("ana@example.com")
    body = {"new_password": "nuvem verde sobre o rio"}

    response = client.post(
        f"{USERS}/{user_id}/reset-password", headers=admin, json=body
    )
    assert response.status_code == 204
    assert client.get(ME, headers=headers).status_code == 401

    headers = login("ana@example.com", "nuvem verde sobre o rio")
    me = client.get(ME, headers=headers).json()
    assert me["must_change_password"] is True


def test_admin_cannot_reset_own_password(client, admin):
    user_id = client.get(ME, headers=admin).json()["id"]
    response = client.post(
        f"{USERS}/{user_id}/reset-password",
        headers=admin,
        json={"new_password": "nuvem verde sobre o rio"},
    )
    assert response.status_code == 409
