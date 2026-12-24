from collections.abc import Callable
from ipaddress import IPv6Address, ip_address, ip_network
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import RoleName, User, UserSession
from app.services import auth_service

DbSession = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)

# O prefixo __Host- faz o navegador recusar o cookie se ele vier de outro
# subdomínio ou sem HTTPS.
SESSION_COOKIE = (
    "__Host-helpdesk_session" if settings.cookie_secure else "helpdesk_session"
)
CSRF_HEADER = "X-Helpdesk-Client"


def require_csrf_header(request: Request) -> None:
    """Recusa requisições que outro site poderia disparar pelo navegador.

    Outro site só consegue enviar um cabeçalho próprio se o CORS permitir, e
    esta API não habilita CORS.
    """
    if CSRF_HEADER not in request.headers:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, f"Envie o cabeçalho {CSRF_HEADER}."
        )


def get_client(request: Request) -> str:
    """Identifica a origem da requisição para o limite de tentativas."""
    host = request.client.host if request.client else ""
    try:
        address = ip_address(host.split("%")[0])
    except ValueError:
        return "unknown"
    if isinstance(address, IPv6Address):
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        # Um único assinante IPv6 costuma controlar uma rede /64 inteira.
        return str(ip_network((address, 64), strict=False))
    return str(address)


Client = Annotated[str, Depends(get_client)]


def get_current_session(
    request: Request,
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> UserSession:
    if credentials:
        token = credentials.credentials
    else:
        # O navegador envia o cookie sozinho; o cabeçalho Authorization, não.
        token = request.cookies.get(SESSION_COOKIE)
        if token and request.method not in ("GET", "HEAD", "OPTIONS"):
            require_csrf_header(request)

    session = auth_service.authenticate(db, token) if token else None
    if session is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Sessão inválida ou expirada.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return session


# Aceita também quem ainda precisa trocar a senha provisória. Use apenas nas
# rotas de autenticação; as demais devem usar CurrentUser ou require_role.
CurrentSession = Annotated[UserSession, Depends(get_current_session)]


def get_current_user(session: CurrentSession) -> User:
    if session.user.must_change_password:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Troque a senha provisória antes de continuar.",
        )
    return session.user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: RoleName) -> Callable[[User], User]:
    """Cria uma dependência que só aceita usuários com um dos perfis."""

    def check_role(user: CurrentUser) -> User:
        if user.role.name not in roles:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Você não tem permissão para esta ação.",
            )
        return user

    return check_role


AdminUser = Annotated[User, Depends(require_role(RoleName.ADMIN))]
StaffUser = Annotated[
    User, Depends(require_role(RoleName.TECHNICIAN, RoleName.ADMIN))
]
