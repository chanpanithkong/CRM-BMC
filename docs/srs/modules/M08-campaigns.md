# M08 Campaigns — build brief

- **Required Capabilities:** Recheck channel permission immediately before every promotional dispatch and Deduplicate recipients by campaign and normalized destination before scheduling
- **Depends on:** Identity and branch scope
- **Phase:** 4
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-085 | M | Campaigns • launch | The system shall recheck channel permission immediately before every promotional dispatch. **Acceptance:** AC-085 (Section 22). **Trace:** Rules: BR-MKT-01; Tables: campaigns; API: API-MKT-005; UI: UI-MKT-01 |
| FR-086 | M | Campaigns • schedule | The system shall deduplicate recipients by campaign and normalized destination before scheduling. **Acceptance:** AC-086 (Section 22). **Trace:** Rules: BR-MKT-02; Tables: campaigns; API: API-MKT-006; UI: UI-MKT-01 |
| FR-087 | M | Campaigns integrity | The system shall require segment id, template id, launch at, budget when creating campaigns and validate references before saving. **Acceptance:** AC-087 (Section 22). **Trace:** Tables: campaigns; API: API-MKT-002; UI: UI-MKT-01 |
| FR-088 | M | Campaigns controls | The system shall block dispatch before the scheduled instant. **Acceptance:** AC-088 (Section 22). **Trace:** Tables: campaigns; API: API-MKT-001; UI: UI-MKT-01 |
| FR-089 | M | Segments integrity | The system shall require label, filter json when creating segments and validate references before saving. **Acceptance:** AC-089 (Section 22). **Trace:** Tables: segments; API: API-MKT-010; UI: UI-MKT-02 |
| FR-090 | M | Segments controls | The system shall reject unsupported audience predicates. **Acceptance:** AC-090 (Section 22). **Trace:** Tables: segments; API: API-MKT-009; UI: UI-MKT-02 |
| FR-091 | M | Templates integrity | The system shall require locale, subject, body when creating templates and validate references before saving. **Acceptance:** AC-091 (Section 22). **Trace:** Tables: templates; API: API-MKT-015; UI: UI-MKT-03 |
| FR-092 | M | Templates controls | The system shall block release with unresolved template variables. **Acceptance:** AC-092 (Section 22). **Trace:** Tables: templates; API: API-MKT-014; UI: UI-MKT-03 |
| FR-093 | M | Recipients integrity | The system shall return campaign id, channel id, delivery state only to authorized readers of recipients. **Acceptance:** AC-093 (Section 22). **Trace:** Tables: recipients; API: API-MKT-020; UI: UI-MKT-04 |
| FR-094 | M | Recipients controls | The system shall separate attempted and delivered counts. **Acceptance:** AC-094 (Section 22). **Trace:** Tables: recipients; API: API-MKT-019; UI: UI-MKT-04 |
| FR-095 | M | Responses integrity | The system shall return recipient id, event key, outcome only to authorized readers of responses. **Acceptance:** AC-095 (Section 22). **Trace:** Tables: responses; API: API-MKT-023; UI: UI-MKT-05 |
| FR-096 | M | Responses controls | The system shall ignore duplicate provider response identifiers. **Acceptance:** AC-096 (Section 22). **Trace:** Tables: responses; API: API-MKT-022; UI: UI-MKT-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-MKT-01 | Campaigns • launch | Recheck channel permission immediately before every promotional dispatch. | Of 100 distinct candidates 12 withdrawals leave at most 88 sends. Record exceptions for Marketer review. |
| BR-MKT-02 | Campaigns • schedule | Deduplicate recipients by campaign and normalized destination before scheduling. | Three rows for one mailbox produce one delivery key. Record exceptions for Marketer review. |

## Database tables

### `campaigns`
_Campaigns records for campaigns keyed by stable UUID. Module: M08 Campaigns. Kind: doc. Status transitions: Appendix H._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": id (UUID PK), tenant_id (RLS), branch_id (FK→branches), doc_no (UQ per tenant), doc_date, status (CHECK per Appendix H), currency_code, exchange_rate NUMERIC(18,8), submitted/approved/completed/cancelled by and at, cancel_reason, notes, created_at/by, updated_at/by, row_version; IDX(tenant_id, branch_id, status, doc_date). |
| segment_id | UUID | FK→segments; IDX | N | - | Segment id for campaigns. Must resolve in the current workspace. |
| template_id | UUID | FK→templates; IDX | N | - | Template id for campaigns. Must resolve in the current workspace. |
| launch_at | TIMESTAMPTZ | - | N | - | Launch at for campaigns. Use UTC. |
| budget | NUMERIC(18,4) | - | N | - | Budget for campaigns. |

### `segments`
_Campaigns records for segments keyed by stable UUID. Module: M08 Campaigns. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| label | VARCHAR(255) | IDX | N | - | Label for segments. Reject empty strings. |
| filter_json | JSONB | - | N | - | Filter json for segments. |

