"""FastAPI application factory and main entry point."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

# Configure structlog
import structlog
from fastapi import FastAPI, status
from pydantic import BaseModel

from .config import get_settings
from .db import close_db, init_db

structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
        if get_settings().logging.format == "json"
        else structlog.dev.ConsoleRenderer(),
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    version: str


class ReadinessResponse(BaseModel):
    """Readiness check response."""

    status: str
    checks: dict[str, str]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager.

    Handles startup and shutdown events.
    """
    settings = get_settings()
    logger.info(
        "Starting Conduit",
        name=settings.name,
        version="0.1.0",
        environment=settings.environment,
    )

    # Initialize database
    init_db()

    # TODO: Start background workers here in future stories

    yield

    # Shutdown
    logger.info("Shutting down Conduit")
    await close_db()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns:
        Configured FastAPI application.
    """
    settings = get_settings()

    app = FastAPI(
        title="Conduit",
        description="Slack ↔ Teams Messaging Bridge",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url="/redoc" if settings.environment != "production" else None,
    )

    # Health endpoints
    @app.get(
        "/health/live",
        response_model=HealthResponse,
        status_code=status.HTTP_200_OK,
        tags=["health"],
    )
    async def liveness() -> HealthResponse:
        """Liveness check - is the app running?"""
        return HealthResponse(status="ok", version="0.1.0")

    @app.get(
        "/health/ready",
        response_model=ReadinessResponse,
        status_code=status.HTTP_200_OK,
        tags=["health"],
    )
    async def readiness() -> ReadinessResponse:
        """Readiness check - is the app ready to serve traffic?"""
        checks = {}

        # Check database connection
        try:
            from sqlalchemy import text

            from .db import AsyncEngine, get_engine

            engine: AsyncEngine = get_engine()
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception as e:
            logger.error("Database health check failed", error=str(e))
            checks["database"] = f"error: {e}"

        # Check secret store
        try:
            from .secrets import get_secrets

            secrets = get_secrets()
            if secrets.health_check():
                checks["secrets"] = "ok"
            else:
                checks["secrets"] = "error: unhealthy"
        except Exception as e:
            logger.error("Secret store health check failed", error=str(e))
            checks["secrets"] = f"error: {e}"

        # Determine overall status
        overall_status = "ok" if all(v == "ok" for v in checks.values()) else "degraded"

        return ReadinessResponse(status=overall_status, checks=checks)

    # Root endpoint
    @app.get("/", tags=["root"])
    async def root() -> dict[str, str]:
        """Root endpoint."""
        return {
            "name": "Conduit",
            "version": "0.1.0",
            "status": "running",
        }

    return app


# Create the app instance for uvicorn
app = create_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()

    uvicorn.run(
        "bridge.main:app",
        host="0.0.0.0",
        port=8080,
        reload=settings.environment == "development",
        log_level=settings.logging.level.lower(),
    )
