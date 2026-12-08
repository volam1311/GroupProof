import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.db import engine
from app.routers import auth, evidence, github, projects, statement, tasks, timeline

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="GroupProof", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for module in (auth, projects, tasks, github, evidence, timeline, statement):
        app.include_router(module.router)

    @app.get("/api/health")
    def health() -> dict:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                try:
                    conn.execute(text("SELECT version_num FROM alembic_version"))
                    database = "ok"
                except SQLAlchemyError:
                    database = "not migrated"
        except SQLAlchemyError:
            logger.exception("Database health check failed")
            database = "unreachable"
        return {"status": "ok", "database": database}

    return app


app = create_app()
