"""Testes de integração contra um PostgreSQL real.

Defina TEST_DATABASE_URL com um banco descartável cujo nome termine em _test:
as tabelas são esvaziadas a cada teste.
"""

import os
from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

test_url = os.environ.get("TEST_DATABASE_URL")
if not test_url or not (make_url(test_url).database or "").endswith("_test"):
    pytest.exit(
        "Defina TEST_DATABASE_URL com um banco cujo nome termine em _test.",
        returncode=2,
    )
# Precisa vir antes de importar a aplicação, que lê a configuração na carga.
os.environ["DATABASE_URL"] = test_url

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import RoleName  # noqa: E402
from app.services import user_service  # noqa: E402

PASSWORD = "girafa azul no telhado"


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    command.upgrade(
        Config(str(Path(__file__).parent.parent / "alembic.ini")), "head"
    )


@pytest.fixture(autouse=True)
def clean_tables(migrated_database):
    with SessionLocal() as db:
        db.execute(
            text(
                "TRUNCATE users, user_sessions, login_attempts, tickets, "
                "ticket_comments"
            )
        )
        db.commit()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    with TestClient(app, client=("203.0.113.10", 50000)) as test_client:
        yield test_client


@pytest.fixture
def make_user():
    """Cria um usuário direto no banco e devolve o id."""

    def _make_user(
        email: str,
        role: RoleName = RoleName.CUSTOMER,
        must_change_password: bool = False,
    ) -> int:
        with SessionLocal() as session:
            return user_service.create_user(
                session,
                name="Pessoa de Teste",
                email=email,
                password=PASSWORD,
                role=role,
                must_change_password=must_change_password,
            ).id

    return _make_user


@pytest.fixture
def login(client):
    """Faz login e devolve o cabeçalho de autorização."""

    def _login(email: str, password: str = PASSWORD) -> dict[str, str]:
        response = client.post(
            "/api/v1/auth/login", json={"email": email, "password": password}
        )
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _login


@pytest.fixture
def admin(make_user, login):
    make_user("admin@example.com", RoleName.ADMIN)
    return login("admin@example.com")
