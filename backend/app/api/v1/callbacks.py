"""What outside systems send to this app: website enquiries (INT-01) and provider reports (INT-05).

There is no session here. Every request is signed as services/connectors.py describes, and each event counts once.
"""
from typing import Annotated, Literal, Optional, TypeVar

from fastapi import APIRouter, Depends, Request
from pydantic import Field, StringConstraints, ValidationError, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.leads import clean_address
from app.core import ratelimit, rbac
from app.core.config import get_settings
from app.core.context import client_ip
from app.core.database import get_db
from app.core.exceptions import AppException, conflict, field_error, unauthorized, unprocessable
from app.models.access import Branch
from app.models.base import utc_now
from app.models.campaigns import Recipient
from app.models.integration import Connector, OutboxEvent
from app.models.platform import Notification
from app.models.sales import Lead, Source
from app.models.support import CaseMessage
from app.services import audit, invoices, routing
from app.services.campaigns import record_response
from app.services.connectors import authenticate
from app.services.crud import Body, Currency, Money, Text255, commit, ok, flush
from app.services.notify import notify_role
from app.services.numbering import local_today, next_number
from app.services.outbox import record_receipt

router = APIRouter(tags=["Public"])
MAX_BODY = 64 * 1024
ENQUIRY_SCORE = 50  # nobody has judged it yet
EventId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Payload = TypeVar("Payload", bound=Body)


async def _signed(request: Request, db: AsyncSession, key: str) -> tuple[Connector, bytes]:
    """Nothing in the body is read before the signature and the time are right."""
    await ratelimit.check(f"incoming:{client_ip()}", get_settings().USER_RATE_PER_MINUTE)
    body = b""
    async for part in request.stream():
        body += part
        if len(body) > MAX_BODY:
            raise AppException(413, "TOO_LARGE", "The request is too large")
    given = (request.headers.get("X-CRM-Timestamp", ""), request.headers.get("X-CRM-Signature", ""))
    connector = await authenticate(db, key, *given, body)
    if connector is None:
        raise unauthorized("INVALID_SIGNATURE", "The signature or the time of this request is not valid")
    return connector, body


def _read(model: type[Payload], body: bytes) -> Payload:
    try:
        return model.model_validate_json(body)
    except ValidationError as exc:
        details = [{"field": ".".join(map(str, e["loc"])), "message_en": e["msg"]} for e in exc.errors(include_input=False, include_url=False)]
        raise unprocessable("ERR_VALIDATION_FAILED", "The request body is not valid", details=details) from exc


# ------------------------------------------------------------------ website enquiries
class Enquiry(Body):
    external_key: EventId  # the website's own number for this enquiry
    name: Text255
    address: Text255  # email, phone or @telegram
    message: Annotated[str, Field(max_length=1000)] = ""
    country: Optional[Literal["KH"]] = None


@router.post("/enquiries/{key}", status_code=202)
async def receive_enquiry(key: str, request: Request, db: AsyncSession = Depends(get_db)):
    connector, body = await _signed(request, db, key)
    if connector.purpose != "ENQUIRIES" or connector.source_id is None:
        raise conflict("WRONG_PURPOSE", "This connector does not take enquiries")
    data = _read(Enquiry, body)
    # One enquiry of a connector at a time, so two from one person cannot both become a lead.
    await db.execute(select(Connector.id).where(Connector.id == connector.id).with_for_update())
    if not await record_receipt(db, connector.id, f"enquiry:{data.external_key}", utc_now()):
        await db.rollback()
        return ok({"accepted": True, "repeated": True})
    source = (await db.execute(select(Source).where(Source.id == connector.source_id))).scalar_one()
    rule = await routing.choose_rule(db, source.id) if source.active else None
    if rule is None:
        open_, label, topic = source.active, source.label, f"enquiries:{connector.id}"
        await db.rollback()  # no receipt: the website can send it again after this is corrected
        why = "No routing rule leads to an active seller" if open_ else "The source is retired"
        for role in (rbac.ADMIN, rbac.MANAGER):
            await notify_role(db, role, "Website enquiries are being refused", f"{label}: {why}", "/routing-rules", topic, "WARNING")
        await db.commit()
        raise conflict("NO_ROUTE" if open_ else "INACTIVE_SOURCE", why)
    values = {"prospect_name": data.name, "channel_address": data.address, "country": data.country}
    clean_address(values)
    actor = audit.system(db, rule.branch_id)
    same = select(Lead).where(Lead.address_hash == values["address_hash"], Lead.status.in_(("NEW", "QUALIFIED"))).order_by(Lead.created_at).limit(1).with_for_update()
    lead = (await db.execute(same)).scalar_one_or_none() if values["address_hash"] else None
    repeated = lead is not None
    if lead is None:
        branch = (await db.execute(select(Branch).where(Branch.id == rule.branch_id))).scalar_one()
        owner = await routing.suggest_owner(db, branch.id)
        if owner is None:
            raise conflict("NO_ROUTE", "No active seller")
        lead = Lead(
            **values, source_id=source.id, owner_id=owner.id, branch_id=branch.id, score=ENQUIRY_SCORE, status="NEW", notes=data.message or None,
            doc_no=await next_number(db, "LEA", branch), doc_date=local_today(),
        )
        db.add(lead)
        await flush(db)
        await audit.record(db, actor, "create", "leads", lead.id, after={"doc_no": lead.doc_no, "source_id": str(source.id), "connector_id": str(connector.id)})
    else:  # the same person asks again: the seller who has them hears about it
        before = lead.notes
        lead.notes = f"{data.message or 'Asked again'}\n---\n{before or ''}"[:2000]
        await flush(db)
        await audit.record(db, actor, "repeat_enquiry", "leads", lead.id, {"notes": before}, {"notes": lead.notes})
    db.add(Notification(user_id=lead.owner_id, title="Customer asked again" if repeated else "New website enquiry", message=f"{lead.doc_no}: {lead.prospect_name}", href=f"/leads?open={lead.id}"))
    await commit(db)
    return ok({"accepted": True, "repeated": repeated})


