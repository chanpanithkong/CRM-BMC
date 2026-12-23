# M13 Analytics — build brief

- **Required Capabilities:** Calculate win rate from won and lost decisions in the selected period and Freeze report filters, rate and cutoff with each snapshot for repeatable exports
- **Depends on:** Identity and branch scope
- **Phase:** 5
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-145 | M | Analytics • run | The system shall calculate win rate from won and lost decisions in the selected period. **Acceptance:** AC-145 (Section 22). **Trace:** Rules: BR-RPT-01; Tables: reports; API: API-RPT-005; UI: UI-RPT-01 |
| FR-146 | M | Analytics • snapshot | The system shall freeze report filters, rate and cutoff with each snapshot for repeatable exports. **Acceptance:** AC-146 (Section 22). **Trace:** Rules: BR-RPT-02; Tables: reports; API: API-RPT-006; UI: UI-RPT-01 |
| FR-147 | M | Reports integrity | The system shall require title, metric, filters when creating reports and validate references before saving. **Acceptance:** AC-147 (Section 22). **Trace:** Tables: reports; API: API-RPT-002; UI: UI-RPT-01 |
| FR-148 | M | Reports controls | The system shall apply branch scope to every report drill-down. **Acceptance:** AC-148 (Section 22). **Trace:** Tables: reports; API: API-RPT-001; UI: UI-RPT-01 |
| FR-149 | M | Subscriptions integrity | The system shall require report id, user id, cadence when creating subscriptions and validate references before saving. **Acceptance:** AC-149 (Section 22). **Trace:** Tables: subscriptions; API: API-RPT-009; UI: UI-RPT-02 |
| FR-150 | M | Subscriptions controls | The system shall recheck recipient access on scheduled delivery. **Acceptance:** AC-150 (Section 22). **Trace:** Tables: subscriptions; API: API-RPT-008; UI: UI-RPT-02 |
| FR-151 | M | Snapshots integrity | The system shall return report id, as of, totals only to authorized readers of snapshots. **Acceptance:** AC-151 (Section 22). **Trace:** Tables: snapshots; API: API-RPT-014; UI: UI-RPT-03 |
| FR-152 | M | Snapshots controls | The system shall preserve historical results after source edits. **Acceptance:** AC-152 (Section 22). **Trace:** Tables: snapshots; API: API-RPT-013; UI: UI-RPT-03 |
| FR-153 | M | Targets sales integrity | The system shall require owner id, period, quota, currency when creating targets sales and validate references before saving. **Acceptance:** AC-153 (Section 22). **Trace:** Tables: targets_sales; API: API-RPT-016; UI: UI-RPT-04 |
| FR-154 | M | Targets sales controls | The system shall prevent duplicate quotas for a seller, currency and month. **Acceptance:** AC-154 (Section 22). **Trace:** Tables: targets_sales; API: API-RPT-015; UI: UI-RPT-04 |
| FR-155 | M | Attributions integrity | The system shall require opportunity id, campaign id, weight when creating attributions and validate references before saving. **Acceptance:** AC-155 (Section 22). **Trace:** Tables: attributions; API: API-RPT-021; UI: UI-RPT-05 |
| FR-156 | M | Attributions controls | The system shall cap combined campaign credit at 100 percent per opportunity. **Acceptance:** AC-156 (Section 22). **Trace:** Tables: attributions; API: API-RPT-020; UI: UI-RPT-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-RPT-01 | Analytics • run | Calculate win rate from won and lost decisions in the selected period. | Eight wins and two losses plus five open deals display 80%. Record exceptions for Analyst review. |
| BR-RPT-02 | Analytics • snapshot | Freeze report filters, rate and cutoff with each snapshot for repeatable exports. | A later USD 100 change does not alter the prior USD 540 weighted snapshot. Record exceptions for Analyst review. |

## Database tables

### `reports`
_Analytics records for reports keyed by stable UUID. Module: M13 Analytics. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| title | VARCHAR(255) | IDX | N | - | Title for reports. Reject empty strings. |
| metric | VARCHAR(255) | - | N | - | Metric for reports. Reject empty strings. |
| filters | JSONB | - | N | - | Filters for reports. |

### `subscriptions`
_Analytics records for subscriptions keyed by stable UUID. Module: M13 Analytics. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| report_id | UUID | FK→reports; IDX | N | - | Report id for subscriptions. Must resolve in the current workspace. |
| user_id | UUID | FK→users; IDX | N | - | User id for subscriptions. Must resolve in the current workspace. |
| cadence | VARCHAR(255) | - | N | - | Cadence for subscriptions. Reject empty strings. |

### `snapshots`
_Analytics records for snapshots keyed by stable UUID. Module: M13 Analytics. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| report_id | UUID | FK→reports; IDX | N | - | Report id for snapshots. Must resolve in the current workspace. |
| as_of | TIMESTAMPTZ | - | N | - | As of for snapshots. Use UTC. |
| totals | JSONB | - | N | - | Totals for snapshots. |

