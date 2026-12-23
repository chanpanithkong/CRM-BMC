# M03 Leads — build brief

- **Required Capabilities:** Convert a qualified lead into an account link, contact link and opportunity in one transaction and Qualify only when need, reachable channel and assigned seller are recorded
- **Depends on:** Identity and branch scope
- **Phase:** 2
- **Type:** Core
- **FRs:** 12

## Functional requirements

| Req ID | Prio | Requirement Title | Detailed Functional Specification |
|---|---|---|---|
| FR-025 | M | Leads • convert | The system shall convert a qualified lead into an account link, contact link and opportunity in one transaction. **Acceptance:** AC-025 (Section 22). **Trace:** Rules: BR-LEA-01; Tables: leads; API: API-LEA-005; UI: UI-LEA-01 |
| FR-026 | M | Leads • qualify | The system shall qualify only when need, reachable channel and assigned seller are recorded. **Acceptance:** AC-026 (Section 22). **Trace:** Rules: BR-LEA-02; Tables: leads; API: API-LEA-006; UI: UI-LEA-01 |
| FR-027 | M | Leads integrity | The system shall require source id, owner id, prospect name, channel address, score when creating leads and validate references before saving. **Acceptance:** AC-027 (Section 22). **Trace:** Tables: leads; API: API-LEA-002; UI: UI-LEA-01 |
| FR-028 | M | Leads controls | The system shall retain the original source on conversion. **Acceptance:** AC-028 (Section 22). **Trace:** Tables: leads; API: API-LEA-001; UI: UI-LEA-01 |
| FR-029 | M | Sources integrity | The system shall require source code, label when creating sources and validate references before saving. **Acceptance:** AC-029 (Section 22). **Trace:** Tables: sources; API: API-LEA-010; UI: UI-LEA-02 |
| FR-030 | M | Sources controls | The system shall disable retired sources for new capture. **Acceptance:** AC-030 (Section 22). **Trace:** Tables: sources; API: API-LEA-009; UI: UI-LEA-02 |
| FR-031 | M | Routing rules integrity | The system shall require source id, branch id, priority when creating routing rules and validate references before saving. **Acceptance:** AC-031 (Section 22). **Trace:** Tables: routing_rules; API: API-LEA-015; UI: UI-LEA-03 |
| FR-032 | M | Routing rules controls | The system shall choose the first eligible rule by ascending priority. **Acceptance:** AC-032 (Section 22). **Trace:** Tables: routing_rules; API: API-LEA-014; UI: UI-LEA-03 |
| FR-033 | M | Qualifications integrity | The system shall require lead id, need, budget, currency when creating qualifications and validate references before saving. **Acceptance:** AC-033 (Section 22). **Trace:** Tables: qualifications; API: API-LEA-020; UI: UI-LEA-04 |
| FR-034 | M | Qualifications controls | The system shall reject negative proposed budgets. **Acceptance:** AC-034 (Section 22). **Trace:** Tables: qualifications; API: API-LEA-019; UI: UI-LEA-04 |
| FR-035 | M | Conversions integrity | The system shall return lead id, opportunity id, contact id only to authorized readers of conversions. **Acceptance:** AC-035 (Section 22). **Trace:** Tables: conversions; API: API-LEA-025; UI: UI-LEA-05 |
| FR-036 | M | Conversions controls | The system shall return the original converted deal on retry. **Acceptance:** AC-036 (Section 22). **Trace:** Tables: conversions; API: API-LEA-024; UI: UI-LEA-05 |

## Business rules

| Rule ID | Rule Name | Mandatory Specification | Exceptions and Governance |
|---|---|---|---|
| BR-LEA-01 | Leads • convert | Convert a qualified lead into an account link, contact link and opportunity in one transaction. | Two concurrent conversions return one opportunity ID and one conversion row. Record exceptions for Seller review. |
| BR-LEA-02 | Leads • qualify | Qualify only when need, reachable channel and assigned seller are recorded. | One missing need blocks qualification and lists the missing field. Record exceptions for Seller review. |

## Database tables

