from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes_ebooks import router as ebooks_router
from app.api.routes_health import router as health_router
from app.api.routes_jobs import router as jobs_router
from app.api.routes_modules import router as modules_router
from app.api.routes_settings import router as settings_router
from app.config import settings
from app.database import create_db_and_tables
from app.services.generation_service import recover_interrupted_generation_jobs
from app.utils.errors import UserFacingError
from app.utils.logging import configure_logging


configure_logging()


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_db_and_tables()
    recover_interrupted_generation_jobs()
    yield


app = FastAPI(title="Generador de eBooks IA API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(UserFacingError)
async def user_facing_error_handler(_: Request, exc: UserFacingError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


app.include_router(health_router, prefix="/api/v1")
app.include_router(settings_router, prefix="/api/v1")
app.include_router(modules_router, prefix="/api/v1")
app.include_router(ebooks_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")
