# M04 Pipeline — build brief

- **Required Capabilities:** Weight open opportunities by probability divided by 100 and exclude closed deals and Require the accepted current quote and matching account before marking a deal won
- **Depends on:** Identity and branch scope
- **Phase:** 2
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-037 | M | Pipeline • forecast | The system shall weight open opportunities by probability divided by 100 and exclude closed deals. **Acceptance:** AC-037 (Section 22). **Trace:** Rules: BR-OPP-01; Tables: opportunities; API: API-OPP-005; UI: UI-OPP-01 |
| FR-038 | M | Pipeline • win | The system shall require the accepted current quote and matching account before marking a deal won. **Acceptance:** AC-038 (Section 22). **Trace:** Rules: BR-OPP-02; Tables: opportunities; API: API-OPP-006; UI: UI-OPP-01 |
| FR-039 | M | Opportunities integrity | The system shall require account id, contact id, owner id, stage id, amount, probability, close date when creating opportunities and validate references before saving. **Acceptance:** AC-039 (Section 22). **Trace:** Tables: opportunities; API: API-OPP-002; UI: UI-OPP-01 |
| FR-040 | M | Opportunities controls | The system shall require a loss reason before closing lost. **Acceptance:** AC-040 (Section 22). **Trace:** Tables: opportunities; API: API-OPP-001; UI: UI-OPP-01 |
| FR-041 | M | Stages integrity | The system shall require label, default pct when creating stages and validate references before saving. **Acceptance:** AC-041 (Section 22). **Trace:** Tables: stages; API: API-OPP-010; UI: UI-OPP-02 |
| FR-042 | M | Stages controls | The system shall validate stage probability bounds. **Acceptance:** AC-042 (Section 22). **Trace:** Tables: stages; API: API-OPP-009; UI: UI-OPP-02 |
| FR-043 | M | Stage events integrity | The system shall return opportunity id, stage id, entered only to authorized readers of stage events. **Acceptance:** AC-043 (Section 22). **Trace:** Tables: stage_events; API: API-OPP-015; UI: UI-OPP-03 |
| FR-044 | M | Stage events controls | The system shall append a timestamp for each stage change. **Acceptance:** AC-044 (Section 22). **Trace:** Tables: stage_events; API: API-OPP-014; UI: UI-OPP-03 |
| FR-045 | M | Losses integrity | The system shall require opportunity id, reason, competitor when creating losses and validate references before saving. **Acceptance:** AC-045 (Section 22). **Trace:** Tables: losses; API: API-OPP-017; UI: UI-OPP-04 |
| FR-046 | M | Losses controls | The system shall exclude lost deals from active totals. **Acceptance:** AC-046 (Section 22). **Trace:** Tables: losses; API: API-OPP-016; UI: UI-OPP-04 |
| FR-047 | M | Stakeholders integrity | The system shall require opportunity id, contact id, influence when creating stakeholders and validate references before saving. **Acceptance:** AC-047 (Section 22). **Trace:** Tables: stakeholders; API: API-OPP-022; UI: UI-OPP-05 |
| FR-048 | M | Stakeholders controls | The system shall prevent duplicate stakeholder roles per deal. **Acceptance:** AC-048 (Section 22). **Trace:** Tables: stakeholders; API: API-OPP-021; UI: UI-OPP-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-OPP-01 | Pipeline • forecast | Weight open opportunities by probability divided by 100 and exclude closed deals. | USD 900 at 60% contributes USD 540 and a lost deal contributes zero. Record exceptions for Seller review. |
| BR-OPP-02 | Pipeline • win | Require the accepted current quote and matching account before marking a deal won. | A superseded acceptance leaves one deal open with zero handoffs. Record exceptions for Seller review. |

## Database tables

