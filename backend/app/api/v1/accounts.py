"""M02 Accounts: accounts, sites, contacts, channels and merges."""
import csv
import io
import uuid
from typing import Annotated, Any, Literal, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import ratelimit, rbac
from app.core.config import get_settings
from app.core.crypto import blind_index, mask_address
from app.core.database import get_db
from app.core.deps import CurrentUser, require_permission
from app.core.exceptions import conflict, field_error, forbidden
from app.models.access import Membership, User
from app.models.accounts import Account, Channel, Contact, Merge, Site
from app.services import addresses, audit, contacts as contact_service, security_alerts
from app.services.crud import Body, Resource, Text255, Versioned, build_router, commit, expect_version, like, linked, ok
from app.services.files import safe_cell
from app.services.idempotency import IdempotentRoute
from app.services.lookup import eligible_sellers, names, user_names


# ------------------------------------------------------------------ record scope (section 16.3)
def visible_accounts(user: CurrentUser):
    stmt = select(Account.id)
    if user.role == rbac.SELLER:
        return stmt.where(Account.owner_id == user.id)
    if user.role == rbac.MANAGER:
        in_branch = select(Membership.user_id).where(Membership.branch_id == user.branch_id)
        return stmt.where(Account.owner_id.in_(in_branch))
    return stmt


def _narrowed(user: CurrentUser) -> bool:
    return user.role in (rbac.SELLER, rbac.MANAGER)


def scope_accounts(stmt, user):
    return stmt.where(Account.id.in_(visible_accounts(user))) if _narrowed(user) else stmt


def scope_sites(stmt, user):
    return stmt.where(Site.account_id.in_(visible_accounts(user))) if _narrowed(user) else stmt


def scope_contacts(stmt, user):
    return stmt.where(Contact.account_id.in_(visible_accounts(user))) if _narrowed(user) else stmt


def _visible_contacts(user):
    return scope_contacts(select(Contact.id), user)


def scope_channels(stmt, user):
    return stmt.where(Channel.contact_id.in_(_visible_contacts(user))) if _narrowed(user) else stmt


def scope_merges(stmt, user):
    return stmt.where(Merge.survivor_id.in_(_visible_contacts(user))) if _narrowed(user) else stmt


async def _require_account(db: AsyncSession, user: CurrentUser, account_id: uuid.UUID) -> None:
    if (await db.execute(visible_accounts(user).where(Account.id == account_id))).scalar_one_or_none() is None:
        raise field_error("account_id", "Account not found in your scope", "INVALID_REFERENCE")


async def _require_owner(db: AsyncSession, owner_id: uuid.UUID) -> None:
    if (await db.execute(eligible_sellers().where(User.id == owner_id))).scalar_one_or_none() is None:
        raise field_error("owner_id", "The owner must be an active sales representative in an active branch", "INELIGIBLE_OWNER")


# ------------------------------------------------------------------ accounts (API-ACC-001 to 007)
class AccountCreate(Body):
    legal_name: Text255
    owner_id: uuid.UUID
    province: Text255


class AccountUpdate(Versioned):
    legal_name: Optional[Text255] = None
    owner_id: Optional[uuid.UUID] = None
    province: Optional[Text255] = None


async def _new_account(db, user, values):
    if user.role == rbac.SELLER:  # section 16.4
        raise forbidden("Sales representatives add contacts to assigned accounts; ask your manager to create the account")
    await _require_owner(db, values["owner_id"])


async def _edit_account(db, user, row, changes):
    if "owner_id" in changes and changes["owner_id"] != row.owner_id:
        if user.role == rbac.SELLER:
            raise forbidden("Only a manager or data steward can change the account owner", "OWNER_CHANGE_DENIED")
        await _require_owner(db, changes["owner_id"])


async def _account_names(db, user, rows):
    owners = await user_names(db, {r.owner_id for r in rows})
    return [{"owner_name": owners.get(r.owner_id)} for r in rows]


async def _account_detail(db, user, row, data):
    counts = {}
    for key, model, extra in (("sites", Site, []), ("contacts", Contact, [Contact.merged_into_id.is_(None)])):
        counts[key] = (await db.execute(select(func.count(model.id)).where(model.account_id == row.id, *extra))).scalar_one()
    data["counts"] = counts


