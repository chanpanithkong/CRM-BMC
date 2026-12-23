# M10 Renewals — build brief

- **Required Capabilities:** Create one renewal opportunity per agreement and expiry cycle at the configured lead time and Activate an agreement only against a won opportunity and a valid date range
- **Depends on:** Identity and branch scope
- **Phase:** 4
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-109 | M | Renewals • renew | The system shall create one renewal opportunity per agreement and expiry cycle at the configured lead time. **Acceptance:** AC-109 (Section 22). **Trace:** Rules: BR-REN-01; Tables: agreements; API: API-REN-005; UI: UI-REN-01 |
| FR-110 | M | Renewals • activate | The system shall activate an agreement only against a won opportunity and a valid date range. **Acceptance:** AC-110 (Section 22). **Trace:** Rules: BR-REN-02; Tables: agreements; API: API-REN-006; UI: UI-REN-01 |
| FR-111 | M | Agreements integrity | The system shall require opportunity id, starts, ends, annual amount when creating agreements and validate references before saving. **Acceptance:** AC-111 (Section 22). **Trace:** Tables: agreements; API: API-REN-002; UI: UI-REN-01 |
| FR-112 | M | Agreements controls | The system shall preserve annual value independently from opportunity probability. **Acceptance:** AC-112 (Section 22). **Trace:** Tables: agreements; API: API-REN-001; UI: UI-REN-01 |
| FR-113 | M | Milestones integrity | The system shall require agreement id, due on, owner id when creating milestones and validate references before saving. **Acceptance:** AC-113 (Section 22). **Trace:** Tables: milestones; API: API-REN-009; UI: UI-REN-02 |
| FR-114 | M | Milestones controls | The system shall notify the assigned owner at the milestone deadline. **Acceptance:** AC-114 (Section 22). **Trace:** Tables: milestones; API: API-REN-008; UI: UI-REN-02 |
| FR-115 | M | Renewals integrity | The system shall return agreement id, opportunity id, cycle only to authorized readers of renewals. **Acceptance:** AC-115 (Section 22). **Trace:** Tables: renewals; API: API-REN-014; UI: UI-REN-03 |
| FR-116 | M | Renewals controls | The system shall link each generated deal to the expiring agreement. **Acceptance:** AC-116 (Section 22). **Trace:** Tables: renewals; API: API-REN-013; UI: UI-REN-03 |
| FR-117 | M | Surveys integrity | The system shall require agreement id, rating, comment when creating surveys and validate references before saving. **Acceptance:** AC-117 (Section 22). **Trace:** Tables: surveys; API: API-REN-017; UI: UI-REN-04 |
| FR-118 | M | Surveys controls | The system shall validate satisfaction ratings on entry. **Acceptance:** AC-118 (Section 22). **Trace:** Tables: surveys; API: API-REN-016; UI: UI-REN-04 |
| FR-119 | M | Handoffs integrity | The system shall return agreement id, agent id, acknowledged only to authorized readers of handoffs. **Acceptance:** AC-119 (Section 22). **Trace:** Tables: handoffs; API: API-REN-022; UI: UI-REN-05 |
| FR-120 | M | Handoffs controls | The system shall record onboarding acknowledgement by assigned agent. **Acceptance:** AC-120 (Section 22). **Trace:** Tables: handoffs; API: API-REN-021; UI: UI-REN-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-REN-01 | Renewals • renew | Create one renewal opportunity per agreement and expiry cycle at the configured lead time. | A 31 January 2027 expiry with 30 days notice creates one deal on 1 January 2027. Record exceptions for Seller review. |
| BR-REN-02 | Renewals • activate | Activate an agreement only against a won opportunity and a valid date range. | An end date one day before start produces zero active agreements. Record exceptions for Seller review. |

## Database tables

### `agreements`
_Renewals records for agreements keyed by stable UUID. Module: M10 Renewals. Kind: doc. Status transitions: Appendix H._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": id (UUID PK), tenant_id (RLS), branch_id (FK→branches), doc_no (UQ per tenant), doc_date, status (CHECK per Appendix H), currency_code, exchange_rate NUMERIC(18,8), submitted/approved/completed/cancelled by and at, cancel_reason, notes, created_at/by, updated_at/by, row_version; IDX(tenant_id, branch_id, status, doc_date). |
| opportunity_id | UUID | FK→opportunities; IDX | N | - | Opportunity id for agreements. Must resolve in the current workspace. |
| starts | DATE | - | N | - | Starts for agreements. |
| ends | DATE | - | N | - | Ends for agreements. |
| annual_amount | NUMERIC(18,4) | - | N | - | Annual amount for agreements. |

### `milestones`
_Renewals records for milestones keyed by stable UUID. Module: M10 Renewals. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| agreement_id | UUID | FK→agreements; IDX | N | - | Agreement id for milestones. Must resolve in the current workspace. |
| due_on | DATE | - | N | - | Due on for milestones. |
| owner_id | UUID | FK→users; IDX | N | - | Owner id for milestones. Must resolve in the current workspace. |

