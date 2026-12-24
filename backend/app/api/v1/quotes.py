"""M06 Quotations: quotes, products, quote lines, approvals and acceptances."""
import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal, Optional

from fastapi import APIRouter, Depends, Response
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.api.v1.leads import Currency, Money, Notes, _flush
from app.api.v1.pipeline import scope_deals, visible_deals
from app.core import ratelimit, rbac
from app.core.config import get_settings
from app.core.context import client_ip
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import AppException, conflict, field_error, forbidden
from app.models.access import Branch, Tenant
from app.models.accounts import Account, Contact, Site
from app.models.base import utc_now
from app.models.platform import Notification
from app.models.quotes import Acceptance, Approval, Product, Quote, QuoteLine
from app.models.sales import Opportunity
from app.services import audit, contacts as contact_service, quote_links, quotes as pricing
from app.services.crud import Body, Resource, Text255, Versioned, build_router, commit, dump, expect_version, ok, plain
from app.services.idempotency import IdempotentRoute
from app.services.lookup import names, user_names
from app.services.numbering import local_today, next_number
from app.services.rates import current_rate, freeze_rate
from app.services.reminders import external_notes

Discount = Annotated[Decimal, Field(ge=0, le=100, decimal_places=4)]  # VR-01
Quantity = Annotated[int, Field(gt=0, le=1_000_000)]  # VR-02: whole packages only
can_view, can_act = require_permission("qte", "view"), require_permission("qte", "update")
EDITABLE = ("DRAFT", "APPROVED")


# ------------------------------------------------------------------ record scope (section 16.3)
def scope_quotes(stmt, user):
    stmt = stmt.where(Quote.opportunity_id.in_(visible_deals(user)))
    return stmt.where(Quote.status.not_in(EDITABLE)) if user.role == rbac.AGENT else stmt  # support sees offers, not drafts


def visible_quotes(user):
    return scope_quotes(select(Quote.id), user)


def in_quote(column):
    return lambda stmt, user: stmt.where(column.in_(visible_quotes(user)))


# ------------------------------------------------------------------ products (API-QTE-011 to 015)
class ProductCreate(Body):
    sku: Text255
    label: Text255
    unit_price: Money
    currency: Currency


class ProductUpdate(Versioned):
    sku: Optional[Text255] = None
    label: Optional[Text255] = None
    unit_price: Optional[Money] = None
    currency: Optional[Currency] = None


async def _edit_product(db, user, row, changes):
    moved = [k for k in ("unit_price", "currency") if k in changes and changes[k] != getattr(row, k)]
    if moved and user.role != rbac.MANAGER:
        raise forbidden("Only a sales manager can change a list price: the discount limit is measured against it", "PRICE_CHANGE_DENIED")


products = Resource(
    path="products", model=Product, module="qte", label="Product", api="API-QTE-011–015", fields=("sku", "label", "unit_price", "currency"),
    search=(Product.sku, Product.label), filters={"currency": Product.currency}, sorts=("sku", "label", "unit_price"), default_sort="sku",
    create=ProductCreate, update=ProductUpdate, before_update=_edit_product, duplicate=("DUPLICATE_SKU", "A product with this SKU already exists"),
)


# ------------------------------------------------------------------ quotes (API-QTE-001 to 010)
class QuoteCreate(Body):
    """The server sets the revision, the currency of the deal and every total (SEC-21)."""

    opportunity_id: uuid.UUID
    expires: date
    discount_pct: Discount
    tax_label: Text255
    notes: Optional[Notes] = None


class QuoteUpdate(Versioned):
    expires: Optional[date] = None
    discount_pct: Optional[Discount] = None
    tax_label: Optional[Text255] = None
    notes: Optional[Notes] = None


def _not_past(expires: date) -> None:
    if expires < local_today():
        raise field_error("expires", "Choose today or a later date")


