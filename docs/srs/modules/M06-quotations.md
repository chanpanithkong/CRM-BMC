# M06 Quotations — build brief

- **Required Capabilities:** Apply the discount before tax and calculate quote totals on the server and Require independent approval above the configured discount limit before issue
- **Depends on:** Identity and branch scope
- **Phase:** 3
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-061 | M | Quotations • calculate | The system shall apply the discount before tax and calculate quote totals on the server. **Acceptance:** AC-061 (Section 22). **Trace:** Rules: BR-QTE-01; Tables: quotes; API: API-QTE-005; UI: UI-QTE-01 |
| FR-062 | M | Quotations • approve | The system shall require independent approval above the configured discount limit before issue. **Acceptance:** AC-062 (Section 22). **Trace:** Rules: BR-QTE-02; Tables: quotes; API: API-QTE-006; UI: UI-QTE-01 |
| FR-063 | M | Quotes integrity | The system shall require opportunity id, revision, expires, net, tax, total, discount pct when creating quotes and validate references before saving. **Acceptance:** AC-063 (Section 22). **Trace:** Tables: quotes; API: API-QTE-002; UI: UI-QTE-01 |
| FR-064 | M | Quotes controls | The system shall prevent acceptance after expiry. **Acceptance:** AC-064 (Section 22). **Trace:** Tables: quotes; API: API-QTE-001; UI: UI-QTE-01 |
| FR-065 | M | Products integrity | The system shall require sku, label, unit price, currency when creating products and validate references before saving. **Acceptance:** AC-065 (Section 22). **Trace:** Tables: products; API: API-QTE-012; UI: UI-QTE-02 |
| FR-066 | M | Products controls | The system shall preserve issued prices after product edits. **Acceptance:** AC-066 (Section 22). **Trace:** Tables: products; API: API-QTE-011; UI: UI-QTE-02 |
| FR-067 | M | Quote lines integrity | The system shall require product id, quantity, unit price when creating quote lines and validate references before saving. **Acceptance:** AC-067 (Section 22). **Trace:** Tables: quote_lines; API: API-QTE-017; UI: UI-QTE-03 |
| FR-068 | M | Quote lines controls | The system shall reject fractional package quantities. **Acceptance:** AC-068 (Section 22). **Trace:** Tables: quote_lines; API: API-QTE-016; UI: UI-QTE-03 |
| FR-069 | M | Approvals integrity | The system shall return quote id, reviewer id, decision only to authorized readers of approvals. **Acceptance:** AC-069 (Section 22). **Trace:** Tables: approvals; API: API-QTE-021; UI: UI-QTE-04 |
| FR-070 | M | Approvals controls | The system shall invalidate approval when commercial terms change. **Acceptance:** AC-070 (Section 22). **Trace:** Tables: approvals; API: API-QTE-020; UI: UI-QTE-04 |
| FR-071 | M | Acceptances integrity | The system shall return quote id, signer, evidence ref only to authorized readers of acceptances. **Acceptance:** AC-071 (Section 22). **Trace:** Tables: acceptances; API: API-QTE-023; UI: UI-QTE-05 |
| FR-072 | M | Acceptances controls | The system shall retain signer evidence against the accepted revision. **Acceptance:** AC-072 (Section 22). **Trace:** Tables: acceptances; API: API-QTE-022; UI: UI-QTE-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-QTE-01 | Quotations • calculate | Apply the discount before tax and calculate quote totals on the server. | Two USD 500 units less 10% plus illustrative 10% tax yield USD 990. Record exceptions for Seller review. |
| BR-QTE-02 | Quotations • approve | Require independent approval above the configured discount limit before issue. | With a 5% limit a 10% discount requires one different approver. Record exceptions for Seller review. |

## Database tables