### `leads`
_Leads records for leads keyed by stable UUID. Module: M03 Leads. Kind: doc. Status transitions: Appendix H._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "doc": id (UUID PK), tenant_id (RLS), branch_id (FK→branches), doc_no (UQ per tenant), doc_date, status (CHECK per Appendix H), currency_code, exchange_rate NUMERIC(18,8), submitted/approved/completed/cancelled by and at, cancel_reason, notes, created_at/by, updated_at/by, row_version; IDX(tenant_id, branch_id, status, doc_date). |
| source_id | UUID | FK→sources; IDX | N | - | Source id for leads. Must resolve in the current workspace. |
| owner_id | UUID | FK→users; IDX | N | - | Owner id for leads. Must resolve in the current workspace. |
| prospect_name | VARCHAR(255) | - | N | - | Prospect name for leads. Reject empty strings. |
| channel_address | VARCHAR(255) | - | N | - | Channel address for leads. Reject empty strings. |
| score | INTEGER | - | N | - | Score for leads. |

### `sources`
_Leads records for sources keyed by stable UUID. Module: M03 Leads. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| source_code | VARCHAR(255) | IDX | N | - | Source code for sources. Reject empty strings. |
| label | VARCHAR(255) | - | N | - | Label for sources. Reject empty strings. |

### `routing_rules`
_Leads records for routing rules keyed by stable UUID. Module: M03 Leads. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| source_id | UUID | FK→sources; IDX | N | - | Source id for routing rules. Must resolve in the current workspace. |
| branch_id | UUID | FK→branches; IDX | N | - | Branch id for routing rules. Must resolve in the current workspace. |
| priority | INTEGER | - | N | - | Priority for routing rules. |

### `qualifications`
_Leads records for qualifications keyed by stable UUID. Module: M03 Leads. Kind: master._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "master": id (UUID PK), tenant_id (FK→tenants, RLS, IDX), created_at/by, updated_at/by, row_version. |
| lead_id | UUID | FK→leads; IDX | N | - | Lead id for qualifications. Must resolve in the current workspace. |
| need | VARCHAR(255) | - | N | - | Need for qualifications. Reject empty strings. |
| budget | NUMERIC(18,4) | - | N | - | Budget for qualifications. |
| currency | VARCHAR(255) | - | N | - | Currency for qualifications. Reject empty strings. |

### `conversions`
_Leads records for conversions keyed by stable UUID. Module: M03 Leads. Kind: ledger._

| Column Name | Data Type | Key / Index | Nullable | Default | Description and Constraints |
|---|---|---|---|---|---|
| (standard columns) | per Section 10.1 | PK / FK / RLS | N | — | Kind "ledger": id (UUID PK), tenant_id (RLS), branch_id where applicable, created_at, created_by — append-only, no update columns. |
| lead_id | UUID | FK→leads; IDX | N | - | Lead id for conversions. Must resolve in the current workspace. |
| opportunity_id | UUID | FK→opportunities; IDX | N | - | Opportunity id for conversions. Must resolve in the current workspace. |
| contact_id | UUID | FK→contacts; IDX | N | - | Contact id for conversions. Must resolve in the current workspace. |

## Status transitions

| Document table | Module | Allowed transitions |
|---|---|---|
| leads | M03 Leads | new → qualified → converted; new → disqualified |

## API endpoints