async def _lock_deal(db: AsyncSession, user: CurrentUser, deal_id: uuid.UUID) -> Opportunity:
    """The deal is locked before its quotes everywhere, so revisions, acceptance and winning take turns."""
    stmt = scope_deals(select(Opportunity).where(Opportunity.id == deal_id), user).with_for_update().execution_options(populate_existing=True)
    deal = (await db.execute(stmt)).scalar_one_or_none()
    if deal is None:
        raise field_error("opportunity_id", "Opportunity not found in your scope", "INVALID_REFERENCE")
    if deal.status != "OPEN":
        raise conflict("INVALID_STATE", "The deal is closed")
    return deal


async def _next_revision(db: AsyncSession, deal: Opportunity) -> dict[str, Any]:
    revision = await pricing.last_revision(db, deal.id) + 1
    if revision == 1:
        branch = (await db.execute(select(Branch).where(Branch.id == deal.branch_id))).scalar_one()
        number = await next_number(db, "QTE", branch)
    else:
        first = (await db.execute(select(Quote.doc_no).where(Quote.opportunity_id == deal.id).limit(1))).scalar_one()
        number = first.rpartition("-R")[0]
    return {
        "opportunity_id": deal.id, "account_id": deal.account_id, "branch_id": deal.branch_id, "revision": revision,
        "doc_no": f"{number}-R{revision:02d}", "doc_date": local_today(), "status": "DRAFT", "currency_code": deal.currency_code,
    }


async def _new_quote(db, user, values):
    _not_past(values["expires"])
    deal = await _lock_deal(db, user, values["opportunity_id"])
    tax_pct = await pricing.tax_percent(db, values["tax_label"])
    values.update(await _next_revision(db, deal), tax_pct=tax_pct, effective_discount_pct=values["discount_pct"], authors=[str(user.id)])


def _change_terms(quote: Quote, user: CurrentUser) -> None:
    """FR-070: new commercial terms need a new approval, from someone who did not write them."""
    if quote.status not in EDITABLE:
        raise conflict("INVALID_STATE", "An issued quote cannot change. Create a new revision instead.")
    if str(user.id) not in quote.authors:
        quote.authors = [*quote.authors, str(user.id)]
    if quote.status == "APPROVED":
        quote.status, quote.approved_at, quote.approved_by = "DRAFT", None, None


async def _edit_quote(db, user, row, changes):
    if row.status not in EDITABLE:
        raise conflict("INVALID_STATE", "An issued quote cannot change. Create a new revision instead.")
    terms = [k for k in ("expires", "discount_pct", "tax_label") if k in changes and changes[k] != getattr(row, k)]
    if "expires" in terms:
        _not_past(changes["expires"])
    if terms:
        _change_terms(row, user)
        for k in terms:
            setattr(row, k, changes[k])
        await pricing.reprice(db, row)


async def _quote_names(db, user, rows):
    accounts = await names(db, Account.id, Account.legal_name, {r.account_id for r in rows})
    deals = await names(db, Opportunity.id, Opportunity.doc_no, {r.opportunity_id for r in rows})
    limits = await names(db, Branch.id, Branch.discount_limit_pct, {r.branch_id for r in rows})
    current = set((await db.execute(select(Quote.id).where(Quote.id.in_([r.id for r in rows]), pricing.is_current()))).scalars())
    return [
        {
            "account_name": accounts.get(r.account_id), "opportunity_no": deals.get(r.opportunity_id),
            "is_current": r.id in current,
            "needs_approval": r.id in current and r.status == "DRAFT" and Decimal(r.effective_discount_pct) > Decimal(limits[r.branch_id]),
        }
        for r in rows
    ]


def _in_riel(quote: Quote, rate: Optional[Decimal]) -> Optional[str]:
    """The same amount shown in riel, never added to the total."""
    if quote.currency_code != "USD" or rate is None:
        return None
    return plain(pricing.to_scale(Decimal(quote.total) * Decimal(rate), "KHR"))