### `quotes`
_Quotations records for quotes keyed by stable UUID. Module: M06 Quotations. Kind: doc. Status transitions: Appendix H._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": id (UUID PK), tenant_id (RLS), branch_id (FK→branches), doc_no (UQ per tenant), doc_date, status (CHECK per Appendix H), currency_code, exchange_rate NUMERIC(18,8), submitted/approved/completed/cancelled by and at, cancel_reason, notes, created_at/by, updated_at/by, row_version; IDX(tenant_id, branch_id, status, doc_date). |
| opportunity_id | UUID | FK→opportunities; IDX | N | - | Opportunity id for quotes. Must resolve in the current workspace. |
| revision | INTEGER | - | N | - | Revision for quotes. |
| expires | DATE | - | N | - | Expires for quotes. |
| net | NUMERIC(18,4) | - | N | - | Net for quotes. |
| tax | NUMERIC(18,4) | - | N | - | Tax for quotes. |
| total | NUMERIC(18,4) | - | N | - | Total for quotes. |
| discount_pct | NUMERIC(18,4) | - | N | - | Discount pct for quotes. |

### `products`
_Quotations records for products keyed by stable UUID. Module: M06 Quotations. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| sku | VARCHAR(255) | IDX | N | - | Sku for products. Reject empty strings. |
| label | VARCHAR(255) | - | N | - | Label for products. Reject empty strings. |
| unit_price | NUMERIC(18,4) | - | N | - | Unit price for products. |
| currency | VARCHAR(255) | - | N | - | Currency for products. Reject empty strings. |

### `quote_lines`
_Quotations records for quote lines keyed by stable UUID. Module: M06 Quotations. Kind: line._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "line": id (UUID PK), tenant_id (RLS), parent_id (FK→quotes ON DELETE CASCADE while draft), line_no; UQ(parent_id, line_no), created_at/by, updated_at/by, row_version. |
| product_id | UUID | FK→products; IDX | N | - | Product id for quote lines. Must resolve in the current workspace. |
| quantity | INTEGER | - | N | - | Quantity for quote lines. |
| unit_price | NUMERIC(18,4) | - | N | - | Unit price for quote lines. |

### `approvals`
_Quotations records for approvals keyed by stable UUID. Module: M06 Quotations. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| quote_id | UUID | FK→quotes; IDX | N | - | Quote id for approvals. Must resolve in the current workspace. |
| reviewer_id | UUID | FK→users; IDX | N | - | Reviewer id for approvals. Must resolve in the current workspace. |
| decision | VARCHAR(255) | - | N | - | Decision for approvals. Reject empty strings. |

### `acceptances`
_Quotations records for acceptances keyed by stable UUID. Module: M06 Quotations. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| quote_id | UUID | FK→quotes; IDX | N | - | Quote id for acceptances. Must resolve in the current workspace. |
| signer | VARCHAR(255) | - | N | - | Signer for acceptances. Reject empty strings. |
| evidence_ref | VARCHAR(255) | - | N | - | Evidence ref for acceptances. Reject empty strings. |

## Status transitions

