# M07 Preferences — build brief

- **Required Capabilities:** Block outreach for a withdrawn purpose across queued and future deliveries and Retain only permitted evidence during erasure and defer held records for review
- **Depends on:** Identity and branch scope
- **Phase:** 3
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-073 | M | Preferences • withdraw | The system shall block outreach for a withdrawn purpose across queued and future deliveries. **Acceptance:** AC-073 (Section 22). **Trace:** Rules: BR-CNS-01; Tables: preferences; API: API-CNS-005; UI: UI-CNS-01 |
| FR-074 | M | Preferences • redact | The system shall retain only permitted evidence during erasure and defer held records for review. **Acceptance:** AC-074 (Section 22). **Trace:** Rules: BR-CNS-02; Tables: preferences; API: API-CNS-006; UI: UI-CNS-01 |
| FR-075 | M | Preferences integrity | The system shall require channel id, purpose, decision, effective when creating preferences and validate references before saving. **Acceptance:** AC-075 (Section 22). **Trace:** Tables: preferences; API: API-CNS-002; UI: UI-CNS-01 |
| FR-076 | M | Preferences controls | The system shall default missing marketing permission to suppressed. **Acceptance:** AC-076 (Section 22). **Trace:** Tables: preferences; API: API-CNS-001; UI: UI-CNS-01 |
| FR-077 | M | Proofs integrity | The system shall require preference id, evidence ref, captured when creating proofs and validate references before saving. **Acceptance:** AC-077 (Section 22). **Trace:** Tables: proofs; API: API-CNS-009; UI: UI-CNS-02 |
| FR-078 | M | Proofs controls | The system shall bind evidence to the original purpose. **Acceptance:** AC-078 (Section 22). **Trace:** Tables: proofs; API: API-CNS-008; UI: UI-CNS-02 |
| FR-079 | M | Withdrawals integrity | The system shall return preference id, received, origin only to authorized readers of withdrawals. **Acceptance:** AC-079 (Section 22). **Trace:** Tables: withdrawals; API: API-CNS-012; UI: UI-CNS-03 |
| FR-080 | M | Withdrawals controls | The system shall apply the latest verified withdrawal before dispatch. **Acceptance:** AC-080 (Section 22). **Trace:** Tables: withdrawals; API: API-CNS-011; UI: UI-CNS-03 |
| FR-081 | M | Holds integrity | The system shall require contact id, reason, review on when creating holds and validate references before saving. **Acceptance:** AC-081 (Section 22). **Trace:** Tables: holds; API: API-CNS-014; UI: UI-CNS-04 |
| FR-082 | M | Holds controls | The system shall exclude held contacts from automatic deletion. **Acceptance:** AC-082 (Section 22). **Trace:** Tables: holds; API: API-CNS-013; UI: UI-CNS-04 |
| FR-083 | M | Privacy requests integrity | The system shall require contact id, request type, deadline when creating privacy requests and validate references before saving. **Acceptance:** AC-083 (Section 22). **Trace:** Tables: privacy_requests; API: API-CNS-019; UI: UI-CNS-05 |
| FR-084 | M | Privacy requests controls | The system shall verify requester identity before releasing data. **Acceptance:** AC-084 (Section 22). **Trace:** Tables: privacy_requests; API: API-CNS-018; UI: UI-CNS-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-CNS-01 | Preferences • withdraw | Block outreach for a withdrawn purpose across queued and future deliveries. | Withdrawing email promotions blocks both queued promotions but leaves one requested service reply eligible. Record exceptions for Steward review. |
| BR-CNS-02 | Preferences • redact | Retain only permitted evidence during erasure and defer held records for review. | Of three records with one active hold two are redacted and one is deferred. Record exceptions for Steward review. |

## Database tables

### `preferences`
_Preferences records for preferences keyed by stable UUID. Module: M07 Preferences. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| channel_id | UUID | FK→channels; IDX | N | - | Channel id for preferences. Must resolve in the current workspace. |
| purpose | VARCHAR(255) | - | N | - | Purpose for preferences. Reject empty strings. |
| decision | VARCHAR(255) | - | N | - | Decision for preferences. Reject empty strings. |
| effective | TIMESTAMPTZ | - | N | - | Effective for preferences. Use UTC. |

### `proofs`
_Preferences records for proofs keyed by stable UUID. Module: M07 Preferences. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| preference_id | UUID | FK→preferences; IDX | N | - | Preference id for proofs. Must resolve in the current workspace. |
| evidence_ref | VARCHAR(255) | - | N | - | Evidence ref for proofs. Reject empty strings. |
| captured | TIMESTAMPTZ | - | N | - | Captured for proofs. Use UTC. |

### `withdrawals`
_Preferences records for withdrawals keyed by stable UUID. Module: M07 Preferences. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| preference_id | UUID | FK→preferences; IDX | N | - | Preference id for withdrawals. Must resolve in the current workspace. |
| received | TIMESTAMPTZ | - | N | - | Received for withdrawals. Use UTC. |
| origin | VARCHAR(255) | - | N | - | Origin for withdrawals. Reject empty strings. |

