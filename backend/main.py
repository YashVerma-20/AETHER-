"""AETHER FastAPI Application Entrypoint.

Configures application lifecycle, CORS, routing, and exception handlers.
"""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.config import get_settings
from backend.routes.health import router as health_router
from backend.routes.tasks import router as tasks_router, benchmark_router
from backend.routes.runs import router as runs_router
from backend.routes.batches import router as batches_router
from backend.routes.metrics import router as metrics_router
from backend.routes.history import router as history_router
from backend.routes.system import router as system_router
from backend.routes.events import router as events_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("aether")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for FastAPI application.
    
    Ensures lightweight startup without loading LLM models or heavy state.
    """
    logger.info("Initializing AETHER backend foundation (Environment: %s)", settings.AETHER_ENV)
    yield
    logger.info("Shutting down AETHER backend foundation")


app = FastAPI(
    title="AETHER Backend Foundation",
    description="Adaptive Evaluation and Teaming through Historical Evidence and Reasoning — API & Database Service",
    version="0.3.0",
    lifespan=lifespan,
)

# CORS configuration for local React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(health_router)
app.include_router(tasks_router)
app.include_router(benchmark_router)
app.include_router(runs_router)
app.include_router(batches_router)
app.include_router(metrics_router)
app.include_router(history_router)
app.include_router(system_router)
app.include_router(events_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)

