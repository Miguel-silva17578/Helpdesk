import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response

from app.api.v1.auth import router as auth_router
from app.api.v1.health import router as health_router
from app.api.v1.tickets import router as tickets_router
from app.api.v1.users import router as users_router
from app.core.config import settings
from app.services.errors import ServiceError

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title=settings.app_name,
    description="API para gerenciamento de chamados de suporte técnico.",
    version=settings.app_version,
)


@app.exception_handler(ServiceError)
def handle_service_error(_request: Request, error: ServiceError) -> JSONResponse:
    return JSONResponse(
        {"detail": error.detail},
        status_code=error.status_code,
        headers=error.headers,
    )


@app.exception_handler(RequestValidationError)
def handle_validation_error(
    _request: Request, error: RequestValidationError
) -> JSONResponse:
    # A resposta padrão repete o valor enviado, que pode ser uma senha.
    details = [
        {key: item[key] for key in ("type", "loc", "msg")}
        for item in error.errors()
    ]
    return JSONResponse({"detail": jsonable_encoder(details)}, status_code=422)


# As telas só carregam arquivos do próprio servidor e nunca abrem em um iframe.
_PAGE_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data:; connect-src 'self'; form-action 'self'; "
    "base-uri 'none'; frame-ancestors 'none'"
)
# A documentação da API carrega scripts de uma CDN e não segue a política acima.
_DOCS_PATHS = {"/docs", "/docs/oauth2-redirect", "/redoc"}


@app.middleware("http")
async def add_security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    path = request.url.path
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if path.startswith("/api/"):
        # Chamados e dados de usuários não podem ficar no cache do navegador.
        response.headers["Cache-Control"] = "no-store"
    elif not path.startswith("/assets/"):
        # Os arquivos em /assets têm o hash no nome; a página precisa revalidar.
        response.headers["Cache-Control"] = "no-cache"
    if path not in _DOCS_PATHS:
        response.headers["Content-Security-Policy"] = _PAGE_POLICY
    return response


app.include_router(health_router)
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(tickets_router, prefix="/api/v1")

if settings.frontend_dist:
    # Tem prioridade menor que as rotas acima. Os endereços das telas, como
    # /chamados/1, recebem o index.html.
    app.frontend(
        "/", directory=settings.frontend_dist, fallback="index.html", check_dir=True
    )
