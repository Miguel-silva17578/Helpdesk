from fastapi import FastAPI

from app.api.v1.health import router as health_router


app = FastAPI(
    title="HelpDesk API",
    description="API para gerenciamento de chamados de suporte técnico.",
    version="0.1.0",
)

app.include_router(health_router)