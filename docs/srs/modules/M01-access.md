# M01 Access — build brief

- **Required Capabilities:** Authenticate a member only after tenant selection and any required second factor and Revoke all sessions for a disabled member within sixty seconds
- **Depends on:** Tenant provisioning
- **Phase:** 1
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-001 | M | Access • login | The system shall authenticate a member only after tenant selection and any required second factor. **Acceptance:** AC-001 (Section 22). **Trace:** Rules: BR-IAM-01; Tables: tenants; API: API-IAM-003; UI: UI-AUT-01, UI-IAM-01 |
| FR-002 | M | Access • disable | The system shall revoke all sessions for a disabled member within sixty seconds. **Acceptance:** AC-002 (Section 22). **Trace:** Rules: BR-IAM-02; Tables: tenants; API: API-IAM-004; UI: UI-IAM-01 |
| FR-003 | M | Tenants integrity | The system shall return slug, display name only to authorized readers of tenants. **Acceptance:** AC-003 (Section 22). **Trace:** Tables: tenants; API: API-IAM-002; UI: UI-IAM-01 |
| FR-004 | M | Tenants controls | The system shall enforce unique workspace slugs. **Acceptance:** AC-004 (Section 22). **Trace:** Tables: tenants; API: API-IAM-001; UI: UI-IAM-01 |
| FR-005 | M | Branches integrity | The system shall require branch code, city when creating branches and validate references before saving. **Acceptance:** AC-005 (Section 22). **Trace:** Tables: branches; API: API-IAM-006; UI: UI-IAM-02 |
| FR-006 | M | Branches controls | The system shall exclude inactive branches from routing. **Acceptance:** AC-006 (Section 22). **Trace:** Tables: branches; API: API-IAM-005; UI: UI-IAM-02 |
| FR-007 | M | Users integrity | The system shall require login email, active when creating users and validate references before saving. **Acceptance:** AC-007 (Section 22). **Trace:** Tables: users; API: API-IAM-011; UI: UI-IAM-03 |
| FR-008 | M | Users controls | The system shall prevent privilege escalation by profile edits. **Acceptance:** AC-008 (Section 22). **Trace:** Tables: users; API: API-IAM-010; UI: UI-IAM-03 |
| FR-009 | M | Memberships integrity | The system shall require user id, branch id, role when creating memberships and validate references before saving. **Acceptance:** AC-009 (Section 22). **Trace:** Tables: memberships; API: API-IAM-018; UI: UI-IAM-04 |
| FR-010 | M | Memberships controls | The system shall check branch membership before every workspace switch. **Acceptance:** AC-010 (Section 22). **Trace:** Tables: memberships; API: API-IAM-017; UI: UI-IAM-04 |
| FR-011 | M | Access events integrity | The system shall return user id, outcome only to authorized readers of access events. **Acceptance:** AC-011 (Section 22). **Trace:** Tables: access_events; API: API-IAM-023; UI: UI-IAM-05 |
| FR-012 | M | Access events controls | The system shall mask credentials in authentication events. **Acceptance:** AC-012 (Section 22). **Trace:** Tables: access_events; API: API-IAM-022; UI: UI-IAM-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-IAM-01 | Access • login | Authenticate a member only after tenant selection and any required second factor. | A manager with a valid password but no second factor receives zero access tokens. Record exceptions for Admin review. |
| BR-IAM-02 | Access • disable | Revoke all sessions for a disabled member within sixty seconds. | Two open sessions both fail after 60 seconds. Record exceptions for Admin review. |

## Database tables

### `tenants`
_Access records for tenants keyed by stable UUID. Module: M01 Access. Kind: global._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "global": id (UUID PK), created_at, updated_at. |
| slug | VARCHAR(255) | IDX | N | - | Slug for tenants. Reject empty strings. |
| display_name | VARCHAR(255) | - | N | - | Display name for tenants. Reject empty strings. |

### `branches`
_Access records for branches keyed by stable UUID. Module: M01 Access. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| branch_code | VARCHAR(255) | IDX | N | - | Branch code for branches. Reject empty strings. |
| city | VARCHAR(255) | - | N | - | City for branches. Reject empty strings. |

### `users`
_Access records for users keyed by stable UUID. Module: M01 Access. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| login_email | VARCHAR(255) | IDX | N | - | Login email for users. Reject empty strings. |
| active | BOOLEAN | - | N | - | Active for users. |

