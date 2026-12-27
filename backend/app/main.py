from contextlib import asynccontextmanager
from contextlib import closing
from ipaddress import IPv4Network, IPv6Network, ip_address, ip_network
import logging
import os
from pathlib import Path
import sqlite3

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from .api import admin, applications, auth, jobs, skills
from .db import connect, database_path, initialize, record_access_request_attempt

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist" / "resume-screening" / "browser"


def trusted_proxy_networks() -> list[IPv4Network | IPv6Network]:
    values = os.getenv("TRUSTED_PROXY_CIDRS", "")
    networks = [ip_network(value.strip(), strict=True) for value in values.split(",") if value.strip()]
    if any(network.prefixlen == 0 for network in networks):
        raise ValueError("TRUSTED_PROXY_CIDRS must not trust all addresses.")
    return networks


def client_address(request: Request, networks: list[IPv4Network | IPv6Network]) -> str | None:
    if request.client is None or "forwarded" in request.headers:
        return None
    try:
        peer = ip_address(request.client.host)
        forwarded = request.headers.getlist("x-forwarded-for")
        if not forwarded:
            if os.getenv("APP_ENV", "").lower() == "production" or any(peer in net for net in networks):
                return None
            return str(peer)
        if not any(peer in net for net in networks):
            return None
        addresses = ",".join(forwarded).split(",")
        for value in reversed(addresses):
            address = ip_address(value.strip())
            if not any(address in net for net in networks):
                return str(address)
    except ValueError:
        return None
    return None


def configure_privacy_logging() -> None:
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("pypdf", "google_genai", "google.genai", "httpx", "httpcore"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.addHandler(logging.NullHandler())
        logger.propagate = False


def create_app(path: Path | None = None) -> FastAPI:
    configure_privacy_logging()
    proxy_networks = trusted_proxy_networks()
    demo_limit_setting = os.getenv("DEMO_SHARED_ACCESS_REQUEST_LIMIT", "false").strip().lower()
    if demo_limit_setting not in ("true", "false"):
        raise ValueError("DEMO_SHARED_ACCESS_REQUEST_LIMIT must be true or false.")
    shared_demo_limit = demo_limit_setting == "true"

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
                peer = "shared-demo" if shared_demo_limit else client_address(request, proxy_networks)
                if peer is None:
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
            response = await call_next(request)
            path = request.url.path
            if (request.method == "GET" and response.status_code == 404
                    and path != "/api" and not path.startswith("/api/")):
                root = FRONTEND_DIR.resolve()
                candidate = (root / path.lstrip("/")).resolve()
                if candidate.is_relative_to(root):
                    file = candidate if candidate.is_file() else root / "index.html"
                    if file.is_file():
                        return FileResponse(file)
            return response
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

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/access-request-config")
    def access_request_config():
        return JSONResponse({"shared_demo_limit": shared_demo_limit}, headers={"Cache-Control": "no-store"})

    return app


app = create_app()
