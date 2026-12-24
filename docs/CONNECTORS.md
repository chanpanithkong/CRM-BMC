# Connecting other systems

Each outside system is a **connector** (Integration → Connectors). Choose what it is used for, save it, then press **Make signing secret** and give the secret to the other side. It is shown once. The connector's page shows the address the other side reports to.

| Used for | Direction | What happens |
|---|---|---|
| Billing | out, and a confirmation back | Every won deal is sent once per deal (INT-03) |
| Website form | in | An enquiry becomes a lead, or joins the open lead with the same address (INT-01) |
| Message service | in | Delivery, bounce, open and click reports (INT-05) |

## The signature (both directions)
Two headers go with every request:

- `X-CRM-Timestamp`: seconds since 1970 (UTC). A request older or newer than 5 minutes is refused.
- `X-CRM-Signature`: `v1=` and the hexadecimal HMAC-SHA256 of `<timestamp>.<body>`, with the signing secret as the key. Sign the exact bytes you send.

```python
import hashlib, hmac, json, time, urllib.request

body = json.dumps({"external_key": "form-1042", "name": "Sok Dara", "address": "dara@example.com", "message": "Course prices?"}).encode()
stamp = str(int(time.time()))
signature = "v1=" + hmac.new(SECRET.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
urllib.request.urlopen(urllib.request.Request(ADDRESS, body, {"Content-Type": "application/json", "X-CRM-Timestamp": stamp, "X-CRM-Signature": signature}))
```
Sign on the web server. A secret inside a web page is no longer a secret.

## Website form → CRM
`external_key` (your number for the enquiry; a repeated one changes nothing), `name`, `address` (email, phone or `@telegram`); optional `message` (up to 1,000 characters) and `country` (`KH` lets a local phone number be read as +855). The answer is `202`.
The connector needs a lead source, and routing rules choose the seller. If no seller fits, the answer is `409` and the managers are told; send it again later.

## CRM → billing
A `POST` to the connector's address. Answer with any `2xx` once you have stored it. Anything else, or no answer, is tried again with growing pauses, so check `event_id` before you create an invoice.

```json
{
  "event_id": "...", "type": "deal.won", "workspace": "myco", "deal_number": "OPP-PP-2026-000012", "customer_name": "Mekong Ltd",
  "quote": {
    "number": "QTE-PP-2026-000009-R02", "revision": 2, "currency": "USD", "accepted_at": "2026-12-02T03:00:00Z",
    "lines": [{"sku": "ENG-1", "label": "English course", "quantity": 2, "unit_price": "500.0000", "amount": "1000.0000"}],
    "subtotal": "1000.0000", "discount_pct": "0", "net": "1000.0000", "tax_label": "VAT", "tax_pct": "10", "tax": "100.0000", "total": "1100.0000", "exchange_rate": "4100"
  }
}
```
Amounts are text, so that no digit is lost. No contact person, note or card data is ever included.

When the invoice exists, confirm it: `{"event_id": "<your id>", "type": "acknowledged", "reference": "<our event_id>"}`. The outbox then shows **Confirmed**.

Better still, report the invoice itself. It confirms the event too:
```json
{"event_id": "<your id>", "type": "invoiced", "reference": "<our event_id>", "invoice": {"id": "INV-2026-0042", "revision": 2, "currency": "USD", "total": "1100.0000"}}
```
The CRM compares it with the revision the customer accepted. If the revision, currency or total differs, or a second invoice comes for the same quote, it waits under Quotations → External invoices, and the sales managers are told. A correction with the same `id` is compared again.

The address must be public and use `https`. For a system inside your own network, add its host to `CONNECTOR_PRIVATE_HOSTS` in `.env`.

## Message service → CRM
`{"event_id": "<your id>", "type": "delivered" | "bounced" | "opened" | "clicked", "reference": "<reference given when the message was sent>"}`. A service with a different format needs a small translator in between, or in `backend/app/api/v1/callbacks.py`.
