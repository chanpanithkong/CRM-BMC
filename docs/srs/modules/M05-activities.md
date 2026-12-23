# M05 Activities — build brief

- **Required Capabilities:** Complete a task only once and cancel unsent reminders in the same commit and Move future reminder times by the same interval as the task due date
- **Depends on:** Identity and branch scope
- **Phase:** 2
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-049 | M | Activities • complete | The system shall complete a task only once and cancel unsent reminders in the same commit. **Acceptance:** AC-049 (Section 22). **Trace:** Rules: BR-ACT-01; Tables: tasks; API: API-ACT-005; UI: UI-ACT-01 |
| FR-050 | M | Activities • reschedule | The system shall move future reminder times by the same interval as the task due date. **Acceptance:** AC-050 (Section 22). **Trace:** Rules: BR-ACT-02; Tables: tasks; API: API-ACT-006; UI: UI-ACT-01 |
| FR-051 | M | Tasks integrity | The system shall require owner id, contact id, subject, due when creating tasks and validate references before saving. **Acceptance:** AC-051 (Section 22). **Trace:** Tables: tasks; API: API-ACT-002; UI: UI-ACT-01 |
| FR-052 | M | Tasks controls | The system shall sort open tasks by due time within the owner queue. **Acceptance:** AC-052 (Section 22). **Trace:** Tables: tasks; API: API-ACT-001; UI: UI-ACT-01 |
| FR-053 | M | Calls integrity | The system shall require contact id, duration seconds, outcome when creating calls and validate references before saving. **Acceptance:** AC-053 (Section 22). **Trace:** Tables: calls; API: API-ACT-009; UI: UI-ACT-02 |
| FR-054 | M | Calls controls | The system shall reject negative call durations. **Acceptance:** AC-054 (Section 22). **Trace:** Tables: calls; API: API-ACT-008; UI: UI-ACT-02 |
| FR-055 | M | Meetings integrity | The system shall require contact id, starts, ends when creating meetings and validate references before saving. **Acceptance:** AC-055 (Section 22). **Trace:** Tables: meetings; API: API-ACT-012; UI: UI-ACT-03 |
| FR-056 | M | Meetings controls | The system shall require a positive meeting interval. **Acceptance:** AC-056 (Section 22). **Trace:** Tables: meetings; API: API-ACT-011; UI: UI-ACT-03 |
| FR-057 | M | Reminders integrity | The system shall require task id, fire at, recipient id when creating reminders and validate references before saving. **Acceptance:** AC-057 (Section 22). **Trace:** Tables: reminders; API: API-ACT-017; UI: UI-ACT-04 |
| FR-058 | M | Reminders controls | The system shall deduplicate reminder dispatch by task, time and recipient. **Acceptance:** AC-058 (Section 22). **Trace:** Tables: reminders; API: API-ACT-016; UI: UI-ACT-04 |
| FR-059 | M | Notes integrity | The system shall require contact id, body, visibility when creating notes and validate references before saving. **Acceptance:** AC-059 (Section 22). **Trace:** Tables: notes; API: API-ACT-022; UI: UI-ACT-05 |
| FR-060 | M | Notes controls | The system shall hide internal notes from external correspondence. **Acceptance:** AC-060 (Section 22). **Trace:** Tables: notes; API: API-ACT-021; UI: UI-ACT-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-ACT-01 | Activities • complete | Complete a task only once and cancel unsent reminders in the same commit. | Two pending reminders become inactive and no second completion event appears. Record exceptions for Seller review. |
| BR-ACT-02 | Activities • reschedule | Move future reminder times by the same interval as the task due date. | Moving 10:00 to 11:30 moves a 09:45 reminder to 11:15. Record exceptions for Seller review. |

## Database tables

### `tasks`
_Activities records for tasks keyed by stable UUID. Module: M05 Activities. Kind: doc. Status transitions: Appendix H._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": id (UUID PK), tenant_id (RLS), branch_id (FK→branches), doc_no (UQ per tenant), doc_date, status (CHECK per Appendix H), currency_code, exchange_rate NUMERIC(18,8), submitted/approved/completed/cancelled by and at, cancel_reason, notes, created_at/by, updated_at/by, row_version; IDX(tenant_id, branch_id, status, doc_date). |
| owner_id | UUID | FK→users; IDX | N | - | Owner id for tasks. Must resolve in the current workspace. |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for tasks. Must resolve in the current workspace. |
| subject | VARCHAR(255) | - | N | - | Subject for tasks. Reject empty strings. |
| due | TIMESTAMPTZ | - | N | - | Due for tasks. Use UTC. |

### `calls`
_Activities records for calls keyed by stable UUID. Module: M05 Activities. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for calls. Must resolve in the current workspace. |
| duration_seconds | INTEGER | - | N | - | Duration seconds for calls. |
| outcome | VARCHAR(255) | - | N | - | Outcome for calls. Reject empty strings. |

