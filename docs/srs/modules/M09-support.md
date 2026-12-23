# M09 Support — build brief

- **Required Capabilities:** Escalate unanswered cases at the configured elapsed deadline using public human replies only and Capture a resolution code and notify the requester once upon resolution
- **Depends on:** Identity and branch scope
- **Phase:** 4
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-097 | M | Support • escalate | The system shall escalate unanswered cases at the configured elapsed deadline using public human replies only. **Acceptance:** AC-097 (Section 22). **Trace:** Rules: BR-SUP-01; Tables: cases; API: API-SUP-005; UI: UI-SUP-01 |
| FR-098 | M | Support • resolve | The system shall capture a resolution code and notify the requester once upon resolution. **Acceptance:** AC-098 (Section 22). **Trace:** Rules: BR-SUP-02; Tables: cases; API: API-SUP-006; UI: UI-SUP-01 |
| FR-099 | M | Cases integrity | The system shall require contact id, queue id, priority, subject, first reply when creating cases and validate references before saving. **Acceptance:** AC-099 (Section 22). **Trace:** Tables: cases; API: API-SUP-002; UI: UI-SUP-01 |
| FR-100 | M | Cases controls | The system shall reopen a resolved case without losing its earlier replies. **Acceptance:** AC-100 (Section 22). **Trace:** Tables: cases; API: API-SUP-001; UI: UI-SUP-01 |
| FR-101 | M | Queues integrity | The system shall require label, owner id when creating queues and validate references before saving. **Acceptance:** AC-101 (Section 22). **Trace:** Tables: queues; API: API-SUP-011; UI: UI-SUP-02 |
| FR-102 | M | Queues controls | The system shall route only to an active queue owner. **Acceptance:** AC-102 (Section 22). **Trace:** Tables: queues; API: API-SUP-010; UI: UI-SUP-02 |
| FR-103 | M | Targets integrity | The system shall require queue id, priority, minutes when creating targets and validate references before saving. **Acceptance:** AC-103 (Section 22). **Trace:** Tables: targets; API: API-SUP-016; UI: UI-SUP-03 |
| FR-104 | M | Targets controls | The system shall reject nonpositive response intervals. **Acceptance:** AC-104 (Section 22). **Trace:** Tables: targets; API: API-SUP-015; UI: UI-SUP-03 |
| FR-105 | M | Replies integrity | The system shall require case id, author id, message, visibility when creating replies and validate references before saving. **Acceptance:** AC-105 (Section 22). **Trace:** Tables: replies; API: API-SUP-021; UI: UI-SUP-04 |
| FR-106 | M | Replies controls | The system shall exclude private messages from customer threads. **Acceptance:** AC-106 (Section 22). **Trace:** Tables: replies; API: API-SUP-020; UI: UI-SUP-04 |
| FR-107 | M | Escalations integrity | The system shall return case id, due at, level only to authorized readers of escalations. **Acceptance:** AC-107 (Section 22). **Trace:** Tables: escalations; API: API-SUP-024; UI: UI-SUP-05 |
| FR-108 | M | Escalations controls | The system shall emit one escalation per case and level. **Acceptance:** AC-108 (Section 22). **Trace:** Tables: escalations; API: API-SUP-023; UI: UI-SUP-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-SUP-01 | Support • escalate | Escalate unanswered cases at the configured elapsed deadline using public human replies only. | A 09:00 case with a 60 minute target and a private note escalates at 10:00. Record exceptions for Agent review. |
| BR-SUP-02 | Support • resolve | Capture a resolution code and notify the requester once upon resolution. | Retrying resolution twice produces one customer notification. Record exceptions for Agent review. |

## Database tables

### `cases`
_Support records for cases keyed by stable UUID. Module: M09 Support. Kind: doc. Status transitions: Appendix H._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": id (UUID PK), tenant_id (RLS), branch_id (FK→branches), doc_no (UQ per tenant), doc_date, status (CHECK per Appendix H), currency_code, exchange_rate NUMERIC(18,8), submitted/approved/completed/cancelled by and at, cancel_reason, notes, created_at/by, updated_at/by, row_version; IDX(tenant_id, branch_id, status, doc_date). |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for cases. Must resolve in the current workspace. |
| queue_id | UUID | FK→queues; IDX | N | - | Queue id for cases. Must resolve in the current workspace. |
| priority | VARCHAR(255) | - | N | - | Priority for cases. Reject empty strings. |
| subject | VARCHAR(255) | - | N | - | Subject for cases. Reject empty strings. |
| first_reply | TIMESTAMPTZ | - | Y | - | First reply for cases. Use UTC. |

### `queues`
_Support records for queues keyed by stable UUID. Module: M09 Support. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| label | VARCHAR(255) | IDX | N | - | Label for queues. Reject empty strings. |
| owner_id | UUID | FK→users; IDX | N | - | Owner id for queues. Must resolve in the current workspace. |