# ------------------------------------------------------------------ provider reports
class InvoiceReport(Body):
    """Appendix F. Amounts only: the lines and the ledger stay in the billing system."""

    id: Text255  # the billing system's own invoice number
    revision: Annotated[int, Field(ge=1)]  # of the quote it invoices
    currency: Currency
    total: Money


class Report(Body):
    event_id: EventId  # the provider's own id: a repeated one changes nothing
    type: Literal["acknowledged", "invoiced", "delivered", "bounced", "opened", "clicked"]
    reference: Text255  # billing: our event_id; messages: the reference given when the message was sent
    invoice: Optional[InvoiceReport] = None

    @model_validator(mode="after")
    def _one_or_the_other(self) -> "Report":
        if (self.type == "invoiced") != (self.invoice is not None):
            raise ValueError("Send invoice with the type invoiced, and only then")
        return self


@router.post("/callbacks/{key}")
async def receive_report(key: str, request: Request, db: AsyncSession = Depends(get_db)):
    connector, body = await _signed(request, db, key)
    data = _read(Report, body)
    if connector.purpose == "BILLING" and data.type == "acknowledged":
        recorded = await _billing(db, connector, data)
    elif connector.purpose == "BILLING" and data.invoice:
        recorded = await _invoice(db, connector, data, data.invoice)
    elif connector.purpose == "MESSAGES" and data.type not in ("acknowledged", "invoiced"):
        recorded = await _message(db, connector, data)
    else:
        raise conflict("WRONG_PURPOSE", "This connector does not report such events")
    await commit(db)
    return ok({"recorded": recorded})


async def _event(db: AsyncSession, connector: Connector, reference: str) -> Optional[OutboxEvent]:
    stmt = select(OutboxEvent).where(OutboxEvent.connector_id == connector.id, OutboxEvent.event_key == reference).with_for_update()
    return (await db.execute(stmt)).scalar_one_or_none()


async def _billing(db: AsyncSession, connector: Connector, data: Report) -> bool:
    event = await _event(db, connector, data.reference)
    if event is None:
        raise field_error("reference", "Unknown event", "INVALID_REFERENCE")
    return await _confirm(db, connector, event)


async def _invoice(db: AsyncSession, connector: Connector, data: Report, invoice: InvoiceReport) -> bool:
    """Appendix F. One invoice of a connector at a time. An unknown reference is kept for review, not refused."""
    await db.execute(select(Connector.id).where(Connector.id == connector.id).with_for_update())
    if not await record_receipt(db, connector.id, f"invoice:{data.event_id}", utc_now()):
        return False
    event = await _event(db, connector, data.reference)
    if event:
        await _confirm(db, connector, event)
    return await invoices.record(db, connector, event, data.reference, invoices.Stated(invoice.id, invoice.revision, invoice.currency, invoice.total))


async def _confirm(db: AsyncSession, connector: Connector, event: OutboxEvent) -> bool:
    """INT-03: matched by our event key, which is therefore the key of the receipt."""
    if not await record_receipt(db, connector.id, event.event_key, utc_now()):
        return False
    if event.delivered_at is None:  # its answer to our request was lost
        event.delivered_at, event.last_error = utc_now(), None
        await flush(db)
    return True


async def _message(db: AsyncSession, connector: Connector, data: Report) -> bool:
    recipient = (await db.execute(select(Recipient.id).where(Recipient.provider_ref == data.reference))).scalar_one_or_none()
    reply = None
    if recipient is None:
        stmt = select(CaseMessage).where(CaseMessage.provider_ref == data.reference).with_for_update()
        reply = (await db.execute(stmt)).scalar_one_or_none()
        if reply is None:
            raise field_error("reference", "Unknown message", "INVALID_REFERENCE")
    if not await record_receipt(db, connector.id, data.event_id, utc_now()):
        return False
    if recipient:
        return await record_response(db, recipient, f"{connector.id}:{data.event_id}", data.type.upper())
    if reply:
        if data.type == "bounced":
            reply.delivery_state = "BOUNCED"
        elif reply.delivery_state in ("SENT", "SENDING", "FAILED"):
            reply.delivery_state = "DELIVERED"
        await flush(db)
    return True


routers = [router]
