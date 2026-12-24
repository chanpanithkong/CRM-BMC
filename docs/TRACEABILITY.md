# Traceability — CRM SRS

Status: `todo` → `api` (backend + tests) → `ui` (page) → `done` (acceptance test passes). `partial`: built and tested as far as this phase allows; the note says what is missing.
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
| FR-025 | M | M03 | Leads • convert | API-LEA-005 | UI-LEA-01 | AC-025 AT-025 ; TS-015 | done | `test_leads.py`. A repeat or simultaneous conversion returns the first result. The contact is the verified owner of the lead's address, or the one the user picks. |
| FR-026 | M | M03 | Leads • qualify | API-LEA-006 | UI-LEA-01 | AC-026 AT-026 ; TS-016 | done | `test_leads.py`. All missing conditions are listed together. |
| FR-027 | M | M03 | Leads integrity | API-LEA-002 | UI-LEA-01 | AC-027 AT-027 | done | `test_leads.py`. Address text is kept as entered; only a valid email, phone or Telegram address counts as reachable. |
| FR-028 | M | M03 | Leads controls | API-LEA-001 | UI-LEA-01 | AC-028 AT-028 | done | `test_leads.py`. The source cannot be edited after capture and is copied to the opportunity. |
| FR-029 | M | M03 | Sources integrity | API-LEA-010 | UI-LEA-02 | AC-029 AT-029 | done | `test_leads.py`. |
| FR-030 | M | M03 | Sources controls | API-LEA-009 | UI-LEA-02 | AC-030 AT-030 | done | `test_leads.py`. `active` flag added to sources. |
| FR-031 | M | M03 | Routing rules integrity | API-LEA-015 | UI-LEA-03 | AC-031 AT-031 | done | `test_leads.py`. |
| FR-032 | M | M03 | Routing rules controls | API-LEA-014 | UI-LEA-03 | AC-032 AT-032 | done | `test_leads.py`. Eligible = active branch with an active seller. The rule sets the branch and suggests the seller with the fewest leads in progress; `owner_id` stays required. |
| FR-033 | M | M03 | Qualifications integrity | API-LEA-020 | UI-LEA-04 | AC-033 AT-033 | done | `test_leads.py`. |
| FR-034 | M | M03 | Qualifications controls | API-LEA-019 | UI-LEA-04 | AC-034 AT-034 | done | `test_leads.py`. Currencies: USD and KHR. |
| FR-035 | M | M03 | Conversions integrity | API-LEA-025 | UI-LEA-05 | AC-035 AT-035 ; TS-021 | done | `test_leads.py`. |
| FR-036 | M | M03 | Conversions controls | API-LEA-024 | UI-LEA-05 | AC-036 AT-036 | done | `test_leads.py`. Unique per lead in the database. |
| FR-037 | M | M04 | Pipeline • forecast | API-OPP-005 | UI-OPP-01 | AC-037 AT-037 ; TS-022 | done | `test_pipeline.py`. Totals are kept per currency. |
| FR-038 | M | M04 | Pipeline • win | API-OPP-006 | UI-OPP-01 | AC-038 AT-038 ; TS-023 | done | `test_pipeline.py`, `test_quote_revisions.py`. The newest issued revision must be accepted; billing connectors are told once. |
| FR-039 | M | M04 | Opportunities integrity | API-OPP-002 | UI-OPP-01 | AC-039 AT-039 | done | `test_pipeline.py`. |
| FR-040 | M | M04 | Opportunities controls | API-OPP-001 | UI-OPP-01 | AC-040 AT-040 | done | `test_pipeline.py`. Creating a loss record also closes the deal, so the two never disagree. |
| FR-041 | M | M04 | Stages integrity | API-OPP-010 | UI-OPP-02 | AC-041 AT-041 | done | `test_pipeline.py`. |
| FR-042 | M | M04 | Stages controls | API-OPP-009 | UI-OPP-02 | AC-042 AT-042 | done | `test_pipeline.py`. |
| FR-043 | M | M04 | Stage events integrity | API-OPP-015 | UI-OPP-03 | AC-043 AT-043 ; TS-026 | done | `test_pipeline.py`. |
| FR-044 | M | M04 | Stage events controls | API-OPP-014 | UI-OPP-03 | AC-044 AT-044 | done | `test_pipeline.py`. Creation is not a stage change; the first event is the first move. |
| FR-045 | M | M04 | Losses integrity | API-OPP-017 | UI-OPP-04 | AC-045 AT-045 | done | `test_pipeline.py`. |
| FR-046 | M | M04 | Losses controls | API-OPP-016 | UI-OPP-04 | AC-046 AT-046 | done | `test_pipeline.py`. |
| FR-047 | M | M04 | Stakeholders integrity | API-OPP-022 | UI-OPP-05 | AC-047 AT-047 | done | `test_pipeline.py`. |
| FR-048 | M | M04 | Stakeholders controls | API-OPP-021 | UI-OPP-05 | AC-048 AT-048 | done | `test_pipeline.py`. Same deal, contact and role: 409 and one row. |
| FR-049 | M | M05 | Activities • complete | API-ACT-005 | UI-ACT-01 | AC-049 AT-049 ; TS-029 | done | `test_activities.py`. A second attempt answers 409. |
| FR-050 | M | M05 | Activities • reschedule | API-ACT-006 | UI-ACT-01 | AC-050 AT-050 ; TS-030 | done | `test_activities.py`. The due time changes only through reschedule. |
| FR-051 | M | M05 | Tasks integrity | API-ACT-002 | UI-ACT-01 | AC-051 AT-051 | done | `test_activities.py`. |
| FR-052 | M | M05 | Tasks controls | API-ACT-001 | UI-ACT-01 | AC-052 AT-052 | done | `test_activities.py`. |
| FR-053 | M | M05 | Calls integrity | API-ACT-009 | UI-ACT-02 | AC-053 AT-053 | done | `test_activities.py`. |
| FR-054 | M | M05 | Calls controls | API-ACT-008 | UI-ACT-02 | AC-054 AT-054 | done | `test_activities.py`. |
| FR-055 | M | M05 | Meetings integrity | API-ACT-012 | UI-ACT-03 | AC-055 AT-055 | done | `test_activities.py`. |
| FR-056 | M | M05 | Meetings controls | API-ACT-011 | UI-ACT-03 | AC-056 AT-056 | done | `test_activities.py`. |
| FR-057 | M | M05 | Reminders integrity | API-ACT-017 | UI-ACT-04 | AC-057 AT-057 | done | `test_activities.py`. |
| FR-058 | M | M05 | Reminders controls | API-ACT-016 | UI-ACT-04 | AC-058 AT-058 | done | `test_activities.py`. Delivered as an in-app notification within `REMINDER_INTERVAL_SECONDS` (30). |
| FR-059 | M | M05 | Notes integrity | API-ACT-022 | UI-ACT-05 | AC-059 AT-059 | done | `test_activities.py`. |
| FR-060 | M | M05 | Notes controls | API-ACT-021 | UI-ACT-05 | AC-060 AT-060 | done | `test_activities.py`, `test_quote_revisions.py`. The customer copy holds external notes only. |
| FR-061 | M | M06 | Quotations • calculate | API-QTE-005 | UI-QTE-01 | AC-061 AT-061 ; TS-036 | done | `test_quotes.py`. |
| FR-062 | M | M06 | Quotations • approve | API-QTE-006 | UI-QTE-01 | AC-062 AT-062 ; TS-037 | done | `test_quotes.py`. |
| FR-063 | M | M06 | Quotes integrity | API-QTE-002 | UI-QTE-01 | AC-063 AT-063 | done | `test_quotes.py`. |
| FR-064 | M | M06 | Quotes controls | API-QTE-001 | UI-QTE-01 | AC-064 AT-064 | done | `test_quotes.py`. |
| FR-065 | M | M06 | Products integrity | API-QTE-012 | UI-QTE-02 | AC-065 AT-065 | done | `test_quotes.py`. |
| FR-066 | M | M06 | Products controls | API-QTE-011 | UI-QTE-02 | AC-066 AT-066 | done | `test_quotes.py`. |
| FR-067 | M | M06 | Quote lines integrity | API-QTE-017 | UI-QTE-03 | AC-067 AT-067 | done | `test_quotes.py`. |
| FR-068 | M | M06 | Quote lines controls | API-QTE-016 | UI-QTE-03 | AC-068 AT-068 | done | `test_quotes.py`. |
| FR-069 | M | M06 | Approvals integrity | API-QTE-021 | UI-QTE-04 | AC-069 AT-069 ; TS-041 | done | `test_quote_revisions.py`. |
| FR-070 | M | M06 | Approvals controls | API-QTE-020 | UI-QTE-04 | AC-070 AT-070 | done | `test_quote_revisions.py`. |
| FR-071 | M | M06 | Acceptances integrity | API-QTE-023 | UI-QTE-05 | AC-071 AT-071 ; TS-042 | done | `test_quote_revisions.py`. |
| FR-072 | M | M06 | Acceptances controls | API-QTE-022 | UI-QTE-05 | AC-072 AT-072 | done | `test_quote_revisions.py`. |
| FR-073 | M | M07 | Preferences • withdraw | API-CNS-005 | UI-CNS-01 | AC-073 AT-073 ; TS-043 | done | `test_preferences.py`, `test_campaigns.py`. The sending queue asks `services/consent.allowed` right before each message. |
| FR-074 | M | M07 | Preferences • redact | API-CNS-006 | UI-CNS-01 | AC-074 AT-074 ; TS-044 | done | `test_preferences.py`. |
| FR-075 | M | M07 | Preferences integrity | API-CNS-002 | UI-CNS-01 | AC-075 AT-075 | done | `test_preferences.py`. |
| FR-076 | M | M07 | Preferences controls | API-CNS-001 | UI-CNS-01 | AC-076 AT-076 | done | `test_preferences.py`. |
| FR-077 | M | M07 | Proofs integrity | API-CNS-009 | UI-CNS-02 | AC-077 AT-077 | done | `test_preferences.py`. |
| FR-078 | M | M07 | Proofs controls | API-CNS-008 | UI-CNS-02 | AC-078 AT-078 | done | `test_preferences.py`. |
| FR-079 | M | M07 | Withdrawals integrity | API-CNS-012 | UI-CNS-03 | AC-079 AT-079 ; TS-047 | done | `test_preferences.py`. |
| FR-080 | M | M07 | Withdrawals controls | API-CNS-011 | UI-CNS-03 | AC-080 AT-080 | done | `test_preferences.py`, `test_campaigns.py`. The sending queue asks `services/consent.allowed` right before each message. |
| FR-081 | M | M07 | Holds integrity | API-CNS-014 | UI-CNS-04 | AC-081 AT-081 | done | `test_preferences.py`. |
| FR-082 | M | M07 | Holds controls | API-CNS-013 | UI-CNS-04 | AC-082 AT-082 | done | `test_preferences.py`. |
| FR-083 | M | M07 | Privacy requests integrity | API-CNS-019 | UI-CNS-05 | AC-083 AT-083 | done | `test_preferences.py`. |
| FR-084 | M | M07 | Privacy requests controls | API-CNS-018 | UI-CNS-05 | AC-084 AT-084 | done | `test_preferences.py`. |
| FR-085 | M | M08 | Campaigns • launch | API-MKT-005 | UI-MKT-01 | AC-085 AT-085 ; TS-050 | done | `test_campaigns.py`. Permission is checked again for each message just before it is sent. |
| FR-086 | M | M08 | Campaigns • schedule | API-MKT-006 | UI-MKT-01 | AC-086 AT-086 ; TS-051 | done | `test_campaigns.py`. One message per address; the scheduling answer lists duplicates and people without permission. |
| FR-087 | M | M08 | Campaigns integrity | API-MKT-002 | UI-MKT-01 | AC-087 AT-087 | done | `test_campaigns.py`. |
| FR-088 | M | M08 | Campaigns controls | API-MKT-001 | UI-MKT-01 | AC-088 AT-088 | done | `test_campaigns.py`. Nothing leaves before the launch time. |
| FR-089 | M | M08 | Segments integrity | API-MKT-010 | UI-MKT-02 | AC-089 AT-089 | done | `test_campaigns.py`. |
| FR-090 | M | M08 | Segments controls | API-MKT-009 | UI-MKT-02 | AC-090 AT-090 | done | `test_campaigns.py`. Fields: province, account, language, medium, deal status. |
| FR-091 | M | M08 | Templates integrity | API-MKT-015 | UI-MKT-03 | AC-091 AT-091 | done | `test_campaigns.py`. |
| FR-092 | M | M08 | Templates controls | API-MKT-014 | UI-MKT-03 | AC-092 AT-092 | done | `test_campaigns.py`. Checked when saving and again when scheduling. |
| FR-093 | M | M08 | Recipients integrity | API-MKT-020 | UI-MKT-04 | AC-093 AT-093 ; TS-055 | done | `test_campaigns.py`. `test_isolation.py`. |
| FR-094 | M | M08 | Recipients controls | API-MKT-019 | UI-MKT-04 | AC-094 AT-094 | done | `test_campaigns.py`. |
| FR-095 | M | M08 | Responses integrity | API-MKT-023 | UI-MKT-05 | AC-095 AT-095 ; TS-056 | done | `test_campaigns.py`. `test_isolation.py`. |
| FR-096 | M | M08 | Responses controls | API-MKT-022 | UI-MKT-05 | AC-096 AT-096 | done | `test_campaigns.py`. Unique event key per recipient. |
| FR-097 | M | M09 | Support • escalate | API-SUP-005 | UI-SUP-01 | AC-097 AT-097 ; TS-057 | done | `test_support.py`. A private note does not stop the clock. |
| FR-098 | M | M09 | Support • resolve | API-SUP-006 | UI-SUP-01 | AC-098 AT-098 ; TS-058 | done | `test_support.py`. A retry sends no second message. |
| FR-099 | M | M09 | Cases integrity | API-SUP-002 | UI-SUP-01 | AC-099 AT-099 | done | `test_support.py`. |
| FR-100 | M | M09 | Cases controls | API-SUP-001 | UI-SUP-01 | AC-100 AT-100 | done | `test_support.py`. |
| FR-101 | M | M09 | Queues integrity | API-SUP-011 | UI-SUP-02 | AC-101 AT-101 | done | `test_support.py`. |
| FR-102 | M | M09 | Queues controls | API-SUP-010 | UI-SUP-02 | AC-102 AT-102 | done | `test_support.py`. The case stays visible as unassigned and managers are told. |
| FR-103 | M | M09 | Targets integrity | API-SUP-016 | UI-SUP-03 | AC-103 AT-103 | done | `test_support.py`. |
| FR-104 | M | M09 | Targets controls | API-SUP-015 | UI-SUP-03 | AC-104 AT-104 | done | `test_support.py`. Minutes run day and night. |
| FR-105 | M | M09 | Replies integrity | API-SUP-021 | UI-SUP-04 | AC-105 AT-105 | done | `test_support.py`. |
| FR-106 | M | M09 | Replies controls | API-SUP-020 | UI-SUP-04 | AC-106 AT-106 | done | `test_support.py`. Private notes are never queued. |
| FR-107 | M | M09 | Escalations integrity | API-SUP-024 | UI-SUP-05 | AC-107 AT-107 ; TS-063 | done | `test_support.py`. `test_isolation.py`. |
| FR-108 | M | M09 | Escalations controls | API-SUP-023 | UI-SUP-05 | AC-108 AT-108 | done | `test_support.py`. One record per case and level, at most 3 levels. |
| FR-109 | M | M10 | Renewals • renew | API-REN-005 | UI-REN-01 | AC-109 AT-109 ; TS-064 | done | `test_renewals.py`. A daily job and the button share one path, so a cycle has one deal. |
| FR-110 | M | M10 | Renewals • activate | API-REN-006 | UI-REN-01 | AC-110 AT-110 ; TS-065 | done | `test_renewals.py`. Also opens the onboarding case. |
| FR-111 | M | M10 | Agreements integrity | API-REN-002 | UI-REN-01 | AC-111 AT-111 | done | `test_renewals.py`. |
| FR-112 | M | M10 | Agreements controls | API-REN-001 | UI-REN-01 | AC-112 AT-112 | done | `test_renewals.py`. The amount is entered, not taken from the forecast. |
| FR-113 | M | M10 | Milestones integrity | API-REN-009 | UI-REN-02 | AC-113 AT-113 | done | `test_renewals.py`. |
| FR-114 | M | M10 | Milestones controls | API-REN-008 | UI-REN-02 | AC-114 AT-114 | done | `test_renewals.py`. The owner is told once per date. |
| FR-115 | M | M10 | Renewals integrity | API-REN-014 | UI-REN-03 | AC-115 AT-115 ; TS-068 | done | `test_renewals.py`. Also `test_isolation.py`. |
| FR-116 | M | M10 | Renewals controls | API-REN-013 | UI-REN-03 | AC-116 AT-116 | done | `test_renewals.py`. |
| FR-117 | M | M10 | Surveys integrity | API-REN-017 | UI-REN-04 | AC-117 AT-117 | done | `test_renewals.py`. |
| FR-118 | M | M10 | Surveys controls | API-REN-016 | UI-REN-04 | AC-118 AT-118 | done | `test_renewals.py`. |
| FR-119 | M | M10 | Handoffs integrity | API-REN-022 | UI-REN-05 | AC-119 AT-119 ; TS-070 | done | `test_renewals.py`. Also `test_isolation.py`. |
| FR-120 | M | M10 | Handoffs controls | API-REN-021 | UI-REN-05 | AC-120 AT-120 | done | `test_renewals.py`. Acknowledged on the onboarding case. |
| FR-121 | M | M11 | Integration • commit | API-INT-005 | UI-INT-01 | AC-121 AT-121 ; TS-071 | done | `test_integration.py`. CSV only. Files are uploaded first through an added `/files` endpoint. |
| FR-122 | M | M11 | Integration • validate | API-INT-006 | UI-INT-01 | AC-122 AT-122 ; TS-072 | done | `test_integration.py`. |
| FR-123 | M | M11 | Imports integrity | API-INT-002 | UI-INT-01 | AC-123 AT-123 | done | `test_integration.py`. |
| FR-124 | M | M11 | Imports controls | API-INT-001 | UI-INT-01 | AC-124 AT-124 | done | `test_integration.py`. |
| FR-125 | M | M11 | Import rows integrity | API-INT-009 | UI-INT-02 | AC-125 AT-125 ; TS-074 | done | `test_integration.py`. |
| FR-126 | M | M11 | Import rows controls | API-INT-008 | UI-INT-02 | AC-126 AT-126 | done | `test_integration.py`. |
| FR-127 | M | M11 | Connectors integrity | API-INT-012 | UI-INT-03 | AC-127 AT-127 | done | `test_integration.py`. |
| FR-128 | M | M11 | Connectors controls | API-INT-011 | UI-INT-03 | AC-128 AT-128 | done | `test_integration.py`. |
| FR-129 | M | M11 | Outbox integrity | API-INT-017 | UI-INT-04 | AC-129 AT-129 ; TS-076 | done | `test_integration.py`. Also `test_exchange.py`: won deals are delivered to a billing connector, signed and retried. |
| FR-130 | M | M11 | Outbox controls | API-INT-016 | UI-INT-04 | AC-130 AT-130 | done | `test_integration.py`. |
| FR-131 | M | M11 | Receipts integrity | API-INT-020 | UI-INT-05 | AC-131 AT-131 ; TS-077 | done | `test_integration.py`. Also `test_exchange.py`: signed public callback endpoint. |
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
| FR-145 | M | M13 | Analytics • run | API-RPT-005 | UI-RPT-01 | AC-145 AT-145 ; TS-085 | done | `test_analytics.py`. 17 measures; totals per currency. |
| FR-146 | M | M13 | Analytics • snapshot | API-RPT-006 | UI-RPT-01 | AC-146 AT-146 ; TS-086 | done | `test_analytics.py`. Figures are stored, not recalculated. |
| FR-147 | M | M13 | Reports integrity | API-RPT-002 | UI-RPT-01 | AC-147 AT-147 | done | `test_analytics.py`. |
| FR-148 | M | M13 | Reports controls | API-RPT-001 | UI-RPT-01 | AC-148 AT-148 | done | `test_analytics.py`. Figures and the records behind them use the same scope. |
| FR-149 | M | M13 | Subscriptions integrity | API-RPT-009 | UI-RPT-02 | AC-149 AT-149 | done | `test_analytics.py`. |
| FR-150 | M | M13 | Subscriptions controls | API-RPT-008 | UI-RPT-02 | AC-150 AT-150 | done | `test_analytics.py`. Lost access stops the delivery. |
| FR-151 | M | M13 | Snapshots integrity | API-RPT-014 | UI-RPT-03 | AC-151 AT-151 ; TS-089 | done | `test_analytics.py`. |
| FR-152 | M | M13 | Snapshots controls | API-RPT-013 | UI-RPT-03 | AC-152 AT-152 | done | `test_analytics.py`. |
| FR-153 | M | M13 | Targets sales integrity | API-RPT-016 | UI-RPT-04 | AC-153 AT-153 | done | `test_analytics.py`. |
| FR-154 | M | M13 | Targets sales controls | API-RPT-015 | UI-RPT-04 | AC-154 AT-154 | done | `test_analytics.py`. One quota per seller, currency and month. |
| FR-155 | M | M13 | Attributions integrity | API-RPT-021 | UI-RPT-05 | AC-155 AT-155 | done | `test_analytics.py`. |
| FR-156 | M | M13 | Attributions controls | API-RPT-020 | UI-RPT-05 | AC-156 AT-156 | done | `test_analytics.py`. Total credit per deal is at most 100%. |

