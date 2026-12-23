"""M12 acceptance: AC-133 to AC-144."""
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select, text, update

from app.core.tenancy import LedgerImmutableError
from app.models.accounts import Contact, Hold
from app.models.base import utc_now
from app.models.governance import AuditEvent, Export, RateCard, RetentionRule, TaxCode
from app.models.integration import Import
from app.services import audit, housekeeping, rates, retention
from app.services.numbering import local_today
from tests.conftest import IS_POSTGRES, code, count
from tests.test_integration import act, rows_csv, staged


def iso(delta: timedelta) -> str:
    return (datetime.now(timezone.utc) + delta).isoformat()


async def grant(people, requester=None, **over) -> dict:
    body = {"requester_id": requester or people.auditor.user_id, "purpose": "Quarterly review", "expires_at": iso(timedelta(hours=1)),
            "window_from": iso(timedelta(hours=-1)), "window_to": iso(timedelta(hours=1)), **over}
    return await people.admin.make("/exports", **body)


async def test_ac_133_ownership_change_is_one_masked_event(people, db):
    a = next(x for x in await people.steward.data("/accounts?page_size=100") if x["legal_name"] == "Mekong Craft Cooperative")
    before = await count(db, AuditEvent)
    r = await people.steward.patch(f"/accounts/{a['id']}", {"owner_id": people.seller_sr.user_id, "row_version": a["row_version"]})
    assert r.status_code == 200 and await count(db, AuditEvent) == before + 1
    event = (await people.auditor.data(f"/audit-events?filter=object_ref:accounts:{a['id']}"))[0]
    r = await people.auditor.post(f"/audit-events/{event['id']}/inspect")
    data = r.json()["data"]
    assert data["intact"] and data["before"] == {"owner_id": a["owner_id"]} and data["after"] == {"owner_id": people.seller_sr.user_id}
    assert "@" not in r.text
    ch = (await people.steward.data("/channels?page_size=1"))[0]
    history = (await people.auditor.get(f"/audit-events?q={ch['id']}")).text
    assert "lina@" not in history


async def test_contact_addresses_are_masked_in_the_trail(people, db):
    c = (await people.steward.data("/contacts"))[0]
    row = await people.steward.make("/channels", contact_id=c["id"], medium="email", address="visible.person@trail.test", verified=False)
    event = (await db.execute(select(AuditEvent).where(AuditEvent.object_ref == f"channels:{row['id']}"))).scalar_one()
    assert "visible.person" not in str(event.after) and event.after["address"].startswith("v•••")


async def test_ac_134_138_export_works_until_expiry_for_its_requester_only(people, db):
    g = await grant(people)
    event = (await people.auditor.data("/audit-events"))[0]
    r = await people.auditor.post(f"/audit-events/{event['id']}/export", {"export_id": g["id"]})
    assert r.status_code == 200 and r.json()["data"]["row_count"] > 0
    url = f"/exports/{g['id']}/download"
    good = await people.auditor.get(url)
    assert good.status_code == 200 and b"row_hash" in good.content
    # A second authenticated user, even another auditor or the approver, gets no file.
    from tests.conftest import new_member, sign_in
    from app.core import rbac
    await new_member(people, "auditor2@tonle.test", rbac.AUDITOR)
    second = await sign_in("auditor2@tonle.test", "Welcome2026")
    await second.post("/auth/change-password", {"current_password": "Welcome2026", "new_password": "Changed2026x"})
    assert (await second.get(url)).status_code == 404 and (await second.get(f"/exports/{g['id']}")).status_code == 404
    assert (await people.admin.get(url)).status_code == 403
    await db.execute(update(Export).where(Export.id == uuid.UUID(g["id"])).values(expires_at=utc_now() - timedelta(seconds=1)))
    await db.commit()
    late = await people.auditor.get(url)
    assert late.status_code == 409 and code(late) == "EXPORT_EXPIRED" and b"row_hash" not in late.content


async def test_export_rules(people):
    assert code(await people.admin.post("/exports", {"requester_id": people.admin.user_id, "purpose": "x", "expires_at": iso(timedelta(1)),
                                                     "window_from": iso(timedelta(-1)), "window_to": iso(timedelta(1))})) == "SELF_APPROVAL"
    old = await grant(people, window_from=iso(timedelta(days=-9)), window_to=iso(timedelta(days=-8)))
    event = (await people.auditor.data("/audit-events"))[0]
    assert code(await people.auditor.post(f"/audit-events/{event['id']}/export", {"export_id": old["id"]})) == "OUTSIDE_WINDOW"
    assert (await people.admin.post(f"/audit-events/{event['id']}/export", {"export_id": old["id"]})).status_code == 403


async def test_ac_136_audit_events_cannot_change(people, db):
    event = (await people.auditor.data("/audit-events"))[0]
    for method in ("PATCH", "PUT", "DELETE"):
        assert (await people.admin.send(method, f"/audit-events/{event['id']}", json={"action": "x"})).status_code == 405
    with pytest.raises(LedgerImmutableError):
        await db.execute(update(AuditEvent).values(action="x"))
    await db.rollback()
    row = (await db.execute(select(AuditEvent).limit(1))).scalar_one()
    row.action = "x"
    with pytest.raises(LedgerImmutableError):
        await db.commit()