### `renewals`
_Renewals records for renewals keyed by stable UUID. Module: M10 Renewals. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| agreement_id | UUID | FK→agreements; IDX | N | - | Agreement id for renewals. Must resolve in the current workspace. |
| opportunity_id | UUID | FK→opportunities; IDX | N | - | Opportunity id for renewals. Must resolve in the current workspace. |
| cycle | DATE | - | N | - | Cycle for renewals. |

### `surveys`
_Renewals records for surveys keyed by stable UUID. Module: M10 Renewals. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| agreement_id | UUID | FK→agreements; IDX | N | - | Agreement id for surveys. Must resolve in the current workspace. |
| rating | INTEGER | - | N | - | Rating for surveys. |
| comment | VARCHAR(255) | - | N | - | Comment for surveys. Reject empty strings. |

### `handoffs`
_Renewals records for handoffs keyed by stable UUID. Module: M10 Renewals. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| agreement_id | UUID | FK→agreements; IDX | N | - | Agreement id for handoffs. Must resolve in the current workspace. |
| agent_id | UUID | FK→users; IDX | N | - | Agent id for handoffs. Must resolve in the current workspace. |
| acknowledged | BOOLEAN | - | N | - | Acknowledged for handoffs. |

## Status transitions

| Document table | Module | Allowed transitions |
|---|---|---|
| agreements | M10 Renewals | draft → active → expired |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-REN-001 | GET | /api/v1/agreements | List agreements (paged, filtered, sorted, scoped). | ren.agreements:V | Query: page, page_size, sort, filter, q → 200 Page[AgreementListItem]; 401/403/422. Idempotency-Key. |
| API-REN-002 | POST | /api/v1/agreements | Create agreements (draft for documents). | ren.agreements:C | AgreementCreate → 201 AgreementRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-REN-003 | GET | /api/v1/agreements/{id} | Get one agreements with lines and links. | ren.agreements:V | → 200 AgreementRead; 404. Idempotency-Key. |
| API-REN-004 | PATCH | /api/v1/agreements/{id} | Update agreements (draft/editable fields only). | ren.agreements:U | AgreementUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-REN-005 | POST | /api/v1/agreements/{id}/renew | Create one renewal opportunity per agreement and expiry cycle at the configured lead time. | ren.agreements:U | RenewRequest (row_version, parameters) → 200 AgreementRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-REN-006 | POST | /api/v1/agreements/{id}/activate | Activate an agreement only against a won opportunity and a valid date range. | ren.agreements:U | ActivateRequest (row_version, parameters) → 200 AgreementRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-REN-007 | GET | /api/v1/agreements/{id}/history | Read-only view "history" of agreements. | ren.agreements:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-REN-008 | GET | /api/v1/milestones | List milestones (paged, filtered, sorted, scoped). | ren.milestones:V | Query: page, page_size, sort, filter, q → 200 Page[MilestoneListItem]; 401/403/422. Idempotency-Key. |
| API-REN-009 | POST | /api/v1/milestones | Create milestones (draft for documents). | ren.milestones:C | MilestoneCreate → 201 MilestoneRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-REN-010 | GET | /api/v1/milestones/{id} | Get one milestones with lines and links. | ren.milestones:V | → 200 MilestoneRead; 404. Idempotency-Key. |
| API-REN-011 | PATCH | /api/v1/milestones/{id} | Update milestones (draft/editable fields only). | ren.milestones:U | MilestoneUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-REN-012 | GET | /api/v1/milestones/{id}/history | Read-only view "history" of milestones. | ren.milestones:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-REN-013 | GET | /api/v1/renewals | List renewals (paged, filtered, sorted, scoped). | ren.renewals:V | Query: page, page_size, sort, filter, q → 200 Page[RenewalListItem]; 401/403/422. Idempotency-Key. |
| API-REN-014 | GET | /api/v1/renewals/{id} | Get one renewals with lines and links. | ren.renewals:V | → 200 RenewalRead; 404. Idempotency-Key. |
| API-REN-015 | GET | /api/v1/renewals/{id}/history | Read-only view "history" of renewals. | ren.renewals:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-REN-016 | GET | /api/v1/surveys | List surveys (paged, filtered, sorted, scoped). | ren.surveys:V | Query: page, page_size, sort, filter, q → 200 Page[SurveyListItem]; 401/403/422. Idempotency-Key. |
| API-REN-017 | POST | /api/v1/surveys | Create surveys (draft for documents). | ren.surveys:C | SurveyCreate → 201 SurveyRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-REN-018 | GET | /api/v1/surveys/{id} | Get one surveys with lines and links. | ren.surveys:V | → 200 SurveyRead; 404. Idempotency-Key. |
| API-REN-019 | PATCH | /api/v1/surveys/{id} | Update surveys (draft/editable fields only). | ren.surveys:U | SurveyUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-REN-020 | GET | /api/v1/surveys/{id}/history | Read-only view "history" of surveys. | ren.surveys:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-REN-021 | GET | /api/v1/handoffs | List handoffs (paged, filtered, sorted, scoped). | ren.handoffs:V | Query: page, page_size, sort, filter, q → 200 Page[HandoffListItem]; 401/403/422. Idempotency-Key. |
| API-REN-022 | GET | /api/v1/handoffs/{id} | Get one handoffs with lines and links. | ren.handoffs:V | → 200 HandoffRead; 404. Idempotency-Key. |
| API-REN-023 | GET | /api/v1/handoffs/{id}/history | Read-only view "history" of handoffs. | ren.handoffs:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-REN-01 | Renewals > Agreements | /agreements | Create and edit agreements within the current scope. | Filterable list and detail panel showing opportunity id, starts, ends, annual amount. draft → active → expired | Create and edit, renew, activate | ren.agreements: API-REN-001–007 |
| UI-REN-02 | Renewals > Milestones | /milestones | Create and edit milestones within the current scope. | Filterable list and detail panel showing agreement id, due on, owner id. | Create and edit | ren.milestones: API-REN-008–012 |
| UI-REN-03 | Renewals > Renewals | /renewals | Inspect renewals within the current scope. | Filterable list and detail panel showing agreement id, opportunity id, cycle. | Inspect | ren.renewals: API-REN-013–015 |
| UI-REN-04 | Renewals > Surveys | /surveys | Create and edit surveys within the current scope. | Filterable list and detail panel showing agreement id, rating, comment. | Create and edit | ren.surveys: API-REN-016–020 |
| UI-REN-05 | Renewals > Handoffs | /handoffs | Inspect handoffs within the current scope. | Filterable list and detail panel showing agreement id, agent id, acknowledged. | Inspect | ren.handoffs: API-REN-021–023 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-109 | Renewals • renew | FR-109; BR-REN-01 | A 31 January 2027 expiry with 30 days notice creates one deal on 1 January 2027. |
| AC-110 | Renewals • activate | FR-110; BR-REN-02 | An end date one day before start produces zero active agreements. |
| AC-111 | Agreements integrity | FR-111 | Omitting opportunity_id returns 422 and inserts zero rows. |
| AC-112 | Agreements controls | FR-112 | A USD 900 agreement remains 900 after forecast recalculation. |
| AC-113 | Milestones integrity | FR-113 | Omitting agreement_id returns 422 and inserts zero rows. |
| AC-114 | Milestones controls | FR-114 | Two retries result in one notification. |
| AC-115 | Renewals integrity | FR-115 | An out-of-scope UUID returns 404 without any field values. |
| AC-116 | Renewals controls | FR-116 | One renewal references one parent. |
| AC-117 | Surveys integrity | FR-117 | Omitting agreement_id returns 422 and inserts zero rows. |
| AC-118 | Surveys controls | FR-118 | Six on a five point scale is rejected. |
| AC-119 | Handoffs integrity | FR-119 | An out-of-scope UUID returns 404 without any field values. |
| AC-120 | Handoffs controls | FR-120 | A second acknowledgement creates zero extra handoffs. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-109 | Renewals • renew | 4 | BR-REN-01 | agreements | API-REN-005 | UI-REN-01 | AC-109 | AT-109 ; TS-064 |
| FR-110 | Renewals • activate | 4 | BR-REN-02 | agreements | API-REN-006 | UI-REN-01 | AC-110 | AT-110 ; TS-065 |
| FR-111 | Agreements integrity | 4 | — | agreements | API-REN-002 | UI-REN-01 | AC-111 | AT-111 |
| FR-112 | Agreements controls | 4 | — | agreements | API-REN-001 | UI-REN-01 | AC-112 | AT-112 |
| FR-113 | Milestones integrity | 4 | — | milestones | API-REN-009 | UI-REN-02 | AC-113 | AT-113 |
| FR-114 | Milestones controls | 4 | — | milestones | API-REN-008 | UI-REN-02 | AC-114 | AT-114 |
| FR-115 | Renewals integrity | 4 | — | renewals | API-REN-014 | UI-REN-03 | AC-115 | AT-115 ; TS-068 |
| FR-116 | Renewals controls | 4 | — | renewals | API-REN-013 | UI-REN-03 | AC-116 | AT-116 |
| FR-117 | Surveys integrity | 4 | — | surveys | API-REN-017 | UI-REN-04 | AC-117 | AT-117 |
| FR-118 | Surveys controls | 4 | — | surveys | API-REN-016 | UI-REN-04 | AC-118 | AT-118 |
| FR-119 | Handoffs integrity | 4 | — | handoffs | API-REN-022 | UI-REN-05 | AC-119 | AT-119 ; TS-070 |
| FR-120 | Handoffs controls | 4 | — | handoffs | API-REN-021 | UI-REN-05 | AC-120 | AT-120 |