async def _quote_detail(db, user, row, data):
    rate = row.exchange_rate or getattr(await current_rate(db), "khr_per_usd", None)
    lines = await pricing.lines_of(db, row.id)
    decisions = (await db.execute(select(Approval).where(Approval.quote_id == row.id).order_by(Approval.created_at.desc()))).scalars().all()
    signed = (await db.execute(select(Acceptance).where(Acceptance.quote_id == row.id))).scalar_one_or_none()
    data.update(
        khr=_in_riel(row, rate), discount_limit_pct=plain(await pricing.discount_limit(db, row.branch_id)),
        may_approve=user.can("qte", "approve") and str(user.id) not in row.authors,
        lines=await quote_lines.read(db, user, lines), approvals=await approvals.read(db, user, decisions),
        acceptance=(await acceptances.read(db, user, [signed]))[0] if signed else None,
    )


def needs_approval():
    return (Quote.status == "DRAFT") & (Quote.effective_discount_pct > pricing.limit_of()) & pricing.is_current()


def awaiting_answer():
    return (Quote.status == "ISSUED") & pricing.is_current()


def _yes_no(name: str, condition):
    def parse(raw: str):
        if raw.lower() not in ("true", "false"):
            raise field_error("filter", f"'{raw}' is not a valid value for {name}")
        return condition() if raw.lower() == "true" else ~condition()

    return parse


quotes = Resource(
    path="quotes", model=Quote, module="qte", label="Quote", api="API-QTE-001–010",
    fields=(
        "doc_no", "doc_date", "status", "opportunity_id", "account_id", "branch_id", "revision", "expires", "currency_code", "discount_pct",
        "effective_discount_pct", "tax_label", "tax_pct", "subtotal", "net", "tax", "total", "exchange_rate", "notes",
    ),
    search=(Quote.doc_no, Quote.notes),
    filters={
        "status": Quote.status, "opportunity_id": Quote.opportunity_id, "account_id": Quote.account_id, "currency_code": Quote.currency_code,
        "needs_approval": _yes_no("needs_approval", needs_approval), "awaiting_answer": _yes_no("awaiting_answer", awaiting_answer),
    },
    sorts=("doc_no", "doc_date", "revision", "expires", "total", "status"), create=QuoteCreate, update=QuoteUpdate, scope=scope_quotes,
    before_create=_new_quote, before_update=_edit_quote, enrich=_quote_names, detail=_quote_detail,
    duplicate=("DUPLICATE_REVISION", "Another revision was created at the same time. Try again."),
)
quotes_router = APIRouter(prefix="/quotes", tags=["Quote"], route_class=IdempotentRoute)


@quotes_router.get("/tax-codes")
async def tax_choices(user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):
    """Tax codes in effect today, for the tax field. Their upkeep stays with the administrator."""
    return ok([{"label": label, "percent": plain(percent)} for label, percent in await pricing.tax_choices(db)])


async def _open(db: AsyncSession, user: CurrentUser, id_: uuid.UUID, row_version: Optional[int]) -> Quote:
    """Lock the deal, then the quote, and check the version the caller saw."""
    quote = await quotes.fetch(db, user, id_)
    await _lock_deal(db, user, quote.opportunity_id)
    quote = await quotes.fetch(db, user, id_, lock=True)
    expect_version(quote, row_version, None)
    return quote


async def _done(db: AsyncSession, user: CurrentUser, quote: Quote):
    await commit(db)
    return ok(await quotes.read_one(db, user, quote))


class CalculateRequest(Versioned):
    pass


