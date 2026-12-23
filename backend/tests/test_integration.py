"""M11 acceptance: AC-121 to AC-132."""
import asyncio
import uuid

import pytest
from sqlalchemy import select, text

from app.models.accounts import Account, Channel, Contact
from app.models.base import utc_now
from app.models.integration import Connector, Import, OutboxEvent, Receipt
from app.services.outbox import dispatch, enqueue, record_receipt
from tests.conftest import code, count, upload

HEADER = "source_key,account_name,full_name,preferred_language,email,province,owner_email"


def rows_csv(prefix: str, total: int = 50, bad: tuple[int, ...] = (17, 42)) -> str:
    lines = [HEADER]
    for n in range(1, total + 1):
        email = "not-an-address" if n in bad else f"{prefix}{n}@import.test"
        lines.append(f"{prefix}-{n},{prefix} Company {n % 3},នាម {prefix} {n},km,{email},Kampot,seller@tonle.test")
    return "\n".join(lines) + "\n"


async def staged(people, csv_text: str, source: str = "legacy", **extra) -> dict:
    f = await upload(people.admin, csv_text)
    return await people.admin.make("/imports", file_key=f["file_key"], digest=f["digest"], source=source, **extra)


async def act(people, imp: dict, action: str):
    current = await people.admin.data(f"/imports/{imp['id']}")
    return await people.admin.post(f"/imports/{imp['id']}/{action}", {"row_version": current["row_version"]})


async def test_ac_122_126_preview_reports_row_numbers_and_changes_nothing(people, db):
    imp = await staged(people, rows_csv("pre"))
    before = [await count(db, m) for m in (Contact, Account, Channel)]
    r = await act(people, imp, "validate")
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["errors"] == [{"row_no": 17, "error_code": "INVALID_EMAIL"}, {"row_no": 42, "error_code": "INVALID_EMAIL"}]
    assert (data["total_rows"], data["valid_rows"], data["status"]) == (50, 48, "VALIDATED")
    assert [await count(db, m) for m in (Contact, Account, Channel)] == before
    bad = await people.admin.data(f"/import-rows?filter=import_id:{imp['id']}&filter=error_code:INVALID_EMAIL&sort=row_no")
    assert [b["row_no"] for b in bad] == [17, 42] and bad[0]["raw_ref"].endswith("#row=17")


async def test_ac_121_commit_inserts_48_and_replay_inserts_none(people, db):
    imp = await staged(people, rows_csv("com"), source="com")
    assert code(await act(people, imp, "commit")) == "INVALID_STATE"
    await act(people, imp, "validate")
    before = await count(db, Contact)
    r = await act(people, imp, "commit")
    assert r.status_code == 200 and r.json()["data"]["inserted_now"] == 48
    assert await count(db, Contact) == before + 48
    again = await act(people, imp, "commit")
    assert again.status_code == 200 and again.json()["data"]["inserted_now"] == 0
    # The same rows in a new batch are recognised by their source keys.
    second = await staged(people, rows_csv("com"), source="com")
    await act(people, second, "validate")
    assert (await act(people, second, "commit")).json()["data"]["inserted_now"] == 0
    assert await count(db, Contact) == before + 48
    names = {c.full_name for c in (await db.execute(select(Contact).where(Contact.external_source == "com"))).scalars()}
    assert "នាម com 1" in names
    assert await count(db, Channel, Channel.verified, Channel.contact_id.in_(select(Contact.id).where(Contact.external_source == "com"))) == 0


async def test_two_commits_at_once_insert_one_set(people, db):
    imp = await staged(people, rows_csv("par", 10, ()), source="par")
    await act(people, imp, "validate")
    version = (await people.admin.data(f"/imports/{imp['id']}"))["row_version"]
    rs = await asyncio.gather(*(people.admin.post(f"/imports/{imp['id']}/commit", {"row_version": version}) for _ in range(3)), return_exceptions=True)
    done = [r.json()["data"]["inserted_now"] for r in rs if not isinstance(r, Exception) and r.status_code == 200]
    assert sum(done) == 10
    assert await count(db, Contact, Contact.external_source == "par") == 10


async def test_ac_123_missing_file_key_inserts_nothing(people, db):
    before = await count(db, Import)
    r = await people.admin.post("/imports", {"digest": "0" * 64, "source": "x"})
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "file_key"
    f = await upload(people.admin, rows_csv("dig", 1, ()))
    assert code(await people.admin.post("/imports", {"file_key": f["file_key"], "digest": "0" * 64, "source": "x"})) == "DIGEST_MISMATCH"
    assert await count(db, Import) == before


async def test_ac_124_repeated_checksum_shows_the_prior_batch(people):
    first, second = await staged(people, rows_csv("sum", 2, ())), await staged(people, rows_csv("sum", 2, ()))
    assert first["prior_batch"] is None
    assert second["prior_batch"]["id"] == first["id"] and second["prior_batch"]["doc_no"] == first["doc_no"]
    assert first["doc_no"].startswith("IMP-PP-") and second["doc_no"] > first["doc_no"]


