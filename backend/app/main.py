"""AlumniConnect FastAPI Modular Monolith Application
Authoritative DBMS Project Implementation following the Master Specifications.
"""

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError

from app.api.v1.api import api_router
from app.core.admission import OneRequestPerConnection
from app.core.config import settings
from app.core.database import SessionLocal, as_domain_error, engine
from app.core.errors import DomainError
from app.core.health import readiness
from app.db.migrate import assert_schema_current
from app.services.projection_service import load_local_graph

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("alumniconnect.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Refuse to start unless MySQL is reachable and at the schema this version needs.

    Startup never changes the database. Run ``python -m app.db.migrate`` when deploying.
    """
    revision = assert_schema_current(engine)
    with SessionLocal() as db:
        load_local_graph(db)
    logger.info(
        "AlumniConnect %s (%s) started at schema %s", settings.VERSION, settings.BUILD_SHA, revision
    )
    yield
    logger.info("Shutting down AlumniConnect backend service.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Alumni-Student Mentorship and Mock Interview Platform (DBMS Mini Project)",
    lifespan=lifespan,
)


app.add_middleware(OneRequestPerConnection, connections=settings.DB_POOL_SIZE)


def _new_error_id() -> str:
    return uuid.uuid4().hex[:12]


@app.middleware("http")
async def report_unexpected_errors(request: Request, call_next):
    """Log the detail of a fault and give the client only an id to quote.

    This is middleware, not an exception handler, so that it runs inside CORSMiddleware and
    the browser is allowed to read the response.
    """
    try:
        return await call_next(request)
    except Exception:
        error_id = _new_error_id()
        logger.exception("Error %s on %s %s", error_id, request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "detail": f"Something went wrong on our side. Quote error ID {error_id}.",
                "error_id": error_id,
            },
        )


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.exception_handler(DBAPIError)
async def database_error_handler(request: Request, exc: DBAPIError):
    domain_error = as_domain_error(exc)
    if domain_error is None:
        raise exc  # a real fault: report_unexpected_errors logs it and hides the SQL
    logger.warning("Rejected by the database on %s: %s", request.url.path, type(exc).__name__)
    return JSONResponse(status_code=domain_error.status_code, content={"detail": str(domain_error)})


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request: Request, exc: RequestValidationError):
    """Say what is wrong without echoing the input, which may contain a password."""
    errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content=jsonable_encoder({"detail": errors}))


app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/health/live", tags=["Health"])
async def liveness():
    """The process is running. Checks nothing else, so an outage elsewhere never restarts it."""
    return {"status": "alive", "version": settings.VERSION, "build": settings.BUILD_SHA}


@app.get("/health/ready", tags=["Health"])
@app.get("/health", tags=["Health"], include_in_schema=False)
@app.get(f"{settings.API_V1_STR}/health", tags=["Health"], include_in_schema=False)
def readiness_check():
    """Whether this instance can serve requests. 503 when MySQL or its schema is not usable.

    "degraded" means an optional dependency is down; each check states the effect on users.
    """
    ready, checks = readiness()
    healthy = all(check["status"] in ("ok", "disabled") for check in checks.values())
    body = {
        "status": "not_ready" if not ready else "healthy" if healthy else "degraded",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "build": settings.BUILD_SHA,
        "checks": checks,
    }
    if not ready:
        raise HTTPException(status_code=503, detail=body)
    return body


@app.get("/", tags=["Root"])
def root():
    return {
        "message": "Welcome to AlumniConnect API",
        "docs_url": "/docs",
        "version": settings.VERSION,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
