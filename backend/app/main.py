import asyncio
import logging
import re
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text
from starlette.exceptions import HTTPException

from app import models  # noqa: F401
from app.api.v1 import (
    access, accounts, activities, analytics, auth, callbacks, campaigns, dashboard, governance, integration, leads, notifications, pipeline, preferences, quotes, renewals, support, timeline, invoices, support_access,
)
from app.core import logs, metrics
from app.core.config import get_settings
from app.core.context import RequestContext, correlation_id, request_context
from app.core.database import AsyncSessionLocal, Base, dedicated, engine
from app.core.exceptions import AppException
from app.services import security_alerts
from app.services.housekeeping import run_daily_jobs
from app.services.seed import seed_demo
from app.services.worker import run_frequent_jobs

settings = get_settings()
logs.configure()
log = logging.getLogger("crm.api")
# Connector addresses stay out of the log
SECRET_PATH = re.compile(r"(/(?:callbacks|enquiries)/).+")
REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


STUCK_AFTER = 30 * 60
_alive: dict[str, float] = {}  # when each background loop last started a pass


async def _repeat(job, seconds: int) -> None:
    while True:
        _alive[job.__name__] = time.monotonic()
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
        jobs = ((run_daily_jobs, max(30, settings.HOUSEKEEPING_INTERVAL_SECONDS)), (run_frequent_jobs, max(5, settings.REMINDER_INTERVAL_SECONDS)))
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
    except Exception as exc:  # noqa: BLE001  details go to the log under the request id, never to the client
        log.exception("Unhandled error %s", request_id)
        await security_alerts.crossing(request_context.get().facts.get("tenant_id"), exc)
        response = _error(500, "INTERNAL_ERROR", "Something went wrong. Quote the request ID when you contact support.", "មានបញ្ហាកើតឡើង។ សូមផ្តល់លេខសំណើនៅពេលទាក់ទងផ្នែកគាំទ្រ។")
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers.setdefault("Cache-Control", "no-store")  # customer data stays out of browser and proxy caches
    if request.url.path != "/docs":  # answers are data, never pages
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    # The path only: query strings can hold contact details (SEC-29).
    seconds = time.perf_counter() - started
    log.info({"method": request.method, "path": SECRET_PATH.sub(r"\1", request.url.path), "status": response.status_code, "ms": round(seconds * 1000)})
    if route := getattr(request.scope.get("route"), "path", None):
        metrics.REQUESTS.labels(request.method, route, str(response.status_code)).observe(seconds)
    return response


app.add_middleware(
    CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_credentials=True, allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "If-Match", "X-Request-ID", "X-CSRF-Token"], max_age=600,
)


@app.exception_handler(AppException)
async def app_exception(request: Request, exc: AppException):
    e = exc.detail["error"]  # type: ignore[index]
    return _error(exc.status_code, e["code"], e["message"], e["message_km"], e["details"], exc.headers)  # type: ignore[index]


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
    """Unhealthy when a background loop has been stuck, so the container is started again (NFR-39)."""
    if any(time.monotonic() - at > STUCK_AFTER + settings.HOUSEKEEPING_INTERVAL_SECONDS for at in _alive.values()):
        return _error(503, "WORKER_STUCK", "Background work has stopped")
    return {"status": "live"}


@app.get("/metrics", include_in_schema=False)
async def show_metrics():
    body, media_type = metrics.render(engine, *dedicated.values())
    return Response(body, media_type=media_type)


@app.get("/health/ready")
async def health_ready():
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        return _error(503, "DEPENDENCY_UNAVAILABLE", "Database unavailable")
    return {"status": "ready", "version": settings.APP_VERSION}


for router in [
    *auth.routers, dashboard.router, notifications.router,
    *access.routers, *accounts.routers, *leads.routers, *pipeline.routers, *activities.routers, *quotes.routers, *preferences.routers,
    *campaigns.routers, *support.routers, *renewals.routers, *analytics.routers, *integration.routers, *callbacks.routers, *governance.routers, timeline.router, *invoices.routers, *support_access.routers,
    # __MODULE_ROUTERS__
]:
    app.include_router(router, prefix=settings.API_V1_PREFIX)