## Phase 1 notes (choices made where the SRS left room)
- **Tenant isolation** is enforced twice: an ORM filter that refuses queries without a tenant, and forced PostgreSQL row-level security for the API's own database role. `tenants` itself has no row security; the API role can only read it.
- **Lists** use `page` / `page_size` (at most 100) rather than cursors.
- **Added endpoints**: file upload, channel lookup and reveal, contact CSV export, rejected-rows CSV, authenticator reset, dashboard and notifications.
- **Sign-in and API rate limits** are shared through Redis when `REDIS_URL` is set (Docker sets it), and counted in memory otherwise.

## Phase 2 notes (choices made where the SRS left room)
- **Scope**: sellers see leads, deals and tasks assigned to them, and activity of their accounts' contacts; managers see their branch. Sellers assign work only to themselves.
- **Open decision OD-02** (qualification fields, stage probabilities): qualification uses need, budget and currency; a new workspace starts with no sources or stages, and sellers or managers add them. The demo has Discovery 20%, Proposal 60%, Negotiation 80%.
- **Fixed lists** replace free text for call outcome, stakeholder influence and note visibility, so duplicates and filters are reliable.
- **Lead scores** run from 0 to 100. Lead addresses are encrypted and masked like contact channels; showing one is logged.
- **Merged contacts**: lists filtered by a contact include activity from the records merged into it; new activity goes to the surviving contact.
- **Reminders** go to the task owner or a manager of the branch.
- **Added endpoints**: owner choices for leads, opportunities and tasks; branch choices and "which rule applies" for routing; lead address reveal; pipeline totals.

