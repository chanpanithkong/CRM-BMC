# M02 Accounts — build brief

- **Required Capabilities:** Preserve the original contact identifiers and reparent activity during an approved merge and Route ambiguous matches to review without merging by name alone
- **Depends on:** Identity and branch scope
- **Phase:** 1
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-013 | M | Accounts • merge | The system shall preserve the original contact identifiers and reparent activity during an approved merge. **Acceptance:** AC-013 (Section 22). **Trace:** Rules: BR-ACC-01; Tables: accounts; API: API-ACC-005; UI: UI-ACC-01 |
| FR-014 | M | Accounts • match | The system shall route ambiguous matches to review without merging by name alone. **Acceptance:** AC-014 (Section 22). **Trace:** Rules: BR-ACC-02; Tables: accounts; API: API-ACC-006; UI: UI-ACC-01 |
| FR-015 | M | Accounts integrity | The system shall require legal name, owner id, province when creating accounts and validate references before saving. **Acceptance:** AC-015 (Section 22). **Trace:** Tables: accounts; API: API-ACC-002; UI: UI-ACC-01 |
| FR-016 | M | Accounts controls | The system shall restrict owner changes to eligible sellers. **Acceptance:** AC-016 (Section 22). **Trace:** Tables: accounts; API: API-ACC-001; UI: UI-ACC-01 |
| FR-017 | M | Sites integrity | The system shall require account id, street, city when creating sites and validate references before saving. **Acceptance:** AC-017 (Section 22). **Trace:** Tables: sites; API: API-ACC-009; UI: UI-ACC-02 |
| FR-018 | M | Sites controls | The system shall keep separate site addresses for each account. **Acceptance:** AC-018 (Section 22). **Trace:** Tables: sites; API: API-ACC-008; UI: UI-ACC-02 |
| FR-019 | M | Contacts integrity | The system shall require account id, full name, preferred language when creating contacts and validate references before saving. **Acceptance:** AC-019 (Section 22). **Trace:** Tables: contacts; API: API-ACC-014; UI: UI-ACC-03 |
| FR-020 | M | Contacts controls | The system shall preserve Khmer contact names through export. **Acceptance:** AC-020 (Section 22). **Trace:** Tables: contacts; API: API-ACC-013; UI: UI-ACC-03 |
| FR-021 | M | Channels integrity | The system shall require contact id, medium, address, verified when creating channels and validate references before saving. **Acceptance:** AC-021 (Section 22). **Trace:** Tables: channels; API: API-ACC-019; UI: UI-ACC-04 |
| FR-022 | M | Channels controls | The system shall distinguish verified from pending destinations. **Acceptance:** AC-022 (Section 22). **Trace:** Tables: channels; API: API-ACC-018; UI: UI-ACC-04 |
| FR-023 | M | Merges integrity | The system shall return survivor id, retired id, reason only to authorized readers of merges. **Acceptance:** AC-023 (Section 22). **Trace:** Tables: merges; API: API-ACC-024; UI: UI-ACC-05 |
| FR-024 | M | Merges controls | The system shall preserve the retired contact as a redirect. **Acceptance:** AC-024 (Section 22). **Trace:** Tables: merges; API: API-ACC-023; UI: UI-ACC-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-ACC-01 | Accounts • merge | Preserve the original contact identifiers and reparent activity during an approved merge. | Two contacts with three calls each yield one active contact and six distinct calls. Record exceptions for Steward review. |
| BR-ACC-02 | Accounts • match | Route ambiguous matches to review without merging by name alone. | Two Sok Dara records with different verified channels remain separate. Record exceptions for Steward review. |

## Database tables

### `accounts`
_Accounts records for accounts keyed by stable UUID. Module: M02 Accounts. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| legal_name | VARCHAR(255) | IDX | N | - | Legal name for accounts. Reject empty strings. |
| owner_id | UUID | FK→users; IDX | N | - | Owner id for accounts. Must resolve in the current workspace. |
| province | VARCHAR(255) | - | N | - | Province for accounts. Reject empty strings. |

### `sites`
_Accounts records for sites keyed by stable UUID. Module: M02 Accounts. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| account_id | UUID | FK→accounts; IDX | N | - | Account id for sites. Must resolve in the current workspace. |
| street | VARCHAR(255) | - | N | - | Street for sites. Reject empty strings. |
| city | VARCHAR(255) | - | N | - | City for sites. Reject empty strings. |

### `contacts`
_Accounts records for contacts keyed by stable UUID. Module: M02 Accounts. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| account_id | UUID | FK→accounts; IDX | N | - | Account id for contacts. Must resolve in the current workspace. |
| full_name | VARCHAR(255) | - | N | - | Full name for contacts. Reject empty strings. |
| preferred_language | VARCHAR(255) | - | N | - | Preferred language for contacts. Reject empty strings. |