| Document table | Module | Allowed transitions |
|---|---|---|
| quotes | M06 Quotations | draft → approved → issued → accepted; issued → expired; issued → declined |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-QTE-001 | GET | /api/v1/quotes | List quotes (paged, filtered, sorted, scoped). | qte.quotes:V | Query: page, page_size, sort, filter, q → 200 Page[QuoteListItem]; 401/403/422. Idempotency-Key. |
| API-QTE-002 | POST | /api/v1/quotes | Create quotes (draft for documents). | qte.quotes:C | QuoteCreate → 201 QuoteRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-QTE-003 | GET | /api/v1/quotes/{id} | Get one quotes with lines and links. | qte.quotes:V | → 200 QuoteRead; 404. Idempotency-Key. |
| API-QTE-004 | PATCH | /api/v1/quotes/{id} | Update quotes (draft/editable fields only). | qte.quotes:U | QuoteUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-QTE-005 | POST | /api/v1/quotes/{id}/calculate | Apply the discount before tax and calculate quote totals on the server. | qte.quotes:V | CalculateRequest (row_version, parameters) → 200 QuoteRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-QTE-006 | POST | /api/v1/quotes/{id}/approve | Require independent approval above the configured discount limit before issue. | qte.quotes:A | ApproveRequest (row_version, parameters) → 200 QuoteRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-QTE-007 | POST | /api/v1/quotes/{id}/issue | Issue action on quotes. | qte.quotes:U | IssueRequest (row_version, parameters) → 200 QuoteRead; 409 INVALID_STATE / STALE_REVISION, 422. Idempotency-Key. |
| API-QTE-008 | POST | /api/v1/quotes/{id}/accept | Accept action on quotes. | qte.quotes:U | AcceptRequest (row_version, parameters) → 200 QuoteRead; 409 INVALID_STATE / STALE_REVISION, 422. Idempotency-Key. |
| API-QTE-009 | POST | /api/v1/quotes/{id}/decline | Decline action on quotes. | qte.quotes:U | DeclineRequest (row_version, parameters) → 200 QuoteRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-QTE-010 | GET | /api/v1/quotes/{id}/history | Read-only view "history" of quotes. | qte.quotes:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-QTE-011 | GET | /api/v1/products | List products (paged, filtered, sorted, scoped). | qte.products:V | Query: page, page_size, sort, filter, q → 200 Page[ProductListItem]; 401/403/422. Idempotency-Key. |
| API-QTE-012 | POST | /api/v1/products | Create products (draft for documents). | qte.products:C | ProductCreate → 201 ProductRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-QTE-013 | GET | /api/v1/products/{id} | Get one products with lines and links. | qte.products:V | → 200 ProductRead; 404. Idempotency-Key. |
| API-QTE-014 | PATCH | /api/v1/products/{id} | Update products (draft/editable fields only). | qte.products:U | ProductUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-QTE-015 | GET | /api/v1/products/{id}/history | Read-only view "history" of products. | qte.products:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-QTE-016 | GET | /api/v1/quote-lines | List quote lines (paged, filtered, sorted, scoped). | qte.quote_lines:V | Query: page, page_size, sort, filter, q → 200 Page[QuoteLineListItem]; 401/403/422. Idempotency-Key. |
| API-QTE-017 | POST | /api/v1/quote-lines | Create quote lines (draft for documents). | qte.quote_lines:C | QuoteLineCreate → 201 QuoteLineRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-QTE-018 | GET | /api/v1/quote-lines/{id} | Get one quote lines with lines and links. | qte.quote_lines:V | → 200 QuoteLineRead; 404. Idempotency-Key. |
| API-QTE-019 | PATCH | /api/v1/quote-lines/{id} | Update quote lines (draft/editable fields only). | qte.quote_lines:U | QuoteLineUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-QTE-020 | GET | /api/v1/approvals | List approvals (paged, filtered, sorted, scoped). | qte.approvals:V | Query: page, page_size, sort, filter, q → 200 Page[ApprovalListItem]; 401/403/422. Idempotency-Key. |
| API-QTE-021 | GET | /api/v1/approvals/{id} | Get one approvals with lines and links. | qte.approvals:V | → 200 ApprovalRead; 404. Idempotency-Key. |
| API-QTE-022 | GET | /api/v1/acceptances | List acceptances (paged, filtered, sorted, scoped). | qte.acceptances:V | Query: page, page_size, sort, filter, q → 200 Page[AcceptanceListItem]; 401/403/422. Idempotency-Key. |
| API-QTE-023 | GET | /api/v1/acceptances/{id} | Get one acceptances with lines and links. | qte.acceptances:V | → 200 AcceptanceRead; 404. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-QTE-01 | Quotations > Quotes | /quotes | Create and edit quotes within the current scope. | Filterable list and detail panel showing opportunity id, revision, expires, net, tax, total, discount pct. draft → approved → issued → accepted; issued → expired; issued → declined | Create and edit, calculate, approve, issue, accept, decline | qte.quotes: API-QTE-001–010 |
| UI-QTE-02 | Quotations > Products | /products | Create and edit products within the current scope. | Filterable list and detail panel showing sku, label, unit price, currency. | Create and edit | qte.products: API-QTE-011–015 |
| UI-QTE-03 | Quotations > Quote lines | /quote-lines | Create and edit quote lines within the current scope. | Filterable list and detail panel showing product id, quantity, unit price. | Create and edit | qte.quote_lines: API-QTE-016–019 |
| UI-QTE-04 | Quotations > Approvals | /approvals | Inspect approvals within the current scope. | Filterable list and detail panel showing quote id, reviewer id, decision. | Inspect | qte.approvals: API-QTE-020–021 |
| UI-QTE-05 | Quotations > Acceptances | /acceptances | Inspect acceptances within the current scope. | Filterable list and detail panel showing quote id, signer, evidence ref. | Inspect | qte.acceptances: API-QTE-022–023 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-061 | Quotations • calculate | FR-061; BR-QTE-01 | Two USD 500 units less 10% plus illustrative 10% tax yield USD 990. |
| AC-062 | Quotations • approve | FR-062; BR-QTE-02 | With a 5% limit a 10% discount requires one different approver. |
| AC-063 | Quotes integrity | FR-063 | Omitting opportunity_id returns 422 and inserts zero rows. |
| AC-064 | Quotes controls | FR-064 | One day after expiry the quote cannot be accepted. |
| AC-065 | Products integrity | FR-065 | Omitting sku returns 422 and inserts zero rows. |
| AC-066 | Products controls | FR-066 | Changing USD 500 to 550 leaves the issued unit price at 500. |
| AC-067 | Quote lines integrity | FR-067 | Omitting product_id returns 422 and inserts zero rows. |
| AC-068 | Quote lines controls | FR-068 | A quantity of 1.5 fails validation. |
| AC-069 | Approvals integrity | FR-069 | An out-of-scope UUID returns 404 without any field values. |
| AC-070 | Approvals controls | FR-070 | One price change requires another approval. |
| AC-071 | Acceptances integrity | FR-071 | An out-of-scope UUID returns 404 without any field values. |
| AC-072 | Acceptances controls | FR-072 | A replay records one signature reference. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-061 | Quotations • calculate | 3 | BR-QTE-01 | quotes | API-QTE-005 | UI-QTE-01 | AC-061 | AT-061 ; TS-036 |
| FR-062 | Quotations • approve | 3 | BR-QTE-02 | quotes | API-QTE-006 | UI-QTE-01 | AC-062 | AT-062 ; TS-037 |
| FR-063 | Quotes integrity | 3 | — | quotes | API-QTE-002 | UI-QTE-01 | AC-063 | AT-063 |
| FR-064 | Quotes controls | 3 | — | quotes | API-QTE-001 | UI-QTE-01 | AC-064 | AT-064 |
| FR-065 | Products integrity | 3 | — | products | API-QTE-012 | UI-QTE-02 | AC-065 | AT-065 |
| FR-066 | Products controls | 3 | — | products | API-QTE-011 | UI-QTE-02 | AC-066 | AT-066 |
| FR-067 | Quote lines integrity | 3 | — | quote_lines | API-QTE-017 | UI-QTE-03 | AC-067 | AT-067 |
| FR-068 | Quote lines controls | 3 | — | quote_lines | API-QTE-016 | UI-QTE-03 | AC-068 | AT-068 |
| FR-069 | Approvals integrity | 3 | — | approvals | API-QTE-021 | UI-QTE-04 | AC-069 | AT-069 ; TS-041 |
| FR-070 | Approvals controls | 3 | — | approvals | API-QTE-020 | UI-QTE-04 | AC-070 | AT-070 |
| FR-071 | Acceptances integrity | 3 | — | acceptances | API-QTE-023 | UI-QTE-05 | AC-071 | AT-071 ; TS-042 |
| FR-072 | Acceptances controls | 3 | — | acceptances | API-QTE-022 | UI-QTE-05 | AC-072 | AT-072 |
