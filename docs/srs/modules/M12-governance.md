# M12 Governance — build brief

- **Required Capabilities:** Record actor, scope, masked changes and correlation ID for privileged writes and exports and Limit audit extraction to the approved purpose and time window
- **Depends on:** Identity and branch scope
- **Phase:** 1
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-133 | M | Governance • inspect | The system shall record actor, scope, masked changes and correlation ID for privileged writes and exports. **Acceptance:** AC-133 (Section 22). **Trace:** Rules: BR-AUD-01; Tables: audit_events; API: API-AUD-003; UI: UI-AUD-01 |
| FR-134 | M | Governance • export | The system shall limit audit extraction to the approved purpose and time window. **Acceptance:** AC-134 (Section 22). **Trace:** Rules: BR-AUD-02; Tables: audit_events; API: API-AUD-004; UI: UI-AUD-01 |
| FR-135 | M | Audit events integrity | The system shall return actor id, action, object ref, correlation id only to authorized readers of audit events. **Acceptance:** AC-135 (Section 22). **Trace:** Tables: audit_events; API: API-AUD-002; UI: UI-AUD-01 |
| FR-136 | M | Audit events controls | The system shall prohibit edits to historical audit events. **Acceptance:** AC-136 (Section 22). **Trace:** Tables: audit_events; API: API-AUD-001; UI: UI-AUD-01 |
| FR-137 | M | Exports integrity | The system shall require requester id, purpose, expires at when creating exports and validate references before saving. **Acceptance:** AC-137 (Section 22). **Trace:** Tables: exports; API: API-AUD-006; UI: UI-AUD-02 |
| FR-138 | M | Exports controls | The system shall restrict export retrieval to the original requester. **Acceptance:** AC-138 (Section 22). **Trace:** Tables: exports; API: API-AUD-005; UI: UI-AUD-02 |
| FR-139 | M | Rate cards integrity | The system shall require effective, khr per usd when creating rate cards and validate references before saving. **Acceptance:** AC-139 (Section 22). **Trace:** Tables: rate_cards; API: API-AUD-011; UI: UI-AUD-03 |
| FR-140 | M | Rate cards controls | The system shall freeze the rate effective on issue. **Acceptance:** AC-140 (Section 22). **Trace:** Tables: rate_cards; API: API-AUD-010; UI: UI-AUD-03 |
| FR-141 | M | Tax codes integrity | The system shall require label, percent, effective when creating tax codes and validate references before saving. **Acceptance:** AC-141 (Section 22). **Trace:** Tables: tax_codes; API: API-AUD-016; UI: UI-AUD-04 |
| FR-142 | M | Tax codes controls | The system shall reject overlapping tax definitions for a code. **Acceptance:** AC-142 (Section 22). **Trace:** Tables: tax_codes; API: API-AUD-015; UI: UI-AUD-04 |
| FR-143 | M | Retention rules integrity | The system shall require category, days when creating retention rules and validate references before saving. **Acceptance:** AC-143 (Section 22). **Trace:** Tables: retention_rules; API: API-AUD-021; UI: UI-AUD-05 |
| FR-144 | M | Retention rules controls | The system shall skip legal holds during scheduled expiry. **Acceptance:** AC-144 (Section 22). **Trace:** Tables: retention_rules; API: API-AUD-020; UI: UI-AUD-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-AUD-01 | Governance • inspect | Record actor, scope, masked changes and correlation ID for privileged writes and exports. | One ownership change yields one event and no clear contact address. Record exceptions for Auditor review. |
| BR-AUD-02 | Governance • export | Limit audit extraction to the approved purpose and time window. | An expired export link returns no file one second past expiry. Record exceptions for Auditor review. |

## Database tables

### `audit_events`
_Governance records for audit events keyed by stable UUID. Module: M12 Governance. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| actor_id | UUID | FK→users; IDX | N | - | Actor id for audit events. Must resolve in the current workspace. |
| action | VARCHAR(255) | - | N | - | Action for audit events. Reject empty strings. |
| object_ref | VARCHAR(255) | - | N | - | Object ref for audit events. Reject empty strings. |
| correlation_id | VARCHAR(255) | - | N | - | Correlation id for audit events. Reject empty strings. |

### `exports`
_Governance records for exports keyed by stable UUID. Module: M12 Governance. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| requester_id | UUID | FK→users; IDX | N | - | Requester id for exports. Must resolve in the current workspace. |
| purpose | VARCHAR(255) | - | N | - | Purpose for exports. Reject empty strings. |
| expires_at | TIMESTAMPTZ | - | N | - | Expires at for exports. Use UTC. |

### `rate_cards`
_Governance records for rate cards keyed by stable UUID. Module: M12 Governance. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| effective | DATE | - | N | - | Effective for rate cards. |
| khr_per_usd | NUMERIC(18,8) | - | N | - | Khr per usd for rate cards. |

