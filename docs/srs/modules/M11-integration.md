# M11 Integration — build brief

- **Required Capabilities:** Commit only validated rows using a stable source key for retries and Preview duplicates and row errors without writing business records
- **Depends on:** Identity and branch scope
- **Phase:** 1
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-121 | M | Integration • commit | The system shall commit only validated rows using a stable source key for retries. **Acceptance:** AC-121 (Section 22). **Trace:** Rules: BR-INT-01; Tables: imports; API: API-INT-005; UI: UI-INT-01 |
| FR-122 | M | Integration • validate | The system shall preview duplicates and row errors without writing business records. **Acceptance:** AC-122 (Section 22). **Trace:** Rules: BR-INT-02; Tables: imports; API: API-INT-006; UI: UI-INT-01 |
| FR-123 | M | Imports integrity | The system shall require file key, digest, source when creating imports and validate references before saving. **Acceptance:** AC-123 (Section 22). **Trace:** Tables: imports; API: API-INT-002; UI: UI-INT-01 |
| FR-124 | M | Imports controls | The system shall flag repeated file digests before committing. **Acceptance:** AC-124 (Section 22). **Trace:** Tables: imports; API: API-INT-001; UI: UI-INT-01 |
| FR-125 | M | Import rows integrity | The system shall return import id, row no, error code, raw ref only to authorized readers of import rows. **Acceptance:** AC-125 (Section 22). **Trace:** Tables: import_rows; API: API-INT-009; UI: UI-INT-02 |
| FR-126 | M | Import rows controls | The system shall map rejected input to original row numbers. **Acceptance:** AC-126 (Section 22). **Trace:** Tables: import_rows; API: API-INT-008; UI: UI-INT-02 |
| FR-127 | M | Connectors integrity | The system shall require provider, secret ref when creating connectors and validate references before saving. **Acceptance:** AC-127 (Section 22). **Trace:** Tables: connectors; API: API-INT-012; UI: UI-INT-03 |
| FR-128 | M | Connectors controls | The system shall return only masked connector configuration. **Acceptance:** AC-128 (Section 22). **Trace:** Tables: connectors; API: API-INT-011; UI: UI-INT-03 |
| FR-129 | M | Outbox integrity | The system shall return connector id, event key, payload ref only to authorized readers of outbox. **Acceptance:** AC-129 (Section 22). **Trace:** Tables: outbox; API: API-INT-017; UI: UI-INT-04 |
| FR-130 | M | Outbox controls | The system shall retain unacknowledged events for retry. **Acceptance:** AC-130 (Section 22). **Trace:** Tables: outbox; API: API-INT-016; UI: UI-INT-04 |
| FR-131 | M | Receipts integrity | The system shall return connector id, event key, received only to authorized readers of receipts. **Acceptance:** AC-131 (Section 22). **Trace:** Tables: receipts; API: API-INT-020; UI: UI-INT-05 |
| FR-132 | M | Receipts controls | The system shall deduplicate provider events per connector. **Acceptance:** AC-132 (Section 22). **Trace:** Tables: receipts; API: API-INT-019; UI: UI-INT-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-INT-01 | Integration • commit | Commit only validated rows using a stable source key for retries. | Of 50 rows with 2 invalid rows the first commit inserts 48 and a replay inserts zero. Record exceptions for Admin review. |
| BR-INT-02 | Integration • validate | Preview duplicates and row errors without writing business records. | A 50 row preview with two bad addresses reports their row numbers and changes zero contacts. Record exceptions for Admin review. |

## Database tables

### `imports`
_Integration records for imports keyed by stable UUID. Module: M11 Integration. Kind: doc. Status transitions: Appendix H._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": id (UUID PK), tenant_id (RLS), branch_id (FK→branches), doc_no (UQ per tenant), doc_date, status (CHECK per Appendix H), currency_code, exchange_rate NUMERIC(18,8), submitted/approved/completed/cancelled by and at, cancel_reason, notes, created_at/by, updated_at/by, row_version; IDX(tenant_id, branch_id, status, doc_date). |
| file_key | VARCHAR(255) | IDX | N | - | File key for imports. Reject empty strings. |
| digest | VARCHAR(255) | - | N | - | Digest for imports. Reject empty strings. |
| source | VARCHAR(255) | - | N | - | Source for imports. Reject empty strings. |

### `import_rows`
_Integration records for import rows keyed by stable UUID. Module: M11 Integration. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| import_id | UUID | FK→imports; IDX | N | - | Import id for import rows. Must resolve in the current workspace. |
| row_no | INTEGER | - | N | - | Row no for import rows. |
| error_code | VARCHAR(255) | - | N | - | Error code for import rows. Reject empty strings. |
| raw_ref | VARCHAR(255) | - | N | - | Raw ref for import rows. Reject empty strings. |