| API ID | Method | Endpoint URL | Description | Permission | Request / Response and Status Codes |
|---|---|---|---|---|---|
| API-LEA-001 | GET | /api/v1/leads | List leads (paged, filtered, sorted, scoped). | lea.leads:V | Query: page, page_size, sort, filter, q → 200 Page[LeadListItem]; 401/403/422. Idempotency-Key. |
| API-LEA-002 | POST | /api/v1/leads | Create leads (draft for documents). | lea.leads:C | LeadCreate → 201 LeadRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-LEA-003 | GET | /api/v1/leads/{id} | Get one leads with lines and links. | lea.leads:V | → 200 LeadRead; 404. Idempotency-Key. |
| API-LEA-004 | PATCH | /api/v1/leads/{id} | Update leads (draft/editable fields only). | lea.leads:U | LeadUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-LEA-005 | POST | /api/v1/leads/{id}/convert | Convert a qualified lead into an account link, contact link and opportunity in one transaction. | lea.leads:U | ConvertRequest (row_version, parameters) → 200 LeadRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-LEA-006 | POST | /api/v1/leads/{id}/qualify | Qualify only when need, reachable channel and assigned seller are recorded. | lea.leads:U | QualifyRequest (row_version, parameters) → 200 LeadRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-LEA-007 | POST | /api/v1/leads/{id}/disqualify | Disqualify action on leads. | lea.leads:U | DisqualifyRequest (row_version, parameters) → 200 LeadRead; 409 INVALID_STATE, 422. Idempotency-Key. |
| API-LEA-008 | GET | /api/v1/leads/{id}/history | Read-only view "history" of leads. | lea.leads:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-LEA-009 | GET | /api/v1/sources | List sources (paged, filtered, sorted, scoped). | lea.sources:V | Query: page, page_size, sort, filter, q → 200 Page[SourceListItem]; 401/403/422. Idempotency-Key. |
| API-LEA-010 | POST | /api/v1/sources | Create sources (draft for documents). | lea.sources:C | SourceCreate → 201 SourceRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-LEA-011 | GET | /api/v1/sources/{id} | Get one sources with lines and links. | lea.sources:V | → 200 SourceRead; 404. Idempotency-Key. |
| API-LEA-012 | PATCH | /api/v1/sources/{id} | Update sources (draft/editable fields only). | lea.sources:U | SourceUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-LEA-013 | GET | /api/v1/sources/{id}/history | Read-only view "history" of sources. | lea.sources:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-LEA-014 | GET | /api/v1/routing-rules | List routing rules (paged, filtered, sorted, scoped). | lea.routing_rules:V | Query: page, page_size, sort, filter, q → 200 Page[RoutingRuleListItem]; 401/403/422. Idempotency-Key. |
| API-LEA-015 | POST | /api/v1/routing-rules | Create routing rules (draft for documents). | lea.routing_rules:C | RoutingRuleCreate → 201 RoutingRuleRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-LEA-016 | GET | /api/v1/routing-rules/{id} | Get one routing rules with lines and links. | lea.routing_rules:V | → 200 RoutingRuleRead; 404. Idempotency-Key. |
| API-LEA-017 | PATCH | /api/v1/routing-rules/{id} | Update routing rules (draft/editable fields only). | lea.routing_rules:U | RoutingRuleUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-LEA-018 | GET | /api/v1/routing-rules/{id}/history | Read-only view "history" of routing rules. | lea.routing_rules:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-LEA-019 | GET | /api/v1/qualifications | List qualifications (paged, filtered, sorted, scoped). | lea.qualifications:V | Query: page, page_size, sort, filter, q → 200 Page[QualificationListItem]; 401/403/422. Idempotency-Key. |
| API-LEA-020 | POST | /api/v1/qualifications | Create qualifications (draft for documents). | lea.qualifications:C | QualificationCreate → 201 QualificationRead; 409 DUPLICATE_*, 422. Idempotency-Key. |
| API-LEA-021 | GET | /api/v1/qualifications/{id} | Get one qualifications with lines and links. | lea.qualifications:V | → 200 QualificationRead; 404. Idempotency-Key. |
| API-LEA-022 | PATCH | /api/v1/qualifications/{id} | Update qualifications (draft/editable fields only). | lea.qualifications:U | QualificationUpdate + row_version → 200; 409 STALE_VERSION/INVALID_STATE, 422. Idempotency-Key. |
| API-LEA-023 | GET | /api/v1/qualifications/{id}/history | Read-only view "history" of qualifications. | lea.qualifications:V | Query parameters → 200 HistoryResponse. Idempotency-Key. |
| API-LEA-024 | GET | /api/v1/conversions | List conversions (paged, filtered, sorted, scoped). | lea.conversions:V | Query: page, page_size, sort, filter, q → 200 Page[ConversionListItem]; 401/403/422. Idempotency-Key. |
| API-LEA-025 | GET | /api/v1/conversions/{id} | Get one conversions with lines and links. | lea.conversions:V | → 200 ConversionRead; 404. Idempotency-Key. |

## UI screens

