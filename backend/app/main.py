import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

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


app.include_router(health_router)
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(tickets_router, prefix="/api/v1")