accounts = Resource(
    path="accounts", model=Account, module="acc", label="Account", api="API-ACC-001–007", fields=("legal_name", "owner_id", "province"),
    search=(Account.legal_name, Account.province), filters={"owner_id": Account.owner_id, "province": Account.province},
    sorts=("legal_name", "province"), default_sort="legal_name", create=AccountCreate, update=AccountUpdate, scope=scope_accounts,
    before_create=_new_account, before_update=_edit_account, enrich=_account_names, detail=_account_detail,
)
accounts_router = APIRouter(prefix="/accounts", tags=["Account"], route_class=IdempotentRoute)


@accounts_router.get("/owners")
async def list_owners(q: str = "", user: CurrentUser = Depends(require_permission("acc", "update")), db: AsyncSession = Depends(get_db)):
    """Choices for the owner field. User administration itself stays with the administrator."""
    stmt = eligible_sellers().where(User.full_name.ilike(like(q.strip()), escape="\\")).order_by(User.full_name).limit(20)
    return ok([{"id": str(u.id), "full_name": u.full_name} for u in (await db.execute(stmt)).scalars()])


class MergeRequest(Versioned):
    survivor_id: uuid.UUID
    retired_id: uuid.UUID
    reason: Text255


@accounts_router.post("/{id}/merge")
async def merge_contacts(
    id: uuid.UUID, payload: MergeRequest, user: CurrentUser = Depends(require_permission("acc", "manage")), db: AsyncSession = Depends(get_db)  # noqa: A002
):
    """API-ACC-005, BR-ACC-01. Section 16.4 reserves merges for the data steward."""
    if user.role != rbac.STEWARD:
        raise forbidden("Only a data steward can merge contacts")
    account = await accounts.fetch(db, user, id, lock=True)
    expect_version(account, payload.row_version, None)
    row = await contact_service.merge(db, user, account, payload.survivor_id, payload.retired_id, payload.reason)
    await commit(db)
    return ok({**(await accounts.read_one(db, user, account)), "merge_id": str(row.id), "survivor_id": str(row.survivor_id)})


class MatchRequest(Versioned):
    pass


@accounts_router.post("/{id}/match")
async def match_contacts(
    id: uuid.UUID, payload: MatchRequest, user: CurrentUser = Depends(require_permission("acc", "view")), db: AsyncSession = Depends(get_db)  # noqa: A002
):
    """API-ACC-006, BR-ACC-02: lists candidates and alerts the stewards. Changes no contact."""
    account = await accounts.fetch(db, user, id)
    candidates, checked = await contact_service.match(db, account)
    if _narrowed(user) and candidates:
        # Do not reveal contacts of accounts outside the caller's scope; the steward sees them all.
        visible = set((await db.execute(_visible_contacts(user).where(Contact.id.in_([uuid.UUID(c["candidate_id"]) for c in candidates])))).scalars())
        for c in candidates:
            if uuid.UUID(c["candidate_id"]) not in visible:
                c.update(candidate_id=None, candidate_name=None, candidate_account_id=None)
    await db.commit()
    return ok({**(await accounts.read_one(db, user, account)), "candidates": candidates, "contacts_checked": checked})


# ------------------------------------------------------------------ sites (API-ACC-008 to 012)
class SiteCreate(Body):
    account_id: uuid.UUID
    street: Text255
    city: Text255


class SiteUpdate(Versioned):
    street: Optional[Text255] = None
    city: Optional[Text255] = None


async def _check_account(db, user, values):
    await _require_account(db, user, values["account_id"])


async def _parent_names(db, user, rows):
    parents = await names(db, Account.id, Account.legal_name, {r.account_id for r in rows})
    return [{"account_name": parents.get(r.account_id)} for r in rows]


sites = Resource(
    path="sites", model=Site, module="acc", label="Site", api="API-ACC-008–012", fields=("account_id", "street", "city"),
    search=(Site.street, Site.city), filters={"account_id": Site.account_id, "city": Site.city}, sorts=("street", "city"),
    create=SiteCreate, update=SiteUpdate, scope=scope_sites, before_create=_check_account, enrich=_parent_names,
)

# ------------------------------------------------------------------ contacts (API-ACC-013 to 017)
Language = Literal["en", "km"]


class ContactCreate(Body):
    account_id: uuid.UUID
    full_name: Text255
    preferred_language: Language