### `holds`
_Preferences records for holds keyed by stable UUID. Module: M07 Preferences. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for holds. Must resolve in the current workspace. |
| reason | VARCHAR(255) | - | N | - | Reason for holds. Reject empty strings. |
| review_on | DATE | - | N | - | Review on for holds. |

### `privacy_requests`
_Preferences records for privacy requests keyed by stable UUID. Module: M07 Preferences. Kind: doc. Status transitions: Appendix H._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": id (UUID PK), tenant_id (RLS), branch_id (FK→branches), doc_no (UQ per tenant), doc_date, status (CHECK per Appendix H), currency_code, exchange_rate NUMERIC(18,8), submitted/approved/completed/cancelled by and at, cancel_reason, notes, created_at/by, updated_at/by, row_version; IDX(tenant_id, branch_id, status, doc_date). |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for privacy requests. Must resolve in the current workspace. |
| request_type | VARCHAR(255) | - | N | - | Request type for privacy requests. Reject empty strings. |
| deadline | DATE | - | N | - | Deadline for privacy requests. |

## Status transitions

| Document table | Module | Allowed transitions |
|---|---|---|
| privacy_requests | M07 Preferences | open → verified → completed |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-CNS-001 | GET | /api/v1/preferences | List preferences (paged, filtered, sorted, scoped). | cns.preferences:V | Query: page, page_size, sort, filter, q → 200 Page[PreferenceListItem]; 401/403/422. Idempotency-Key. |
| API-CNS-002 | POST | /api/v1/preferences | Create preferences (draft for documents). | cns.preferences:C | PreferenceCreate → 201 PreferenceRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-CNS-003 | GET | /api/v1/preferences/{id} | Get one preferences with lines and links. | cns.preferences:V | → 200 PreferenceRead; 404. Idempotency-Key. |
| API-CNS-004 | PATCH | /api/v1/preferences/{id} | Update preferences (draft/editable fields only). | cns.preferences:U | PreferenceUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-CNS-005 | POST | /api/v1/preferences/{id}/withdraw | Block outreach for a withdrawn purpose across queued and future deliveries. | cns.preferences:U | WithdrawRequest (row_version, parameters) → 200 PreferenceRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CNS-006 | POST | /api/v1/preferences/{id}/redact | Retain only permitted evidence during erasure and defer held records for review. | cns.preferences:M | RedactRequest (row_version, reason) → 200 PreferenceRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CNS-007 | GET | /api/v1/preferences/{id}/history | Read-only view "history" of preferences. | cns.preferences:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-CNS-008 | GET | /api/v1/proofs | List proofs (paged, filtered, sorted, scoped). | cns.proofs:V | Query: page, page_size, sort, filter, q → 200 Page[ProofListItem]; 401/403/422. Idempotency-Key. |
| API-CNS-009 | POST | /api/v1/proofs | Create proofs (draft for documents). | cns.proofs:C | ProofCreate → 201 ProofRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-CNS-010 | GET | /api/v1/proofs/{id} | Get one proofs with lines and links. | cns.proofs:V | → 200 ProofRead; 404. Idempotency-Key. |
| API-CNS-011 | GET | /api/v1/withdrawals | List withdrawals (paged, filtered, sorted, scoped). | cns.withdrawals:V | Query: page, page_size, sort, filter, q → 200 Page[WithdrawalListItem]; 401/403/422. Idempotency-Key. |
| API-CNS-012 | GET | /api/v1/withdrawals/{id} | Get one withdrawals with lines and links. | cns.withdrawals:V | → 200 WithdrawalRead; 404. Idempotency-Key. |
| API-CNS-013 | GET | /api/v1/holds | List holds (paged, filtered, sorted, scoped). | cns.holds:V | Query: page, page_size, sort, filter, q → 200 Page[HoldListItem]; 401/403/422. Idempotency-Key. |
| API-CNS-014 | POST | /api/v1/holds | Create holds (draft for documents). | cns.holds:C | HoldCreate → 201 HoldRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-CNS-015 | GET | /api/v1/holds/{id} | Get one holds with lines and links. | cns.holds:V | → 200 HoldRead; 404. Idempotency-Key. |
| API-CNS-016 | PATCH | /api/v1/holds/{id} | Update holds (draft/editable fields only). | cns.holds:U | HoldUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-CNS-017 | GET | /api/v1/holds/{id}/history | Read-only view "history" of holds. | cns.holds:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-CNS-018 | GET | /api/v1/privacy-requests | List privacy requests (paged, filtered, sorted, scoped). | cns.privacy_requests:V | Query: page, page_size, sort, filter, q → 200 Page[PrivacyRequestListItem]; 401/403/422. Idempotency-Key. |
| API-CNS-019 | POST | /api/v1/privacy-requests | Create privacy requests (draft for documents). | cns.privacy_requests:C | PrivacyRequestCreate → 201 PrivacyRequestRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-CNS-020 | GET | /api/v1/privacy-requests/{id} | Get one privacy requests with lines and links. | cns.privacy_requests:V | → 200 PrivacyRequestRead; 404. Idempotency-Key. |
| API-CNS-021 | PATCH | /api/v1/privacy-requests/{id} | Update privacy requests (draft/editable fields only). | cns.privacy_requests:U | PrivacyRequestUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-CNS-022 | POST | /api/v1/privacy-requests/{id}/verify | Verify action on privacy requests. | cns.privacy_requests:U | VerifyRequest (row_version, parameters) → 200 PrivacyRequestRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CNS-023 | POST | /api/v1/privacy-requests/{id}/complete | Complete a task only once and cancel unsent reminders in the same commit. | cns.privacy_requests:U | CompleteRequest (row_version, parameters) → 200 PrivacyRequestRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-CNS-024 | GET | /api/v1/privacy-requests/{id}/history | Read-only view "history" of privacy requests. | cns.privacy_requests:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-CNS-01 | Preferences > Preferences | /preferences | Create and edit preferences within the current scope. | Filterable list and detail panel showing channel id, purpose, decision, effective. | Create and edit, withdraw, redact | cns.preferences: API-CNS-001–007 |
| UI-CNS-02 | Preferences > Proofs | /proofs | Create proofs within the current scope. | Filterable list and detail panel showing preference id, evidence ref, captured. | Create | cns.proofs: API-CNS-008–010 |
| UI-CNS-03 | Preferences > Withdrawals | /withdrawals | Inspect withdrawals within the current scope. | Filterable list and detail panel showing preference id, received, origin. | Inspect | cns.withdrawals: API-CNS-011–012 |
| UI-CNS-04 | Preferences > Holds | /holds | Create and edit holds within the current scope. | Filterable list and detail panel showing contact id, reason, review on. | Create and edit | cns.holds: API-CNS-013–017 |
| UI-CNS-05 | Preferences > Privacy requests | /privacy-requests | Create and edit privacy requests within the current scope. | Filterable list and detail panel showing contact id, request type, deadline. open → verified → completed | Create and edit, verify, complete | cns.privacy_requests: API-CNS-018–024 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-073 | Preferences • withdraw | FR-073; BR-CNS-01 | Withdrawing email promotions blocks both queued promotions but leaves one requested service reply eligible. |
| AC-074 | Preferences • redact | FR-074; BR-CNS-02 | Of three records with one active hold two are redacted and one is deferred. |
| AC-075 | Preferences integrity | FR-075 | Omitting channel_id returns 422 and inserts zero rows. |
| AC-076 | Preferences controls | FR-076 | Zero matching decisions allow zero promotional sends. |
| AC-077 | Proofs integrity | FR-077 | Omitting preference_id returns 422 and inserts zero rows. |
| AC-078 | Proofs controls | FR-078 | One email proof grants zero SMS permissions. |
| AC-079 | Withdrawals integrity | FR-079 | An out-of-scope UUID returns 404 without any field values. |
| AC-080 | Withdrawals controls | FR-080 | A later withdrawal overrides one older consent. |
| AC-081 | Holds integrity | FR-081 | Omitting contact_id returns 422 and inserts zero rows. |
| AC-082 | Holds controls | FR-082 | One held contact survives the expiry job. |
| AC-083 | Privacy requests integrity | FR-083 | Omitting contact_id returns 422 and inserts zero rows. |
| AC-084 | Privacy requests controls | FR-084 | An unverified request yields zero files. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-073 | Preferences • withdraw | 3 | BR-CNS-01 | preferences | API-CNS-005 | UI-CNS-01 | AC-073 | AT-073 ; TS-043 |
| FR-074 | Preferences • redact | 3 | BR-CNS-02 | preferences | API-CNS-006 | UI-CNS-01 | AC-074 | AT-074 ; TS-044 |
| FR-075 | Preferences integrity | 3 | — | preferences | API-CNS-002 | UI-CNS-01 | AC-075 | AT-075 |
| FR-076 | Preferences controls | 3 | — | preferences | API-CNS-001 | UI-CNS-01 | AC-076 | AT-076 |
| FR-077 | Proofs integrity | 3 | — | proofs | API-CNS-009 | UI-CNS-02 | AC-077 | AT-077 |
| FR-078 | Proofs controls | 3 | — | proofs | API-CNS-008 | UI-CNS-02 | AC-078 | AT-078 |
| FR-079 | Withdrawals integrity | 3 | — | withdrawals | API-CNS-012 | UI-CNS-03 | AC-079 | AT-079 ; TS-047 |
| FR-080 | Withdrawals controls | 3 | — | withdrawals | API-CNS-011 | UI-CNS-03 | AC-080 | AT-080 |
| FR-081 | Holds integrity | 3 | — | holds | API-CNS-014 | UI-CNS-04 | AC-081 | AT-081 |
| FR-082 | Holds controls | 3 | — | holds | API-CNS-013 | UI-CNS-04 | AC-082 | AT-082 |
| FR-083 | Privacy requests integrity | 3 | — | privacy_requests | API-CNS-019 | UI-CNS-05 | AC-083 | AT-083 |
| FR-084 | Privacy requests controls | 3 | — | privacy_requests | API-CNS-018 | UI-CNS-05 | AC-084 | AT-084 |