### `channels`
_Accounts records for channels keyed by stable UUID. Module: M02 Accounts. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for channels. Must resolve in the current workspace. |
| medium | VARCHAR(255) | - | N | - | Medium for channels. Reject empty strings. |
| address | VARCHAR(255) | - | N | - | Address for channels. Reject empty strings. |
| verified | BOOLEAN | - | N | - | Verified for channels. |

### `merges`
_Accounts records for merges keyed by stable UUID. Module: M02 Accounts. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| survivor_id | UUID | FK→contacts; IDX | N | - | Survivor id for merges. Must resolve in the current workspace. |
| retired_id | UUID | FK→contacts; IDX | N | - | Retired id for merges. Must resolve in the current workspace. |
| reason | VARCHAR(255) | - | N | - | Reason for merges. Reject empty strings. |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-ACC-001 | GET | /api/v1/accounts | List accounts (paged, filtered, sorted, scoped). | acc.accounts:V | Query: page, page_size, sort, filter, q → 200 Page[AccountListItem]; 401/403/422. Idempotency-Key. |
| API-ACC-002 | POST | /api/v1/accounts | Create accounts (draft for documents). | acc.accounts:C | AccountCreate → 201 AccountRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-ACC-003 | GET | /api/v1/accounts/{id} | Get one accounts with lines and links. | acc.accounts:V | → 200 AccountRead; 404. Idempotency-Key. |
| API-ACC-004 | PATCH | /api/v1/accounts/{id} | Update accounts (draft/editable fields only). | acc.accounts:U | AccountUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-ACC-005 | POST | /api/v1/accounts/{id}/merge | Preserve the original contact identifiers and reparent activity during an approved merge. | acc.accounts:M | MergeRequest (row_version, reason) → 200 AccountRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-ACC-006 | POST | /api/v1/accounts/{id}/match | Route ambiguous matches to review without merging by name alone. | acc.accounts:V | MatchRequest (row_version, parameters) → 200 AccountRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-ACC-007 | GET | /api/v1/accounts/{id}/history | Read-only view "history" of accounts. | acc.accounts:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-ACC-008 | GET | /api/v1/sites | List sites (paged, filtered, sorted, scoped). | acc.sites:V | Query: page, page_size, sort, filter, q → 200 Page[SiteListItem]; 401/403/422. Idempotency-Key. |
| API-ACC-009 | POST | /api/v1/sites | Create sites (draft for documents). | acc.sites:C | SiteCreate → 201 SiteRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-ACC-010 | GET | /api/v1/sites/{id} | Get one sites with lines and links. | acc.sites:V | → 200 SiteRead; 404. Idempotency-Key. |
| API-ACC-011 | PATCH | /api/v1/sites/{id} | Update sites (draft/editable fields only). | acc.sites:U | SiteUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-ACC-012 | GET | /api/v1/sites/{id}/history | Read-only view "history" of sites. | acc.sites:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-ACC-013 | GET | /api/v1/contacts | List contacts (paged, filtered, sorted, scoped). | acc.contacts:V | Query: page, page_size, sort, filter, q → 200 Page[ContactListItem]; 401/403/422. Idempotency-Key. |
| API-ACC-014 | POST | /api/v1/contacts | Create contacts (draft for documents). | acc.contacts:C | ContactCreate → 201 ContactRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-ACC-015 | GET | /api/v1/contacts/{id} | Get one contacts with lines and links. | acc.contacts:V | → 200 ContactRead; 404. Idempotency-Key. |
| API-ACC-016 | PATCH | /api/v1/contacts/{id} | Update contacts (draft/editable fields only). | acc.contacts:U | ContactUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-ACC-017 | GET | /api/v1/contacts/{id}/history | Read-only view "history" of contacts. | acc.contacts:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-ACC-018 | GET | /api/v1/channels | List channels (paged, filtered, sorted, scoped). | acc.channels:V | Query: page, page_size, sort, filter, q → 200 Page[ChannelListItem]; 401/403/422. Idempotency-Key. |
| API-ACC-019 | POST | /api/v1/channels | Create channels (draft for documents). | acc.channels:C | ChannelCreate → 201 ChannelRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-ACC-020 | GET | /api/v1/channels/{id} | Get one channels with lines and links. | acc.channels:V | → 200 ChannelRead; 404. Idempotency-Key. |
| API-ACC-021 | PATCH | /api/v1/channels/{id} | Update channels (draft/editable fields only). | acc.channels:U | ChannelUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-ACC-022 | GET | /api/v1/channels/{id}/history | Read-only view "history" of channels. | acc.channels:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-ACC-023 | GET | /api/v1/merges | List merges (paged, filtered, sorted, scoped). | acc.merges:V | Query: page, page_size, sort, filter, q → 200 Page[MergeListItem]; 401/403/422. Idempotency-Key. |
| API-ACC-024 | GET | /api/v1/merges/{id} | Get one merges with lines and links. | acc.merges:V | → 200 MergeRead; 404. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-ACC-01 | Accounts > Accounts | /accounts | Create and edit accounts within the current scope. | Filterable list and detail panel showing legal name, owner id, province. | Create and edit, merge, match | acc.accounts: API-ACC-001–007 |
| UI-ACC-02 | Accounts > Sites | /sites | Create and edit sites within the current scope. | Filterable list and detail panel showing account id, street, city. | Create and edit | acc.sites: API-ACC-008–012 |
| UI-ACC-03 | Accounts > Contacts | /contacts | Create and edit contacts within the current scope. | Filterable list and detail panel showing account id, full name, preferred language. | Create and edit | acc.contacts: API-ACC-013–017 |
| UI-ACC-04 | Accounts > Channels | /channels | Create and edit channels within the current scope. | Filterable list and detail panel showing contact id, medium, address, verified. | Create and edit | acc.channels: API-ACC-018–022 |
| UI-ACC-05 | Accounts > Merges | /merges | Inspect merges within the current scope. | Filterable list and detail panel showing survivor id, retired id, reason. | Inspect | acc.merges: API-ACC-023–024 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-013 | Accounts • merge | FR-013; BR-ACC-01 | Two contacts with three calls each yield one active contact and six distinct calls. |
| AC-014 | Accounts • match | FR-014; BR-ACC-02 | Two Sok Dara records with different verified channels remain separate. |
| AC-015 | Accounts integrity | FR-015 | Omitting legal_name returns 422 and inserts zero rows. |
| AC-016 | Accounts controls | FR-016 | One inactive assignee triggers rejection. |
| AC-017 | Sites integrity | FR-017 | Omitting account_id returns 422 and inserts zero rows. |
| AC-018 | Sites controls | FR-018 | Editing site A leaves site B unchanged. |
| AC-019 | Contacts integrity | FR-019 | Omitting account_id returns 422 and inserts zero rows. |
| AC-020 | Contacts controls | FR-020 | One imported Khmer name round-trips unchanged. |
| AC-021 | Channels integrity | FR-021 | Omitting contact_id returns 422 and inserts zero rows. |
| AC-022 | Channels controls | FR-022 | One unverified mailbox receives zero promotions. |
| AC-023 | Merges integrity | FR-023 | An out-of-scope UUID returns 404 without any field values. |
| AC-024 | Merges controls | FR-024 | Opening either ID shows the same survivor. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-013 | Accounts • merge | 1 | BR-ACC-01 | accounts | API-ACC-005 | UI-ACC-01 | AC-013 | AT-013 ; TS-008 |
| FR-014 | Accounts • match | 1 | BR-ACC-02 | accounts | API-ACC-006 | UI-ACC-01 | AC-014 | AT-014 ; TS-009 |
| FR-015 | Accounts integrity | 1 | — | accounts | API-ACC-002 | UI-ACC-01 | AC-015 | AT-015 |
| FR-016 | Accounts controls | 1 | — | accounts | API-ACC-001 | UI-ACC-01 | AC-016 | AT-016 |
| FR-017 | Sites integrity | 1 | — | sites | API-ACC-009 | UI-ACC-02 | AC-017 | AT-017 |
| FR-018 | Sites controls | 1 | — | sites | API-ACC-008 | UI-ACC-02 | AC-018 | AT-018 |
| FR-019 | Contacts integrity | 1 | — | contacts | API-ACC-014 | UI-ACC-03 | AC-019 | AT-019 |
| FR-020 | Contacts controls | 1 | — | contacts | API-ACC-013 | UI-ACC-03 | AC-020 | AT-020 |
| FR-021 | Channels integrity | 1 | — | channels | API-ACC-019 | UI-ACC-04 | AC-021 | AT-021 |
| FR-022 | Channels controls | 1 | — | channels | API-ACC-018 | UI-ACC-04 | AC-022 | AT-022 |
| FR-023 | Merges integrity | 1 | — | merges | API-ACC-024 | UI-ACC-05 | AC-023 | AT-023 ; TS-014 |
| FR-024 | Merges controls | 1 | — | merges | API-ACC-023 | UI-ACC-05 | AC-024 | AT-024 |