## Phase 3 notes (choices made where the SRS left room)
**Quotations**
- **Server-set figures**: revision, currency and every total. A total sent by a client is refused. USD rounds to 2 decimals and KHR to 0, half up, at each step.
- **Numbers**: revisions of a deal share one number, such as `QTE-PP-2026-000001-R01` and `-R02`.
- **Tax** is chosen from the codes in effect today; use a 0% code for exempt customers. After a rate change the quote must be calculated again.
- **Discount limit (OD-02)** is set per branch, 5% by default. It is compared with the discount against the price list, so cutting a line price counts too. Within the limit no reviewer is needed: issuing records both steps. Above it, a manager who did not write any of the terms approves. Only a manager can change an existing list price.
- **New terms** (price, quantity, discount, expiry, tax, lines) cancel an approval. Internal notes do not.
- **Current revision** is the newest one issued. A draft does not replace what the customer holds. Work lists and dashboard cards leave out closed deals and replaced revisions.
- **Exchange rate** is frozen when the quote is issued. The riel amount is for information and is not part of the total.
- **Expiry**: acceptance is refused from the day after the last valid day. A daily job then marks the quote expired.
- **Customer copy** is a printable A4 page, saved as PDF from the browser, with labels in both languages. View permission is enough, because sellers have no export permission.