### `meetings`
_Activities records for meetings keyed by stable UUID. Module: M05 Activities. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for meetings. Must resolve in the current workspace. |
| starts | TIMESTAMPTZ | - | N | - | Starts for meetings. Use UTC. |
| ends | TIMESTAMPTZ | - | N | - | Ends for meetings. Use UTC. |

### `reminders`
_Activities records for reminders keyed by stable UUID. Module: M05 Activities. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| task_id | UUID | FK→tasks; IDX | N | - | Task id for reminders. Must resolve in the current workspace. |
| fire_at | TIMESTAMPTZ | - | N | - | Fire at for reminders. Use UTC. |
| recipient_id | UUID | FK→users; IDX | N | - | Recipient id for reminders. Must resolve in the current workspace. |

### `notes`
_Activities records for notes keyed by stable UUID. Module: M05 Activities. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for notes. Must resolve in the current workspace. |
| body | VARCHAR(255) | - | N | - | Body for notes. Reject empty strings. |
| visibility | VARCHAR(255) | - | N | - | Visibility for notes. Reject empty strings. |

## Status transitions

| Document table | Module | Allowed transitions |
|---|---|---|
| tasks | M05 Activities | open → completed |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-ACT-001 | GET | /api/v1/tasks | List tasks (paged, filtered, sorted, scoped). | act.tasks:V | Query: page, page_size, sort, filter, q → 200 Page[TaskListItem]; 401/403/422. Idempotency-Key. |
| API-ACT-002 | POST | /api/v1/tasks | Create tasks (draft for documents). | act.tasks:C | TaskCreate → 201 TaskRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-ACT-003 | GET | /api/v1/tasks/{id} | Get one tasks with lines and links. | act.tasks:V | → 200 TaskRead; 404. Idempotency-Key. |
| API-ACT-004 | PATCH | /api/v1/tasks/{id} | Update tasks (draft/editable fields only). | act.tasks:U | TaskUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-ACT-005 | POST | /api/v1/tasks/{id}/complete | Complete a task only once and cancel unsent reminders in the same commit. | act.tasks:U | CompleteRequest (row_version, parameters) → 200 TaskRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-ACT-006 | POST | /api/v1/tasks/{id}/reschedule | Move future reminder times by the same interval as the task due date. | act.tasks:U | RescheduleRequest (row_version, parameters) → 200 TaskRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-ACT-007 | GET | /api/v1/tasks/{id}/history | Read-only view "history" of tasks. | act.tasks:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-ACT-008 | GET | /api/v1/calls | List calls (paged, filtered, sorted, scoped). | act.calls:V | Query: page, page_size, sort, filter, q → 200 Page[CallListItem]; 401/403/422. Idempotency-Key. |
| API-ACT-009 | POST | /api/v1/calls | Create calls (draft for documents). | act.calls:C | CallCreate → 201 CallRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-ACT-010 | GET | /api/v1/calls/{id} | Get one calls with lines and links. | act.calls:V | → 200 CallRead; 404. Idempotency-Key. |
| API-ACT-011 | GET | /api/v1/meetings | List meetings (paged, filtered, sorted, scoped). | act.meetings:V | Query: page, page_size, sort, filter, q → 200 Page[MeetingListItem]; 401/403/422. Idempotency-Key. |
| API-ACT-012 | POST | /api/v1/meetings | Create meetings (draft for documents). | act.meetings:C | MeetingCreate → 201 MeetingRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-ACT-013 | GET | /api/v1/meetings/{id} | Get one meetings with lines and links. | act.meetings:V | → 200 MeetingRead; 404. Idempotency-Key. |
| API-ACT-014 | PATCH | /api/v1/meetings/{id} | Update meetings (draft/editable fields only). | act.meetings:U | MeetingUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-ACT-015 | GET | /api/v1/meetings/{id}/history | Read-only view "history" of meetings. | act.meetings:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-ACT-016 | GET | /api/v1/reminders | List reminders (paged, filtered, sorted, scoped). | act.reminders:V | Query: page, page_size, sort, filter, q → 200 Page[ReminderListItem]; 401/403/422. Idempotency-Key. |
| API-ACT-017 | POST | /api/v1/reminders | Create reminders (draft for documents). | act.reminders:C | ReminderCreate → 201 ReminderRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-ACT-018 | GET | /api/v1/reminders/{id} | Get one reminders with lines and links. | act.reminders:V | → 200 ReminderRead; 404. Idempotency-Key. |
| API-ACT-019 | PATCH | /api/v1/reminders/{id} | Update reminders (draft/editable fields only). | act.reminders:U | ReminderUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-ACT-020 | GET | /api/v1/reminders/{id}/history | Read-only view "history" of reminders. | act.reminders:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-ACT-021 | GET | /api/v1/notes | List notes (paged, filtered, sorted, scoped). | act.notes:V | Query: page, page_size, sort, filter, q → 200 Page[NoteListItem]; 401/403/422. Idempotency-Key. |
| API-ACT-022 | POST | /api/v1/notes | Create notes (draft for documents). | act.notes:C | NoteCreate → 201 NoteRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-ACT-023 | GET | /api/v1/notes/{id} | Get one notes with lines and links. | act.notes:V | → 200 NoteRead; 404. Idempotency-Key. |
| API-ACT-024 | PATCH | /api/v1/notes/{id} | Update notes (draft/editable fields only). | act.notes:U | NoteUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-ACT-025 | GET | /api/v1/notes/{id}/history | Read-only view "history" of notes. | act.notes:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-ACT-01 | Activities > Tasks | /tasks | Create and edit tasks within the current scope. | Filterable list and detail panel showing owner id, contact id, subject, due. open → completed | Create and edit, complete, reschedule | act.tasks: API-ACT-001–007 |
| UI-ACT-02 | Activities > Calls | /calls | Create calls within the current scope. | Filterable list and detail panel showing contact id, duration seconds, outcome. | Create | act.calls: API-ACT-008–010 |
| UI-ACT-03 | Activities > Meetings | /meetings | Create and edit meetings within the current scope. | Filterable list and detail panel showing contact id, starts, ends. | Create and edit | act.meetings: API-ACT-011–015 |
| UI-ACT-04 | Activities > Reminders | /reminders | Create and edit reminders within the current scope. | Filterable list and detail panel showing task id, fire at, recipient id. | Create and edit | act.reminders: API-ACT-016–020 |
| UI-ACT-05 | Activities > Notes | /notes | Create and edit notes within the current scope. | Filterable list and detail panel showing contact id, body, visibility. | Create and edit | act.notes: API-ACT-021–025 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-049 | Activities • complete | FR-049; BR-ACT-01 | Two pending reminders become inactive and no second completion event appears. |
| AC-050 | Activities • reschedule | FR-050; BR-ACT-02 | Moving 10:00 to 11:30 moves a 09:45 reminder to 11:15. |
| AC-051 | Tasks integrity | FR-051 | Omitting owner_id returns 422 and inserts zero rows. |
| AC-052 | Tasks controls | FR-052 | 09:00 appears before 10:00 on the same day. |
| AC-053 | Calls integrity | FR-053 | Omitting contact_id returns 422 and inserts zero rows. |
| AC-054 | Calls controls | FR-054 | Minus one second returns 422. |
| AC-055 | Meetings integrity | FR-055 | Omitting contact_id returns 422 and inserts zero rows. |
| AC-056 | Meetings controls | FR-056 | Equal start and finish are rejected. |
| AC-057 | Reminders integrity | FR-057 | Omitting task_id returns 422 and inserts zero rows. |
| AC-058 | Reminders controls | FR-058 | Two worker attempts produce one message. |
| AC-059 | Notes integrity | FR-059 | Omitting contact_id returns 422 and inserts zero rows. |
| AC-060 | Notes controls | FR-060 | One private note appears zero times in an exported offer. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-049 | Activities • complete | 2 | BR-ACT-01 | tasks | API-ACT-005 | UI-ACT-01 | AC-049 | AT-049 ; TS-029 |
| FR-050 | Activities • reschedule | 2 | BR-ACT-02 | tasks | API-ACT-006 | UI-ACT-01 | AC-050 | AT-050 ; TS-030 |
| FR-051 | Tasks integrity | 2 | — | tasks | API-ACT-002 | UI-ACT-01 | AC-051 | AT-051 |
| FR-052 | Tasks controls | 2 | — | tasks | API-ACT-001 | UI-ACT-01 | AC-052 | AT-052 |
| FR-053 | Calls integrity | 2 | — | calls | API-ACT-009 | UI-ACT-02 | AC-053 | AT-053 |
| FR-054 | Calls controls | 2 | — | calls | API-ACT-008 | UI-ACT-02 | AC-054 | AT-054 |
| FR-055 | Meetings integrity | 2 | — | meetings | API-ACT-012 | UI-ACT-03 | AC-055 | AT-055 |
| FR-056 | Meetings controls | 2 | — | meetings | API-ACT-011 | UI-ACT-03 | AC-056 | AT-056 |
| FR-057 | Reminders integrity | 2 | — | reminders | API-ACT-017 | UI-ACT-04 | AC-057 | AT-057 |
| FR-058 | Reminders controls | 2 | — | reminders | API-ACT-016 | UI-ACT-04 | AC-058 | AT-058 |
| FR-059 | Notes integrity | 2 | — | notes | API-ACT-022 | UI-ACT-05 | AC-059 | AT-059 |
| FR-060 | Notes controls | 2 | — | notes | API-ACT-021 | UI-ACT-05 | AC-060 | AT-060 |
