from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .api import admin, applications, auth, jobs, skills
from .db import database_path, initialize


def create_app(path: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        initialize(app.state.database)
        yield

    app = FastAPI(title="Resume Screening", lifespan=lifespan)
    app.state.database = path or database_path()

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