**Preferences**
- **Purposes**: promotions and surveys need a permission with a proof newer than any withdrawal, and a verified address. Service replies are allowed until withdrawn. A refusal follows the address across contacts that share it.
- **Erasure** needs a verified erasure request and a second data steward. It keeps a one-way address fingerprint, decisions, evidence references, deals, signatures and the audit trail. A legal hold defers it and tells the stewards.
- **Holds** end only when someone releases them; the review date is a reminder.
- **Data file** for an access request is built on demand and never stored. It is available until 7 days after completion, and leaves out internal notes.
- **Dormant contacts**: a retention rule for `contacts` erases contacts with no recent activity or deals, except those on hold.
- **Raw import files** follow the retention rule for imports, not a contact's erasure.

**Added endpoints**: tax choices, new revision and customer copy for quotes; removing a quote line; releasing a hold; downloading a data file.

## Phase 4 notes (choices made where the SRS left room)
**Sending**
- **Message service (OD-06)** is a setting: `simulate` in development (recorded as sent, nothing leaves the computer), `off` in production until one is chosen, or `smtp` for email. Simulating is refused in production.
- **At most once**: a message is claimed before it is sent. If a send is interrupted and may have gone out, it is recorded as failed and not repeated.
- **Delivered** is only recorded when the service reports it. Plain SMTP reports refusals, not arrival, and has no opens or clicks; those need a provider with callbacks.

