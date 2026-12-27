from contextlib import asynccontextmanager
from contextlib import closing
from ipaddress import ip_address
import logging
from pathlib import Path
import sqlite3

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .api import admin, applications, auth, jobs, skills
from .db import connect, database_path, initialize, record_access_request_attempt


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
            if request.method == "POST" and request.url.path == "/api/access-requests":
                if not request.client or "x-forwarded-for" in request.headers or "forwarded" in request.headers:
                    return JSONResponse(status_code=503, content={
                        "error": {"code": "REQUESTS_UNAVAILABLE", "message": "Access requests are unavailable."}
                    })
                try:
                    peer = str(ip_address(request.client.host))
                except ValueError:
                    return JSONResponse(status_code=503, content={
                        "error": {"code": "REQUESTS_UNAVAILABLE", "message": "Access requests are unavailable."}
                    })
                try:
                    with closing(connect(request.app.state.database)) as db:
                        allowed = record_access_request_attempt(db, peer)
                except sqlite3.Error as exc:
                    logging.getLogger("app").error("Access request rate limit failed (%s).", type(exc).__name__)
                    return JSONResponse(status_code=503, content={
                        "error": {"code": "REQUESTS_UNAVAILABLE", "message": "Access requests are unavailable."}
                    })
                if not allowed:
                    return JSONResponse(status_code=429, content={
                        "error": {"code": "RATE_LIMITED", "message": "Too many requests. Try again later."}
                    })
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
    app.include_router(auth.public_router)
    app.include_router(admin.router)
    app.include_router(jobs.router)
    app.include_router(skills.router)
    app.include_router(applications.router)
    return app


app = create_app()
