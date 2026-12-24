"""Prepara o banco dos testes de navegador e sobe a API com as telas.

Uso: python e2e/server.py PORTA. Exige TEST_DATABASE_URL com um banco
descartável cujo nome termine em _test: as tabelas são esvaziadas.
"""

import os
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
test_url = os.environ.get("TEST_DATABASE_URL", "")
if not test_url or not (make_url(test_url).database or "").endswith("_test"):
    sys.exit("Defina TEST_DATABASE_URL com um banco cujo nome termine em _test.")

# Precisa vir antes de importar a aplicação, que lê a configuração na carga.
os.environ["DATABASE_URL"] = test_url
os.environ["FRONTEND_DIST"] = str(ROOT / "frontend" / "dist")
os.environ["COOKIE_SECURE"] = "true"
os.chdir(ROOT / "backend")
sys.path.insert(0, str(ROOT / "backend"))

import uvicorn  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import RoleName  # noqa: E402
from app.services import user_service  # noqa: E402

command.upgrade(Config("alembic.ini"), "head")
with SessionLocal() as db:
    db.execute(
        text(
            "TRUNCATE users, user_sessions, login_attempts, tickets, "
            "ticket_comments RESTART IDENTITY"
        )
    )
    user_service.create_user(
        db,
        name="Alice Admin",
        email="admin@example.com",
        password="girafa azul no telhado",
        role=RoleName.ADMIN,
        must_change_password=False,
    )

uvicorn.run("app.main:app", host="127.0.0.1", port=int(sys.argv[1]))