**Campaigns**
- One recipient per address, even when contacts share it. The subject, text and recipients are fixed when scheduling; only the launch time and notes can change after that.
- A campaign missed by more than 24 hours waits for someone to launch it by hand.
- Every promotion names its sender and carries a link to stop. The link opens a public page and changes nothing until the button is pressed, because mail scanners open links too.

**Support**
- Deadlines count elapsed time, day and night. Each missed interval adds a level, up to 3.
- Case messages that waited more than 24 hours are not sent.
- Reply text is encrypted with a key per case. Erasing the contact destroys the key.
- Managers can read cases but not open them (section 16.4).

**Renewals**
- The notice period is set per branch, 30 days by default. The renewal deal is created once per agreement and end date.
- If no active seller or contact is left, managers are told instead.

## Phase 5 notes (choices made where the SRS left room)
- **Running** a report needs view permission only; saving, changing and snapshots need update. A seller's figures cover their own work.
- **Currencies** are never added together. The exchange rate is shown for information.
- **Privileged changes** can be read by the administrator, audit reviewer, sales manager and business analyst.
- **Analysts** see deal and campaign numbers when giving credit, not customer names.
- **Scheduled jobs** appear in the audit trail as "System".
- **Subscriptions** deliver a snapshot and a notification inside the app, not an email attachment.