### `tax_codes`
_Governance records for tax codes keyed by stable UUID. Module: M12 Governance. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| label | VARCHAR(255) | IDX | N | - | Label for tax codes. Reject empty strings. |
| percent | NUMERIC(18,4) | - | N | - | Percent for tax codes. |
| effective | DATE | - | N | - | Effective for tax codes. |

### `retention_rules`
_Governance records for retention rules keyed by stable UUID. Module: M12 Governance. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| category | VARCHAR(255) | IDX | N | - | Category for retention rules. Reject empty strings. |
| days | INTEGER | - | N | - | Days for retention rules. |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-AUD-001 | GET | /api/v1/audit-events | List audit events (paged, filtered, sorted, scoped). | aud.audit_events:V | Query: page, page_size, sort, filter, q → 200 Page[AuditEventListItem]; 401/403/422. Idempotency-Key. |
| API-AUD-002 | GET | /api/v1/audit-events/{id} | Get one audit events with lines and links. | aud.audit_events:V | → 200 AuditEventRead; 404. Idempotency-Key. |
| API-AUD-003 | POST | /api/v1/audit-events/{id}/inspect | Record actor, scope, masked changes and correlation ID for privileged writes and exports. | aud.audit_events:V | InspectRequest (row_version, parameters) → 200 AuditEventRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-AUD-004 | POST | /api/v1/audit-events/{id}/export | Limit audit extraction to the approved purpose and time window. | aud.audit_events:E | ExportRequest (row_version, parameters) → 200 AuditEventRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-AUD-005 | GET | /api/v1/exports | List exports (paged, filtered, sorted, scoped). | aud.exports:V | Query: page, page_size, sort, filter, q → 200 Page[ExportListItem]; 401/403/422. Idempotency-Key. |
| API-AUD-006 | POST | /api/v1/exports | Create exports (draft for documents). | aud.exports:C | ExportCreate → 201 ExportRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-AUD-007 | GET | /api/v1/exports/{id} | Get one exports with lines and links. | aud.exports:V | → 200 ExportRead; 404. Idempotency-Key. |
| API-AUD-008 | PATCH | /api/v1/exports/{id} | Update exports (draft/editable fields only). | aud.exports:U | ExportUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-AUD-009 | GET | /api/v1/exports/{id}/history | Read-only view "history" of exports. | aud.exports:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-AUD-010 | GET | /api/v1/rate-cards | List rate cards (paged, filtered, sorted, scoped). | aud.rate_cards:V | Query: page, page_size, sort, filter, q → 200 Page[RateCardListItem]; 401/403/422. Idempotency-Key. |
| API-AUD-011 | POST | /api/v1/rate-cards | Create rate cards (draft for documents). | aud.rate_cards:C | RateCardCreate → 201 RateCardRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-AUD-012 | GET | /api/v1/rate-cards/{id} | Get one rate cards with lines and links. | aud.rate_cards:V | → 200 RateCardRead; 404. Idempotency-Key. |
| API-AUD-013 | PATCH | /api/v1/rate-cards/{id} | Update rate cards (draft/editable fields only). | aud.rate_cards:U | RateCardUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-AUD-014 | GET | /api/v1/rate-cards/{id}/history | Read-only view "history" of rate cards. | aud.rate_cards:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-AUD-015 | GET | /api/v1/tax-codes | List tax codes (paged, filtered, sorted, scoped). | aud.tax_codes:V | Query: page, page_size, sort, filter, q → 200 Page[TaxCodeListItem]; 401/403/422. Idempotency-Key. |
| API-AUD-016 | POST | /api/v1/tax-codes | Create tax codes (draft for documents). | aud.tax_codes:C | TaxCodeCreate → 201 TaxCodeRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-AUD-017 | GET | /api/v1/tax-codes/{id} | Get one tax codes with lines and links. | aud.tax_codes:V | → 200 TaxCodeRead; 404. Idempotency-Key. |
| API-AUD-018 | PATCH | /api/v1/tax-codes/{id} | Update tax codes (draft/editable fields only). | aud.tax_codes:U | TaxCodeUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-AUD-019 | GET | /api/v1/tax-codes/{id}/history | Read-only view "history" of tax codes. | aud.tax_codes:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-AUD-020 | GET | /api/v1/retention-rules | List retention rules (paged, filtered, sorted, scoped). | aud.retention_rules:V | Query: page, page_size, sort, filter, q → 200 Page[RetentionRuleListItem]; 401/403/422. Idempotency-Key. |
| API-AUD-021 | POST | /api/v1/retention-rules | Create retention rules (draft for documents). | aud.retention_rules:C | RetentionRuleCreate → 201 RetentionRuleRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-AUD-022 | GET | /api/v1/retention-rules/{id} | Get one retention rules with lines and links. | aud.retention_rules:V | → 200 RetentionRuleRead; 404. Idempotency-Key. |
| API-AUD-023 | PATCH | /api/v1/retention-rules/{id} | Update retention rules (draft/editable fields only). | aud.retention_rules:U | RetentionRuleUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-AUD-024 | GET | /api/v1/retention-rules/{id}/history | Read-only view "history" of retention rules. | aud.retention_rules:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-AUD-01 | Governance > Audit events | /audit-events | Inspect audit events within the current scope. | Filterable list and detail panel showing actor id, action, object ref, correlation id. | Inspect, inspect, export | aud.audit_events: API-AUD-001–004 |
| UI-AUD-02 | Governance > Exports | /exports | Create and edit exports within the current scope. | Filterable list and detail panel showing requester id, purpose, expires at. | Create and edit | aud.exports: API-AUD-005–009 |
| UI-AUD-03 | Governance > Rate cards | /rate-cards | Create and edit rate cards within the current scope. | Filterable list and detail panel showing effective, khr per usd. | Create and edit | aud.rate_cards: API-AUD-010–014 |
| UI-AUD-04 | Governance > Tax codes | /tax-codes | Create and edit tax codes within the current scope. | Filterable list and detail panel showing label, percent, effective. | Create and edit | aud.tax_codes: API-AUD-015–019 |
| UI-AUD-05 | Governance > Retention rules | /retention-rules | Create and edit retention rules within the current scope. | Filterable list and detail panel showing category, days. | Create and edit | aud.retention_rules: API-AUD-020–024 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-133 | Governance • inspect | FR-133; BR-AUD-01 | One ownership change yields one event and no clear contact address. |
| AC-134 | Governance • export | FR-134; BR-AUD-02 | An expired export link returns no file one second past expiry. |
| AC-135 | Audit events integrity | FR-135 | An out-of-scope UUID returns 404 without any field values. |
| AC-136 | Audit events controls | FR-136 | An attempted update changes zero rows. |
| AC-137 | Exports integrity | FR-137 | Omitting requester_id returns 422 and inserts zero rows. |
| AC-138 | Exports controls | FR-138 | A second authenticated user receives no download. |
| AC-139 | Rate cards integrity | FR-139 | Omitting effective returns 422 and inserts zero rows. |
| AC-140 | Rate cards controls | FR-140 | A newer 4200 rate leaves a 4100 snapshot intact. |
| AC-141 | Tax codes integrity | FR-141 | Omitting label returns 422 and inserts zero rows. |
| AC-142 | Tax codes controls | FR-142 | Two versions on the same date trigger one conflict. |
| AC-143 | Retention rules integrity | FR-143 | Omitting category returns 422 and inserts zero rows. |
| AC-144 | Retention rules controls | FR-144 | Three expired items with one hold yield two eligible removals. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-133 | Governance • inspect | 1 | BR-AUD-01 | audit_events | API-AUD-003 | UI-AUD-01 | AC-133 | AT-133 ; TS-078 |
| FR-134 | Governance • export | 1 | BR-AUD-02 | audit_events | API-AUD-004 | UI-AUD-01 | AC-134 | AT-134 ; TS-079 |
| FR-135 | Audit events integrity | 1 | — | audit_events | API-AUD-002 | UI-AUD-01 | AC-135 | AT-135 ; TS-080 |
| FR-136 | Audit events controls | 1 | — | audit_events | API-AUD-001 | UI-AUD-01 | AC-136 | AT-136 |
| FR-137 | Exports integrity | 1 | — | exports | API-AUD-006 | UI-AUD-02 | AC-137 | AT-137 |
| FR-138 | Exports controls | 1 | — | exports | API-AUD-005 | UI-AUD-02 | AC-138 | AT-138 |
| FR-139 | Rate cards integrity | 1 | — | rate_cards | API-AUD-011 | UI-AUD-03 | AC-139 | AT-139 |
| FR-140 | Rate cards controls | 1 | — | rate_cards | API-AUD-010 | UI-AUD-03 | AC-140 | AT-140 |
| FR-141 | Tax codes integrity | 1 | — | tax_codes | API-AUD-016 | UI-AUD-04 | AC-141 | AT-141 |
| FR-142 | Tax codes controls | 1 | — | tax_codes | API-AUD-015 | UI-AUD-04 | AC-142 | AT-142 |
| FR-143 | Retention rules integrity | 1 | — | retention_rules | API-AUD-021 | UI-AUD-05 | AC-143 | AT-143 |
| FR-144 | Retention rules controls | 1 | — | retention_rules | API-AUD-020 | UI-AUD-05 | AC-144 | AT-144 |
