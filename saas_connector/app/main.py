"""
app/main.py
────────────
FastAPI application factory.

• Registers all routers under /api/v1.
• Creates DB tables on startup.
• Registers a global exception handler for clean JSON error responses.
• Adds request-timing middleware for basic observability.
"""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.models.database import create_tables
from app.routes import github_router, weather_router, health_router
from app.utils.exceptions import SaaSConnectorError
from app.utils.logger import get_logger
from config.settings import get_settings

logger = get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run startup/shutdown logic around the app's lifetime."""
    logger.info("Application starting up…")
    create_tables()
    yield
    logger.info("Application shutting down.")


def create_app() -> FastAPI:
    app = FastAPI(
        title="SaaS Data Connector",
        description=(
            "A Hevo-style data pipeline that fetches, transforms, "
            "and stores data from GitHub and OpenWeather APIs."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    # ── Routers ───────────────────────────────────────────────
    API_PREFIX = "/api/v1"
    app.include_router(health_router)
    app.include_router(github_router, prefix=API_PREFIX)
    app.include_router(weather_router, prefix=API_PREFIX)

    # ── Global exception handler ──────────────────────────────
    @app.exception_handler(SaaSConnectorError)
    async def connector_error_handler(request: Request, exc: SaaSConnectorError):
        logger.error(f"Unhandled SaaSConnectorError: {exc}")
        return JSONResponse(
            status_code=500,
            content={"error": type(exc).__name__, "detail": str(exc)},
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(request: Request, exc: Exception):
        logger.exception(f"Unhandled exception: {exc}")
        return JSONResponse(
            status_code=500,
            content={"error": "InternalServerError", "detail": "An unexpected error occurred."},
        )

    # ── Request timing middleware ─────────────────────────────
    @app.middleware("http")
    async def add_process_time_header(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = round(time.perf_counter() - start, 4)
        response.headers["X-Process-Time"] = str(elapsed)
        logger.debug(f"{request.method} {request.url.path} → {response.status_code} ({elapsed}s)")
        return response

    return app


app = create_app()