## Security, integration and operations
Added after phase 5. Tests are in `test_exchange.py`, `test_operations.py` and `test_platform_operations.py` unless named.

| Area | Built | Requirements |
|---|---|---|
| Website enquiries become leads | Signed, checked for source and external key, no duplicates | INT-01 |
| Billing hand-off | One signed event per won deal, retried, confirmed by event number; card data refused | INT-03, SEC-31 |
| Provider callbacks | Signature and time checked before a receipt is recorded | INT-05 |
| Customer accepts online | Random link that expires, limited per address, time and address logged | SEC-30 |
| Sign-in | Ten recovery codes, session limit, list of one's own sessions, temporary passwords that end after 7 days, second check on refresh; the signing key can be replaced without signing anyone out | SEC-02, 03, 04, 12 |
| Browser | Content policy with one-time codes, no framing, no server names | SEC-13, 14 |
| Moving from another system | Contacts, deals, agreements and consent with control totals; all or nothing. `test_migration.py` | FR-121, Appendix L |
| Invoices of the billing system | Compared with the accepted revision; differences wait for a manager. `test_invoices.py` | Appendix F |
| Account timeline | Everything about a customer in one list, limited to what the role may see. `test_timeline.py` | SRS scope, account page |
| Support access | Asked by an operator, approved by the customer, at most 24 hours, audited. `test_support_access.py` | SEC-33 |
| Own database for a large customer | Copy with comparison, separate health. `test_dedicated.py` | NFR-18 |
| Files | ClamAV scan before use; refused while the scanner is down | SEC-22 |
| Alerts to administrators | Repeated failed sign-ins, role changes, authenticator resets, large exports, broken audit chain, a stopped write into another workspace | SEC-23, 24 |
| Field keys | Can be replaced without stopping (`python -m app.cli reencrypt`) | SEC-16 |
| Limits | Shared between API processes through Redis | SEC-19 |
| Jobs | Three tries with growing waits, then an alert; shown on the Jobs page | NFR-16 |
| Backups | Encrypted daily copy, continuous log copy, 35 daily and 12 monthly, automatic restore test | NFR-12, 13, 40, 41, SEC-18 |
| Logs | API: 90 days as daily files, then one year encrypted with the backups. Other services: the last 500 MB only | SEC-29 (partly) |
| Maintenance notice | `python -m app.cli announce-maintenance`, at least 72 hours ahead unless marked urgent | NFR-11 |
| Keyboard shortcuts | List under Ctrl + / and in the account menu | NFR-25 |
| Security checklist | [Self-check](SECURITY_CHECKLIST.md) against ASVS 5.0 level 2 and the Top 10:2025 | SEC-27 (partly) |
| Threat analysis | [Draft](THREAT_MODEL.md), to be reviewed by a person | SEC-26 (partly) |
| Monitoring | JSON logs with request number, Prometheus figures, alert rules, Grafana dashboard, health checks | NFR-38, 39, 45 |
| Containers | Pinned versions, normal users, read-only where possible | NFR-42, SEC-28 |
| Build checks (CI) | Tests on SQLite and PostgreSQL, ruff, mypy, ESLint, Vitest, vulnerability scans of packages and of all three images, secret scan, page tests with at least 70% coverage, pictures of Khmer text, module boundaries, saved API description, start of a brand-new install | NFR-19, 20, 22, SEC-25, 26 |

