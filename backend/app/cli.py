"""Comandos de administração executados no terminal do servidor.

Uso: python -m app.cli create-admin
"""

import argparse
import sys
from getpass import getpass

from pydantic import SecretStr, ValidationError

from app.db.session import SessionLocal
from app.models import RoleName
from app.schemas.user import UserCreate
from app.services import user_service
from app.services.errors import ServiceError


def create_admin() -> int:
    name = input("Nome: ")
    email = input("E-mail: ")
    # A senha não é aceita como argumento para não ficar no histórico.
    password = getpass("Senha: ")
    if password != getpass("Repita a senha: "):
        print("As senhas não são iguais.", file=sys.stderr)
        return 1

    try:
        data = UserCreate(
            name=name,
            email=email,
            password=SecretStr(password),
            role=RoleName.ADMIN,
        )
    except ValidationError as error:
        fields = ", ".join(str(item["loc"][0]) for item in error.errors())
        print(f"Dados inválidos: {fields}.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        try:
            user = user_service.create_user(
                db,
                name=data.name,
                email=data.email,
                password=data.password.get_secret_value(),
                role=data.role,
                must_change_password=False,
            )
        except ServiceError as error:
            print(error.detail, file=sys.stderr)
            return 1
        print(f"Administrador {user.email} criado.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("create-admin", help="cria um administrador")
    parser.parse_args()
    return create_admin()


if __name__ == "__main__":
    sys.exit(main())
