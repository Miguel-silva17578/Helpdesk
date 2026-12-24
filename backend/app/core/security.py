import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Argon2id com os padrões da biblioteca (64 MiB, 3 iterações), acima do
# mínimo recomendado pela OWASP.
_hasher = PasswordHasher()

# Comparado quando o e-mail não existe, para que o tempo de resposta não
# revele quais e-mails estão cadastrados.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    # O token tem 256 bits aleatórios, então um hash rápido é suficiente.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