### `templates`
_Campaigns records for templates keyed by stable UUID. Module: M08 Campaigns. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| locale | VARCHAR(255) | IDX | N | - | Locale for templates. Reject empty strings. |
| subject | VARCHAR(255) | - | N | - | Subject for templates. Reject empty strings. |
| body | VARCHAR(255) | - | N | - | Body for templates. Reject empty strings. |

### `recipients`
_Campaigns records for recipients keyed by stable UUID. Module: M08 Campaigns. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| campaign_id | UUID | FK→campaigns; IDX | N | - | Campaign id for recipients. Must resolve in the current workspace. |
| channel_id | UUID | FK→channels; IDX | N | - | Channel id for recipients. Must resolve in the current workspace. |
| delivery_state | VARCHAR(255) | - | N | - | Delivery state for recipients. Reject empty strings. |

### `responses`
_Campaigns records for responses keyed by stable UUID. Module: M08 Campaigns. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| recipient_id | UUID | FK→recipients; IDX | N | - | Recipient id for responses. Must resolve in the current workspace. |
| event_key | VARCHAR(255) | IDX | N | - | Event key for responses. Reject empty strings. |
| outcome | VARCHAR(255) | - | N | - | Outcome for responses. Reject empty strings. |

## Status transitions

| Document table | Module | Allowed transitions |
|---|---|---|
| campaigns | M08 Campaigns | draft → scheduled → running → completed |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-MKT-001 | GET | /api/v1/campaigns | List campaigns (paged, filtered, sorted, scoped). | mkt.campaigns:V | Query: page, page_size, sort, filter, q → 200 Page[CampaignListItem]; 401/403/422. Idempotency-Key. |
| API-MKT-002 | POST | /api/v1/campaigns | Create campaigns (draft for documents). | mkt.campaigns:C | CampaignCreate → 201 CampaignRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-MKT-003 | GET | /api/v1/campaigns/{id} | Get one campaigns with lines and links. | mkt.campaigns:V | → 200 CampaignRead; 404. Idempotency-Key. |
| API-MKT-004 | PATCH | /api/v1/campaigns/{id} | Update campaigns (draft/editable fields only). | mkt.campaigns:U | CampaignUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-MKT-005 | POST | /api/v1/campaigns/{id}/launch | Recheck channel permission immediately before every promotional dispatch. | mkt.campaigns:M | LaunchRequest (row_version, parameters) → 200 CampaignRead / 202 job; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-MKT-006 | POST | /api/v1/campaigns/{id}/schedule | Deduplicate recipients by campaign and normalized destination before scheduling. | mkt.campaigns:U | ScheduleRequest (row_version, parameters) → 200 CampaignRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-MKT-007 | POST | /api/v1/campaigns/{id}/finish | Finish action on campaigns. | mkt.campaigns:U | FinishRequest (row_version, parameters) → 200 CampaignRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-MKT-008 | GET | /api/v1/campaigns/{id}/history | Read-only view "history" of campaigns. | mkt.campaigns:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-MKT-009 | GET | /api/v1/segments | List segments (paged, filtered, sorted, scoped). | mkt.segments:V | Query: page, page_size, sort, filter, q → 200 Page[SegmentListItem]; 401/403/422. Idempotency-Key. |
| API-MKT-010 | POST | /api/v1/segments | Create segments (draft for documents). | mkt.segments:C | SegmentCreate → 201 SegmentRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-MKT-011 | GET | /api/v1/segments/{id} | Get one segments with lines and links. | mkt.segments:V | → 200 SegmentRead; 404. Idempotency-Key. |
| API-MKT-012 | PATCH | /api/v1/segments/{id} | Update segments (draft/editable fields only). | mkt.segments:U | SegmentUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-MKT-013 | GET | /api/v1/segments/{id}/history | Read-only view "history" of segments. | mkt.segments:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-MKT-014 | GET | /api/v1/templates | List templates (paged, filtered, sorted, scoped). | mkt.templates:V | Query: page, page_size, sort, filter, q → 200 Page[TemplateListItem]; 401/403/422. Idempotency-Key. |
| API-MKT-015 | POST | /api/v1/templates | Create templates (draft for documents). | mkt.templates:C | TemplateCreate → 201 TemplateRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-MKT-016 | GET | /api/v1/templates/{id} | Get one templates with lines and links. | mkt.templates:V | → 200 TemplateRead; 404. Idempotency-Key. |
| API-MKT-017 | PATCH | /api/v1/templates/{id} | Update templates (draft/editable fields only). | mkt.templates:U | TemplateUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-MKT-018 | GET | /api/v1/templates/{id}/history | Read-only view "history" of templates. | mkt.templates:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-MKT-019 | GET | /api/v1/recipients | List recipients (paged, filtered, sorted, scoped). | mkt.recipients:V | Query: page, page_size, sort, filter, q → 200 Page[RecipientListItem]; 401/403/422. Idempotency-Key. |
| API-MKT-020 | GET | /api/v1/recipients/{id} | Get one recipients with lines and links. | mkt.recipients:V | → 200 RecipientRead; 404. Idempotency-Key. |
| API-MKT-021 | GET | /api/v1/recipients/{id}/history | Read-only view "history" of recipients. | mkt.recipients:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-MKT-022 | GET | /api/v1/responses | List responses (paged, filtered, sorted, scoped). | mkt.responses:V | Query: page, page_size, sort, filter, q → 200 Page[ResponseListItem]; 401/403/422. Idempotency-Key. |
| API-MKT-023 | GET | /api/v1/responses/{id} | Get one responses with lines and links. | mkt.responses:V | → 200 ResponseRead; 404. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-MKT-01 | Campaigns > Campaigns | /campaigns | Create and edit campaigns within the current scope. | Filterable list and detail panel showing segment id, template id, launch at, budget. draft → scheduled → running → completed | Create and edit, launch, schedule, finish | mkt.campaigns: API-MKT-001–008 |
| UI-MKT-02 | Campaigns > Segments | /segments | Create and edit segments within the current scope. | Filterable list and detail panel showing label, filter json. | Create and edit | mkt.segments: API-MKT-009–013 |
| UI-MKT-03 | Campaigns > Templates | /templates | Create and edit templates within the current scope. | Filterable list and detail panel showing locale, subject, body. | Create and edit | mkt.templates: API-MKT-014–018 |
| UI-MKT-04 | Campaigns > Recipients | /recipients | Inspect recipients within the current scope. | Filterable list and detail panel showing campaign id, channel id, delivery state. | Inspect | mkt.recipients: API-MKT-019–021 |
| UI-MKT-05 | Campaigns > Responses | /responses | Inspect responses within the current scope. | Filterable list and detail panel showing recipient id, event key, outcome. | Inspect | mkt.responses: API-MKT-022–023 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-085 | Campaigns • launch | FR-085; BR-MKT-01 | Of 100 distinct candidates 12 withdrawals leave at most 88 sends. |
| AC-086 | Campaigns • schedule | FR-086; BR-MKT-02 | Three rows for one mailbox produce one delivery key. |
| AC-087 | Campaigns integrity | FR-087 | Omitting segment_id returns 422 and inserts zero rows. |
| AC-088 | Campaigns controls | FR-088 | One minute early the worker sends zero messages. |
| AC-089 | Segments integrity | FR-089 | Omitting label returns 422 and inserts zero rows. |
| AC-090 | Segments controls | FR-090 | One unrecognized operator returns 422. |
| AC-091 | Templates integrity | FR-091 | Omitting locale returns 422 and inserts zero rows. |
| AC-092 | Templates controls | FR-092 | One missing name token prevents launch. |
| AC-093 | Recipients integrity | FR-093 | An out-of-scope UUID returns 404 without any field values. |
| AC-094 | Recipients controls | FR-094 | One bounce and one success yield one delivery. |
| AC-095 | Responses integrity | FR-095 | An out-of-scope UUID returns 404 without any field values. |
| AC-096 | Responses controls | FR-096 | Two identical receipts count once. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-085 | Campaigns • launch | 4 | BR-MKT-01 | campaigns | API-MKT-005 | UI-MKT-01 | AC-085 | AT-085 ; TS-050 |
| FR-086 | Campaigns • schedule | 4 | BR-MKT-02 | campaigns | API-MKT-006 | UI-MKT-01 | AC-086 | AT-086 ; TS-051 |
| FR-087 | Campaigns integrity | 4 | — | campaigns | API-MKT-002 | UI-MKT-01 | AC-087 | AT-087 |
| FR-088 | Campaigns controls | 4 | — | campaigns | API-MKT-001 | UI-MKT-01 | AC-088 | AT-088 |
| FR-089 | Segments integrity | 4 | — | segments | API-MKT-010 | UI-MKT-02 | AC-089 | AT-089 |
| FR-090 | Segments controls | 4 | — | segments | API-MKT-009 | UI-MKT-02 | AC-090 | AT-090 |
| FR-091 | Templates integrity | 4 | — | templates | API-MKT-015 | UI-MKT-03 | AC-091 | AT-091 |
| FR-092 | Templates controls | 4 | — | templates | API-MKT-014 | UI-MKT-03 | AC-092 | AT-092 |
| FR-093 | Recipients integrity | 4 | — | recipients | API-MKT-020 | UI-MKT-04 | AC-093 | AT-093 ; TS-055 |
| FR-094 | Recipients controls | 4 | — | recipients | API-MKT-019 | UI-MKT-04 | AC-094 | AT-094 |
| FR-095 | Responses integrity | 4 | — | responses | API-MKT-023 | UI-MKT-05 | AC-095 | AT-095 ; TS-056 |
| FR-096 | Responses controls | 4 | — | responses | API-MKT-022 | UI-MKT-05 | AC-096 | AT-096 |