### `targets_sales`
_Analytics records for targets sales keyed by stable UUID. Module: M13 Analytics. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| owner_id | UUID | FK→users; IDX | N | - | Owner id for targets sales. Must resolve in the current workspace. |
| period | DATE | - | N | - | Period for targets sales. |
| quota | NUMERIC(18,4) | - | N | - | Quota for targets sales. |
| currency | VARCHAR(255) | - | N | - | Currency for targets sales. Reject empty strings. |

### `attributions`
_Analytics records for attributions keyed by stable UUID. Module: M13 Analytics. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| opportunity_id | UUID | FK→opportunities; IDX | N | - | Opportunity id for attributions. Must resolve in the current workspace. |
| campaign_id | UUID | FK→campaigns; IDX | N | - | Campaign id for attributions. Must resolve in the current workspace. |
| weight | INTEGER | - | N | - | Weight for attributions. |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-RPT-001 | GET | /api/v1/reports | List reports (paged, filtered, sorted, scoped). | rpt.reports:V | Query: page, page_size, sort, filter, q → 200 Page[ReportListItem]; 401/403/422. Idempotency-Key. |
| API-RPT-002 | POST | /api/v1/reports | Create reports (draft for documents). | rpt.reports:C | ReportCreate → 201 ReportRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-RPT-003 | GET | /api/v1/reports/{id} | Get one reports with lines and links. | rpt.reports:V | → 200 ReportRead; 404. Idempotency-Key. |
| API-RPT-004 | PATCH | /api/v1/reports/{id} | Update reports (draft/editable fields only). | rpt.reports:U | ReportUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-RPT-005 | POST | /api/v1/reports/{id}/run | Calculate win rate from won and lost decisions in the selected period. | rpt.reports:U | RunRequest (row_version, parameters) → 200 ReportRead / 202 job; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-RPT-006 | POST | /api/v1/reports/{id}/snapshot | Freeze report filters, rate and cutoff with each snapshot for repeatable exports. | rpt.reports:U | SnapshotRequest (row_version, parameters) → 200 ReportRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-RPT-007 | GET | /api/v1/reports/{id}/history | Read-only view "history" of reports. | rpt.reports:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-RPT-008 | GET | /api/v1/subscriptions | List subscriptions (paged, filtered, sorted, scoped). | rpt.subscriptions:V | Query: page, page_size, sort, filter, q → 200 Page[SubscriptionListItem]; 401/403/422. Idempotency-Key. |
| API-RPT-009 | POST | /api/v1/subscriptions | Create subscriptions (draft for documents). | rpt.subscriptions:C | SubscriptionCreate → 201 SubscriptionRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-RPT-010 | GET | /api/v1/subscriptions/{id} | Get one subscriptions with lines and links. | rpt.subscriptions:V | → 200 SubscriptionRead; 404. Idempotency-Key. |
| API-RPT-011 | PATCH | /api/v1/subscriptions/{id} | Update subscriptions (draft/editable fields only). | rpt.subscriptions:U | SubscriptionUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-RPT-012 | GET | /api/v1/subscriptions/{id}/history | Read-only view "history" of subscriptions. | rpt.subscriptions:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-RPT-013 | GET | /api/v1/snapshots | List snapshots (paged, filtered, sorted, scoped). | rpt.snapshots:V | Query: page, page_size, sort, filter, q → 200 Page[SnapshotListItem]; 401/403/422. Idempotency-Key. |
| API-RPT-014 | GET | /api/v1/snapshots/{id} | Get one snapshots with lines and links. | rpt.snapshots:V | → 200 SnapshotRead; 404. Idempotency-Key. |
| API-RPT-015 | GET | /api/v1/targets-sales | List targets sales (paged, filtered, sorted, scoped). | rpt.targets_sales:V | Query: page, page_size, sort, filter, q → 200 Page[TargetsSaleListItem]; 401/403/422. Idempotency-Key. |
| API-RPT-016 | POST | /api/v1/targets-sales | Create targets sales (draft for documents). | rpt.targets_sales:C | TargetsSaleCreate → 201 TargetsSaleRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-RPT-017 | GET | /api/v1/targets-sales/{id} | Get one targets sales with lines and links. | rpt.targets_sales:V | → 200 TargetsSaleRead; 404. Idempotency-Key. |
| API-RPT-018 | PATCH | /api/v1/targets-sales/{id} | Update targets sales (draft/editable fields only). | rpt.targets_sales:U | TargetsSaleUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-RPT-019 | GET | /api/v1/targets-sales/{id}/history | Read-only view "history" of targets sales. | rpt.targets_sales:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-RPT-020 | GET | /api/v1/attributions | List attributions (paged, filtered, sorted, scoped). | rpt.attributions:V | Query: page, page_size, sort, filter, q → 200 Page[AttributionListItem]; 401/403/422. Idempotency-Key. |
| API-RPT-021 | POST | /api/v1/attributions | Create attributions (draft for documents). | rpt.attributions:C | AttributionCreate → 201 AttributionRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-RPT-022 | GET | /api/v1/attributions/{id} | Get one attributions with lines and links. | rpt.attributions:V | → 200 AttributionRead; 404. Idempotency-Key. |
| API-RPT-023 | PATCH | /api/v1/attributions/{id} | Update attributions (draft/editable fields only). | rpt.attributions:U | AttributionUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-RPT-024 | GET | /api/v1/attributions/{id}/history | Read-only view "history" of attributions. | rpt.attributions:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-RPT-01 | Analytics > Reports | /reports | Create and edit reports within the current scope. | Filterable list and detail panel showing title, metric, filters. | Create and edit, run, snapshot | rpt.reports: API-RPT-001–007 |
| UI-RPT-02 | Analytics > Subscriptions | /subscriptions | Create and edit subscriptions within the current scope. | Filterable list and detail panel showing report id, user id, cadence. | Create and edit | rpt.subscriptions: API-RPT-008–012 |
| UI-RPT-03 | Analytics > Snapshots | /snapshots | Inspect snapshots within the current scope. | Filterable list and detail panel showing report id, as of, totals. | Inspect | rpt.snapshots: API-RPT-013–014 |
| UI-RPT-04 | Analytics > Targets sales | /targets-sales | Create and edit targets sales within the current scope. | Filterable list and detail panel showing owner id, period, quota, currency. | Create and edit | rpt.targets_sales: API-RPT-015–019 |
| UI-RPT-05 | Analytics > Attributions | /attributions | Create and edit attributions within the current scope. | Filterable list and detail panel showing opportunity id, campaign id, weight. | Create and edit | rpt.attributions: API-RPT-020–024 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-145 | Analytics • run | FR-145; BR-RPT-01 | Eight wins and two losses plus five open deals display 80%. |
| AC-146 | Analytics • snapshot | FR-146; BR-RPT-02 | A later USD 100 change does not alter the prior USD 540 weighted snapshot. |
| AC-147 | Reports integrity | FR-147 | Omitting title returns 422 and inserts zero rows. |
| AC-148 | Reports controls | FR-148 | Two branches with one permitted yield one branch in detail. |
| AC-149 | Subscriptions integrity | FR-149 | Omitting report_id returns 422 and inserts zero rows. |
| AC-150 | Subscriptions controls | FR-150 | A revoked analyst receives zero attachments. |
| AC-151 | Snapshots integrity | FR-151 | An out-of-scope UUID returns 404 without any field values. |
| AC-152 | Snapshots controls | FR-152 | A closed snapshot retains its original timestamp and totals. |
| AC-153 | Targets sales integrity | FR-153 | Omitting owner_id returns 422 and inserts zero rows. |
| AC-154 | Targets sales controls | FR-154 | A second USD quota in December is rejected. |
| AC-155 | Attributions integrity | FR-155 | Omitting opportunity_id returns 422 and inserts zero rows. |
| AC-156 | Attributions controls | FR-156 | 60 plus 50 percent is rejected. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-145 | Analytics • run | 5 | BR-RPT-01 | reports | API-RPT-005 | UI-RPT-01 | AC-145 | AT-145 ; TS-085 |
| FR-146 | Analytics • snapshot | 5 | BR-RPT-02 | reports | API-RPT-006 | UI-RPT-01 | AC-146 | AT-146 ; TS-086 |
| FR-147 | Reports integrity | 5 | — | reports | API-RPT-002 | UI-RPT-01 | AC-147 | AT-147 |
| FR-148 | Reports controls | 5 | — | reports | API-RPT-001 | UI-RPT-01 | AC-148 | AT-148 |
| FR-149 | Subscriptions integrity | 5 | — | subscriptions | API-RPT-009 | UI-RPT-02 | AC-149 | AT-149 |
| FR-150 | Subscriptions controls | 5 | — | subscriptions | API-RPT-008 | UI-RPT-02 | AC-150 | AT-150 |
| FR-151 | Snapshots integrity | 5 | — | snapshots | API-RPT-014 | UI-RPT-03 | AC-151 | AT-151 ; TS-089 |
| FR-152 | Snapshots controls | 5 | — | snapshots | API-RPT-013 | UI-RPT-03 | AC-152 | AT-152 |
| FR-153 | Targets sales integrity | 5 | — | targets_sales | API-RPT-016 | UI-RPT-04 | AC-153 | AT-153 |
| FR-154 | Targets sales controls | 5 | — | targets_sales | API-RPT-015 | UI-RPT-04 | AC-154 | AT-154 |
| FR-155 | Attributions integrity | 5 | — | attributions | API-RPT-021 | UI-RPT-05 | AC-155 | AT-155 |
| FR-156 | Attributions controls | 5 | — | attributions | API-RPT-020 | UI-RPT-05 | AC-156 | AT-156 |