### Acceptance checks under another name
| Checks | Test |
|---|---|
| AC-011, 023, 071, 093, 095, 107, 119, 125, 129, 131, 135 | `test_isolation.py`: a record of another workspace answers 404 without values |
| AC-044, 046, 089, 103, 114, 118, 126, 128, 138, 152, 154 | Tested together with their neighbour, for example `test_ac_043_044_...` |

## Speed
Lists stop counting at 10,000 and show "10,000+"; older records are reached with a search or filter.

Measured on a shared 4-core laptop with everything in Docker, against 100,000 contacts, 500,000 leads and 5 million activities spread over 50 sellers. 50 people worked at the same time for one minute.

| Target | Result | |
|---|---|---|
| Writes within 1 s (NFR-01) | 95% within 0.7 s | met |
| Reads within 300 ms (NFR-01) | 95% within 0.23 to 0.66 s, depending on the page; half within 0.07 to 0.31 s | **not met on this laptop** |
| Exact email search within 300 ms (NFR-03) | 95% within 226 ms | met |
| 20 activity writes per second (NFR-05) | held for 20 seconds, no failures; the 15 minutes were not run | partly checked |
| Reports within 5 s (NFR-08) | slowest 0.4 s | met |
| Pages: first view 1.5 s, ready 2.5 s, next page 1 s (NFR-02) | 0.18 s, 1.05 s and 0.37 s at most, with demo data and no network delay | met on this laptop |
| Export 100,000 rows within 2 minutes (NFR-08) | 23 s | met |
| Choose 10,000 campaign recipients within 5 minutes (NFR-09) | 4.5 s | met |