### `connectors`
_Integration records for connectors keyed by stable UUID. Module: M11 Integration. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| provider | VARCHAR(255) | IDX | N | - | Provider for connectors. Reject empty strings. |
| secret_ref | VARCHAR(255) | - | N | - | Secret ref for connectors. Reject empty strings. |

### `outbox`
_Integration records for outbox keyed by stable UUID. Module: M11 Integration. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| connector_id | UUID | FK→connectors; IDX | N | - | Connector id for outbox. Must resolve in the current workspace. |
| event_key | VARCHAR(255) | IDX | N | - | Event key for outbox. Reject empty strings. |
| payload_ref | VARCHAR(255) | - | N | - | Payload ref for outbox. Reject empty strings. |

### `receipts`
_Integration records for receipts keyed by stable UUID. Module: M11 Integration. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| connector_id | UUID | FK→connectors; IDX | N | - | Connector id for receipts. Must resolve in the current workspace. |
| event_key | VARCHAR(255) | IDX | N | - | Event key for receipts. Reject empty strings. |
| received | TIMESTAMPTZ | - | N | - | Received for receipts. Use UTC. |

## Status transitions

| Document table | Module | Allowed transitions |
|---|---|---|
| imports | M11 Integration | staged → validated → committed |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-INT-001 | GET | /api/v1/imports | List imports (paged, filtered, sorted, scoped). | int.imports:V | Query: page, page_size, sort, filter, q → 200 Page[ImportListItem]; 401/403/422. Idempotency-Key. |
| API-INT-002 | POST | /api/v1/imports | Create imports (draft for documents). | int.imports:C | ImportCreate → 201 ImportRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-INT-003 | GET | /api/v1/imports/{id} | Get one imports with lines and links. | int.imports:V | → 200 ImportRead; 404. Idempotency-Key. |
| API-INT-004 | PATCH | /api/v1/imports/{id} | Update imports (draft/editable fields only). | int.imports:U | ImportUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-INT-005 | POST | /api/v1/imports/{id}/commit | Commit only validated rows using a stable source key for retries. | int.imports:M | CommitRequest (row_version, parameters) → 200 ImportRead / 202 job; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-INT-006 | POST | /api/v1/imports/{id}/validate | Preview duplicates and row errors without writing business records. | int.imports:M | ValidateRequest (row_version, parameters) → 200 ImportRead / 202 job; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-INT-007 | GET | /api/v1/imports/{id}/history | Read-only view "history" of imports. | int.imports:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-INT-008 | GET | /api/v1/import-rows | List import rows (paged, filtered, sorted, scoped). | int.import_rows:V | Query: page, page_size, sort, filter, q → 200 Page[ImportRowListItem]; 401/403/422. Idempotency-Key. |
| API-INT-009 | GET | /api/v1/import-rows/{id} | Get one import rows with lines and links. | int.import_rows:V | → 200 ImportRowRead; 404. Idempotency-Key. |
| API-INT-010 | GET | /api/v1/import-rows/{id}/history | Read-only view "history" of import rows. | int.import_rows:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-INT-011 | GET | /api/v1/connectors | List connectors (paged, filtered, sorted, scoped). | int.connectors:V | Query: page, page_size, sort, filter, q → 200 Page[ConnectorListItem]; 401/403/422. Idempotency-Key. |
| API-INT-012 | POST | /api/v1/connectors | Create connectors (draft for documents). | int.connectors:C | ConnectorCreate → 201 ConnectorRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-INT-013 | GET | /api/v1/connectors/{id} | Get one connectors with lines and links. | int.connectors:V | → 200 ConnectorRead; 404. Idempotency-Key. |
| API-INT-014 | PATCH | /api/v1/connectors/{id} | Update connectors (draft/editable fields only). | int.connectors:U | ConnectorUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-INT-015 | GET | /api/v1/connectors/{id}/history | Read-only view "history" of connectors. | int.connectors:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-INT-016 | GET | /api/v1/outbox | List outbox (paged, filtered, sorted, scoped). | int.outbox:V | Query: page, page_size, sort, filter, q → 200 Page[OutboxListItem]; 401/403/422. Idempotency-Key. |
| API-INT-017 | GET | /api/v1/outbox/{id} | Get one outbox with lines and links. | int.outbox:V | → 200 OutboxRead; 404. Idempotency-Key. |
| API-INT-018 | GET | /api/v1/outbox/{id}/history | Read-only view "history" of outbox. | int.outbox:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-INT-019 | GET | /api/v1/receipts | List receipts (paged, filtered, sorted, scoped). | int.receipts:V | Query: page, page_size, sort, filter, q → 200 Page[ReceiptListItem]; 401/403/422. Idempotency-Key. |
| API-INT-020 | GET | /api/v1/receipts/{id} | Get one receipts with lines and links. | int.receipts:V | → 200 ReceiptRead; 404. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-INT-01 | Integration > Imports | /imports | Create and edit imports within the current scope. | Filterable list and detail panel showing file key, digest, source. staged → validated → committed | Create and edit, commit, validate | int.imports: API-INT-001–007 |
| UI-INT-02 | Integration > Import rows | /import-rows | Inspect import rows within the current scope. | Filterable list and detail panel showing import id, row no, error code, raw ref. | Inspect | int.import_rows: API-INT-008–010 |
| UI-INT-03 | Integration > Connectors | /connectors | Create and edit connectors within the current scope. | Filterable list and detail panel showing provider, secret ref. | Create and edit | int.connectors: API-INT-011–015 |
| UI-INT-04 | Integration > Outbox | /outbox | Inspect outbox within the current scope. | Filterable list and detail panel showing connector id, event key, payload ref. | Inspect | int.outbox: API-INT-016–018 |
| UI-INT-05 | Integration > Receipts | /receipts | Inspect receipts within the current scope. | Filterable list and detail panel showing connector id, event key, received. | Inspect | int.receipts: API-INT-019–020 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-121 | Integration • commit | FR-121; BR-INT-01 | Of 50 rows with 2 invalid rows the first commit inserts 48 and a replay inserts zero. |
| AC-122 | Integration • validate | FR-122; BR-INT-02 | A 50 row preview with two bad addresses reports their row numbers and changes zero contacts. |
| AC-123 | Imports integrity | FR-123 | Omitting file_key returns 422 and inserts zero rows. |
| AC-124 | Imports controls | FR-124 | A repeated checksum displays one prior batch. |
| AC-125 | Import rows integrity | FR-125 | An out-of-scope UUID returns 404 without any field values. |
| AC-126 | Import rows controls | FR-126 | An invalid row 17 remains identified as 17. |
| AC-127 | Connectors integrity | FR-127 | Omitting provider returns 422 and inserts zero rows. |
| AC-128 | Connectors controls | FR-128 | Zero secret bytes appear in a detail response. |
| AC-129 | Outbox integrity | FR-129 | An out-of-scope UUID returns 404 without any field values. |
| AC-130 | Outbox controls | FR-130 | After a timeout one event remains pending. |
| AC-131 | Receipts integrity | FR-131 | An out-of-scope UUID returns 404 without any field values. |
| AC-132 | Receipts controls | FR-132 | One event replay produces zero new receipts. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-121 | Integration • commit | 1 | BR-INT-01 | imports | API-INT-005 | UI-INT-01 | AC-121 | AT-121 ; TS-071 |
| FR-122 | Integration • validate | 1 | BR-INT-02 | imports | API-INT-006 | UI-INT-01 | AC-122 | AT-122 ; TS-072 |
| FR-123 | Imports integrity | 1 | — | imports | API-INT-002 | UI-INT-01 | AC-123 | AT-123 |
| FR-124 | Imports controls | 1 | — | imports | API-INT-001 | UI-INT-01 | AC-124 | AT-124 |
| FR-125 | Import rows integrity | 1 | — | import_rows | API-INT-009 | UI-INT-02 | AC-125 | AT-125 ; TS-074 |
| FR-126 | Import rows controls | 1 | — | import_rows | API-INT-008 | UI-INT-02 | AC-126 | AT-126 |
| FR-127 | Connectors integrity | 1 | — | connectors | API-INT-012 | UI-INT-03 | AC-127 | AT-127 |
| FR-128 | Connectors controls | 1 | — | connectors | API-INT-011 | UI-INT-03 | AC-128 | AT-128 |
| FR-129 | Outbox integrity | 1 | — | outbox | API-INT-017 | UI-INT-04 | AC-129 | AT-129 ; TS-076 |
| FR-130 | Outbox controls | 1 | — | outbox | API-INT-016 | UI-INT-04 | AC-130 | AT-130 |
| FR-131 | Receipts integrity | 1 | — | receipts | API-INT-020 | UI-INT-05 | AC-131 | AT-131 ; TS-077 |
| FR-132 | Receipts controls | 1 | — | receipts | API-INT-019 | UI-INT-05 | AC-132 | AT-132 |