class ContactUpdate(Versioned):
    account_id: Optional[uuid.UUID] = None
    full_name: Optional[Text255] = None
    preferred_language: Optional[Language] = None


async def _edit_contact(db, user, row, changes):
    if row.merged_into_id is not None:
        raise conflict("INVALID_STATE", "This contact was merged; edit the surviving contact")
    if row.redacted_at is not None:
        raise conflict("INVALID_STATE", "This contact was erased")
    if "account_id" in changes:
        await _require_account(db, user, changes["account_id"])


async def _contact_detail(db, user, row, data):
    """FR-024: either identifier opens the survivor."""
    if row.merged_into_id is not None:
        survivor = await contact_service.resolve(db, row)
        data.clear()
        data.update((await contacts.read(db, user, [survivor]))[0], redirected_from=str(row.id))
        row = survivor
    data["merged_ids"] = [str(i) for i in (await contact_service.lineage(db, row.id))[1:]]
    data["activity_count"] = await contact_service.activity_count(db, row.id)


contacts = Resource(
    path="contacts", model=Contact, module="acc", label="Contact", api="API-ACC-013–017", fields=("account_id", "full_name", "preferred_language"),
    search=(Contact.full_name,), filters={"account_id": Contact.account_id, "preferred_language": Contact.preferred_language},
    sorts=("full_name",), default_sort="full_name", create=ContactCreate, update=ContactUpdate, scope=scope_contacts,
    list_scope=lambda stmt, user: stmt.where(Contact.merged_into_id.is_(None)),
    before_create=_check_account, before_update=_edit_contact, enrich=_parent_names, detail=_contact_detail,
)
contacts_router = APIRouter(prefix="/contacts", tags=["Contact"], route_class=IdempotentRoute)


@contacts_router.get("/export")
async def export_contacts(
    q: Annotated[str, Query(max_length=255)] = "", user: CurrentUser = Depends(require_permission("acc", "export")), db: AsyncSession = Depends(get_db)
):
    """FR-020: names leave exactly as stored. Channel addresses are not included."""
    await ratelimit.check(f"export:{user.id}", get_settings().EXPORT_RATE_PER_MINUTE)
    stmt = scope_contacts(select(Contact, Account.legal_name).join(Account, Account.id == Contact.account_id), user)
    stmt = stmt.where(Contact.merged_into_id.is_(None), Contact.full_name.ilike(like(q.strip()), escape="\\")).order_by(Contact.full_name, Contact.id)
    buf = io.StringIO(newline="")
    out = csv.writer(buf)
    out.writerow(["contact_id", "full_name", "preferred_language", "account_name"])
    rows = (await db.execute(stmt)).all()
    out.writerows([str(c.id), safe_cell(c.full_name), c.preferred_language, safe_cell(name)] for c, name in rows)
    await audit.record(db, user, "export", "contacts", user.branch_id, after={"rows": len(rows), "filter": q or None})
    await security_alerts.exported(db, user.user.full_name, "contacts", len(rows))
    await db.commit()
    return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="contacts.csv"'})


# ------------------------------------------------------------------ channels (API-ACC-018 to 022)
Medium = Literal["email", "phone", "telegram"]


class ChannelCreate(Body):
    contact_id: uuid.UUID
    medium: Medium
    address: Text255
    verified: bool
    country: Optional[Literal["KH"]] = None


class ChannelUpdate(Versioned):
    address: Optional[Text255] = None
    verified: Optional[bool] = None
    country: Optional[Literal["KH"]] = None


def _normalized(medium: str, values: dict[str, Any]) -> None:
    country = values.pop("country", None)
    if "address" not in values:
        return
    raw = values["address"]
    try:
        address = addresses.normalize(medium, raw, country)
    except addresses.AddressError as exc:
        raise field_error("address", str(exc), exc.code)
    values.update(address=address, original_input=raw, address_hash=blind_index(addresses.index_form(medium, address)))


async def _unique_on_contact(db, contact_id, address_hash, skip=None):
    stmt = select(Channel.id).where(Channel.contact_id == contact_id, Channel.address_hash == address_hash, Channel.id != skip)
    if (await db.execute(stmt.limit(1))).scalar_one_or_none():
        raise conflict("DUPLICATE_CHANNEL", "This contact already has this address")