@pytest.mark.parametrize("path,body,missing,model", [
    ("/exports", {"purpose": "x", "expires_at": "2030-01-01T00:00:00Z", "window_from": "2026-01-01T00:00:00Z", "window_to": "2026-02-01T00:00:00Z"}, "requester_id", Export),
    ("/rate-cards", {"khr_per_usd": "4100"}, "effective", RateCard),
    ("/tax-codes", {"percent": "10", "effective": "2027-01-01"}, "label", TaxCode),
    ("/retention-rules", {"days": 30}, "category", RetentionRule),
], ids=["ac_137", "ac_139", "ac_141", "ac_143"])
async def test_missing_required_field_inserts_nothing(people, db, path, body, missing, model):
    before = await count(db, model)
    r = await people.admin.post(path, body)
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == missing
    assert await count(db, model) == before


async def test_ac_140_newer_rate_leaves_the_snapshot(people, db):
    snapshot = await rates.freeze_rate(db)
    assert snapshot.khr_per_usd == Decimal("4100")
    await people.admin.make("/rate-cards", effective=local_today().isoformat(), khr_per_usd="4200")
    assert (await rates.freeze_rate(db)).khr_per_usd == Decimal("4200") and snapshot.khr_per_usd == Decimal("4100")
    old = next(c for c in await people.admin.data("/rate-cards") if c["khr_per_usd"] == "4100")
    assert code(await people.admin.patch(f"/rate-cards/{old['id']}", {"khr_per_usd": "1", "row_version": old["row_version"]})) == "INVALID_STATE"
    for bad in ("0", "-1", "1.123456789"):
        assert (await people.admin.post("/rate-cards", {"effective": "2027-05-05", "khr_per_usd": bad})).status_code == 422


async def test_ac_142_two_tax_versions_on_one_date_conflict(people):
    body = {"label": "Service", "percent": "5", "effective": "2027-03-01"}
    rs = [await people.admin.post("/tax-codes", body), await people.admin.post("/tax-codes", {**body, "label": "SERVICE", "percent": "7"})]
    assert [r.status_code for r in rs] == [201, 409] and code(rs[1]) == "DUPLICATE_TAX_VERSION"
    assert (await people.admin.post("/tax-codes", {**body, "effective": "2027-04-01"})).status_code == 201


async def test_ac_144_hold_leaves_two_of_three_removals(people, db):
    batches = []
    for n in range(3):
        imp = await staged(people, rows_csv(f"ret{n}", 1, ()), source=f"ret{n}")
        await act(people, imp, "validate")
        await act(people, imp, "commit")
        batches.append(uuid.UUID(imp["id"]))
    await db.execute(update(Import).where(Import.id.in_(batches)).values(created_at=utc_now() - timedelta(days=400)))
    held = (await db.execute(select(Contact.id).where(Contact.import_id == batches[1]))).scalar_one()
    db.add(Hold(contact_id=held, reason="Dispute", review_on=local_today()))
    await db.commit()
    rule = await people.admin.make("/retention-rules", category="imports", days=365)
    assert rule["preview"] == {"expired": 3, "eligible": 2, "held": 1}
    assert (await retention.apply(db))["imports"] == 2
    await db.commit()
    assert set((await db.execute(select(Import.id).where(Import.id.in_(batches)))).scalars()) == {batches[1]}
    assert await count(db, Contact, Contact.external_source.in_(["ret0", "ret1", "ret2"])) == 3  # contacts stay


async def test_audit_chain_holds_and_daily_job_runs_once(people, db):
    assert await audit.verify_chain(db) is None
    await housekeeping.run_daily_jobs()
    await housekeeping.run_daily_jobs()
    runs = (await db.execute(text("SELECT job_name, status, summary FROM background_job_runs ORDER BY job_name"))).all()
    assert len(runs) == len({r.job_name for r in runs}) * (1 if IS_POSTGRES else 2)  # RLS hides the other workspace
    assert {r.status for r in runs} == {"SUCCESS"} and "intact" in {r.summary for r in runs}


@pytest.mark.skipif(IS_POSTGRES, reason="a trigger blocks the tampering itself; see test_postgres")
async def test_tampering_is_detected(people, db):
    row = (await db.execute(text("SELECT id, action, seq FROM audit_events ORDER BY seq LIMIT 1 OFFSET 2"))).one()
    await db.execute(text("UPDATE audit_events SET action = 'forged' WHERE id = :i"), {"i": row.id})
    await db.commit()
    assert await audit.verify_chain(db) is not None
    await db.execute(text("UPDATE audit_events SET action = :a WHERE id = :i"), {"a": row.action, "i": row.id})
    await db.commit()


async def test_notifications_belong_to_their_reader(people):
    mine = (await people.steward.data("/notifications"))["items"]
    if mine:
        assert (await people.seller.post(f"/notifications/{mine[0]['id']}/read")).status_code == 404
        assert (await people.steward.post(f"/notifications/{mine[0]['id']}/read")).status_code == 200
    assert (await people.steward.post("/notifications/read-all")).status_code == 200
    assert (await people.steward.data("/notifications"))["unread"] == 0