The slowest pages are the list of calls and searches by part of a name. Repeat the test on the real server before go-live (AC-NFR-01 asks for 30 minutes).

## Accessibility
Automatic WCAG 2.2 AA checks (axe) of every page of eight roles found no problems left. Phone, tablet and desktop widths, light and dark, English and Khmer were covered between them, not every combination for every role. A manual check with a keyboard and a screen reader is still to do (NFR-26).

## Choices and limits
- Backups stay on the same server until `BACKUP_REMOTE` points to storage elsewhere. The two-person approval for a restore (SEC-18) is a written procedure, not enforced by the software.
- The audit trail is copied into the encrypted backups. It is write-once only if object lock is turned on at that storage (SEC-23).
- Prometheus evaluates the alert rules, but sending them by email or chat needs an Alertmanager.
- The search indexes need `ILIKE` marked as leakproof, because of row-level security. Migrations do this when the database owner is allowed to; otherwise searches still work, but slowly.

## Not built or not checked
- A real mail provider and a real billing system: neither is chosen (OD-06). The connectors were tested against a test receiver.
- Support deadlines in business hours; they count elapsed time.
- Safari, Firefox and real phones; the full 30-minute load run on server hardware.
- An automatic scan (OWASP ZAP) of a test server before release (SEC-26).
- The three open points of the security checklist: they need the real server.
- An undo for a finished import.
- Penetration test, native Khmer review, user acceptance and legal advice need people outside development.