@quotes_router.post("/{id}/calculate")
async def calculate(id: uuid.UUID, payload: CalculateRequest, user: CurrentUser = Depends(can_view), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-QTE-005, BR-QTE-01: totals from the saved lines and the tax in effect today."""
    quote = await _open(db, user, id, payload.row_version)
    if quote.status not in EDITABLE:
        raise conflict("INVALID_STATE", "The totals of an issued quote are final")
    before = dump(quote, "status", "tax_pct", "net", "tax", "total")
    if await pricing.reprice(db, quote):
        if quote.status == "APPROVED":  # the approved figures no longer hold
            quote.status, quote.approved_at, quote.approved_by = "DRAFT", None, None
        await _flush(db)
        await audit.record(db, user, "calculate", "quotes", quote.id, before, dump(quote, *before))
    return await _done(db, user, quote)


async def _ready(db: AsyncSession, quote: Quote) -> None:
    """What every approval and issue needs: lines, a live expiry date and totals that are still right."""
    if not await pricing.lines_of(db, quote.id):
        raise conflict("INVALID_STATE", "Add at least one line first")
    if quote.expires < local_today():
        raise conflict("QUOTE_EXPIRED", "The expiry date has passed. Choose a later one.")
    if await pricing.reprice(db, quote):
        raise conflict("INVALID_STATE", "The tax rate changed since this quote was calculated. Calculate it again.")


class ApproveRequest(Versioned):
    decision: Literal["APPROVED", "REJECTED"] = "APPROVED"
    reason: Optional[Text255] = None


@quotes_router.post("/{id}/approve")
async def approve(
    id: uuid.UUID, payload: ApproveRequest, user: CurrentUser = Depends(require_permission("qte", "approve")), db: AsyncSession = Depends(get_db)  # noqa: A002
):
    """API-QTE-006, BR-QTE-02: one decision by a reviewer who wrote none of the terms."""
    quote = await _open(db, user, id, payload.row_version)
    if quote.status != "DRAFT":
        raise conflict("INVALID_STATE", "Only a draft can be approved")
    if str(user.id) in quote.authors:  # SEC-09
        raise forbidden("You worked on this quote. Another manager must approve it.", "SELF_APPROVAL")
    if payload.decision == "REJECTED" and not payload.reason:
        raise field_error("reason", "Say what must change")
    await _ready(db, quote)
    db.add(Approval(
        quote_id=quote.id, reviewer_id=user.id, decision=payload.decision, reason=payload.reason, branch_id=quote.branch_id,
        discount_pct=quote.effective_discount_pct, total=quote.total,
    ))
    if payload.decision == "APPROVED":
        quote.status, quote.approved_at, quote.approved_by = "APPROVED", utc_now(), user.id
    title = "Quote approved" if payload.decision == "APPROVED" else "Quote not approved"
    db.add_all(
        Notification(user_id=uuid.UUID(a), title=title, message=f"{quote.doc_no}" + (f": {payload.reason}" if payload.reason else ""), href=f"/quotes?open={quote.id}", topic=f"quote:{quote.id}")
        for a in quote.authors
    )
    await _flush(db)
    await audit.record(db, user, "approve" if payload.decision == "APPROVED" else "reject", "quotes", quote.id, {"status": "DRAFT"}, {"status": quote.status, "total": plain(quote.total)}, payload.reason)
    return await _done(db, user, quote)


class IssueRequest(Versioned):
    pass


@quotes_router.post("/{id}/issue")
async def issue(id: uuid.UUID, payload: IssueRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-QTE-007: fix the terms and the exchange rate. Within the discount limit no reviewer is needed."""
    quote = await _open(db, user, id, payload.row_version)
    if quote.status not in EDITABLE:
        raise conflict("INVALID_STATE", "This quote was already issued")
    current = await pricing.current_revision(db, quote.opportunity_id)
    if current and current.revision > quote.revision:
        raise conflict("STALE_REVISION", "A newer revision was already issued for this deal")
    await _ready(db, quote)
    before = quote.status
    if before == "DRAFT":
        limit = await pricing.discount_limit(db, quote.branch_id)
        if Decimal(quote.effective_discount_pct) > limit:
            raise conflict("APPROVAL_REQUIRED", "The discount is above the branch limit. A manager who did not work on this quote must approve it first.")
        quote.approved_at = utc_now()
    rate = await freeze_rate(db)  # FR-140
    quote.status, quote.submitted_at, quote.submitted_by, quote.exchange_rate = "ISSUED", utc_now(), user.id, rate.khr_per_usd
    quote.doc_date = local_today()
    await _flush(db)
    if before == "DRAFT":  # draft → approved → issued (Appendix H), both steps on record
        await audit.record(db, user, "approve", "quotes", quote.id, {"status": "DRAFT"}, {"status": "APPROVED"}, "Within the discount limit")
    await audit.record(db, user, "issue", "quotes", quote.id, {"status": "APPROVED"}, {"status": "ISSUED", "total": plain(quote.total), "exchange_rate": plain(rate.khr_per_usd)})
    return await _done(db, user, quote)


class AcceptRequest(Versioned):
    signer: Text255
    evidence_ref: Text255


@quotes_router.post("/{id}/accept")
async def accept(id: uuid.UUID, payload: AcceptRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-QTE-008, FR-064, FR-072: the customer's signature against exactly this revision."""
    quote = await quotes.fetch(db, user, id)
    if quote.status != "ACCEPTED":
        await _lock_deal(db, user, quote.opportunity_id)
        quote = await quotes.fetch(db, user, id, lock=True)
    if quote.status == "ACCEPTED":  # a replay returns the signature already on file
        signed = (await db.execute(select(Acceptance).where(Acceptance.quote_id == quote.id))).scalar_one()
        if (signed.signer, signed.evidence_ref) != (payload.signer, payload.evidence_ref):
            raise conflict("INVALID_STATE", "This quote was already accepted with other evidence")
        return ok(await quotes.read_one(db, user, quote))
    expect_version(quote, payload.row_version, None)
    try:
        await pricing.accept(db, user, quote, payload.signer, payload.evidence_ref)
    except (IntegrityError, StaleDataError):
        raise conflict("STALE_VERSION", "This record was changed by someone else. Reload it and review before saving.")
    return await _done(db, user, quote)


class DeclineRequest(Versioned):
    reason: Optional[Text255] = None


@quotes_router.post("/{id}/decline")
async def decline(id: uuid.UUID, payload: DeclineRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """API-QTE-009."""
    quote = await _open(db, user, id, payload.row_version)
    if quote.status != "ISSUED":
        raise conflict("INVALID_STATE", "Only an issued quote can be declined")
    quote.status, quote.cancelled_at, quote.cancelled_by, quote.cancel_reason = "DECLINED", utc_now(), user.id, payload.reason
    await _flush(db)
    await audit.record(db, user, "decline", "quotes", quote.id, {"status": "ISSUED"}, {"status": "DECLINED"}, payload.reason)
    return await _done(db, user, quote)


class ReviseRequest(Versioned):
    expires: date


@quotes_router.post("/{id}/revise", status_code=201)
async def revise(id: uuid.UUID, payload: ReviseRequest, user: CurrentUser = Depends(require_permission("qte", "create")), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """A new draft with the same lines and terms. The earlier revision stays as it is."""
    old = await _open(db, user, id, payload.row_version)
    _not_past(payload.expires)
    deal = await _lock_deal(db, user, old.opportunity_id)
    new = Quote(
        **{**(await _next_revision(db, deal)), "currency_code": old.currency_code}, expires=payload.expires, discount_pct=old.discount_pct,
        tax_label=old.tax_label, tax_pct=old.tax_pct, notes=old.notes, authors=[*(a for a in old.authors if a != str(user.id)), str(user.id)],
    )
    db.add(new)
    await _flush(db)
    lines = await pricing.lines_of(db, old.id)
    listed = await names(db, Product.id, Product.unit_price, {x.product_id for x in lines})
    db.add_all(
        QuoteLine(parent_id=new.id, line_no=n, product_id=x.product_id, label=x.label, quantity=x.quantity, unit_price=x.unit_price, list_price=listed[x.product_id])
        for n, x in enumerate(lines, start=1)
    )
    await _flush(db)
    await pricing.reprice(db, new)
    await _flush(db)
    await audit.record(db, user, "create", "quotes", new.id, after={**dump(new, *quotes.fields), "revised_from": old.doc_no})
    return await _done(db, user, new)


@quotes_router.get("/{id}/offer")
async def offer(id: uuid.UUID, user: CurrentUser = Depends(can_view), db: AsyncSession = Depends(get_db)):  # noqa: A002
    quote = await quotes.fetch(db, user, id)
    if quote.status in EDITABLE:
        raise conflict("INVALID_STATE", "Issue the quote before sending it to the customer")
    return ok(await offer_document(db, quote))


async def offer_document(db: AsyncSession, quote: Quote) -> dict[str, Any]:
    """The customer's copy, printed or opened from their link. Nothing internal is in it (FR-060): each field here is chosen, not dumped."""
    deal = (await db.execute(select(Opportunity).where(Opportunity.id == quote.opportunity_id))).scalar_one()
    contact = await contact_service.resolve(db, (await db.execute(select(Contact).where(Contact.id == deal.contact_id))).scalar_one())
    account = (await db.execute(select(Account).where(Account.id == quote.account_id))).scalar_one()
    site = (await db.execute(select(Site).where(Site.account_id == account.id).order_by(Site.created_at).limit(1))).scalar_one_or_none()
    branch = (await db.execute(select(Branch).where(Branch.id == quote.branch_id))).scalar_one()
    tenant = (await db.execute(select(Tenant).where(Tenant.id == quote.tenant_id))).scalar_one()
    remarks = await external_notes(db, await contact_service.lineage(db, contact.id))
    return {
        **dump(quote, "id", "doc_no", "doc_date", "status", "revision", "expires", "currency_code", "discount_pct", "tax_label", "tax_pct", "subtotal", "net", "tax", "total", "exchange_rate"),
        "khr": _in_riel(quote, quote.exchange_rate), "seller_name": tenant.display_name, "seller_city": branch.city, "account_name": account.legal_name,
        "account_address": f"{site.street}, {site.city}" if site else account.province, "contact_name": contact.full_name, "language": contact.preferred_language,
        "lines": [
            {**dump(x, "line_no", "label", "quantity", "unit_price"), "amount": plain(x.quantity * Decimal(x.unit_price))} for x in await pricing.lines_of(db, quote.id)
        ],
        "remarks": [n.body for n in remarks],
    }


# ------------------------------------------------------------------ the customer's own link (SEC-30)
# No Idempotency-Key here: a replay would need the link kept in readable form.
links_router = APIRouter(prefix="/quotes", tags=["Quote"])


class LinkRequest(Versioned):
    pass


@links_router.post("/{id}/link", status_code=201)
async def create_link(id: uuid.UUID, payload: LinkRequest, response: Response, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """Shown once. A new link replaces the earlier one."""
    quote = await _open(db, user, id, payload.row_version)
    await pricing.require_acceptable(db, quote)
    token, link = await quote_links.create(db, quote)
    await audit.record(db, user, "create_link", "quotes", quote.id, after={"link_id": str(link.id), "expires_at": plain(link.expires_at)})
    await commit(db)
    response.headers["Cache-Control"] = "no-store"
    return ok({"url": f"{get_settings().PUBLIC_URL.rstrip('/')}/quote-offer#{token}", "expires_at": plain(link.expires_at)})


offers_router = APIRouter(prefix="/quote-offers", tags=["Public"])


class OfferRequest(Body):
    token: Annotated[str, Field(max_length=200)]


class OfferAcceptance(OfferRequest):
    signer: Text255
    agreed: Literal[True]


async def _shown(db: AsyncSession, quote: Quote) -> dict[str, Any]:
    signed = (await db.execute(select(Acceptance).where(Acceptance.quote_id == quote.id))).scalar_one_or_none()
    try:
        await pricing.require_acceptable(db, quote)
        open_ = (await db.execute(select(Opportunity.id).where(Opportunity.id == quote.opportunity_id, Opportunity.status == "OPEN"))).first() is not None
    except AppException:
        open_ = False
    return {**(await offer_document(db, quote)), "can_accept": open_, "accepted_by": signed.signer if signed else None, "accepted_at": plain(signed.created_at) if signed else None}


@offers_router.post("/view")
async def view_offer(payload: OfferRequest, response: Response, db: AsyncSession = Depends(get_db)):
    """Public. The token names one issued quote and shows only what its printed copy shows."""
    await ratelimit.check(f"offer:{client_ip()}", get_settings().AUTH_RATE_PER_MINUTE)
    link = await quote_links.find(db, payload.token)
    if link.viewed_at is None:
        link.viewed_at = utc_now()
        await commit(db)
    response.headers["Cache-Control"] = "no-store"
    return ok(await _shown(db, (await db.execute(select(Quote).where(Quote.id == link.quote_id))).scalar_one()))


@offers_router.post("/accept")
async def accept_offer(payload: OfferAcceptance, response: Response, db: AsyncSession = Depends(get_db)):
    """Public. The audit trail keeps the time and the address it came from."""
    await ratelimit.check(f"offer:{client_ip()}", get_settings().AUTH_RATE_PER_MINUTE)
    link = await quote_links.find(db, payload.token)
    deal_id = select(Quote.opportunity_id).where(Quote.id == link.quote_id).scalar_subquery()
    deal = (await db.execute(select(Opportunity).where(Opportunity.id == deal_id).with_for_update())).scalar_one()
    quote = (await db.execute(select(Quote).where(Quote.id == link.quote_id).with_for_update())).scalar_one()
    if quote.status != "ACCEPTED":  # pressing twice changes nothing
        if deal.status != "OPEN":
            raise conflict("INVALID_STATE", "The deal is closed")
        try:
            await pricing.accept(db, audit.outsider(db, quote.branch_id, "CUSTOMER"), quote, payload.signer, f"Online link {link.id}")
        except (IntegrityError, StaleDataError):
            raise conflict("STALE_VERSION", "This record was changed by someone else. Reload it and review before saving.")
        db.add(Notification(user_id=deal.owner_id, title="Quote accepted online", message=f"{quote.doc_no}: {payload.signer}", href=f"/quotes?open={quote.id}", topic=f"quote:{quote.id}"))
        await commit(db)
    response.headers["Cache-Control"] = "no-store"
    return ok(await _shown(db, quote))


# ------------------------------------------------------------------ quote lines (API-QTE-016 to 019)
class LineCreate(Body):
    parent_id: uuid.UUID
    product_id: uuid.UUID
    quantity: Quantity
    unit_price: Money


class LineUpdate(Versioned):
    quantity: Optional[Quantity] = None
    unit_price: Optional[Money] = None


async def _editable_quote(db: AsyncSession, user: CurrentUser, quote_id: uuid.UUID) -> Quote:
    stmt = scope_quotes(select(Quote).where(Quote.id == quote_id), user)
    quote = (await db.execute(stmt)).scalar_one_or_none()
    if quote is None:
        raise field_error("parent_id", "Quote not found in your scope", "INVALID_REFERENCE")
    await _lock_deal(db, user, quote.opportunity_id)
    quote = await quotes.fetch(db, user, quote_id, lock=True)
    _change_terms(quote, user)
    return quote


async def _reprice(db: AsyncSession, quote: Quote) -> None:
    await _flush(db)
    await pricing.reprice(db, quote)
    await _flush(db)


async def _line_names(db, user, rows):
    items = await names(db, Product.id, Product.sku, {r.product_id for r in rows})
    found = {q.id: q for q in (await db.execute(select(Quote).where(Quote.id.in_({r.parent_id for r in rows})))).scalars()}
    return [
        {"quote_no": found[r.parent_id].doc_no, "quote_status": found[r.parent_id].status, "currency_code": found[r.parent_id].currency_code,
         "sku": items.get(r.product_id), "amount": plain(r.quantity * Decimal(r.unit_price))}
        for r in rows
    ]


quote_lines = Resource(
    path="quote-lines", model=QuoteLine, module="qte", label="Quote line", api="API-QTE-016–019",
    fields=("parent_id", "line_no", "product_id", "label", "quantity", "unit_price", "list_price"), search=(QuoteLine.label,),
    filters={"parent_id": QuoteLine.parent_id, "product_id": QuoteLine.product_id}, sorts=("line_no", "quantity", "unit_price"),
    update=LineUpdate, scope=in_quote(QuoteLine.parent_id), enrich=_line_names,
)
lines_router = APIRouter(prefix="/quote-lines", tags=["Quote line"], route_class=IdempotentRoute)


@lines_router.post("", status_code=201)
async def add_line(payload: LineCreate, user: CurrentUser = Depends(require_permission("qte", "create")), db: AsyncSession = Depends(get_db)):
    """API-QTE-017: the label and list price are copied, so later product edits do not reach the quote (FR-066)."""
    quote = await _editable_quote(db, user, payload.parent_id)
    product = (await db.execute(select(Product).where(Product.id == payload.product_id))).scalar_one_or_none()
    if product is None:
        raise field_error("product_id", "Product not found in this workspace", "INVALID_REFERENCE")
    if product.currency != quote.currency_code:
        raise field_error("product_id", f"This product is priced in {product.currency}, the quote is in {quote.currency_code}", "CURRENCY_MISMATCH")
    last = max((x.line_no for x in await pricing.lines_of(db, quote.id)), default=0)
    line = QuoteLine(**payload.model_dump(), line_no=last + 1, label=product.label, list_price=product.unit_price)
    db.add(line)
    await _reprice(db, quote)
    await audit.record(db, user, "create", "quote_lines", line.id, after=dump(line, *quote_lines.fields))
    await commit(db)
    return ok(await quote_lines.read_one(db, user, line))


async def _edit_line(db, user, row, changes):
    if any(changes[k] != getattr(row, k) for k in changes):
        await _editable_quote(db, user, row.parent_id)


async def _line_changed(db, user, row, changes):
    await _reprice(db, (await db.execute(select(Quote).where(Quote.id == row.parent_id))).scalar_one())


quote_lines.before_update, quote_lines.after_update = _edit_line, _line_changed


class RemoveRequest(Versioned):
    pass


@lines_router.post("/{id}/remove")
async def remove_line(id: uuid.UUID, payload: RemoveRequest, user: CurrentUser = Depends(can_act), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """Take a line out of a quote that has not been issued."""
    line = await quote_lines.fetch(db, user, id, lock=True)  # line, deal, quote: the same order as an edit
    expect_version(line, payload.row_version, None)
    quote = await _editable_quote(db, user, line.parent_id)
    gone = dump(line, *quote_lines.fields)
    await db.delete(line)
    await _reprice(db, quote)
    await audit.record(db, user, "remove", "quote_lines", id, before=gone)
    await commit(db)
    return ok({"id": str(id), "parent_id": str(quote.id)})


# ------------------------------------------------------------------ approvals (API-QTE-020, 021) and acceptances (022, 023)
async def _quote_refs(db, rows):
    return {q.id: q for q in (await db.execute(select(Quote).where(Quote.id.in_({r.quote_id for r in rows})))).scalars()}


async def _approval_names(db, user, rows):
    found, people = await _quote_refs(db, rows), await user_names(db, {r.reviewer_id for r in rows})
    return [{"quote_no": found[r.quote_id].doc_no, "currency_code": found[r.quote_id].currency_code, "reviewer_name": people.get(r.reviewer_id)} for r in rows]


async def _acceptance_names(db, user, rows):
    found = await _quote_refs(db, rows)
    return [
        {"quote_no": q.doc_no, "revision": q.revision, "total": plain(q.total), "currency_code": q.currency_code} for q in (found[r.quote_id] for r in rows)
    ]


approvals = Resource(
    path="approvals", model=Approval, module="qte", label="Approval", api="API-QTE-020–021", versioned=False,
    fields=("quote_id", "reviewer_id", "decision", "reason", "discount_pct", "total"), filters={"quote_id": Approval.quote_id, "decision": Approval.decision},
    sorts=("decision",), scope=in_quote(Approval.quote_id), enrich=_approval_names,
)
acceptances = Resource(
    path="acceptances", model=Acceptance, module="qte", label="Acceptance", api="API-QTE-022–023", versioned=False,
    fields=("quote_id", "signer", "evidence_ref"), search=(Acceptance.signer, Acceptance.evidence_ref), filters={"quote_id": Acceptance.quote_id},
    sorts=("signer",), scope=in_quote(Acceptance.quote_id), enrich=_acceptance_names,
)

routers = [
    links_router, offers_router, build_router(quotes, quotes_router), build_router(products), build_router(quote_lines, lines_router), build_router(approvals), build_router(acceptances),
]
