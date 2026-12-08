import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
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

    if settings.frontend_dist:
        _serve_frontend(app, Path(settings.frontend_dist).resolve())

    return app


def _serve_frontend(app: FastAPI, dist: Path) -> None:
    index = dist / "index.html"
    if not index.is_file():
        raise RuntimeError(f"GROUPPROOF_FRONTEND_DIST has no index.html: {dist}")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
        file = (dist / path).resolve()
        if path and file.is_file() and file.is_relative_to(dist):
            return FileResponse(file)
        # Client-side routes such as /projects/1/settle all load the app shell.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()