async def test_row_problems_are_named(people):
    lines = [HEADER, "k1,Fresh Co,A,en,a@rows.test,Kep,seller@tonle.test", "k1,Fresh Co,B,en,b@rows.test,Kep,seller@tonle.test",
             "k3,Fresh Co,C,en,a@rows.test,Kep,seller@tonle.test", "k4,Fresh Co,,en,,Kep,seller@tonle.test", "k5,Fresh Co,E,fr,,Kep,seller@tonle.test",
             "k6,Unknown Co,F,en,,Kep,nobody@tonle.test", "k7,Unknown Co,G,en,,,seller@tonle.test"]
    r = await act(people, await staged(people, "\n".join(lines), source="rows"), "validate")
    assert {e["row_no"]: e["error_code"] for e in r.json()["data"]["errors"]} == {
        2: "DUPLICATE_IN_FILE", 3: "DUPLICATE_IN_FILE", 4: "MISSING_FULL_NAME", 5: "INVALID_LANGUAGE", 6: "INELIGIBLE_OWNER", 7: "MISSING_PROVINCE"}


async def test_rejected_rows_download_is_formula_safe(people):
    text_ = HEADER + "\nx1,=cmd(),Bad,en,broken,Kep,seller@tonle.test\n"
    imp = await staged(people, text_, source="rej")
    await act(people, imp, "validate")
    r = await people.admin.get(f"/imports/{imp['id']}/rejected")
    assert r.status_code == 200 and "1,INVALID_EMAIL,x1,'=cmd()" in r.content.decode("utf-8-sig")


@pytest.mark.parametrize("body", ["a,b\n1,2\n", HEADER + "\n", "source_key,source_key\n1,2\n"])
async def test_unusable_files_are_refused(people, body):
    r = await act(people, await staged(people, body), "validate")
    assert r.status_code == 422 and code(r) == "INVALID_FILE"


async def test_mapping_reads_other_headings(people):
    csv_text = "ID,Firm,Person,province,owner_email\n1,Mapped Co,Someone,Kep,seller@tonle.test\n"
    imp = await staged(people, csv_text, source="map", mapping={"source_key": "ID", "account_name": "Firm", "full_name": "Person"})
    assert (await act(people, imp, "validate")).json()["data"]["valid_rows"] == 1


async def test_ac_127_128_connector_hides_its_secret(people, db):
    before = await count(db, Connector)
    r = await people.admin.post("/connectors", {"secret_ref": "vault://x"})
    assert r.status_code == 422 and await count(db, Connector) == before
    secret = "vault://kv/super-private-path"
    row = await people.admin.make("/connectors", provider="Mailer", secret_ref=secret)
    for path in (f"/connectors/{row['id']}", "/connectors", f"/connectors/{row['id']}/history"):
        body = (await people.admin.get(path)).text
        assert "super-private" not in body and "vault" not in body
    raw = (await db.execute(text("SELECT secret_ref FROM connectors WHERE provider = 'Mailer'"))).scalar_one()
    assert "super-private" not in raw


async def test_ac_130_timeout_leaves_the_event_pending(people, db):
    connector = (await db.execute(select(Connector.id).limit(1))).scalar_one()
    for e in (await db.execute(select(OutboxEvent))).scalars():
        e.delivered_at = utc_now()
    event = enqueue(db, connector, f"t-{uuid.uuid4()}", "ref")
    await db.commit()

    async def slow(_):
        raise TimeoutError

    async def fine(_):
        return None

    assert await dispatch(db, slow) == (0, 1)
    shown = await people.admin.data(f"/outbox/{event.id}")
    assert shown["state"] == "PENDING" and shown["attempts"] == 1 and shown["last_error"] == "TimeoutError"
    assert await dispatch(db, fine) == (0, 0)  # waits for its next attempt time
    event.next_attempt_at = utc_now()
    await db.commit()
    assert await dispatch(db, fine) == (1, 0)
    assert (await people.admin.data(f"/outbox/{event.id}"))["state"] == "DELIVERED"


async def test_ac_132_replayed_event_adds_no_receipt(db):
    connector = (await db.execute(select(Connector.id).limit(1))).scalar_one()
    before = await count(db, Receipt)
    assert await record_receipt(db, connector, "evt-1", utc_now()) is True
    assert await record_receipt(db, connector, "evt-1", utc_now()) is False
    await db.commit()
    assert await count(db, Receipt) == before + 1


async def test_upload_ignores_an_idempotency_key(people):
    f = {"file": ("a.csv", HEADER.encode(), "text/csv")}
    for _ in range(2):
        r = await people.admin.send("POST", "/files", files=f, headers={"Idempotency-Key": "upload-key"})
        assert r.status_code == 201, r.text
    assert (await people.admin.send("POST", "/files", files={"file": ("a.exe", b"MZ", "text/csv")})).status_code == 422
    assert (await people.steward.send("POST", "/files", files=f)).status_code == 403
