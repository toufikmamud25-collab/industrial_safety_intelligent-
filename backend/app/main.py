from __future__ import annotations

import logging
import time

from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.agents import (
    router as agents_router,
)
from app.api.routes.auth import (
    router as auth_router,
)
from app.api.routes.operations import (
    router as operations_router,
)
from app.api.routes.phase7 import (
    router as phase7_router,
)
from app.api.routes.plants import (
    router as plants_router,
)
from app.api.routes.rag import (
    router as rag_router,
)
from app.api.routes.resources import (
    router as resources_router,
)
from app.api.routes.risk import (
    router as risk_router,
)
from app.api.routes.simulation import (
    router as simulation_router,
)
from app.api.routes.websocket import (
    router as websocket_router,
)

from app.core.config import settings
from app.core.logging import configure_logging
from app.db.base import Base
from app.db.seed import seed_database
from app.db.session import (
    AsyncSessionLocal,
    engine as database_engine,
)
from app.rag.seed import seed_demo_documents
from app.services.runtime_state import runtime_state
from app.simulation.engine import (
    engine as simulation_engine,
)

import app.models  # noqa: F401


configure_logging(settings.log_level)

logger = logging.getLogger(__name__)


# =========================================================
# Application Lifespan
# =========================================================


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info(
        "Starting Industrial Safety backend"
    )

    runtime_started = False
    simulation_started = False

    try:
        # -------------------------------------------------
        # Database initialization
        # -------------------------------------------------

        async with database_engine.begin() as connection:
            await connection.run_sync(
                Base.metadata.create_all
            )

        async with AsyncSessionLocal() as session:
            await seed_database(session)
            await seed_demo_documents(session)

        # -------------------------------------------------
        # Runtime services
        # -------------------------------------------------

        await runtime_state.start()
        runtime_started = True

        # -------------------------------------------------
        # Simulation background loop
        # -------------------------------------------------

        await simulation_engine.start_background()
        simulation_started = True

        logger.info(
            "Industrial Safety backend started"
        )

        yield

    except Exception:
        logger.exception(
            "Application lifespan failed"
        )
        raise

    finally:
        logger.info(
            "Stopping Industrial Safety backend"
        )

        if simulation_started:
            try:
                await simulation_engine.stop_background()

            except Exception:
                logger.exception(
                    "Failed to stop simulation engine"
                )

        if runtime_started:
            try:
                await runtime_state.stop()

            except Exception:
                logger.exception(
                    "Failed to stop runtime state"
                )

        try:
            await database_engine.dispose()

        except Exception:
            logger.exception(
                "Failed to dispose database engine"
            )

        logger.info(
            "Industrial Safety backend stopped"
        )


# =========================================================
# FastAPI Application
# =========================================================


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Industrial safety digital twin and "
        "multi-agent intelligence backend."
    ),
    lifespan=lifespan,
)


# =========================================================
# CORS
# =========================================================


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================================================
# Request Context Middleware
# =========================================================


@app.middleware("http")
async def request_context(
    request: Request,
    call_next,
):
    request_id = request.headers.get(
        "X-Request-ID",
        f"REQ-{uuid4().hex[:10].upper()}",
    )

    started = time.perf_counter()
    failed = False

    try:
        response = await call_next(request)

    except Exception:
        failed = True
        raise

    finally:
        duration_ms = (
            time.perf_counter() - started
        ) * 1000

        runtime_state.record_request(
            duration_ms,
            failed,
        )

    response.headers[
        "X-Request-ID"
    ] = request_id

    return response


# =========================================================
# Exception Handler
# =========================================================


@app.exception_handler(Exception)
async def unexpected_error(
    request: Request,
    exc: Exception,
):
    request_id = request.headers.get(
        "X-Request-ID",
    )

    logger.exception(
        "Unexpected request error. "
        "method=%s path=%s request_id=%s",
        request.method,
        request.url.path,
        request_id,
    )

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": (
                    "Unexpected server error"
                ),
                "details": {
                    "type": (
                        type(exc).__name__
                    ),
                    "request_id": request_id,
                },
            },
        },
    )


# =========================================================
# Routers
# =========================================================


app.include_router(auth_router)
app.include_router(plants_router)
app.include_router(resources_router)
app.include_router(websocket_router)
app.include_router(simulation_router)
app.include_router(agents_router)
app.include_router(risk_router)
app.include_router(rag_router)
app.include_router(operations_router)
app.include_router(phase7_router)


# =========================================================
# Root Endpoint
# =========================================================


@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "phase": 1,
        "docs": "/docs",
        "health": "/api/health",
        "simulation_health": (
            "/api/simulation/health"
        ),
    }