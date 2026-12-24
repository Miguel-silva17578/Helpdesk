from app.services.errors import InvalidPasswordError

MIN_LENGTH = 12
MAX_LENGTH = 128
MIN_DISTINCT_CHARACTERS = 5

# Sequências previsíveis que não podem formar a maior parte da senha.
_WEAK_TERMS = (
    "administrador",
    "helpdesk",
    "password",
    "qwertyuiop",
    "1234567890",
    "123456789",
    "12345678",
    "123456",
    "senha",
    "admin",
    "qwerty",
    "mudar",
)


def validate_new_password(password: str, *, email: str) -> None:
    """Recusa senhas curtas, longas demais ou fáceis de adivinhar."""
    if len(password) < MIN_LENGTH:
        raise InvalidPasswordError(
            f"A senha deve ter pelo menos {MIN_LENGTH} caracteres."
        )
    if len(password) > MAX_LENGTH:
        raise InvalidPasswordError(
            f"A senha deve ter no máximo {MAX_LENGTH} caracteres."
        )

    remaining = password.lower()
    for term in (email.lower(), email.lower().split("@")[0], *_WEAK_TERMS):
        if len(term) >= 4:
            remaining = remaining.replace(term, "")

    if (
        len(set(password.lower())) < MIN_DISTINCT_CHARACTERS
        or len(remaining) < MIN_LENGTH // 2
    ):
        raise InvalidPasswordError(
            "Senha fácil de adivinhar. Use uma frase com várias palavras."
        )
