from sqlalchemy import select

from app import cli
from app.models import User
from tests.conftest import PASSWORD


def run(monkeypatch, *, email="chefe@example.com", passwords=(PASSWORD, PASSWORD)):
    inputs = iter(["Chefe", email])
    secrets = iter(passwords)
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    monkeypatch.setattr(cli, "getpass", lambda _: next(secrets))
    return cli.create_admin()


def test_create_admin(monkeypatch, client, login, db):
    assert run(monkeypatch) == 0
    assert db.scalar(select(User)).role.name == "admin"
    headers = login("chefe@example.com")
    assert client.get("/api/v1/users", headers=headers).status_code == 200


def test_create_admin_rejects_bad_input(monkeypatch, db):
    assert run(monkeypatch, passwords=(PASSWORD, "outra")) == 1
    assert run(monkeypatch, passwords=("curta", "curta")) == 1
    assert run(monkeypatch, email="invalido") == 1
    assert db.scalar(select(User)) is None
