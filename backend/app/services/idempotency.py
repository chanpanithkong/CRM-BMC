"""Idempotency-Key support (NFR-15, SRS 15.1).

A key is bound to tenant, caller, route and body digest for 24 hours. The key is reserved before the
handler runs, so two simultaneous requests with one key execute once. A failed request frees its key.
"""
import hashlib
import hmac
import json
import uuid
from datetime import timedelta
from typing import Any, Callable, Coroutine

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.exceptions import conflict, field_error
from app.core.tenancy import set_tenant
from app.models.base import utc_now
from app.models.platform import IdempotencyKey

TTL = timedelta(hours=24)


class Replay(Exception):
    def __init__(self, status: int, body: Any):
        self.status, self.body = status, body


async def begin(request: Request, tenant_id: uuid.UUID, user_id: uuid.UUID) -> None:
    key = request.headers.get("Idempotency-Key")
    if not key or not getattr(request.state, "can_replay", False) or request.method not in ("POST", "PATCH"):
        return
    if len(key) > 128:
        raise field_error("Idempotency-Key", "At most 128 characters")
    # Keyed digest: bodies may carry passwords, so a plain hash must not be stored.
    digest = hmac.new(get_settings().DATA_ENCRYPTION_KEY.encode(), await request.body(), hashlib.sha256).hexdigest()
    route = f"{request.method} {request.url.path}"
    async with AsyncSessionLocal() as db:
        await set_tenant(db, tenant_id)
        mine = (IdempotencyKey.user_id == user_id, IdempotencyKey.key == key)
        row = (await db.execute(select(IdempotencyKey).where(*mine))).scalar_one_or_none()
        if row and row.created_at < utc_now() - TTL:
            await db.delete(row)
            await db.flush()
            row = None
        if row:
            if row.route != route or not hmac.compare_digest(row.body_digest, digest):
                raise conflict("IDEMPOTENCY_MISMATCH", "This Idempotency-Key was used for a different request")
            if row.status_code is None:
                raise conflict("IDEMPOTENCY_IN_PROGRESS", "The first request with this key has not finished; check its result before retrying")
            raise Replay(row.status_code, json.loads(row.response or "null"))
        row = IdempotencyKey(user_id=user_id, key=key, route=route, body_digest=digest)
        db.add(row)
        try:
            await db.commit()
        except IntegrityError:
            raise conflict("IDEMPOTENCY_IN_PROGRESS", "The first request with this key has not finished; check its result before retrying")
        request.state.idempotency = (tenant_id, row.id)


async def _finish(request: Request, response: Response | None) -> None:
    ref = getattr(request.state, "idempotency", None)
    if ref is None:
        return
    async with AsyncSessionLocal() as db:
        await set_tenant(db, ref[0])
        if response is None:
            await db.execute(delete(IdempotencyKey).where(IdempotencyKey.id == ref[1]))
        else:
            row = (await db.execute(select(IdempotencyKey).where(IdempotencyKey.id == ref[1]))).scalar_one()
            row.status_code, row.response = response.status_code, bytes(response.body).decode()
        await db.commit()


class IdempotentRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            request.state.can_replay = True  # begin() must only reserve keys that _finish() will settle
            try:
                response = await original(request)
            except Replay as r:
                return JSONResponse(r.body, r.status, headers={"Idempotency-Replayed": "true"})
            except Exception:
                await _finish(request, None)
                raise
            await _finish(request, response)
            return response

        return handler
