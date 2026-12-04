from __future__ import annotations

from contextlib import asynccontextmanager
import logging
import threading

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.routes import attendance, audit_logs, auth, classes, courses, face, sessions, students
from . import database
from .core.config import settings
from .schemas.models import HealthResponse

logger = logging.getLogger(__name__)


def _preload_face_model() -> None:
    """Load buffalo_l off the request path; failures surface on the first face request."""
    try:
        from .services.face import get_face_service

        get_face_service()
        logger.info("InsightFace model preloaded.")
    except Exception:  # pragma: no cover - depends on the local model installation
        logger.exception("Could not preload the InsightFace model.")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.face_preload_model:
        threading.Thread(target=_preload_face_model, name="face-model-preload", daemon=True).start()
    yield


app = FastAPI(title=settings.app_name, version="0.4.0", description="REST API backed by SQLAlchemy. Run Alembic migrations before starting.", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=True, allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Content-Type", "Authorization"])


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "Dữ liệu yêu cầu không hợp lệ.", "errors": jsonable_encoder(exc.errors())})


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=exc.headers)


@app.get("/api/health", response_model=HealthResponse, tags=["Health"])
def health_check():
    storage = "sqlserver" if database.database_url.startswith("mssql") else "sqlite"
    return HealthResponse(status="ok", service="faceattendance-api", storage=storage)


for route in (auth.router, students.router, classes.router, courses.router, sessions.router, attendance.router, face.router, audit_logs.router):
    app.include_router(route, prefix=settings.api_prefix)