### `targets`
_Support records for targets keyed by stable UUID. Module: M09 Support. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| queue_id | UUID | FK→queues; IDX | N | - | Queue id for targets. Must resolve in the current workspace. |
| priority | VARCHAR(255) | - | N | - | Priority for targets. Reject empty strings. |
| minutes | INTEGER | - | N | - | Minutes for targets. |

### `replies`
_Support records for replies keyed by stable UUID. Module: M09 Support. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| case_id | UUID | FK→cases; IDX | N | - | Case id for replies. Must resolve in the current workspace. |
| author_id | UUID | FK→users; IDX | N | - | Author id for replies. Must resolve in the current workspace. |
| message | VARCHAR(255) | - | N | - | Message for replies. Reject empty strings. |
| visibility | VARCHAR(255) | - | N | - | Visibility for replies. Reject empty strings. |

### `escalations`
_Support records for escalations keyed by stable UUID. Module: M09 Support. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| case_id | UUID | FK→cases; IDX | N | - | Case id for escalations. Must resolve in the current workspace. |
| due_at | TIMESTAMPTZ | - | N | - | Due at for escalations. Use UTC. |
| level | INTEGER | - | N | - | Level for escalations. |

## Status transitions

| Document table | Module | Allowed transitions |
|---|---|---|
| cases | M09 Support | open → resolved → closed; resolved → open |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-SUP-001 | GET | /api/v1/cases | List cases (paged, filtered, sorted, scoped). | sup.cases:V | Query: page, page_size, sort, filter, q → 200 Page[CaseListItem]; 401/403/422. Idempotency-Key. |
| API-SUP-002 | POST | /api/v1/cases | Create cases (draft for documents). | sup.cases:C | CaseCreate → 201 CaseRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-SUP-003 | GET | /api/v1/cases/{id} | Get one cases with lines and links. | sup.cases:V | → 200 CaseRead; 404. Idempotency-Key. |
| API-SUP-004 | PATCH | /api/v1/cases/{id} | Update cases (draft/editable fields only). | sup.cases:U | CaseUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-SUP-005 | POST | /api/v1/cases/{id}/escalate | Escalate unanswered cases at the configured elapsed deadline using public human replies only. | sup.cases:U | EscalateRequest (row_version, parameters) → 200 CaseRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUP-006 | POST | /api/v1/cases/{id}/resolve | Capture a resolution code and notify the requester once upon resolution. | sup.cases:U | ResolveRequest (row_version, parameters) → 200 CaseRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUP-007 | POST | /api/v1/cases/{id}/close | Close action on cases. | sup.cases:U | CloseRequest (row_version, parameters) → 200 CaseRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUP-008 | POST | /api/v1/cases/{id}/reopen | Reopen action on cases. | sup.cases:U | ReopenRequest (row_version, reason) → 200 CaseRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-SUP-009 | GET | /api/v1/cases/{id}/history | Read-only view "history" of cases. | sup.cases:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-SUP-010 | GET | /api/v1/queues | List queues (paged, filtered, sorted, scoped). | sup.queues:V | Query: page, page_size, sort, filter, q → 200 Page[QueueListItem]; 401/403/422. Idempotency-Key. |
| API-SUP-011 | POST | /api/v1/queues | Create queues (draft for documents). | sup.queues:C | QueueCreate → 201 QueueRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-SUP-012 | GET | /api/v1/queues/{id} | Get one queues with lines and links. | sup.queues:V | → 200 QueueRead; 404. Idempotency-Key. |
| API-SUP-013 | PATCH | /api/v1/queues/{id} | Update queues (draft/editable fields only). | sup.queues:U | QueueUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-SUP-014 | GET | /api/v1/queues/{id}/history | Read-only view "history" of queues. | sup.queues:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-SUP-015 | GET | /api/v1/targets | List targets (paged, filtered, sorted, scoped). | sup.targets:V | Query: page, page_size, sort, filter, q → 200 Page[TargetListItem]; 401/403/422. Idempotency-Key. |
| API-SUP-016 | POST | /api/v1/targets | Create targets (draft for documents). | sup.targets:C | TargetCreate → 201 TargetRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-SUP-017 | GET | /api/v1/targets/{id} | Get one targets with lines and links. | sup.targets:V | → 200 TargetRead; 404. Idempotency-Key. |
| API-SUP-018 | PATCH | /api/v1/targets/{id} | Update targets (draft/editable fields only). | sup.targets:U | TargetUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-SUP-019 | GET | /api/v1/targets/{id}/history | Read-only view "history" of targets. | sup.targets:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-SUP-020 | GET | /api/v1/replies | List replies (paged, filtered, sorted, scoped). | sup.replies:V | Query: page, page_size, sort, filter, q → 200 Page[ReplieListItem]; 401/403/422. Idempotency-Key. |
| API-SUP-021 | POST | /api/v1/replies | Create replies (draft for documents). | sup.replies:C | ReplieCreate → 201 ReplieRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-SUP-022 | GET | /api/v1/replies/{id} | Get one replies with lines and links. | sup.replies:V | → 200 ReplieRead; 404. Idempotency-Key. |
| API-SUP-023 | GET | /api/v1/escalations | List escalations (paged, filtered, sorted, scoped). | sup.escalations:V | Query: page, page_size, sort, filter, q → 200 Page[EscalationListItem]; 401/403/422. Idempotency-Key. |
| API-SUP-024 | GET | /api/v1/escalations/{id} | Get one escalations with lines and links. | sup.escalations:V | → 200 EscalationRead; 404. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-SUP-01 | Support > Cases | /cases | Create and edit cases within the current scope. | Filterable list and detail panel showing contact id, queue id, priority, subject, first reply. open → resolved → closed; resolved → open | Create and edit, escalate, resolve, close, reopen | sup.cases: API-SUP-001–009 |
| UI-SUP-02 | Support > Queues | /queues | Create and edit queues within the current scope. | Filterable list and detail panel showing label, owner id. | Create and edit | sup.queues: API-SUP-010–014 |
| UI-SUP-03 | Support > Targets | /targets | Create and edit targets within the current scope. | Filterable list and detail panel showing queue id, priority, minutes. | Create and edit | sup.targets: API-SUP-015–019 |
| UI-SUP-04 | Support > Replies | /replies | Create replies within the current scope. | Filterable list and detail panel showing case id, author id, message, visibility. | Create | sup.replies: API-SUP-020–022 |
| UI-SUP-05 | Support > Escalations | /escalations | Inspect escalations within the current scope. | Filterable list and detail panel showing case id, due at, level. | Inspect | sup.escalations: API-SUP-023–024 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-097 | Support • escalate | FR-097; BR-SUP-01 | A 09:00 case with a 60 minute target and a private note escalates at 10:00. |
| AC-098 | Support • resolve | FR-098; BR-SUP-02 | Retrying resolution twice produces one customer notification. |
| AC-099 | Cases integrity | FR-099 | Omitting contact_id returns 422 and inserts zero rows. |
| AC-100 | Cases controls | FR-100 | Two historic messages remain visible after reopening. |
| AC-101 | Queues integrity | FR-101 | Omitting label returns 422 and inserts zero rows. |
| AC-102 | Queues controls | FR-102 | An unavailable owner leaves one visible unassigned case. |
| AC-103 | Targets integrity | FR-103 | Omitting queue_id returns 422 and inserts zero rows. |
| AC-104 | Targets controls | FR-104 | Zero minutes fails validation. |
| AC-105 | Replies integrity | FR-105 | Omitting case_id returns 422 and inserts zero rows. |
| AC-106 | Replies controls | FR-106 | Of two private and one public entry only one is delivered. |
| AC-107 | Escalations integrity | FR-107 | An out-of-scope UUID returns 404 without any field values. |
| AC-108 | Escalations controls | FR-108 | Two checks at level 1 create one escalation. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-097 | Support • escalate | 4 | BR-SUP-01 | cases | API-SUP-005 | UI-SUP-01 | AC-097 | AT-097 ; TS-057 |
| FR-098 | Support • resolve | 4 | BR-SUP-02 | cases | API-SUP-006 | UI-SUP-01 | AC-098 | AT-098 ; TS-058 |
| FR-099 | Cases integrity | 4 | — | cases | API-SUP-002 | UI-SUP-01 | AC-099 | AT-099 |
| FR-100 | Cases controls | 4 | — | cases | API-SUP-001 | UI-SUP-01 | AC-100 | AT-100 |
| FR-101 | Queues integrity | 4 | — | queues | API-SUP-011 | UI-SUP-02 | AC-101 | AT-101 |
| FR-102 | Queues controls | 4 | — | queues | API-SUP-010 | UI-SUP-02 | AC-102 | AT-102 |
| FR-103 | Targets integrity | 4 | — | targets | API-SUP-016 | UI-SUP-03 | AC-103 | AT-103 |
| FR-104 | Targets controls | 4 | — | targets | API-SUP-015 | UI-SUP-03 | AC-104 | AT-104 |
| FR-105 | Replies integrity | 4 | — | replies | API-SUP-021 | UI-SUP-04 | AC-105 | AT-105 |
| FR-106 | Replies controls | 4 | — | replies | API-SUP-020 | UI-SUP-04 | AC-106 | AT-106 |
| FR-107 | Escalations integrity | 4 | — | escalations | API-SUP-024 | UI-SUP-05 | AC-107 | AT-107 ; TS-063 |
| FR-108 | Escalations controls | 4 | — | escalations | API-SUP-023 | UI-SUP-05 | AC-108 | AT-108 |