### `opportunities`
_Pipeline records for opportunities keyed by stable UUID. Module: M04 Pipeline. Kind: doc. Status transitions: Appendix H._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": id (UUID PK), tenant_id (RLS), branch_id (FK→branches), doc_no (UQ per tenant), doc_date, status (CHECK per Appendix H), currency_code, exchange_rate NUMERIC(18,8), submitted/approved/completed/cancelled by and at, cancel_reason, notes, created_at/by, updated_at/by, row_version; IDX(tenant_id, branch_id, status, doc_date). |
| account_id | UUID | FK→accounts; IDX | N | - | Account id for opportunities. Must resolve in the current workspace. |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for opportunities. Must resolve in the current workspace. |
| owner_id | UUID | FK→users; IDX | N | - | Owner id for opportunities. Must resolve in the current workspace. |
| stage_id | UUID | FK→stages; IDX | N | - | Stage id for opportunities. Must resolve in the current workspace. |
| amount | NUMERIC(18,4) | - | N | - | Amount for opportunities. |
| probability | INTEGER | - | N | - | Probability for opportunities. |
| close_date | DATE | - | N | - | Close date for opportunities. |

### `stages`
_Pipeline records for stages keyed by stable UUID. Module: M04 Pipeline. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| label | VARCHAR(255) | IDX | N | - | Label for stages. Reject empty strings. |
| default_pct | INTEGER | - | N | - | Default pct for stages. |

### `stage_events`
_Pipeline records for stage events keyed by stable UUID. Module: M04 Pipeline. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| opportunity_id | UUID | FK→opportunities; IDX | N | - | Opportunity id for stage events. Must resolve in the current workspace. |
| stage_id | UUID | FK→stages; IDX | N | - | Stage id for stage events. Must resolve in the current workspace. |
| entered | TIMESTAMPTZ | - | N | - | Entered for stage events. Use UTC. |

### `losses`
_Pipeline records for losses keyed by stable UUID. Module: M04 Pipeline. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| opportunity_id | UUID | FK→opportunities; IDX | N | - | Opportunity id for losses. Must resolve in the current workspace. |
| reason | VARCHAR(255) | - | N | - | Reason for losses. Reject empty strings. |
| competitor | VARCHAR(255) | - | N | - | Competitor for losses. Reject empty strings. |

### `stakeholders`
_Pipeline records for stakeholders keyed by stable UUID. Module: M04 Pipeline. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| opportunity_id | UUID | FK→opportunities; IDX | N | - | Opportunity id for stakeholders. Must resolve in the current workspace. |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for stakeholders. Must resolve in the current workspace. |
| influence | VARCHAR(255) | - | N | - | Influence for stakeholders. Reject empty strings. |

## Status transitions