### `memberships`
_Access records for memberships keyed by stable UUID. Module: M01 Access. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| user_id | UUID | FK→users; IDX | N | - | User id for memberships. Must resolve in the current workspace. |
| branch_id | UUID | FK→branches; IDX | N | - | Branch id for memberships. Must resolve in the current workspace. |
| role | VARCHAR(255) | - | N | - | Role for memberships. Reject empty strings. |

### `access_events`
_Access records for access events keyed by stable UUID. Module: M01 Access. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| user_id | UUID | FK→users; IDX | N | - | User id for access events. Must resolve in the current workspace. |
| outcome | VARCHAR(255) | - | N | - | Outcome for access events. Reject empty strings. |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-IAM-001 | GET | /api/v1/tenants | List tenants (paged, filtered, sorted, scoped). | iam.tenants:V | Query: page, page_size, sort, filter, q → 200 Page[TenantListItem]; 401/403/422. Idempotency-Key. |
| API-IAM-002 | GET | /api/v1/tenants/{id} | Get one tenants with lines and links. | iam.tenants:V | → 200 TenantRead; 404. Idempotency-Key. |
| API-IAM-003 | POST | /api/v1/tenants/login | Authenticate a member only after tenant selection and any required second factor. | Public (Workspace credentials and MFA) | LoginRequest (row_version, parameters) → 200 TenantRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-IAM-004 | POST | /api/v1/tenants/disable | Revoke all sessions for a disabled member within sixty seconds. | iam.tenants:M | DisableRequest (row_version, reason) → 200 TenantRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-IAM-005 | GET | /api/v1/branches | List branches (paged, filtered, sorted, scoped). | iam.branches:V | Query: page, page_size, sort, filter, q → 200 Page[BrancheListItem]; 401/403/422. Idempotency-Key. |
| API-IAM-006 | POST | /api/v1/branches | Create branches (draft for documents). | iam.branches:C | BrancheCreate → 201 BrancheRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-IAM-007 | GET | /api/v1/branches/{id} | Get one branches with lines and links. | iam.branches:V | → 200 BrancheRead; 404. Idempotency-Key. |
| API-IAM-008 | PATCH | /api/v1/branches/{id} | Update branches (draft/editable fields only). | iam.branches:U | BrancheUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-IAM-009 | GET | /api/v1/branches/{id}/history | Read-only view "history" of branches. | iam.branches:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-IAM-010 | GET | /api/v1/users | List users (paged, filtered, sorted, scoped). | iam.users:V | Query: page, page_size, sort, filter, q → 200 Page[UserListItem]; 401/403/422. Idempotency-Key. |
| API-IAM-011 | POST | /api/v1/users | Create users (draft for documents). | iam.users:C | UserCreate → 201 UserRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-IAM-012 | GET | /api/v1/users/{id} | Get one users with lines and links. | iam.users:V | → 200 UserRead; 404. Idempotency-Key. |
| API-IAM-013 | PATCH | /api/v1/users/{id} | Update users (draft/editable fields only). | iam.users:U | UserUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-IAM-014 | POST | /api/v1/users/{id}/refresh | Refresh action on users. | Public (Rotating refresh credential) | RefreshRequest (row_version, parameters) → 200 UserRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-IAM-015 | POST | /api/v1/users/{id}/logout | Logout action on users. | Authenticated user (own data) | LogoutRequest (row_version, parameters) → 200 UserRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-IAM-016 | GET | /api/v1/users/{id}/history | Read-only view "history" of users. | iam.users:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-IAM-017 | GET | /api/v1/memberships | List memberships (paged, filtered, sorted, scoped). | iam.memberships:V | Query: page, page_size, sort, filter, q → 200 Page[MembershipListItem]; 401/403/422. Idempotency-Key. |
| API-IAM-018 | POST | /api/v1/memberships | Create memberships (draft for documents). | iam.memberships:C | MembershipCreate → 201 MembershipRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-IAM-019 | GET | /api/v1/memberships/{id} | Get one memberships with lines and links. | iam.memberships:V | → 200 MembershipRead; 404. Idempotency-Key. |
| API-IAM-020 | PATCH | /api/v1/memberships/{id} | Update memberships (draft/editable fields only). | iam.memberships:U | MembershipUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-IAM-021 | GET | /api/v1/memberships/{id}/history | Read-only view "history" of memberships. | iam.memberships:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-IAM-022 | GET | /api/v1/access-events | List access events (paged, filtered, sorted, scoped). | iam.access_events:V | Query: page, page_size, sort, filter, q → 200 Page[AccessEventListItem]; 401/403/422. Idempotency-Key. |
| API-IAM-023 | GET | /api/v1/access-events/{id} | Get one access events with lines and links. | iam.access_events:V | → 200 AccessEventRead; 404. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-IAM-01 | Access > Tenants | /tenants | Inspect tenants within the current scope. | Filterable list and detail panel showing slug, display name. | Inspect, login, disable | iam.tenants: API-IAM-001–004 |
| UI-IAM-02 | Access > Branches | /branches | Create and edit branches within the current scope. | Filterable list and detail panel showing branch code, city. | Create and edit | iam.branches: API-IAM-005–009 |
| UI-IAM-03 | Access > Users | /users | Create and edit users within the current scope. | Filterable list and detail panel showing login email, active. | Create and edit, refresh, logout | iam.users: API-IAM-010–016 |
| UI-IAM-04 | Access > Memberships | /memberships | Create and edit memberships within the current scope. | Filterable list and detail panel showing user id, branch id, role. | Create and edit | iam.memberships: API-IAM-017–021 |
| UI-IAM-05 | Access > Access events | /access-events | Inspect access events within the current scope. | Filterable list and detail panel showing user id, outcome. | Inspect | iam.access_events: API-IAM-022–023 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-001 | Access • login | FR-001; BR-IAM-01 | A manager with a valid password but no second factor receives zero access tokens. |
| AC-002 | Access • disable | FR-002; BR-IAM-02 | Two open sessions both fail after 60 seconds. |
| AC-003 | Tenants integrity | FR-003 | An out-of-scope UUID returns 404 without any field values. |
| AC-004 | Tenants controls | FR-004 | A repeated tonle slug creates zero additional tenants. |
| AC-005 | Branches integrity | FR-005 | Omitting branch_code returns 422 and inserts zero rows. |
| AC-006 | Branches controls | FR-006 | One disabled branch receives zero assignments. |
| AC-007 | Users integrity | FR-007 | Omitting login_email returns 422 and inserts zero rows. |
| AC-008 | Users controls | FR-008 | An attempted role change through profile update returns 422. |
| AC-009 | Memberships integrity | FR-009 | Omitting user_id returns 422 and inserts zero rows. |
| AC-010 | Memberships controls | FR-010 | A user assigned only to PP cannot open SR. |
| AC-011 | Access events integrity | FR-011 | An out-of-scope UUID returns 404 without any field values. |
| AC-012 | Access events controls | FR-012 | A failed login exposes zero password characters. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-001 | Access • login | 1 | BR-IAM-01 | tenants | API-IAM-003 | UI-AUT-01, UI-IAM-01 | AC-001 | AT-001 ; TS-001 |
| FR-002 | Access • disable | 1 | BR-IAM-02 | tenants | API-IAM-004 | UI-IAM-01 | AC-002 | AT-002 ; TS-002 |
| FR-003 | Tenants integrity | 1 | — | tenants | API-IAM-002 | UI-IAM-01 | AC-003 | AT-003 ; TS-003 |
| FR-004 | Tenants controls | 1 | — | tenants | API-IAM-001 | UI-IAM-01 | AC-004 | AT-004 |
| FR-005 | Branches integrity | 1 | — | branches | API-IAM-006 | UI-IAM-02 | AC-005 | AT-005 |
| FR-006 | Branches controls | 1 | — | branches | API-IAM-005 | UI-IAM-02 | AC-006 | AT-006 |
| FR-007 | Users integrity | 1 | — | users | API-IAM-011 | UI-IAM-03 | AC-007 | AT-007 |
| FR-008 | Users controls | 1 | — | users | API-IAM-010 | UI-IAM-03 | AC-008 | AT-008 |
| FR-009 | Memberships integrity | 1 | — | memberships | API-IAM-018 | UI-IAM-04 | AC-009 | AT-009 |
| FR-010 | Memberships controls | 1 | — | memberships | API-IAM-017 | UI-IAM-04 | AC-010 | AT-010 |
| FR-011 | Access events integrity | 1 | — | access_events | API-IAM-023 | UI-IAM-05 | AC-011 | AT-011 ; TS-007 |
| FR-012 | Access events controls | 1 | — | access_events | API-IAM-022 | UI-IAM-05 | AC-012 | AT-012 |
