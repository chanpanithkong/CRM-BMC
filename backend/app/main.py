import asyncio
import json
import logging
import re
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException

import app.models  # noqa: F401
from app.api.v1 import access, accounts, activities, auth, dashboard, governance, integration, leads, notifications, pipeline, preferences, quotes
from app.core.config import get_settings
from app.core.context import RequestContext, correlation_id, request_context
from app.core.database import AsyncSessionLocal, Base, engine
from app.core.exceptions import AppException
from app.services.housekeeping import run_daily_jobs
from app.services.reminders import dispatch_all
from app.services.seed import seed_demo

settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("crm.api")
REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


async def _repeat(job, seconds: int) -> None:
    while True:
        try:
            await job()
        except Exception:  # noqa: BLE001  keep the loop alive
            log.exception("Background job %s failed", job.__name__)
        await asyncio.sleep(seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.assert_safe()
    if settings.DATABASE_URL.startswith("sqlite"):  # PostgreSQL schemas come from Alembic, with row-level security
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        if settings.SEED_DEMO_DATA:
            async with AsyncSessionLocal() as db:
                await seed_demo(db)
    workers = []
    if settings.ENABLE_BACKGROUND_WORKER and settings.ENVIRONMENT != "test":
        jobs = ((run_daily_jobs, max(30, settings.HOUSEKEEPING_INTERVAL_SECONDS)), (dispatch_all, max(5, settings.REMINDER_INTERVAL_SECONDS)))
        workers = [asyncio.create_task(_repeat(job, seconds)) for job, seconds in jobs]
    yield
    for worker in workers:
        worker.cancel()
    await asyncio.gather(*workers, return_exceptions=True)


docs = not settings.is_production
app = FastAPI(
    title=settings.APP_NAME, version=settings.APP_VERSION, lifespan=lifespan,
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json" if docs else None, docs_url="/docs" if docs else None, redoc_url=None,
)


def _error(status: int, code: str, message: str, message_km: str | None = None, details=None, headers=None) -> JSONResponse:
    error = {"code": code, "message": message, "message_km": message_km or message, "details": details, "request_id": correlation_id()}
    return JSONResponse({"success": False, "error": error}, status, headers=headers)


@app.middleware("http")
async def request_scope(request: Request, call_next):
    given = request.headers.get("X-Request-ID", "")
    request_id = given if REQUEST_ID.match(given) else uuid.uuid4().hex
    ip = request.client.host if request.client else ""
    if settings.TRUST_PROXY_HEADERS:
        ip = request.headers.get("X-Real-IP", ip)[:64]
    request_context.set(RequestContext(request_id, ip))
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:  # noqa: BLE001  details go to the log under the request id, never to the client
        log.exception("Unhandled error %s", request_id)
        response = _error(500, "INTERNAL_ERROR", "Something went wrong. Quote the request ID when you contact support.", "មានបញ្ហាកើតឡើង។ សូមផ្តល់លេខសំណើនៅពេលទាក់ទងផ្នែកគាំទ្រ។")
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    # The path only: query strings can hold contact details (SEC-29).
    log.info(json.dumps({"request_id": request_id, "method": request.method, "path": request.url.path, "status": response.status_code, "ms": round((time.perf_counter() - started) * 1000)}))
    return response


app.add_middleware(
    CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_credentials=True, allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "If-Match", "X-Request-ID"], max_age=600,
)


@app.exception_handler(AppException)
async def app_exception(request: Request, exc: AppException):
    e = exc.detail["error"]
    return _error(exc.status_code, e["code"], e["message"], e["message_km"], e["details"], exc.headers)


@app.exception_handler(HTTPException)
async def http_exception(request: Request, exc: HTTPException):
    return _error(exc.status_code, f"HTTP_{exc.status_code}", str(exc.detail), headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_exception(request: Request, exc: RequestValidationError):
    details = [
        {"field": ".".join(str(x) for x in e["loc"] if x not in ("body", "query", "path")), "message_en": e["msg"], "message_km": "ទិន្នន័យបញ្ចូលមិនត្រឹមត្រូវ"}
        for e in exc.errors()
    ]
    summary = "; ".join(f"{d['field']}: {d['message_en']}" for d in details[:3])
    return _error(422, "ERR_VALIDATION_FAILED", summary, "ទិន្នន័យបញ្ចូលមិនត្រឹមត្រូវ", details)


@app.get("/health/live")
async def health_live():
    return {"status": "live"}


@app.get("/health/ready")
async def health_ready():
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        return _error(503, "DEPENDENCY_UNAVAILABLE", "Database unavailable")
    return {"status": "ready", "version": settings.APP_VERSION}


for router in [
    auth.router, dashboard.router, notifications.router,
    *access.routers, *accounts.routers, *leads.routers, *pipeline.routers, *activities.routers, *quotes.routers, *preferences.routers, *integration.routers, *governance.routers,
    # __MODULE_ROUTERS__
]:
    app.include_router(router, prefix=settings.API_V1_PREFIX)