async def _new_channel(db, user, values):
    # Locking the contact makes the duplicate check hold under concurrent requests.
    stmt = scope_contacts(select(Contact).where(Contact.id == values["contact_id"]), user).with_for_update()
    contact = (await db.execute(stmt)).scalar_one_or_none()
    if contact is None:
        raise field_error("contact_id", "Contact not found in your scope", "INVALID_REFERENCE")
    if contact.merged_into_id is not None:
        raise conflict("INVALID_STATE", "This contact was merged; use the surviving contact")
    if contact.redacted_at is not None:
        raise conflict("INVALID_STATE", "This contact was erased")
    _normalized(values["medium"], values)
    await _unique_on_contact(db, contact.id, values["address_hash"])


async def _edit_channel(db, user, row, changes):
    if row.redacted_at is not None:
        raise conflict("INVALID_STATE", "This address was erased")
    _normalized(row.medium, changes)
    if changes.get("address_hash", row.address_hash) != row.address_hash:
        await _unique_on_contact(db, row.contact_id, changes["address_hash"], row.id)
        changes.setdefault("verified", False)  # proof belonged to the old address


async def _channel_names(db, user, rows):
    people = await names(db, Contact.id, Contact.full_name, {r.contact_id for r in rows})
    return [
        {"contact_name": people.get(r.contact_id), "address": mask_address(r.address), "masked": True, "state": "ERASED" if r.redacted_at else "VERIFIED" if r.verified else "PENDING"}
        for r in rows
    ]


channels = Resource(
    path="channels", model=Channel, module="acc", label="Channel", api="API-ACC-018–022", fields=("contact_id", "medium", "address", "verified"),
    search=(linked(Channel.contact_id, select(Contact.id), Contact.full_name),),
    filters={"contact_id": Channel.contact_id, "medium": Channel.medium, "verified": Channel.verified}, sorts=("medium",),
    create=ChannelCreate, update=ChannelUpdate, scope=scope_channels, before_create=_new_channel, before_update=_edit_channel, enrich=_channel_names,
)
channels_router = APIRouter(prefix="/channels", tags=["Channel"], route_class=IdempotentRoute)


@channels_router.get("/find")
async def find_channel(
    medium: Medium, address: Annotated[str, Query(max_length=255)], user: CurrentUser = Depends(require_permission("acc", "view")), db: AsyncSession = Depends(get_db)
):
    """NFR-03: exact lookup by normalized address, through the blind index."""
    try:
        normalized = addresses.normalize(medium, address, "KH")
    except addresses.AddressError as exc:
        raise field_error("address", str(exc), exc.code)
    stmt = scope_channels(select(Channel).where(Channel.address_hash == blind_index(addresses.index_form(medium, normalized))), user).limit(50)
    return ok(await channels.read(db, user, (await db.execute(stmt)).scalars().all()))


@channels_router.post("/{id}/reveal")
async def reveal_channel(id: uuid.UUID, user: CurrentUser = Depends(require_permission("acc", "update")), db: AsyncSession = Depends(get_db)):  # noqa: A002
    """NFR-35: the clear address is shown only on request, and each reveal is logged."""
    row = await channels.fetch(db, user, id)
    await audit.record(db, user, "reveal", "channels", row.id)
    await db.commit()
    return ok({"id": str(row.id), "address": row.address, "original_input": row.original_input})


# ------------------------------------------------------------------ merges (API-ACC-023, 024)
async def _merge_names(db, user, rows):
    people = await names(db, Contact.id, Contact.full_name, {i for r in rows for i in (r.survivor_id, r.retired_id)})
    actors = await user_names(db, {r.created_by for r in rows})
    return [{"survivor_name": people.get(r.survivor_id), "retired_name": people.get(r.retired_id), "actor_name": actors.get(r.created_by)} for r in rows]


merges = Resource(
    path="merges", model=Merge, module="acc", label="Merge", api="API-ACC-023–024", versioned=False, fields=("survivor_id", "retired_id", "reason"),
    search=(Merge.reason,), filters={"survivor_id": Merge.survivor_id, "retired_id": Merge.retired_id}, scope=scope_merges, enrich=_merge_names,
)

routers = [
    build_router(accounts, accounts_router), build_router(sites), build_router(contacts, contacts_router),
    build_router(channels, channels_router), build_router(merges),
]