| Screen ID | Sidebar Screen | URL Route | Page Purpose | Layout, Table Columns and Forms | Search, Filters and Actions | API Mapping |
|---|---|---|---|---|---|---|
| UI-LEA-01 | Leads > Leads | /leads | Create and edit leads within the current scope. | Filterable list and detail panel showing source id, owner id, prospect name, channel address, score. new → qualified → converted; new → disqualified | Create and edit, convert, qualify, disqualify | lea.leads: API-LEA-001–008 |
| UI-LEA-02 | Leads > Sources | /sources | Create and edit sources within the current scope. | Filterable list and detail panel showing source code, label. | Create and edit | lea.sources: API-LEA-009–013 |
| UI-LEA-03 | Leads > Routing rules | /routing-rules | Create and edit routing rules within the current scope. | Filterable list and detail panel showing source id, branch id, priority. | Create and edit | lea.routing_rules: API-LEA-014–018 |
| UI-LEA-04 | Leads > Qualifications | /qualifications | Create and edit qualifications within the current scope. | Filterable list and detail panel showing lead id, need, budget, currency. | Create and edit | lea.qualifications: API-LEA-019–023 |
| UI-LEA-05 | Leads > Conversions | /conversions | Inspect conversions within the current scope. | Filterable list and detail panel showing lead id, opportunity id, contact id. | Inspect | lea.conversions: API-LEA-024–025 |

## Acceptance criteria

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-025 | Leads • convert | FR-025; BR-LEA-01 | Two concurrent conversions return one opportunity ID and one conversion row. |
| AC-026 | Leads • qualify | FR-026; BR-LEA-02 | One missing need blocks qualification and lists the missing field. |
| AC-027 | Leads integrity | FR-027 | Omitting source_id returns 422 and inserts zero rows. |
| AC-028 | Leads controls | FR-028 | One web enquiry stays attributed to web. |
| AC-029 | Sources integrity | FR-029 | Omitting source_code returns 422 and inserts zero rows. |
| AC-030 | Sources controls | FR-030 | An inactive source produces zero new leads. |
| AC-031 | Routing rules integrity | FR-031 | Omitting source_id returns 422 and inserts zero rows. |
| AC-032 | Routing rules controls | FR-032 | Priority 1 precedes priority 2. |
| AC-033 | Qualifications integrity | FR-033 | Omitting lead_id returns 422 and inserts zero rows. |
| AC-034 | Qualifications controls | FR-034 | USD -1 fails with 422. |
| AC-035 | Conversions integrity | FR-035 | An out-of-scope UUID returns 404 without any field values. |
| AC-036 | Conversions controls | FR-036 | Three replays return one ID. |

## Traceability

| Req ID | Title | Phase | Business rules | Database entities | API endpoints | UI screens | AC | Tests |
|---|---|---|---|---|---|---|---|---|
| FR-025 | Leads • convert | 2 | BR-LEA-01 | leads | API-LEA-005 | UI-LEA-01 | AC-025 | AT-025 ; TS-015 |
| FR-026 | Leads • qualify | 2 | BR-LEA-02 | leads | API-LEA-006 | UI-LEA-01 | AC-026 | AT-026 ; TS-016 |
| FR-027 | Leads integrity | 2 | — | leads | API-LEA-002 | UI-LEA-01 | AC-027 | AT-027 |
| FR-028 | Leads controls | 2 | — | leads | API-LEA-001 | UI-LEA-01 | AC-028 | AT-028 |
| FR-029 | Sources integrity | 2 | — | sources | API-LEA-010 | UI-LEA-02 | AC-029 | AT-029 |
| FR-030 | Sources controls | 2 | — | sources | API-LEA-009 | UI-LEA-02 | AC-030 | AT-030 |
| FR-031 | Routing rules integrity | 2 | — | routing_rules | API-LEA-015 | UI-LEA-03 | AC-031 | AT-031 |
| FR-032 | Routing rules controls | 2 | — | routing_rules | API-LEA-014 | UI-LEA-03 | AC-032 | AT-032 |
| FR-033 | Qualifications integrity | 2 | — | qualifications | API-LEA-020 | UI-LEA-04 | AC-033 | AT-033 |
| FR-034 | Qualifications controls | 2 | — | qualifications | API-LEA-019 | UI-LEA-04 | AC-034 | AT-034 |
| FR-035 | Conversions integrity | 2 | — | conversions | API-LEA-025 | UI-LEA-05 | AC-035 | AT-035 ; TS-021 |
| FR-036 | Conversions controls | 2 | — | conversions | API-LEA-024 | UI-LEA-05 | AC-036 | AT-036 |
