"""Invoices reported by the external billing system, and the review of those that do not fit the accepted quote (Appendix F)."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import StringConstraints
from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.pipeline import visible_deals
from app.core import rbac
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict
from app.models.base import utc_now
from app.models.integration import Connector
from app.models.quotes import ExternalInvoice, Quote
from app.models.sales import Opportunity
from app.services import audit
from app.services.crud import Resource, Versioned, build_router, commit, expect_version, flush, ok, plain
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names, user_names


def _scope(stmt, user: CurrentUser):
    """An invoice that fits no deal belongs to no branch; every sales manager sees it."""
    mine = ExternalInvoice.opportunity_id.in_(visible_deals(user))
    return stmt.where(or_(mine, ExternalInvoice.opportunity_id.is_(None)) if user.role == rbac.MANAGER else mine)


async def _names(db, user, rows):
    deals = await names(db, Opportunity.id, Opportunity.doc_no, {r.opportunity_id for r in rows})
    numbers = await names(db, Quote.id, Quote.doc_no, {r.quote_id for r in rows})
    totals = await names(db, Quote.id, Quote.total, {r.quote_id for r in rows})
    providers = await names(db, Connector.id, Connector.provider, {r.connector_id for r in rows})
    people = await user_names(db, {r.resolved_by for r in rows})
    return [
        {
            "opportunity_no": deals.get(r.opportunity_id), "quote_no": numbers.get(r.quote_id), "quote_total": plain(totals.get(r.quote_id)),
            "provider": providers.get(r.connector_id), "resolved_by_name": people.get(r.resolved_by),
        }
        for r in rows
    ]


invoices = Resource(
    path="invoices", model=ExternalInvoice, module="qte", label="External invoice", api="Appendix F",
    fields=("external_id", "status", "problems", "revision", "currency", "total", "reference", "opportunity_id", "quote_id", "resolution", "resolved_at"),
    search=(ExternalInvoice.external_id, ExternalInvoice.reference), filters={"status": ExternalInvoice.status, "opportunity_id": ExternalInvoice.opportunity_id},
    sorts=("external_id", "status", "total"), scope=_scope, enrich=_names,
)
invoices_router = APIRouter(prefix="/invoices", tags=["External invoice"], route_class=IdempotentRoute)


class ResolveRequest(Versioned):
    resolution: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


@invoices_router.post("/{id}/resolve")
async def resolve(id: uuid.UUID, payload: ResolveRequest, user: CurrentUser = Depends(require_permission("qte", "approve")), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """Closes the review with its reason. It changes neither the quote nor the invoice in the billing system."""
    row = await invoices.fetch(db, user, id, lock=True)
    expect_version(row, payload.row_version, None)
    if row.status != "QUARANTINED":
        raise conflict("INVALID_STATE", "This invoice is not waiting for a review")
    row.status, row.resolution, row.resolved_at, row.resolved_by = "RESOLVED", payload.resolution, utc_now(), user.id
    await flush(db)
    await audit.record(db, user, "resolve", "external_invoices", row.id, {"status": "QUARANTINED"}, {"status": "RESOLVED"}, payload.resolution)
    await commit(db)
    return ok(await invoices.read_one(db, user, row))


routers = [build_router(invoices, invoices_router)]
