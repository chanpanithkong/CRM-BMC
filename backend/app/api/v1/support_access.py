"""SEC-33: the workspace administrator decides about, watches and ends the access of platform operators."""
import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, Response
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import ratelimit
from app.core.config import get_settings
from app.core.context import client_ip
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error
from app.models.access import Branch, SupportGrant
from app.models.base import utc_now
from app.services import audit, auth, support_access as service
from app.services.crud import Body, Resource, Versioned, build_router, commit, expect_version, flush, ok
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names, user_names

can_decide = require_permission("iam", "manage")


async def _extra(db, user, rows):
    people, branches = await user_names(db, {r.decided_by for r in rows}), await names(db, Branch.id, Branch.branch_code, {r.branch_id for r in rows})
    return [
        {
            "decided_by_name": people.get(r.decided_by), "branch_code": branches.get(r.branch_id),
            "state": "EXPIRED" if r.status == "ACTIVE" and not service.is_open(r) else r.status,
        }
        for r in rows
    ]


grants = Resource(
    path="support-grants", model=SupportGrant, module="iam", label="Support access", api="SEC-33",
    fields=("operator", "reason", "status", "branch_id", "role", "may_change", "decided_at", "expires_at", "ended_at"),
    search=(SupportGrant.operator, SupportGrant.reason), filters={"status": SupportGrant.status}, sorts=("operator", "status", "expires_at"), enrich=_extra,
)
router = APIRouter(prefix="/support-grants", tags=["Support access"], route_class=IdempotentRoute)


async def _decide(db: AsyncSession, user: CurrentUser, id_: uuid.UUID, version: int | None, status: str) -> SupportGrant:
    grant: SupportGrant = await grants.fetch(db, user, id_, lock=True)
    expect_version(grant, version, None)
    if grant.status != status:
        raise conflict("INVALID_STATE", "This request was already decided or has ended")
    return grant


async def _save(db: AsyncSession, user: CurrentUser, grant: SupportGrant, action: str, before: str, **facts: Any) -> dict[str, Any]:
    await flush(db)
    await audit.record(db, user, action, "support_grants", grant.id, {"status": before}, {"status": grant.status, **facts})
    await commit(db)
    return ok(await grants.read_one(db, user, grant))


class ApproveRequest(Versioned):
    branch_id: uuid.UUID
    role: Literal["DATA_STEWARD", "SUPPORT_AGENT", "CAMPAIGN_MANAGER", "BUSINESS_ANALYST"]
    hours: Annotated[int, Field(ge=1, le=service.MAX_HOURS)]
    may_change: bool = False


@router.post("/{id}/approve")
async def approve(id: uuid.UUID, payload: ApproveRequest, user: CurrentUser = Depends(can_decide), db: AsyncSession = Depends(get_db)):  # noqa: A002
    grant = await _decide(db, user, id, payload.row_version, "REQUESTED")
    if (await db.execute(select(Branch.id).where(Branch.id == payload.branch_id, Branch.active))).scalar_one_or_none() is None:
        raise field_error("branch_id", "Choose an active branch", "INVALID_REFERENCE")
    await service.approve(db, grant, user.id, payload.branch_id, payload.role, payload.hours, payload.may_change)
    return await _save(db, user, grant, "approve", "REQUESTED", role=payload.role, hours=payload.hours, may_change=payload.may_change)


class GrantAction(Versioned):
    pass


@router.post("/{id}/decline")
async def decline(id: uuid.UUID, payload: GrantAction, user: CurrentUser = Depends(can_decide), db: AsyncSession = Depends(get_db)):  # noqa: A002
    grant = await _decide(db, user, id, payload.row_version, "REQUESTED")
    grant.status, grant.decided_at, grant.decided_by = "DECLINED", utc_now(), user.id
    return await _save(db, user, grant, "decline", "REQUESTED")


@router.post("/{id}/end")
async def end(id: uuid.UUID, payload: GrantAction, user: CurrentUser = Depends(can_decide), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """Takes effect with the operator's next request."""
    grant = await _decide(db, user, id, payload.row_version, "ACTIVE")
    await service.end(db, grant)
    return await _save(db, user, grant, "end", "ACTIVE")


# No Idempotency-Key: a replay would have to keep a session token in readable form.
open_router = APIRouter(prefix="/support-grants", tags=["Public"])


class OpenRequest(Body):
    token: Annotated[str, Field(min_length=40, max_length=200)]


@open_router.post("/open")
async def open_with_link(payload: OpenRequest, response: Response, user_agent: Annotated[str, Header()] = "", db: AsyncSession = Depends(get_db)):
    """Public: the operator's one-time link."""
    await ratelimit.check(f"auth:{client_ip()}", get_settings().AUTH_RATE_PER_MINUTE)
    return ok(auth.deliver(response, await service.redeem(db, payload.token, user_agent)))


routers = [open_router, build_router(grants, router)]
