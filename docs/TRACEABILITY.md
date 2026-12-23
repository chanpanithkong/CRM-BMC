# Traceability — CRM SRS

Status: `todo` → `api` (backend + tests) → `ui` (page) → `done` (acceptance test passes).
Update this file as each requirement is implemented. `O` (optional) requirements may be `deferred`.

| Req ID | Prio | Module | Title | API | UI | AC / Tests | Status | Notes |
|---|---|---|---|---|---|---|---|---|
| FR-001 | M | M01 | Access • login | API-IAM-003 | UI-AUT-01, UI-IAM-01 | AC-001 AT-001 ; TS-001 | done | `test_access.py`. Workspace + email + password; MFA for administrator, manager, auditor. Recovery codes deferred: another administrator resets the authenticator. |
| FR-002 | M | M01 | Access • disable | API-IAM-004 | UI-IAM-01 | AC-002 AT-002 ; TS-002 | done | `test_access.py`. |
| FR-003 | M | M01 | Tenants integrity | API-IAM-002 | UI-IAM-01 | AC-003 AT-003 ; TS-003 | done | `test_access.py`. |
| FR-004 | M | M01 | Tenants controls | API-IAM-001 | UI-IAM-01 | AC-004 AT-004 | done | `test_access.py`. Workspaces are created with `app.cli create-tenant`, not by the API: the app role may only read `tenants`. |
| FR-005 | M | M01 | Branches integrity | API-IAM-006 | UI-IAM-02 | AC-005 AT-005 | done | `test_access.py`. |
| FR-006 | M | M01 | Branches controls | API-IAM-005 | UI-IAM-02 | AC-006 AT-006 | done | `test_access.py`. |
| FR-007 | M | M01 | Users integrity | API-IAM-011 | UI-IAM-03 | AC-007 AT-007 | done | `test_access.py`. |
| FR-008 | M | M01 | Users controls | API-IAM-010 | UI-IAM-03 | AC-008 AT-008 | done | `test_access.py`. |
| FR-009 | M | M01 | Memberships integrity | API-IAM-018 | UI-IAM-04 | AC-009 AT-009 | done | `test_access.py`. |
| FR-010 | M | M01 | Memberships controls | API-IAM-017 | UI-IAM-04 | AC-010 AT-010 | done | `test_access.py`. |
| FR-011 | M | M01 | Access events integrity | API-IAM-023 | UI-IAM-05 | AC-011 AT-011 ; TS-007 | done | `test_access.py`. `user_id` is empty when the login used is unknown. |
| FR-012 | M | M01 | Access events controls | API-IAM-022 | UI-IAM-05 | AC-012 AT-012 | done | `test_access.py`. |
| FR-013 | M | M02 | Accounts • merge | API-ACC-005 | UI-ACC-01 | AC-013 AT-013 ; TS-008 | done | `test_accounts.py`. Data steward only. Retired id keeps answering with the survivor. |
| FR-014 | M | M02 | Accounts • match | API-ACC-006 | UI-ACC-01 | AC-014 AT-014 ; TS-009 | done | `test_accounts.py`. Suggests candidates only; never merges by itself. |
| FR-015 | M | M02 | Accounts integrity | API-ACC-002 | UI-ACC-01 | AC-015 AT-015 | done | `test_accounts.py`. |
| FR-016 | M | M02 | Accounts controls | API-ACC-001 | UI-ACC-01 | AC-016 AT-016 | done | `test_accounts.py`. Sales representatives cannot create accounts or change owners (section 16.4). |
| FR-017 | M | M02 | Sites integrity | API-ACC-009 | UI-ACC-02 | AC-017 AT-017 | done | `test_accounts.py`. |
| FR-018 | M | M02 | Sites controls | API-ACC-008 | UI-ACC-02 | AC-018 AT-018 | done | `test_accounts.py`. |
| FR-019 | M | M02 | Contacts integrity | API-ACC-014 | UI-ACC-03 | AC-019 AT-019 | done | `test_accounts.py`. |
| FR-020 | M | M02 | Contacts controls | API-ACC-013 | UI-ACC-03 | AC-020 AT-020 | done | `test_accounts.py`. |
| FR-021 | M | M02 | Channels integrity | API-ACC-019 | UI-ACC-04 | AC-021 AT-021 | done | `test_accounts.py`. Addresses are encrypted at rest and masked; `reveal` is an added, audited endpoint. |
| FR-022 | M | M02 | Channels controls | API-ACC-018 | UI-ACC-04 | AC-022 AT-022 | done | `test_accounts.py`. |
| FR-023 | M | M02 | Merges integrity | API-ACC-024 | UI-ACC-05 | AC-023 AT-023 ; TS-014 | done | `test_accounts.py`. |
| FR-024 | M | M02 | Merges controls | API-ACC-023 | UI-ACC-05 | AC-024 AT-024 | done | `test_accounts.py`. |
| FR-025 | M | M03 | Leads • convert | API-LEA-005 | UI-LEA-01 | AC-025 AT-025 ; TS-015 | todo | |
| FR-026 | M | M03 | Leads • qualify | API-LEA-006 | UI-LEA-01 | AC-026 AT-026 ; TS-016 | todo | |
| FR-027 | M | M03 | Leads integrity | API-LEA-002 | UI-LEA-01 | AC-027 AT-027 | todo | |
| FR-028 | M | M03 | Leads controls | API-LEA-001 | UI-LEA-01 | AC-028 AT-028 | todo | |
| FR-029 | M | M03 | Sources integrity | API-LEA-010 | UI-LEA-02 | AC-029 AT-029 | todo | |
| FR-030 | M | M03 | Sources controls | API-LEA-009 | UI-LEA-02 | AC-030 AT-030 | todo | |
| FR-031 | M | M03 | Routing rules integrity | API-LEA-015 | UI-LEA-03 | AC-031 AT-031 | todo | |
| FR-032 | M | M03 | Routing rules controls | API-LEA-014 | UI-LEA-03 | AC-032 AT-032 | todo | |
| FR-033 | M | M03 | Qualifications integrity | API-LEA-020 | UI-LEA-04 | AC-033 AT-033 | todo | |
| FR-034 | M | M03 | Qualifications controls | API-LEA-019 | UI-LEA-04 | AC-034 AT-034 | todo | |
| FR-035 | M | M03 | Conversions integrity | API-LEA-025 | UI-LEA-05 | AC-035 AT-035 ; TS-021 | todo | |
| FR-036 | M | M03 | Conversions controls | API-LEA-024 | UI-LEA-05 | AC-036 AT-036 | todo | |
| FR-037 | M | M04 | Pipeline • forecast | API-OPP-005 | UI-OPP-01 | AC-037 AT-037 ; TS-022 | todo | |
| FR-038 | M | M04 | Pipeline • win | API-OPP-006 | UI-OPP-01 | AC-038 AT-038 ; TS-023 | todo | |
| FR-039 | M | M04 | Opportunities integrity | API-OPP-002 | UI-OPP-01 | AC-039 AT-039 | todo | |
| FR-040 | M | M04 | Opportunities controls | API-OPP-001 | UI-OPP-01 | AC-040 AT-040 | todo | |
| FR-041 | M | M04 | Stages integrity | API-OPP-010 | UI-OPP-02 | AC-041 AT-041 | todo | |
| FR-042 | M | M04 | Stages controls | API-OPP-009 | UI-OPP-02 | AC-042 AT-042 | todo | |
| FR-043 | M | M04 | Stage events integrity | API-OPP-015 | UI-OPP-03 | AC-043 AT-043 ; TS-026 | todo | |
| FR-044 | M | M04 | Stage events controls | API-OPP-014 | UI-OPP-03 | AC-044 AT-044 | todo | |
| FR-045 | M | M04 | Losses integrity | API-OPP-017 | UI-OPP-04 | AC-045 AT-045 | todo | |
| FR-046 | M | M04 | Losses controls | API-OPP-016 | UI-OPP-04 | AC-046 AT-046 | todo | |
| FR-047 | M | M04 | Stakeholders integrity | API-OPP-022 | UI-OPP-05 | AC-047 AT-047 | todo | |
| FR-048 | M | M04 | Stakeholders controls | API-OPP-021 | UI-OPP-05 | AC-048 AT-048 | todo | |
| FR-049 | M | M05 | Activities • complete | API-ACT-005 | UI-ACT-01 | AC-049 AT-049 ; TS-029 | todo | |
| FR-050 | M | M05 | Activities • reschedule | API-ACT-006 | UI-ACT-01 | AC-050 AT-050 ; TS-030 | todo | |
| FR-051 | M | M05 | Tasks integrity | API-ACT-002 | UI-ACT-01 | AC-051 AT-051 | todo | |
| FR-052 | M | M05 | Tasks controls | API-ACT-001 | UI-ACT-01 | AC-052 AT-052 | todo | |
| FR-053 | M | M05 | Calls integrity | API-ACT-009 | UI-ACT-02 | AC-053 AT-053 | todo | |
| FR-054 | M | M05 | Calls controls | API-ACT-008 | UI-ACT-02 | AC-054 AT-054 | todo | |
| FR-055 | M | M05 | Meetings integrity | API-ACT-012 | UI-ACT-03 | AC-055 AT-055 | todo | |
| FR-056 | M | M05 | Meetings controls | API-ACT-011 | UI-ACT-03 | AC-056 AT-056 | todo | |
| FR-057 | M | M05 | Reminders integrity | API-ACT-017 | UI-ACT-04 | AC-057 AT-057 | todo | |
| FR-058 | M | M05 | Reminders controls | API-ACT-016 | UI-ACT-04 | AC-058 AT-058 | todo | |
| FR-059 | M | M05 | Notes integrity | API-ACT-022 | UI-ACT-05 | AC-059 AT-059 | todo | |
| FR-060 | M | M05 | Notes controls | API-ACT-021 | UI-ACT-05 | AC-060 AT-060 | todo | |
| FR-061 | M | M06 | Quotations • calculate | API-QTE-005 | UI-QTE-01 | AC-061 AT-061 ; TS-036 | todo | |
| FR-062 | M | M06 | Quotations • approve | API-QTE-006 | UI-QTE-01 | AC-062 AT-062 ; TS-037 | todo | |
| FR-063 | M | M06 | Quotes integrity | API-QTE-002 | UI-QTE-01 | AC-063 AT-063 | todo | |
| FR-064 | M | M06 | Quotes controls | API-QTE-001 | UI-QTE-01 | AC-064 AT-064 | todo | |
| FR-065 | M | M06 | Products integrity | API-QTE-012 | UI-QTE-02 | AC-065 AT-065 | todo | |
| FR-066 | M | M06 | Products controls | API-QTE-011 | UI-QTE-02 | AC-066 AT-066 | todo | |
| FR-067 | M | M06 | Quote lines integrity | API-QTE-017 | UI-QTE-03 | AC-067 AT-067 | todo | |
| FR-068 | M | M06 | Quote lines controls | API-QTE-016 | UI-QTE-03 | AC-068 AT-068 | todo | |
| FR-069 | M | M06 | Approvals integrity | API-QTE-021 | UI-QTE-04 | AC-069 AT-069 ; TS-041 | todo | |
| FR-070 | M | M06 | Approvals controls | API-QTE-020 | UI-QTE-04 | AC-070 AT-070 | todo | |
| FR-071 | M | M06 | Acceptances integrity | API-QTE-023 | UI-QTE-05 | AC-071 AT-071 ; TS-042 | todo | |
| FR-072 | M | M06 | Acceptances controls | API-QTE-022 | UI-QTE-05 | AC-072 AT-072 | todo | |
| FR-073 | M | M07 | Preferences • withdraw | API-CNS-005 | UI-CNS-01 | AC-073 AT-073 ; TS-043 | todo | |
| FR-074 | M | M07 | Preferences • redact | API-CNS-006 | UI-CNS-01 | AC-074 AT-074 ; TS-044 | todo | |
| FR-075 | M | M07 | Preferences integrity | API-CNS-002 | UI-CNS-01 | AC-075 AT-075 | todo | |
| FR-076 | M | M07 | Preferences controls | API-CNS-001 | UI-CNS-01 | AC-076 AT-076 | todo | |
| FR-077 | M | M07 | Proofs integrity | API-CNS-009 | UI-CNS-02 | AC-077 AT-077 | todo | |
| FR-078 | M | M07 | Proofs controls | API-CNS-008 | UI-CNS-02 | AC-078 AT-078 | todo | |
| FR-079 | M | M07 | Withdrawals integrity | API-CNS-012 | UI-CNS-03 | AC-079 AT-079 ; TS-047 | todo | |
| FR-080 | M | M07 | Withdrawals controls | API-CNS-011 | UI-CNS-03 | AC-080 AT-080 | todo | |
| FR-081 | M | M07 | Holds integrity | API-CNS-014 | UI-CNS-04 | AC-081 AT-081 | todo | |
| FR-082 | M | M07 | Holds controls | API-CNS-013 | UI-CNS-04 | AC-082 AT-082 | todo | |
| FR-083 | M | M07 | Privacy requests integrity | API-CNS-019 | UI-CNS-05 | AC-083 AT-083 | todo | |
| FR-084 | M | M07 | Privacy requests controls | API-CNS-018 | UI-CNS-05 | AC-084 AT-084 | todo | |
| FR-085 | M | M08 | Campaigns • launch | API-MKT-005 | UI-MKT-01 | AC-085 AT-085 ; TS-050 | todo | |
| FR-086 | M | M08 | Campaigns • schedule | API-MKT-006 | UI-MKT-01 | AC-086 AT-086 ; TS-051 | todo | |
| FR-087 | M | M08 | Campaigns integrity | API-MKT-002 | UI-MKT-01 | AC-087 AT-087 | todo | |
| FR-088 | M | M08 | Campaigns controls | API-MKT-001 | UI-MKT-01 | AC-088 AT-088 | todo | |
| FR-089 | M | M08 | Segments integrity | API-MKT-010 | UI-MKT-02 | AC-089 AT-089 | todo | |
| FR-090 | M | M08 | Segments controls | API-MKT-009 | UI-MKT-02 | AC-090 AT-090 | todo | |
| FR-091 | M | M08 | Templates integrity | API-MKT-015 | UI-MKT-03 | AC-091 AT-091 | todo | |
| FR-092 | M | M08 | Templates controls | API-MKT-014 | UI-MKT-03 | AC-092 AT-092 | todo | |
| FR-093 | M | M08 | Recipients integrity | API-MKT-020 | UI-MKT-04 | AC-093 AT-093 ; TS-055 | todo | |
| FR-094 | M | M08 | Recipients controls | API-MKT-019 | UI-MKT-04 | AC-094 AT-094 | todo | |
| FR-095 | M | M08 | Responses integrity | API-MKT-023 | UI-MKT-05 | AC-095 AT-095 ; TS-056 | todo | |
| FR-096 | M | M08 | Responses controls | API-MKT-022 | UI-MKT-05 | AC-096 AT-096 | todo | |
| FR-097 | M | M09 | Support • escalate | API-SUP-005 | UI-SUP-01 | AC-097 AT-097 ; TS-057 | todo | |
| FR-098 | M | M09 | Support • resolve | API-SUP-006 | UI-SUP-01 | AC-098 AT-098 ; TS-058 | todo | |
| FR-099 | M | M09 | Cases integrity | API-SUP-002 | UI-SUP-01 | AC-099 AT-099 | todo | |
| FR-100 | M | M09 | Cases controls | API-SUP-001 | UI-SUP-01 | AC-100 AT-100 | todo | |
| FR-101 | M | M09 | Queues integrity | API-SUP-011 | UI-SUP-02 | AC-101 AT-101 | todo | |
| FR-102 | M | M09 | Queues controls | API-SUP-010 | UI-SUP-02 | AC-102 AT-102 | todo | |
| FR-103 | M | M09 | Targets integrity | API-SUP-016 | UI-SUP-03 | AC-103 AT-103 | todo | |
| FR-104 | M | M09 | Targets controls | API-SUP-015 | UI-SUP-03 | AC-104 AT-104 | todo | |
| FR-105 | M | M09 | Replies integrity | API-SUP-021 | UI-SUP-04 | AC-105 AT-105 | todo | |
| FR-106 | M | M09 | Replies controls | API-SUP-020 | UI-SUP-04 | AC-106 AT-106 | todo | |
| FR-107 | M | M09 | Escalations integrity | API-SUP-024 | UI-SUP-05 | AC-107 AT-107 ; TS-063 | todo | |
| FR-108 | M | M09 | Escalations controls | API-SUP-023 | UI-SUP-05 | AC-108 AT-108 | todo | |
| FR-109 | M | M10 | Renewals • renew | API-REN-005 | UI-REN-01 | AC-109 AT-109 ; TS-064 | todo | |
| FR-110 | M | M10 | Renewals • activate | API-REN-006 | UI-REN-01 | AC-110 AT-110 ; TS-065 | todo | |
| FR-111 | M | M10 | Agreements integrity | API-REN-002 | UI-REN-01 | AC-111 AT-111 | todo | |
| FR-112 | M | M10 | Agreements controls | API-REN-001 | UI-REN-01 | AC-112 AT-112 | todo | |
| FR-113 | M | M10 | Milestones integrity | API-REN-009 | UI-REN-02 | AC-113 AT-113 | todo | |
| FR-114 | M | M10 | Milestones controls | API-REN-008 | UI-REN-02 | AC-114 AT-114 | todo | |
| FR-115 | M | M10 | Renewals integrity | API-REN-014 | UI-REN-03 | AC-115 AT-115 ; TS-068 | todo | |
| FR-116 | M | M10 | Renewals controls | API-REN-013 | UI-REN-03 | AC-116 AT-116 | todo | |
| FR-117 | M | M10 | Surveys integrity | API-REN-017 | UI-REN-04 | AC-117 AT-117 | todo | |
| FR-118 | M | M10 | Surveys controls | API-REN-016 | UI-REN-04 | AC-118 AT-118 | todo | |
| FR-119 | M | M10 | Handoffs integrity | API-REN-022 | UI-REN-05 | AC-119 AT-119 ; TS-070 | todo | |
| FR-120 | M | M10 | Handoffs controls | API-REN-021 | UI-REN-05 | AC-120 AT-120 | todo | |
| FR-121 | M | M11 | Integration • commit | API-INT-005 | UI-INT-01 | AC-121 AT-121 ; TS-071 | done | `test_integration.py`. CSV only. Files are uploaded first through an added `/files` endpoint. |
| FR-122 | M | M11 | Integration • validate | API-INT-006 | UI-INT-01 | AC-122 AT-122 ; TS-072 | done | `test_integration.py`. |
| FR-123 | M | M11 | Imports integrity | API-INT-002 | UI-INT-01 | AC-123 AT-123 | done | `test_integration.py`. |
| FR-124 | M | M11 | Imports controls | API-INT-001 | UI-INT-01 | AC-124 AT-124 | done | `test_integration.py`. |
| FR-125 | M | M11 | Import rows integrity | API-INT-009 | UI-INT-02 | AC-125 AT-125 ; TS-074 | done | `test_integration.py`. |
| FR-126 | M | M11 | Import rows controls | API-INT-008 | UI-INT-02 | AC-126 AT-126 | done | `test_integration.py`. |
| FR-127 | M | M11 | Connectors integrity | API-INT-012 | UI-INT-03 | AC-127 AT-127 | done | `test_integration.py`. |
| FR-128 | M | M11 | Connectors controls | API-INT-011 | UI-INT-03 | AC-128 AT-128 | done | `test_integration.py`. |
| FR-129 | M | M11 | Outbox integrity | API-INT-017 | UI-INT-04 | AC-129 AT-129 ; TS-076 | done | `test_integration.py`. The outbox records and retries; no provider transport is connected yet (open decision OD-06). |
| FR-130 | M | M11 | Outbox controls | API-INT-016 | UI-INT-04 | AC-130 AT-130 | done | `test_integration.py`. |
| FR-131 | M | M11 | Receipts integrity | API-INT-020 | UI-INT-05 | AC-131 AT-131 ; TS-077 | done | `test_integration.py`. Recorded by a service function; no public callback endpoint until a provider is chosen (OD-06). |
| FR-132 | M | M11 | Receipts controls | API-INT-019 | UI-INT-05 | AC-132 AT-132 | done | `test_integration.py`. |
| FR-133 | M | M12 | Governance • inspect | API-AUD-003 | UI-AUD-01 | AC-133 AT-133 ; TS-078 | done | `test_governance.py`. |
| FR-134 | M | M12 | Governance • export | API-AUD-004 | UI-AUD-01 | AC-134 AT-134 ; TS-079 | done | `test_governance.py`. Needs an approval by an administrator for a named auditor and time window. |
| FR-135 | M | M12 | Audit events integrity | API-AUD-002 | UI-AUD-01 | AC-135 AT-135 ; TS-080 | done | `test_governance.py`. |
| FR-136 | M | M12 | Audit events controls | API-AUD-001 | UI-AUD-01 | AC-136 AT-136 | done | `test_governance.py`. |
| FR-137 | M | M12 | Exports integrity | API-AUD-006 | UI-AUD-02 | AC-137 AT-137 | done | `test_governance.py`. |
| FR-138 | M | M12 | Exports controls | API-AUD-005 | UI-AUD-02 | AC-138 AT-138 | done | `test_governance.py`. |
| FR-139 | M | M12 | Rate cards integrity | API-AUD-011 | UI-AUD-03 | AC-139 AT-139 | done | `test_governance.py`. |
| FR-140 | M | M12 | Rate cards controls | API-AUD-010 | UI-AUD-03 | AC-140 AT-140 | done | `test_governance.py`. |
| FR-141 | M | M12 | Tax codes integrity | API-AUD-016 | UI-AUD-04 | AC-141 AT-141 | done | `test_governance.py`. |
| FR-142 | M | M12 | Tax codes controls | API-AUD-015 | UI-AUD-04 | AC-142 AT-142 | done | `test_governance.py`. |
| FR-143 | M | M12 | Retention rules integrity | API-AUD-021 | UI-AUD-05 | AC-143 AT-143 | done | `test_governance.py`. Daily job inside the API process; `calls` and `holds` tables exist early for this and for merges. |
| FR-144 | M | M12 | Retention rules controls | API-AUD-020 | UI-AUD-05 | AC-144 AT-144 | done | `test_governance.py`. |
| FR-145 | M | M13 | Analytics • run | API-RPT-005 | UI-RPT-01 | AC-145 AT-145 ; TS-085 | todo | |
| FR-146 | M | M13 | Analytics • snapshot | API-RPT-006 | UI-RPT-01 | AC-146 AT-146 ; TS-086 | todo | |
| FR-147 | M | M13 | Reports integrity | API-RPT-002 | UI-RPT-01 | AC-147 AT-147 | todo | |
| FR-148 | M | M13 | Reports controls | API-RPT-001 | UI-RPT-01 | AC-148 AT-148 | todo | |
| FR-149 | M | M13 | Subscriptions integrity | API-RPT-009 | UI-RPT-02 | AC-149 AT-149 | todo | |
| FR-150 | M | M13 | Subscriptions controls | API-RPT-008 | UI-RPT-02 | AC-150 AT-150 | todo | |
| FR-151 | M | M13 | Snapshots integrity | API-RPT-014 | UI-RPT-03 | AC-151 AT-151 ; TS-089 | todo | |
| FR-152 | M | M13 | Snapshots controls | API-RPT-013 | UI-RPT-03 | AC-152 AT-152 | todo | |
| FR-153 | M | M13 | Targets sales integrity | API-RPT-016 | UI-RPT-04 | AC-153 AT-153 | todo | |
| FR-154 | M | M13 | Targets sales controls | API-RPT-015 | UI-RPT-04 | AC-154 AT-154 | todo | |
| FR-155 | M | M13 | Attributions integrity | API-RPT-021 | UI-RPT-05 | AC-155 AT-155 | todo | |
| FR-156 | M | M13 | Attributions controls | API-RPT-020 | UI-RPT-05 | AC-156 AT-156 | todo | |

## Phase 1 notes (choices made where the SRS left room)
- **Tenant isolation** is enforced twice: an ORM filter that refuses queries without a tenant, and forced PostgreSQL row-level security for the API's own database role. `tenants` itself has no row security; the API role can only read it.
- **Lists** use `page` / `page_size` (at most 100) rather than cursors.
- **Added endpoints**: file upload, channel lookup and reveal, contact CSV export, rejected-rows CSV, authenticator reset, dashboard and notifications.
- **Sign-in and API rate limits** are counted in memory, so the API runs as one worker. Move them to a shared store before adding workers.
- **Not in this phase**: provider delivery and callbacks (OD-06), authenticator recovery codes, and every requirement still marked `todo`.