| Document table | Module | Allowed transitions |
|---|---|---|
| opportunities | M04 Pipeline | open → won; open → lost |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-OPP-001 | GET | /api/v1/opportunities | List opportunities (paged, filtered, sorted, scoped). | opp.opportunities:V | Query: page, page_size, sort, filter, q → 200 Page[OpportunitieListItem]; 401/403/422. Idempotency-Key. |
| API-OPP-002 | POST | /api/v1/opportunities | Create opportunities (draft for documents). | opp.opportunities:C | OpportunitieCreate → 201 OpportunitieRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-OPP-003 | GET | /api/v1/opportunities/{id} | Get one opportunities with lines and links. | opp.opportunities:V | → 200 OpportunitieRead; 404. Idempotency-Key. |
| API-OPP-004 | PATCH | /api/v1/opportunities/{id} | Update opportunities (draft/editable fields only). | opp.opportunities:U | OpportunitieUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-OPP-005 | POST | /api/v1/opportunities/{id}/forecast | Weight open opportunities by probability divided by 100 and exclude closed deals. | opp.opportunities:V | ForecastRequest (row_version, parameters) → 200 OpportunitieRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-OPP-006 | POST | /api/v1/opportunities/{id}/win | Require the accepted current quote and matching account before marking a deal won. | opp.opportunities:U | WinRequest (row_version, parameters) → 200 OpportunitieRead; 409 INVALID_STATE / STALE_REVISION, 422. Idempotency-Key. |
| API-OPP-007 | POST | /api/v1/opportunities/{id}/lose | Lose action on opportunities. | opp.opportunities:U | LoseRequest (row_version, reason) → 200 OpportunitieRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-OPP-008 | GET | /api/v1/opportunities/{id}/history | Read-only view "history" of opportunities. | opp.opportunities:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-OPP-009 | GET | /api/v1/stages | List stages (paged, filtered, sorted, scoped). | opp.stages:V | Query: page, page_size, sort, filter, q → 200 Page[StageListItem]; 401/403/422. Idempotency-Key. |
| API-OPP-010 | POST | /api/v1/stages | Create stages (draft for documents). | opp.stages:C | StageCreate → 201 StageRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-OPP-011 | GET | /api/v1/stages/{id} | Get one stages with lines and links. | opp.stages:V | → 200 StageRead; 404. Idempotency-Key. |
| API-OPP-012 | PATCH | /api/v1/stages/{id} | Update stages (draft/editable fields only). | opp.stages:U | StageUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-OPP-013 | GET | /api/v1/stages/{id}/history | Read-only view "history" of stages. | opp.stages:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-OPP-014 | GET | /api/v1/stage-events | List stage events (paged, filtered, sorted, scoped). | opp.stage_events:V | Query: page, page_size, sort, filter, q → 200 Page[StageEventListItem]; 401/403/422. Idempotency-Key. |
| API-OPP-015 | GET | /api/v1/stage-events/{id} | Get one stage events with lines and links. | opp.stage_events:V | → 200 StageEventRead; 404. Idempotency-Key. |
| API-OPP-016 | GET | /api/v1/losses | List losses (paged, filtered, sorted, scoped). | opp.losses:V | Query: page, page_size, sort, filter, q → 200 Page[LosseListItem]; 401/403/422. Idempotency-Key. |
| API-OPP-017 | POST | /api/v1/losses | Create losses (draft for documents). | opp.losses:C | LosseCreate → 201 LosseRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-OPP-018 | GET | /api/v1/losses/{id} | Get one losses with lines and links. | opp.losses:V | → 200 LosseRead; 404. Idempotency-Key. |
| API-OPP-019 | PATCH | /api/v1/losses/{id} | Update losses (draft/editable fields only). | opp.losses:U | LosseUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-OPP-020 | GET | /api/v1/losses/{id}/history | Read-only view "history" of losses. | opp.losses:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-OPP-021 | GET | /api/v1/stakeholders | List stakeholders (paged, filtered, sorted, scoped). | opp.stakeholders:V | Query: page, page_size, sort, filter, q → 200 Page[StakeholderListItem]; 401/403/422. Idempotency-Key. |
| API-OPP-022 | POST | /api/v1/stakeholders | Create stakeholders (draft for documents). | opp.stakeholders:C | StakeholderCreate → 201 StakeholderRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-OPP-023 | GET | /api/v1/stakeholders/{id} | Get one stakeholders with lines and links. | opp.stakeholders:V | → 200 StakeholderRead; 404. Idempotency-Key. |
| API-OPP-024 | PATCH | /api/v1/stakeholders/{id} | Update stakeholders (draft/editable fields only). | opp.stakeholders:U | StakeholderUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-OPP-025 | GET | /api/v1/stakeholders/{id}/history | Read-only view "history" of stakeholders. | opp.stakeholders:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-OPP-01 | Pipeline > Opportunities | /opportunities | Create and edit opportunities within the current scope. | Filterable list and detail panel showing account id, contact id, owner id, stage id, amount, probability, close date. open → won; open → lost | Create and edit, forecast, win, lose | opp.opportunities: API-OPP-001–008 |
| UI-OPP-02 | Pipeline > Stages | /stages | Create and edit stages within the current scope. | Filterable list and detail panel showing label, default pct. | Create and edit | opp.stages: API-OPP-009–013 |
| UI-OPP-03 | Pipeline > Stage events | /stage-events | Inspect stage events within the current scope. | Filterable list and detail panel showing opportunity id, stage id, entered. | Inspect | opp.stage_events: API-OPP-014–015 |
| UI-OPP-04 | Pipeline > Losses | /losses | Create and edit losses within the current scope. | Filterable list and detail panel showing opportunity id, reason, competitor. | Create and edit | opp.losses: API-OPP-016–020 |
| UI-OPP-05 | Pipeline > Stakeholders | /stakeholders | Create and edit stakeholders within the current scope. | Filterable list and detail panel showing opportunity id, contact id, influence. | Create and edit | opp.stakeholders: API-OPP-021–025 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-037 | Pipeline • forecast | FR-037; BR-OPP-01 | USD 900 at 60% contributes USD 540 and a lost deal contributes zero. |
| AC-038 | Pipeline • win | FR-038; BR-OPP-02 | A superseded acceptance leaves one deal open with zero handoffs. |
| AC-039 | Opportunities integrity | FR-039 | Omitting account_id returns 422 and inserts zero rows. |
| AC-040 | Opportunities controls | FR-040 | An empty reason keeps one deal open. |
| AC-041 | Stages integrity | FR-041 | Omitting label returns 422 and inserts zero rows. |
| AC-042 | Stages controls | FR-042 | 101 percent is rejected. |
| AC-043 | Stage events integrity | FR-043 | An out-of-scope UUID returns 404 without any field values. |
| AC-044 | Stage events controls | FR-044 | Two changes produce two ordered events. |
| AC-045 | Losses integrity | FR-045 | Omitting opportunity_id returns 422 and inserts zero rows. |
| AC-046 | Losses controls | FR-046 | One USD 900 loss adds zero to forecast. |
| AC-047 | Stakeholders integrity | FR-047 | Omitting opportunity_id returns 422 and inserts zero rows. |
| AC-048 | Stakeholders controls | FR-048 | Two identical links produce one relationship. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-037 | Pipeline • forecast | 2 | BR-OPP-01 | opportunities | API-OPP-005 | UI-OPP-01 | AC-037 | AT-037 ; TS-022 |
| FR-038 | Pipeline • win | 2 | BR-OPP-02 | opportunities | API-OPP-006 | UI-OPP-01 | AC-038 | AT-038 ; TS-023 |
| FR-039 | Opportunities integrity | 2 | — | opportunities | API-OPP-002 | UI-OPP-01 | AC-039 | AT-039 |
| FR-040 | Opportunities controls | 2 | — | opportunities | API-OPP-001 | UI-OPP-01 | AC-040 | AT-040 |
| FR-041 | Stages integrity | 2 | — | stages | API-OPP-010 | UI-OPP-02 | AC-041 | AT-041 |
| FR-042 | Stages controls | 2 | — | stages | API-OPP-009 | UI-OPP-02 | AC-042 | AT-042 |
| FR-043 | Stage events integrity | 2 | — | stage_events | API-OPP-015 | UI-OPP-03 | AC-043 | AT-043 ; TS-026 |
| FR-044 | Stage events controls | 2 | — | stage_events | API-OPP-014 | UI-OPP-03 | AC-044 | AT-044 |
| FR-045 | Losses integrity | 2 | — | losses | API-OPP-017 | UI-OPP-04 | AC-045 | AT-045 |
| FR-046 | Losses controls | 2 | — | losses | API-OPP-016 | UI-OPP-04 | AC-046 | AT-046 |
| FR-047 | Stakeholders integrity | 2 | — | stakeholders | API-OPP-022 | UI-OPP-05 | AC-047 | AT-047 |
| FR-048 | Stakeholders controls | 2 | — | stakeholders | API-OPP-021 | UI-OPP-05 | AC-048 | AT-048 |
