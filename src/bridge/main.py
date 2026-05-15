"""FastAPI application factory and main entry point."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

# Configure structlog
import structlog
from fastapi import FastAPI, status
from pydantic import BaseModel

from .config import get_settings
from .db import close_db, init_db

# Teams adapter (Story -1.4B migration - Teams SDK Python)
from .teams_adapter import TeamsAdapterV2
from .webhook_routes import router as webhook_router

# Configure stdlib logging so structlog.stdlib.filter_by_level lets our
# events through. Without this, stdlib's root logger defaults to WARNING
# and every logger.info() call is silently dropped.
logging.basicConfig(
    level=getattr(logging, get_settings().logging.level.upper(), logging.INFO),
    format="%(message)s",
)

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
async def lifespan(fastapi_app: FastAPI) -> AsyncGenerator[None, None]:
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

    # Initialize Teams adapter (Story -1.4B)
    teams_adapter = TeamsAdapterV2()

    # Create Teams message handler
    async def teams_message_handler(message, ctx):
        # TODO: This will be connected to the relay engine in Epic 0
        # For now, just log that we received the message
        logger.info(
            "teams_incoming_message",
            sender_name=message.sender_name,
            text_length=len(message.text),
            conversation_id=message.conversation_id,
        )

    # Initialize Teams adapter with the FastAPI app
    await teams_adapter.initialize(fastapi_app, message_handler=teams_message_handler)

    # Store adapter in app state for health checks
    fastapi_app.state.teams_adapter = teams_adapter

    logger.info(
        "teams_adapter_ready",
        bot_id=teams_adapter.app.bot_id[:8] + "..." if teams_adapter.app and teams_adapter.app.bot_id else None,
    )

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

    # Store Teams adapter reference in app state for health checks
    # This will be set during lifespan initialization
    app.state.teams_adapter = None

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

        # Check Teams adapter (Story -1.4B)
        try:
            if hasattr(app.state, "teams_adapter") and app.state.teams_adapter and app.state.teams_adapter.app:
                checks["teams"] = "ok"
            else:
                checks["teams"] = "initializing"
        except Exception as e:
            logger.error("Teams adapter health check failed", error=str(e))
            checks["teams"] = f"error: {e}"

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

    # Webhook routes (Slack and Teams)
    app.include_router(webhook_router)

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
