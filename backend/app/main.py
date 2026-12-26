from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .api import admin, applications, auth, jobs, skills
from .db import database_path, initialize


def configure_privacy_logging() -> None:
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("pypdf", "google_genai", "google.genai", "httpx", "httpcore"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.addHandler(logging.NullHandler())
        logger.propagate = False


def create_app(path: Path | None = None) -> FastAPI:
    configure_privacy_logging()
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        initialize(app.state.database)
        yield

    app = FastAPI(title="Resume Screening", lifespan=lifespan)
    app.state.database = path or database_path()

    @app.middleware("http")
    async def safe_errors(request: Request, call_next):
        try:
            return await call_next(request)
        except Exception as exc:
            logging.getLogger("app").error("Request failed (%s).", type(exc).__name__)
            return JSONResponse(status_code=500, content={
                "error": {"code": "INTERNAL_ERROR", "message": "The request failed. Please try again."}
            })

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"error": exc.detail}, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        messages = [str(error["msg"]).replace("Value error, ", "") for error in exc.errors()]
        return JSONResponse(status_code=422, content={"error": {"code": "VALIDATION_ERROR", "message": "; ".join(messages)}})

    app.include_router(auth.router)
    app.include_router(admin.router)
    app.include_router(jobs.router)
    app.include_router(skills.router)
    app.include_router(applications.router)
    return app


app = create_app()
