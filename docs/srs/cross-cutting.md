# Cross-cutting requirements — ICT_BMC_Customer_Relationship_Management_SRS_v1.0

## Roles

| Code | Role | Description |
|---|---|---|
| Admin | Tenant administrator | Provision identities and connectors |
| Steward | Data steward | Review duplicates and privacy requests |
| Seller | Sales representative | Manage assigned deals and activities |
| Manager | Sales manager | Approve discounts and supervise branch pipeline |
| Marketer | Campaign manager | Manage eligible audiences and outreach |
| Agent | Support agent | Handle assigned queues and onboarding |
| Auditor | Audit reviewer | Inspect masked evidence and controlled exports |
| Analyst | Business analyst | Run scoped performance reports |

## Role-by-module permission matrix

| Role | IAM | ACC | LEA | OPP | ACT | QTE | CNS | MKT | SUP | REN | INT | AUD | RPT |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tenant administrator | VCUM | — | — | — | — | — | — | — | — | — | VCUM | VCUM | V |
| Data steward | — | VCUM | — | — | — | — | VCUM | — | — | — | — | — | V |
| Sales representative | — | VCU | VCUM | VCUM | VCUM | VCUM | V | — | — | VCUM | — | — | V |
| Sales manager | — | VCUMAE | VCUM | VCUMAE | VCUMAE | VCUMAE | V | — | VU | VCUMAE | — | — | VCUMAE |
| Campaign manager | — | V | — | — | — | — | V | VCUM | — | — | — | — | V |
| Support agent | — | V | — | — | — | V | V | — | VCUM | — | — | — | V |
| Audit reviewer | — | — | — | — | — | — | — | — | — | — | — | VE | V |
| Business analyst | — | — | — | — | — | — | — | — | — | — | — | — | VCUM |

## Non-functional requirements

| NFR ID | Category | Attribute | Measurable Requirement Specification |
|---|---|---|---|
| NFR-01 | Performance | API response time | At 50 concurrent users, p95 reads within 300 ms and writes within 1 s over 30 minutes. |
| NFR-02 | Performance | Page load time | Proposed: first contentful paint ≤ 1.5 s and interactive ≤ 2.5 s on a 20 Mbps connection for dashboard and list screens (cached assets); subsequent route changes ≤ 1 s. |
| NFR-03 | Performance | Lookup latency | Exact normalized email searches complete within 300 ms p95 at reference load. |
| NFR-04 | Performance | Concurrent users | Support 50 active users per tenant and 1,000 per cluster. |
| NFR-05 | Performance | Transaction throughput | Sustain 20 activity writes per second per tenant for 15 minutes without duplicates. |
| NFR-06 | Performance | Database performance | All list queries use indexed predicates; no query in the reference workload exceeds 200 ms at the reference data volume; slow-query log threshold 500 ms with alerting. |
| NFR-07 | Performance | Large dataset handling | Exercise filters over 100,000 contacts, 500,000 leads and 5 million activities. |
| NFR-08 | Performance | Report generation | Monthly pipeline p95 under 5 seconds. Export 100,000 rows within 2 minutes. |
| NFR-09 | Performance | Batch processing | Evaluate 10,000 campaign candidates in 5 minutes before dispatch. |
| NFR-10 | Availability | Service availability | Proposed cloud SLA: 99.5% monthly availability excluding announced maintenance windows (Sunday 00:00–04:00 Asia/Phnom_Penh); on-premises availability depends on customer infrastructure. |
| NFR-11 | Availability | Planned maintenance | Database migrations run with zero-downtime patterns (expand/contract); maintenance windows announced ≥ 72 hours in advance through in-app notification. |
| NFR-12 | Reliability | Data durability | No loss of committed transactions: PostgreSQL synchronous commit on; WAL archived continuously to encrypted object storage. |
| NFR-13 | Reliability | Recovery point objective | Proposed RPO ≤ 15 minutes (cloud) using continuous WAL archiving; on-premises RPO ≤ 24 hours minimum with daily backups, ≤ 15 minutes if WAL archiving is enabled. |
| NFR-14 | Reliability | Recovery time objective | Proposed RTO ≤ 4 hours for full restoration of a tenant or installation; documented runbook tested quarterly. |
| NFR-15 | Reliability | Idempotency | All state-changing endpoints marked idempotent accept an Idempotency-Key header; replays within 24 hours return the original response without side effects. |
| NFR-16 | Reliability | Background job resilience | Jobs retry up to 3 times with exponential backoff; failures are visible in Settings › Integrations & Data and alert administrators. |
| NFR-17 | Scalability | Horizontal scaling | API and worker containers are stateless and scale horizontally; sessions stored in PostgreSQL/Redis; file storage in S3-compatible storage. |
| NFR-18 | Scalability | Tenant growth | Architecture supports at least 500 CRM tenants on a shared cluster with per-tenant RLS; large tenants can be moved to a dedicated database without code change (configuration of connection routing). |
| NFR-19 | Maintainability | Modular monolith boundaries | Each module is a Python package with its own routers, services, repositories and schemas; cross-module calls use published service interfaces or domain events; import-linter rules enforce boundaries in CI. |
| NFR-20 | Maintainability | Code quality | Backend: ruff, mypy (strict for domain and services), pytest coverage ≥ 80% for domain services and ≥ 90% for the totals, tax, currency and forecast services. Frontend: ESLint, TypeScript strict, Vitest/Testing Library coverage ≥ 70% for components with logic. |
| NFR-21 | Maintainability | Database migrations | All schema changes via Alembic with reviewed migration scripts; every migration reversible or accompanied by a documented forward-fix; migrations tested on a production-size anonymized dataset before release. |
| NFR-22 | Maintainability | API versioning | Prefix /api/v1; breaking changes only in a new version; deprecations announced ≥ 6 months before removal; OpenAPI document generated on every build. |
| NFR-23 | Maintainability | Configuration over code | Tax rates, exchange rates, numbering, approval thresholds, discount limits, account mapping and templates are data; no tax rate is hard-coded. |
| NFR-24 | Usability | Learnability | Nine of ten trained sellers can qualify one lead in two minutes unaided. |
| NFR-25 | Usability | Keyboard operation | All data-entry screens support full keyboard operation with documented shortcuts (e.g. Ctrl+K search, Ctrl+S save, Esc close); sales screens are fully touch operable. |
| NFR-26 | Accessibility | WCAG conformance | User interface conforms to WCAG 2.2 Level AA for contrast, keyboard access, focus visibility, labels and error identification; verified with automated axe checks and manual review of key screens. |
| NFR-27 | Compatibility | Browser support | Latest two major versions of Chrome, Edge, Firefox and Safari (desktop) and Chrome on Android and Safari on iOS; Internet Explorer not supported. |
| NFR-28 | Compatibility | Device responsiveness | Layouts supported at ≥ 1280 px (desktop), 768–1279 px (tablet) and 360–767 px (mobile); support and sales screens optimized for 8–11 inch tablets and Android phones with camera. |
| NFR-29 | Compatibility | Printers | A4 quote PDFs preserve Khmer labels and repeated line headings across three pages. |
| NFR-30 | Localization | Khmer Unicode rendering | All UI text, PDFs, Excel exports and e-mails render Khmer Unicode correctly (no broken subscript consonants or vowel signs) using Noto Sans Khmer embedded in PDFs; verified by visual regression tests on a Khmer sample text set. |
| NFR-31 | Localization | Bilingual content | All user-facing strings externalized in next-intl message files (en, km); missing Khmer keys fall back to English and are reported in CI; translations reviewed by a native Khmer business user. |
| NFR-32 | Localization | Number, date and time formats | Dates displayed per user locale with Asia/Phnom_Penh time zone; stored as UTC TIMESTAMPTZ; KHR amounts displayed without decimals with ៛ symbol; USD with 2 decimals. |
| NFR-33 | Data | Monetary precision | All amounts NUMERIC(18,4); unit costs NUMERIC(18,6); exchange rates NUMERIC(18,8); FLOAT/DOUBLE prohibited in schema (CI check) and in calculations (Decimal only). |
| NFR-34 | Data | Data retention | Run daily expiry checks by category and exclude all held rows. |
| NFR-35 | Privacy | Personal data minimization | Mask all channel addresses in campaign previews. Log every reveal. |
| NFR-36 | Auditability | Audit coverage | Events of BR-AUD-01 are logged with user, time, IP, before/after values (masked for sensitive fields). |
| NFR-37 | Auditability | Traceability of numbers | Every forecast movement, quote and exported billing line links to its source document; every dashboard and report figure can be drilled to source documents. |
| NFR-38 | Operability | Observability | Structured JSON logs with request ID and tenant ID; Prometheus metrics (latency, error rate, queue depth, DB pool); dashboards and alerts for error rate > 2% over 5 minutes and p95 latency breaches. |
| NFR-39 | Operability | Health checks | Liveness and readiness endpoints for API and workers; container restart on failed liveness; load balancer removes unready instances. |
| NFR-40 | Backup | Backup schedule | Daily full logical/physical backup and continuous WAL archiving; object storage versioning; backups encrypted with AES-256 and stored in a separate location; retention 35 daily, 12 monthly. |
| NFR-41 | Backup | Restore testing | Monthly automated restore into an isolated environment with integrity checks (row counts, forecast balance reconciliation, quote balance check, audit chain verification). |
| NFR-42 | Deployment | Containerization | All services built as Docker images with pinned versions, non-root users and health checks; Docker Compose for single-server/on-premises; same images deployable to a container orchestrator for cloud. |
| NFR-43 | Deployment | Environment parity | Development, test, staging and production use identical images; configuration only via environment variables and secrets (Appendix J). |
| NFR-44 | Portability | On-premises installation | Single-server on-premises install on a Linux host with 8 vCPU, 32 GB RAM, 500 GB SSD (proposed minimum for one CRM with ≤ 50 users; 4 vCPU, 16 GB RAM for ≤ 15 users) completes from documented script in ≤ 2 hours. |
| NFR-45 | Supportability | Error diagnostics | Every error response includes a request_id; support can trace the request in logs without accessing business data. |

## Security requirements

| SEC ID | Category | Attribute | Measurable Requirement Specification |
|---|---|---|---|
| SEC-01 | Authentication | Password hashing | Passwords hashed with Argon2id (memory ≥ 64 MiB, iterations ≥ 3, parallelism 1, parameters reviewed annually per OWASP Password Storage Cheat Sheet); plaintext never logged or stored. |
| SEC-02 | Authentication | Multi-factor authentication | TOTP (RFC 6238) MFA enforced for Admin, Manager and Auditor (FR); recovery codes hashed; MFA reset requires administrator plus identity verification and is audited. |
| SEC-03 | Authentication | Token lifecycle | Access JWT lifetime ≤ 15 minutes signed with asymmetric keys (EdDSA or RS256) rotated at least every 90 days with key ID (kid); refresh tokens opaque, rotated on use, stored hashed, revocable; reuse detection revokes the family. |
| SEC-04 | Authentication | Session security | Refresh token cookie HttpOnly, Secure, SameSite=Strict, path-scoped; idle timeout 30 minutes (proposed), absolute 12 hours; concurrent session limit configurable. |
| SEC-05 | Authentication | Brute-force protection | Account lockout and IP throttling per FR; generic error messages; CAPTCHA after 3 failures from a new device (optional). |
| SEC-06 | Authorization | RBAC enforcement | Every route declares a permission dependency; deny by default; automated test fails the build if a route lacks a permission; object-level checks verify tenant, branch and record scope (sellers: assigned only). |
| SEC-07 | Authorization | Data isolation | PostgreSQL row-level security on all tenant tables using session variables set per transaction from the verified token; application DB role is not a superuser and cannot bypass RLS; cross-tenant access tests in CI. |
| SEC-08 | Authorization | Field-level security | Serialization layer removes restricted fields based on permissions (Section 16.4); exports and PDFs use the same serializers. |
| SEC-09 | Authorization | Segregation of duties | Reject all self-approvals including requests by dual-role users. |
| SEC-10 | Transport | TLS encryption | TLS 1.2 minimum, TLS 1.3 preferred, modern cipher suites only, HSTS max-age ≥ 1 year with includeSubDomains; HTTP redirected to HTTPS; internal service traffic on private networks, TLS for external databases. |
| SEC-11 | Web | CORS configuration | CORS allows only the configured frontend origins (CORS_ALLOWED_ORIGINS, no wildcard with credentials), allowed methods and headers explicitly listed; preflight cached ≤ 10 minutes. |
| SEC-12 | Web | CSRF protection | State-changing requests authenticated by bearer token in Authorization header; cookie-based refresh endpoint protected by SameSite=Strict plus a CSRF token (double-submit) and Origin header validation. |
| SEC-13 | Web | XSS prevention | React output encoding by default; no dangerouslySetInnerHTML except sanitized content via DOMPurify; Content-Security-Policy with nonces, no unsafe-inline scripts; templates for PDFs and e-mails rendered in sandboxed Jinja2 with autoescape. |
| SEC-14 | Web | Security headers | CSP, X-Content-Type-Options: nosniff, Referrer-Policy: strict-origin-when-cross-origin, Permissions-Policy, frame-ancestors none (except configured embedding). |
| SEC-15 | Data | SQL injection prevention | All database access through SQLAlchemy parameterized queries; raw SQL only via text() with bound parameters and code review; dynamic sorting/filtering restricted to allow-listed columns. |
| SEC-16 | Data | Encryption at rest | Database volumes and object storage encrypted (AES-256); sensitive fields (channel addresses, MFA secrets, integration secrets) additionally encrypted at application level with AES-256-GCM and keys from the secrets manager; key rotation supported. |
| SEC-17 | Data | Secrets management | Secrets supplied via Docker secrets or a secrets manager (e.g. HashiCorp Vault or cloud KMS); never in images, repositories or logs; secret scanning in CI (gitleaks). |
| SEC-18 | Data | Backup encryption | Backups encrypted before leaving the host; keys stored separately from backups; restore requires two-person approval in production. |
| SEC-19 | API | Rate limiting | Per-user and per-IP rate limits in Redis (proposed: 300 requests/minute per user, 30/minute for auth endpoints, 10/minute for exports); 429 responses with Retry-After. |
| SEC-20 | API | Input validation | All request bodies validated by Pydantic v2 schemas with strict types, length limits and enumerations; unknown fields rejected (extra="forbid"); maximum request size 10 MB (except uploads). |
| SEC-21 | API | Mass assignment protection | Separate Create/Update/Read schemas; server-controlled fields (status, totals, taxes, balances, tenant_id, costs) never accepted from clients. |
| SEC-22 | Files | Secure file uploads | Allow-listed extensions and verified MIME by magic bytes; size limits; malware scan (ClamAV) before availability; files stored outside web root with random keys; downloads via short-lived signed URLs; image re-encoding to strip metadata. |
| SEC-23 | Audit | Audit log protection | INSERT-only audit table with hash chain (BR-AUD-01), replicated to write-once storage; daily verification; alerts on verification failure. |
| SEC-24 | Audit | Security event monitoring | Alerts for repeated login failures, privilege changes, MFA resets, exports of personal data above threshold, and RLS violations. |
| SEC-25 | Supply chain | Dependency vulnerability management | Automated scanning of Python (pip-audit), Node (npm audit / OSV) and container images (Trivy) on every build; critical vulnerabilities fixed within 7 days, high within 30 days; SBOM produced per release (CycloneDX). |
| SEC-26 | Supply chain | Secure SDLC | Threat model per module before implementation; mandatory code review; SAST (Semgrep/Bandit) in CI; DAST (OWASP ZAP baseline) against staging before release. |
| SEC-27 | Verification | OWASP alignment | Controls verified against OWASP ASVS 5.0 Level 2 (released May 2025) and mapped to the OWASP Top 10:2025 categories (current edition per owasp.org), including A03 Software Supply Chain Failures and A10 Mishandling of Exceptional Conditions; penetration test by an independent party before production go-live. |
| SEC-28 | Operations | Least privilege infrastructure | Containers run as non-root with read-only filesystems where possible; database application role limited to DML on application schema; admin access via bastion with MFA. |
| SEC-29 | Operations | Logging hygiene | Logs exclude passwords, tokens, card numbers and bank account numbers; personal data masked; log retention 90 days online, 1 year archived (proposed). |
| SEC-30 | Web | Customer link security | Quote acceptance links use signed, random tokens (≥ 128 bits), expire (default 7 days after delivery), expose only customer-visible data, are rate limited and log IP and time of approvals. |
| SEC-31 | Payments | Payment data handling | Reject card data in all billing handoff schemas. |
| SEC-32 | Privacy | Personal data protection | Personal data processed only for defined purposes; access restricted; data export and correction supported (FR); applicable Cambodian personal-data legislation to be confirmed by legal adviser (Appendix M). |
| SEC-33 | Multi-tenancy | Tenant support access | Platform operators cannot access tenant business data without a time-boxed, tenant-approved support grant; all actions under the grant are audited and visible to the tenant. |

## Error handling

| HTTP | Condition | Recovery |
|---|---|---|
| 401 | Expired session | Attempt a single refresh then sign in |
| 403 | Missing permission | Keep current record unchanged |
| 404 | Missing or inaccessible object | Return identical response for both |
| 409 | Stale revision or replay mismatch | Show latest authorized version and require review |
| 422 | Invalid input | Return field path, localized reason and request ID |
| 429 | Request limit | Respect Retry-After |
| 503 | Dependency unavailable | Preserve the key and reconcile before retrying |

## Status transitions (all)

| Document table | Module | Allowed transitions |
|---|---|---|
| leads | M03 Leads | new → qualified → converted; new → disqualified |
| opportunities | M04 Pipeline | open → won; open → lost |
| tasks | M05 Activities | open → completed |
| quotes | M06 Quotations | draft → approved → issued → accepted; issued → expired; issued → declined |
| privacy_requests | M07 Preferences | open → verified → completed |
| campaigns | M08 Campaigns | draft → scheduled → running → completed |
| cases | M09 Support | open → resolved → closed; resolved → open |
| agreements | M10 Renewals | draft → active → expired |
| imports | M11 Integration | staged → validated → committed |

## Report logic

| Report ID | Formulas and logic | Source tables | Permission | Grouping and totals | Currency treatment |
|---|---|---|---|---|---|
| RPT-01 | Converted leads divided by leads created in cohort | leads, conversions | rpt.reports:V | source | N/A |
| RPT-02 | Count new leads by owner | leads | rpt.reports:V | owner | N/A |
| RPT-03 | Sum open net amounts | opportunities | rpt.reports:V | stage | Separate by currency |
| RPT-04 | Sum open amount times probability divided by 100 | opportunities | rpt.reports:V | owner | Separate by currency |
| RPT-05 | Won divided by won plus lost by decision date | opportunities | rpt.reports:V | owner | N/A |
| RPT-06 | Count distinct lost deals | losses, opportunities | rpt.reports:V | reason | N/A |
| RPT-07 | Count open tasks due before cutoff | tasks | rpt.reports:V | owner | N/A |
| RPT-08 | Sum latest unexpired issued totals | quotes | rpt.reports:V | currency | Separate by currency |
| RPT-09 | Count distinct withdrawn channels | withdrawals, preferences | rpt.reports:V | purpose | N/A |
| RPT-10 | Delivered divided by attempted deliveries | recipients | rpt.reports:V | campaign | N/A |
| RPT-11 | First human response minus creation in elapsed minutes | cases, targets | rpt.reports:V | priority | N/A |
| RPT-12 | Count distinct escalated cases | escalations, cases | rpt.reports:V | queue | N/A |
| RPT-13 | Sum active annual amounts expiring in next 30 days | agreements | rpt.reports:V | expiry week | Separate by currency |
| RPT-14 | Sum valid ratings divided by response count | surveys | rpt.reports:V | agreement | N/A |
| RPT-15 | Count rows with nonempty error code | import_rows | rpt.reports:V | import | N/A |
| RPT-16 | Count events by action and actor | audit_events | rpt.reports:V | action | N/A |
| RPT-17 | Won net divided by period quota | opportunities, targets_sales | rpt.reports:V | owner | Separate by currency |

## Navigation groups

| Navigation group | Screens |
|---|---|
| Login | Login (UI-AUT-01) |
| Access > Tenants | Access > Tenants (UI-IAM-01) |
| Access > Branches | Access > Branches (UI-IAM-02) |
| Access > Users | Access > Users (UI-IAM-03) |
| Access > Memberships | Access > Memberships (UI-IAM-04) |
| Access > Access events | Access > Access events (UI-IAM-05) |
| Accounts > Accounts | Accounts > Accounts (UI-ACC-01) |
| Accounts > Sites | Accounts > Sites (UI-ACC-02) |
| Accounts > Contacts | Accounts > Contacts (UI-ACC-03) |
| Accounts > Channels | Accounts > Channels (UI-ACC-04) |
| Accounts > Merges | Accounts > Merges (UI-ACC-05) |
| Leads > Leads | Leads > Leads (UI-LEA-01) |
| Leads > Sources | Leads > Sources (UI-LEA-02) |
| Leads > Routing rules | Leads > Routing rules (UI-LEA-03) |
| Leads > Qualifications | Leads > Qualifications (UI-LEA-04) |
| Leads > Conversions | Leads > Conversions (UI-LEA-05) |
| Pipeline > Opportunities | Pipeline > Opportunities (UI-OPP-01) |
| Pipeline > Stages | Pipeline > Stages (UI-OPP-02) |
| Pipeline > Stage events | Pipeline > Stage events (UI-OPP-03) |
| Pipeline > Losses | Pipeline > Losses (UI-OPP-04) |
| Pipeline > Stakeholders | Pipeline > Stakeholders (UI-OPP-05) |
| Activities > Tasks | Activities > Tasks (UI-ACT-01) |
| Activities > Calls | Activities > Calls (UI-ACT-02) |
| Activities > Meetings | Activities > Meetings (UI-ACT-03) |
| Activities > Reminders | Activities > Reminders (UI-ACT-04) |
| Activities > Notes | Activities > Notes (UI-ACT-05) |
| Quotations > Quotes | Quotations > Quotes (UI-QTE-01) |
| Quotations > Products | Quotations > Products (UI-QTE-02) |
| Quotations > Quote lines | Quotations > Quote lines (UI-QTE-03) |
| Quotations > Approvals | Quotations > Approvals (UI-QTE-04) |
| Quotations > Acceptances | Quotations > Acceptances (UI-QTE-05) |
| Preferences > Preferences | Preferences > Preferences (UI-CNS-01) |
| Preferences > Proofs | Preferences > Proofs (UI-CNS-02) |
| Preferences > Withdrawals | Preferences > Withdrawals (UI-CNS-03) |
| Preferences > Holds | Preferences > Holds (UI-CNS-04) |
| Preferences > Privacy requests | Preferences > Privacy requests (UI-CNS-05) |
| Campaigns > Campaigns | Campaigns > Campaigns (UI-MKT-01) |
| Campaigns > Segments | Campaigns > Segments (UI-MKT-02) |
| Campaigns > Templates | Campaigns > Templates (UI-MKT-03) |
| Campaigns > Recipients | Campaigns > Recipients (UI-MKT-04) |
| Campaigns > Responses | Campaigns > Responses (UI-MKT-05) |
| Support > Cases | Support > Cases (UI-SUP-01) |
| Support > Queues | Support > Queues (UI-SUP-02) |
| Support > Targets | Support > Targets (UI-SUP-03) |
| Support > Replies | Support > Replies (UI-SUP-04) |
| Support > Escalations | Support > Escalations (UI-SUP-05) |
| Renewals > Agreements | Renewals > Agreements (UI-REN-01) |
| Renewals > Milestones | Renewals > Milestones (UI-REN-02) |
| Renewals > Renewals | Renewals > Renewals (UI-REN-03) |
| Renewals > Surveys | Renewals > Surveys (UI-REN-04) |
| Renewals > Handoffs | Renewals > Handoffs (UI-REN-05) |
| Integration > Imports | Integration > Imports (UI-INT-01) |
| Integration > Import rows | Integration > Import rows (UI-INT-02) |
| Integration > Connectors | Integration > Connectors (UI-INT-03) |
| Integration > Outbox | Integration > Outbox (UI-INT-04) |
| Integration > Receipts | Integration > Receipts (UI-INT-05) |
| Governance > Audit events | Governance > Audit events (UI-AUD-01) |
| Governance > Exports | Governance > Exports (UI-AUD-02) |
| Governance > Rate cards | Governance > Rate cards (UI-AUD-03) |
| Governance > Tax codes | Governance > Tax codes (UI-AUD-04) |
| Governance > Retention rules | Governance > Retention rules (UI-AUD-05) |
| Analytics > Reports | Analytics > Reports (UI-RPT-01) |
| Analytics > Subscriptions | Analytics > Subscriptions (UI-RPT-02) |
| Analytics > Snapshots | Analytics > Snapshots (UI-RPT-03) |
| Analytics > Targets sales | Analytics > Targets sales (UI-RPT-04) |
| Analytics > Attributions | Analytics > Attributions (UI-RPT-05) |

## Screen inventory / sitemap

| Screen ID | Module | Sidebar path | Route |
|---|---|---|---|
| UI-AUT-01 | M01 Access | Login | /login |
| UI-IAM-01 | M01 Access | Access > Tenants | /tenants |
| UI-IAM-02 | M01 Access | Access > Branches | /branches |
| UI-IAM-03 | M01 Access | Access > Users | /users |
| UI-IAM-04 | M01 Access | Access > Memberships | /memberships |
| UI-IAM-05 | M01 Access | Access > Access events | /access-events |
| UI-ACC-01 | M02 Accounts | Accounts > Accounts | /accounts |
| UI-ACC-02 | M02 Accounts | Accounts > Sites | /sites |
| UI-ACC-03 | M02 Accounts | Accounts > Contacts | /contacts |
| UI-ACC-04 | M02 Accounts | Accounts > Channels | /channels |
| UI-ACC-05 | M02 Accounts | Accounts > Merges | /merges |
| UI-LEA-01 | M03 Leads | Leads > Leads | /leads |
| UI-LEA-02 | M03 Leads | Leads > Sources | /sources |
| UI-LEA-03 | M03 Leads | Leads > Routing rules | /routing-rules |
| UI-LEA-04 | M03 Leads | Leads > Qualifications | /qualifications |
| UI-LEA-05 | M03 Leads | Leads > Conversions | /conversions |
| UI-OPP-01 | M04 Pipeline | Pipeline > Opportunities | /opportunities |
| UI-OPP-02 | M04 Pipeline | Pipeline > Stages | /stages |
| UI-OPP-03 | M04 Pipeline | Pipeline > Stage events | /stage-events |
| UI-OPP-04 | M04 Pipeline | Pipeline > Losses | /losses |
| UI-OPP-05 | M04 Pipeline | Pipeline > Stakeholders | /stakeholders |
| UI-ACT-01 | M05 Activities | Activities > Tasks | /tasks |
| UI-ACT-02 | M05 Activities | Activities > Calls | /calls |
| UI-ACT-03 | M05 Activities | Activities > Meetings | /meetings |
| UI-ACT-04 | M05 Activities | Activities > Reminders | /reminders |
| UI-ACT-05 | M05 Activities | Activities > Notes | /notes |
| UI-QTE-01 | M06 Quotations | Quotations > Quotes | /quotes |
| UI-QTE-02 | M06 Quotations | Quotations > Products | /products |
| UI-QTE-03 | M06 Quotations | Quotations > Quote lines | /quote-lines |
| UI-QTE-04 | M06 Quotations | Quotations > Approvals | /approvals |
| UI-QTE-05 | M06 Quotations | Quotations > Acceptances | /acceptances |
| UI-CNS-01 | M07 Preferences | Preferences > Preferences | /preferences |
| UI-CNS-02 | M07 Preferences | Preferences > Proofs | /proofs |
| UI-CNS-03 | M07 Preferences | Preferences > Withdrawals | /withdrawals |
| UI-CNS-04 | M07 Preferences | Preferences > Holds | /holds |
| UI-CNS-05 | M07 Preferences | Preferences > Privacy requests | /privacy-requests |
| UI-MKT-01 | M08 Campaigns | Campaigns > Campaigns | /campaigns |
| UI-MKT-02 | M08 Campaigns | Campaigns > Segments | /segments |
| UI-MKT-03 | M08 Campaigns | Campaigns > Templates | /templates |
| UI-MKT-04 | M08 Campaigns | Campaigns > Recipients | /recipients |
| UI-MKT-05 | M08 Campaigns | Campaigns > Responses | /responses |
| UI-SUP-01 | M09 Support | Support > Cases | /cases |
| UI-SUP-02 | M09 Support | Support > Queues | /queues |
| UI-SUP-03 | M09 Support | Support > Targets | /targets |
| UI-SUP-04 | M09 Support | Support > Replies | /replies |
| UI-SUP-05 | M09 Support | Support > Escalations | /escalations |
| UI-REN-01 | M10 Renewals | Renewals > Agreements | /agreements |
| UI-REN-02 | M10 Renewals | Renewals > Milestones | /milestones |
| UI-REN-03 | M10 Renewals | Renewals > Renewals | /renewals |
| UI-REN-04 | M10 Renewals | Renewals > Surveys | /surveys |
| UI-REN-05 | M10 Renewals | Renewals > Handoffs | /handoffs |
| UI-INT-01 | M11 Integration | Integration > Imports | /imports |
| UI-INT-02 | M11 Integration | Integration > Import rows | /import-rows |
| UI-INT-03 | M11 Integration | Integration > Connectors | /connectors |
| UI-INT-04 | M11 Integration | Integration > Outbox | /outbox |
| UI-INT-05 | M11 Integration | Integration > Receipts | /receipts |
| UI-AUD-01 | M12 Governance | Governance > Audit events | /audit-events |
| UI-AUD-02 | M12 Governance | Governance > Exports | /exports |
| UI-AUD-03 | M12 Governance | Governance > Rate cards | /rate-cards |
| UI-AUD-04 | M12 Governance | Governance > Tax codes | /tax-codes |
| UI-AUD-05 | M12 Governance | Governance > Retention rules | /retention-rules |
| UI-RPT-01 | M13 Analytics | Analytics > Reports | /reports |
| UI-RPT-02 | M13 Analytics | Analytics > Subscriptions | /subscriptions |
| UI-RPT-03 | M13 Analytics | Analytics > Snapshots | /snapshots |
| UI-RPT-04 | M13 Analytics | Analytics > Targets sales | /targets-sales |
| UI-RPT-05 | M13 Analytics | Analytics > Attributions | /attributions |

## Workflows

### 13.1 WF-01 Enquiry through renewal
| Element | Specification |
|---|---|
| Actors | Seller, Manager, Agent |
| Preconditions | Active product and price, verified account and service queue. |
| Trigger | Sok Dara requests a quotation. |
| Main flow | (1) Capture the web enquiry and match the email to a verified contact. (2) Assign a seller and qualify the need for two training packages. (3) Convert once and schedule discovery. (4) Set proposal probability to 60% on USD 900 net. (5) Obtain independent discount approval and issue the current revision. (6) Record acceptance, close won and activate the agreement. (7) Assign the onboarding case and schedule renewal. |
| Alternative flows | (A1) If declined, record a loss reason and stop the handoff. |
| Exceptions | (E1) If the offer has expired, issue a new revision before accepting. |
| Document statuses | Qualified → converted → won → active |
| Approval gates | Separate seller and approver. |
| Database changes | leads, opportunities, quotes, agreements, cases |
| Commercial impact | USD 990 commercial commitment. Billing occurs externally. |
| Related functional requirements | FR-025, FR-038, FR-062, FR-110 |
| Audit requirements | Preserve the lead and revision IDs through handoff. |
| Acceptance criteria | One conversion, one accepted revision and one active agreement. |

### 13.2 WF-02 Accounts
| Element | Specification |
|---|---|
| Actors | Steward |
| Preconditions | Active branch membership and accounts access. |
| Trigger | Route ambiguous matches to review without merging by name alone. |
| Main flow | (1) Select the source record and verify legal_name, owner_id. (2) Route ambiguous matches to review without merging by name alone. (3) Preserve the original contact identifiers and reparent activity during an approved merge. |
| Alternative flows | (A1) Two Sok Dara records with different verified channels remain separate. |
| Exceptions | (E1) On a stale version reload the accounts record before repeating the decision. |
| Document statuses | Source version → reviewed result |
| Approval gates | Verify Steward scope and resource permission. |
| Database changes | accounts sites contacts channels merges |
| Commercial impact | No journal entry. Track the source event. |
| Related functional requirements | FR-013, FR-014 |
| Audit requirements | Log actor and accounts identifier with the outcome. |
| Acceptance criteria | Two contacts with three calls each yield one active contact and six distinct calls. |

### 13.3 WF-03 Leads
| Element | Specification |
|---|---|
| Actors | Seller |
| Preconditions | Active branch membership and leads access. |
| Trigger | Qualify only when need, reachable channel and assigned seller are recorded. |
| Main flow | (1) Select the source record and verify source_id:sources, owner_id. (2) Qualify only when need, reachable channel and assigned seller are recorded. (3) Convert a qualified lead into an account link, contact link and opportunity in one transaction. |
| Alternative flows | (A1) One missing need blocks qualification and lists the missing field. |
| Exceptions | (E1) On a stale version reload the leads record before repeating the decision. |
| Document statuses | new → qualified → converted; new → disqualified |
| Approval gates | Verify Seller scope and resource permission. |
| Database changes | leads sources routing_rules qualifications conversions |
| Commercial impact | No journal entry. Track the source event. |
| Related functional requirements | FR-025, FR-026 |
| Audit requirements | Log actor and leads identifier with the outcome. |
| Acceptance criteria | Two concurrent conversions return one opportunity ID and one conversion row. |

### 13.4 WF-04 Pipeline
| Element | Specification |
|---|---|
| Actors | Seller |
| Preconditions | Active branch membership and opportunities access. |
| Trigger | Require the accepted current quote and matching account before marking a deal won. |
| Main flow | (1) Select the source record and verify account_id:accounts, contact_id:contacts. (2) Require the accepted current quote and matching account before marking a deal won. (3) Weight open opportunities by probability divided by 100 and exclude closed deals. |
| Alternative flows | (A1) A superseded acceptance leaves one deal open with zero handoffs. |
| Exceptions | (E1) On a stale version reload the opportunities record before repeating the decision. |
| Document statuses | open → won; open → lost |
| Approval gates | Verify Seller scope and resource permission. |
| Database changes | opportunities stages stage_events losses stakeholders |
| Commercial impact | No journal entry. Track the source event. |
| Related functional requirements | FR-037, FR-038 |
| Audit requirements | Log actor and opportunities identifier with the outcome. |
| Acceptance criteria | USD 900 at 60% contributes USD 540 and a lost deal contributes zero. |

### 13.5 WF-05 Activities
| Element | Specification |
|---|---|
| Actors | Seller |
| Preconditions | Active branch membership and tasks access. |
| Trigger | Move future reminder times by the same interval as the task due date. |
| Main flow | (1) Select the source record and verify owner_id, contact_id:contacts. (2) Move future reminder times by the same interval as the task due date. (3) Complete a task only once and cancel unsent reminders in the same commit. |
| Alternative flows | (A1) Moving 10:00 to 11:30 moves a 09:45 reminder to 11:15. |
| Exceptions | (E1) On a stale version reload the tasks record before repeating the decision. |
| Document statuses | open → completed |
| Approval gates | Verify Seller scope and resource permission. |
| Database changes | tasks calls meetings reminders notes |
| Commercial impact | No journal entry. Track the source event. |
| Related functional requirements | FR-049, FR-050 |
| Audit requirements | Log actor and tasks identifier with the outcome. |
| Acceptance criteria | Two pending reminders become inactive and no second completion event appears. |

### 13.6 WF-06 Quotations
| Element | Specification |
|---|---|
| Actors | Seller |
| Preconditions | Active branch membership and quotes access. |
| Trigger | Require independent approval above the configured discount limit before issue. |
| Main flow | (1) Select the source record and verify opportunity_id:opportunities, revision:i. (2) Require independent approval above the configured discount limit before issue. (3) Apply the discount before tax and calculate quote totals on the server. |
| Alternative flows | (A1) With a 5% limit a 10% discount requires one different approver. |
| Exceptions | (E1) On a stale version reload the quotes record before repeating the decision. |
| Document statuses | draft → approved → issued → accepted; issued → expired; issued → declined |
| Approval gates | Verify Seller scope and resource permission. |
| Database changes | quotes products quote_lines approvals acceptances |
| Commercial impact | No journal entry. Retain the frozen commercial terms. |
| Related functional requirements | FR-061, FR-062 |
| Audit requirements | Log actor and quotes identifier with the outcome. |
| Acceptance criteria | Two USD 500 units less 10% plus illustrative 10% tax yield USD 990. |

### 13.7 WF-07 Preferences
| Element | Specification |
|---|---|
| Actors | Steward |
| Preconditions | Active branch membership and preferences access. |
| Trigger | Retain only permitted evidence during erasure and defer held records for review. |
| Main flow | (1) Select the source record and verify channel_id:channels, purpose. (2) Retain only permitted evidence during erasure and defer held records for review. (3) Block outreach for a withdrawn purpose across queued and future deliveries. |
| Alternative flows | (A1) Of three records with one active hold two are redacted and one is deferred. |
| Exceptions | (E1) On a stale version reload the preferences record before repeating the decision. |
| Document statuses | Source version → reviewed result |
| Approval gates | Verify Steward scope and resource permission. |
| Database changes | preferences proofs withdrawals holds privacy_requests |
| Commercial impact | No journal entry. Track the source event. |
| Related functional requirements | FR-073, FR-074 |
| Audit requirements | Log actor and preferences identifier with the outcome. |
| Acceptance criteria | Withdrawing email promotions blocks both queued promotions but leaves one requested service reply eligible. |

### 13.8 WF-08 Campaigns
| Element | Specification |
|---|---|
| Actors | Marketer |
| Preconditions | Active branch membership and campaigns access. |
| Trigger | Deduplicate recipients by campaign and normalized destination before scheduling. |
| Main flow | (1) Select the source record and verify segment_id:segments, template_id:templates. (2) Deduplicate recipients by campaign and normalized destination before scheduling. (3) Recheck channel permission immediately before every promotional dispatch. |
| Alternative flows | (A1) Three rows for one mailbox produce one delivery key. |
| Exceptions | (E1) On a stale version reload the campaigns record before repeating the decision. |
| Document statuses | draft → scheduled → running → completed |
| Approval gates | Verify Marketer scope and resource permission. |
| Database changes | campaigns segments templates recipients responses |
| Commercial impact | No journal entry. Track the source event. |
| Related functional requirements | FR-085, FR-086 |
| Audit requirements | Log actor and campaigns identifier with the outcome. |
| Acceptance criteria | Of 100 distinct candidates 12 withdrawals leave at most 88 sends. |

### 13.9 WF-09 Support
| Element | Specification |
|---|---|
| Actors | Agent |
| Preconditions | Active branch membership and cases access. |
| Trigger | Capture a resolution code and notify the requester once upon resolution. |
| Main flow | (1) Select the source record and verify contact_id:contacts, queue_id:queues. (2) Capture a resolution code and notify the requester once upon resolution. (3) Escalate unanswered cases at the configured elapsed deadline using public human replies only. |
| Alternative flows | (A1) Retrying resolution twice produces one customer notification. |
| Exceptions | (E1) On a stale version reload the cases record before repeating the decision. |
| Document statuses | open → resolved → closed; resolved → open |
| Approval gates | Verify Agent scope and resource permission. |
| Database changes | cases queues targets replies escalations |
| Commercial impact | No journal entry. Track the source event. |
| Related functional requirements | FR-097, FR-098 |
| Audit requirements | Log actor and cases identifier with the outcome. |
| Acceptance criteria | A 09:00 case with a 60 minute target and a private note escalates at 10:00. |

### 13.10 WF-10 Renewals
| Element | Specification |
|---|---|
| Actors | Seller |
| Preconditions | Active branch membership and agreements access. |
| Trigger | Activate an agreement only against a won opportunity and a valid date range. |
| Main flow | (1) Select the source record and verify opportunity_id:opportunities, starts:d. (2) Activate an agreement only against a won opportunity and a valid date range. (3) Create one renewal opportunity per agreement and expiry cycle at the configured lead time. |
| Alternative flows | (A1) An end date one day before start produces zero active agreements. |
| Exceptions | (E1) On a stale version reload the agreements record before repeating the decision. |
| Document statuses | draft → active → expired |
| Approval gates | Verify Seller scope and resource permission. |
| Database changes | agreements milestones renewals surveys handoffs |
| Commercial impact | No journal entry. Retain the frozen commercial terms. |
| Related functional requirements | FR-109, FR-110 |
| Audit requirements | Log actor and agreements identifier with the outcome. |
| Acceptance criteria | A 31 January 2027 expiry with 30 days notice creates one deal on 1 January 2027. |

### 13.11 WF-11 Integration
| Element | Specification |
|---|---|
| Actors | Admin |
| Preconditions | Active branch membership and imports access. |
| Trigger | Preview duplicates and row errors without writing business records. |
| Main flow | (1) Select the source record and verify file_key, digest. (2) Preview duplicates and row errors without writing business records. (3) Commit only validated rows using a stable source key for retries. |
| Alternative flows | (A1) A 50 row preview with two bad addresses reports their row numbers and changes zero contacts. |
| Exceptions | (E1) On a stale version reload the imports record before repeating the decision. |
| Document statuses | staged → validated → committed |
| Approval gates | Verify Admin scope and resource permission. |
| Database changes | imports import_rows connectors outbox receipts |
| Commercial impact | No journal entry. Track the source event. |
| Related functional requirements | FR-121, FR-122 |
| Audit requirements | Log actor and imports identifier with the outcome. |
| Acceptance criteria | Of 50 rows with 2 invalid rows the first commit inserts 48 and a replay inserts zero. |

### 13.12 WF-12 Governance
| Element | Specification |
|---|---|
| Actors | Auditor |
| Preconditions | Active branch membership and audit_events access. |
| Trigger | Limit audit extraction to the approved purpose and time window. |
| Main flow | (1) Select the source record and verify actor_id, action. (2) Limit audit extraction to the approved purpose and time window. (3) Record actor, scope, masked changes and correlation ID for privileged writes and exports. |
| Alternative flows | (A1) An expired export link returns no file one second past expiry. |
| Exceptions | (E1) On a stale version reload the audit_events record before repeating the decision. |
| Document statuses | Source version → reviewed result |
| Approval gates | Verify Auditor scope and resource permission. |
| Database changes | audit_events exports rate_cards tax_codes retention_rules |
| Commercial impact | No journal entry. Track the source event. |
| Related functional requirements | FR-133, FR-134 |
| Audit requirements | Log actor and audit_events identifier with the outcome. |
| Acceptance criteria | One ownership change yields one event and no clear contact address. |

### 13.13 WF-13 Analytics
| Element | Specification |
|---|---|
| Actors | Analyst |
| Preconditions | Active branch membership and reports access. |
| Trigger | Freeze report filters, rate and cutoff with each snapshot for repeatable exports. |
| Main flow | (1) Select the source record and verify title, metric. (2) Freeze report filters, rate and cutoff with each snapshot for repeatable exports. (3) Calculate win rate from won and lost decisions in the selected period. |
| Alternative flows | (A1) A later USD 100 change does not alter the prior USD 540 weighted snapshot. |
| Exceptions | (E1) On a stale version reload the reports record before repeating the decision. |
| Document statuses | Source version → reviewed result |
| Approval gates | Verify Analyst scope and resource permission. |
| Database changes | reports subscriptions snapshots targets_sales attributions |
| Commercial impact | No journal entry. Track the source event. |
| Related functional requirements | FR-145, FR-146 |
| Audit requirements | Log actor and reports identifier with the outcome. |
| Acceptance criteria | Eight wins and two losses plus five open deals display 80%. |

## Environment variables

| Variable | Purpose | Handling |
|---|---|---|
| DATABASE_URL | PostgreSQL application connection | Inject privately and rotate |
| REDIS_URL | Queue connection | Restrict to internal clients |
| S3_BUCKET | Private CRM attachments | Separate per environment |
| JWT_KEY_REF | Signing key reference | Resolve through secret store |
| TZ | Business calendar | Asia/Phnom_Penh |
| WEB_IMAGE, API_IMAGE | Deployable artifacts | Pin approved digests |

## Acceptance criteria not tied to one module

| AC ID | Capability | Traces To | Measurable Acceptance Criterion |
|---|---|---|---|
| AC-NFR-01 | Performance: API response time | NFR-01 | At 50 concurrent users, p95 reads within 300 ms and writes within 1 s over 30 minutes. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-02 | Performance: Page load time | NFR-02 | Proposed: first contentful paint ≤ 1.5 s and interactive ≤ 2.5 s on a 20 Mbps connection for dashboard and list screens (cached assets); subsequent route changes ≤ 1 s. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-03 | Performance: Lookup latency | NFR-03 | Exact normalized email searches complete within 300 ms p95 at reference load. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-04 | Performance: Concurrent users | NFR-04 | Support 50 active users per tenant and 1,000 per cluster. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-05 | Performance: Transaction throughput | NFR-05 | Sustain 20 activity writes per second per tenant for 15 minutes without duplicates. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-06 | Performance: Database performance | NFR-06 | All list queries use indexed predicates; no query in the reference workload exceeds 200 ms at the reference data volume; slow-query log threshold 500 ms with alerting. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-07 | Performance: Large dataset handling | NFR-07 | Exercise filters over 100,000 contacts, 500,000 leads and 5 million activities. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-08 | Performance: Report generation | NFR-08 | Monthly pipeline p95 under 5 seconds. Export 100,000 rows within 2 minutes. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-09 | Performance: Batch processing | NFR-09 | Evaluate 10,000 campaign candidates in 5 minutes before dispatch. Verified by: Load test (k6/Locust) on the reference dataset; results recorded per endpoint. |
| AC-NFR-10 | Availability: Service availability | NFR-10 | Proposed cloud SLA: 99.5% monthly availability excluding announced maintenance windows (Sunday 00:00–04:00 Asia/Phnom_Penh); on-premises availability depends on customer infrastructure. Verified by: Monitoring report over a 30-day pilot. |
| AC-NFR-11 | Availability: Planned maintenance | NFR-11 | Database migrations run with zero-downtime patterns (expand/contract); maintenance windows announced ≥ 72 hours in advance through in-app notification. Verified by: Monitoring report over a 30-day pilot. |
| AC-NFR-12 | Reliability: Data durability | NFR-12 | No loss of committed transactions: PostgreSQL synchronous commit on; WAL archived continuously to encrypted object storage. Verified by: Fault-injection and restore tests. |
| AC-NFR-13 | Reliability: Recovery point objective | NFR-13 | Proposed RPO ≤ 15 minutes (cloud) using continuous WAL archiving; on-premises RPO ≤ 24 hours minimum with daily backups, ≤ 15 minutes if WAL archiving is enabled. Verified by: Fault-injection and restore tests. |
| AC-NFR-14 | Reliability: Recovery time objective | NFR-14 | Proposed RTO ≤ 4 hours for full restoration of a tenant or installation; documented runbook tested quarterly. Verified by: Fault-injection and restore tests. |
| AC-NFR-15 | Reliability: Idempotency | NFR-15 | All state-changing endpoints marked idempotent accept an Idempotency-Key header; replays within 24 hours return the original response without side effects. Verified by: Fault-injection and restore tests. |
| AC-NFR-16 | Reliability: Background job resilience | NFR-16 | Jobs retry up to 3 times with exponential backoff; failures are visible in Settings › Integrations & Data and alert administrators. Verified by: Fault-injection and restore tests. |
| AC-NFR-17 | Scalability: Horizontal scaling | NFR-17 | API and worker containers are stateless and scale horizontally; sessions stored in PostgreSQL/Redis; file storage in S3-compatible storage. Verified by: Scale-out test adding API replicas. |
| AC-NFR-18 | Scalability: Tenant growth | NFR-18 | Architecture supports at least 500 CRM tenants on a shared cluster with per-tenant RLS; large tenants can be moved to a dedicated database without code change (configuration of connection routing). Verified by: Scale-out test adding API replicas. |
| AC-NFR-19 | Maintainability: Modular monolith boundaries | NFR-19 | Each module is a Python package with its own routers, services, repositories and schemas; cross-module calls use published service interfaces or domain events; import-linter rules enforce boundaries in CI. Verified by: CI quality gates and code review checklist. |
| AC-NFR-20 | Maintainability: Code quality | NFR-20 | Backend: ruff, mypy (strict for domain and services), pytest coverage ≥ 80% for domain services and ≥ 90% for the totals, tax, currency and forecast services. Frontend: ESLint, TypeScript strict, Vitest/Testing Library coverage ≥ 70% for components with logic. Verified by: CI quality gates and code review checklist. |
| AC-NFR-21 | Maintainability: Database migrations | NFR-21 | All schema changes via Alembic with reviewed migration scripts; every migration reversible or accompanied by a documented forward-fix; migrations tested on a production-size anonymized dataset before release. Verified by: CI quality gates and code review checklist. |
| AC-NFR-22 | Maintainability: API versioning | NFR-22 | Prefix /api/v1; breaking changes only in a new version; deprecations announced ≥ 6 months before removal; OpenAPI document generated on every build. Verified by: CI quality gates and code review checklist. |
| AC-NFR-23 | Maintainability: Configuration over code | NFR-23 | Tax rates, exchange rates, numbering, approval thresholds, discount limits, account mapping and templates are data; no tax rate is hard-coded. Verified by: CI quality gates and code review checklist. |
| AC-NFR-24 | Usability: Learnability | NFR-24 | Nine of ten trained sellers can qualify one lead in two minutes unaided. Verified by: UAT timed tasks with 5 trained users. |
| AC-NFR-25 | Usability: Keyboard operation | NFR-25 | All data-entry screens support full keyboard operation with documented shortcuts (e.g. Ctrl+K search, Ctrl+S save, Esc close); sales screens are fully touch operable. Verified by: UAT timed tasks with 5 trained users. |
| AC-NFR-26 | Accessibility: WCAG conformance | NFR-26 | User interface conforms to WCAG 2.2 Level AA for contrast, keyboard access, focus visibility, labels and error identification; verified with automated axe checks and manual review of key screens. Verified by: axe automated scan and manual keyboard review. |
| AC-NFR-27 | Compatibility: Browser support | NFR-27 | Latest two major versions of Chrome, Edge, Firefox and Safari (desktop) and Chrome on Android and Safari on iOS; Internet Explorer not supported. Verified by: Cross-browser and device test matrix. |
| AC-NFR-28 | Compatibility: Device responsiveness | NFR-28 | Layouts supported at ≥ 1280 px (desktop), 768–1279 px (tablet) and 360–767 px (mobile); support and sales screens optimized for 8–11 inch tablets and Android phones with camera. Verified by: Cross-browser and device test matrix. |
| AC-NFR-29 | Compatibility: Printers | NFR-29 | A4 quote PDFs preserve Khmer labels and repeated line headings across three pages. Verified by: Cross-browser and device test matrix. |
| AC-NFR-30 | Localization: Khmer Unicode rendering | NFR-30 | All UI text, PDFs, Excel exports and e-mails render Khmer Unicode correctly (no broken subscript consonants or vowel signs) using Noto Sans Khmer embedded in PDFs; verified by visual regression tests on a Khmer sample text set. Verified by: Visual regression with Khmer sample set; native review. |
| AC-NFR-31 | Localization: Bilingual content | NFR-31 | All user-facing strings externalized in next-intl message files (en, km); missing Khmer keys fall back to English and are reported in CI; translations reviewed by a native Khmer business user. Verified by: Visual regression with Khmer sample set; native review. |
| AC-NFR-32 | Localization: Number, date and time formats | NFR-32 | Dates displayed per user locale with Asia/Phnom_Penh time zone; stored as UTC TIMESTAMPTZ; KHR amounts displayed without decimals with ៛ symbol; USD with 2 decimals. Verified by: Visual regression with Khmer sample set; native review. |
| AC-NFR-33 | Data: Monetary precision | NFR-33 | All amounts NUMERIC(18,4); unit costs NUMERIC(18,6); exchange rates NUMERIC(18,8); FLOAT/DOUBLE prohibited in schema (CI check) and in calculations (Decimal only). Verified by: Schema CI check and unit tests. |
| AC-NFR-34 | Data: Data retention | NFR-34 | Run daily expiry checks by category and exclude all held rows. Verified by: Schema CI check and unit tests. |
| AC-NFR-35 | Privacy: Personal data minimization | NFR-35 | Mask all channel addresses in campaign previews. Log every reveal. Verified by: Access review and log inspection. |
| AC-NFR-36 | Auditability: Audit coverage | NFR-36 | Events of BR-AUD-01 are logged with user, time, IP, before/after values (masked for sensitive fields). Verified by: Audit coverage test per event type. |
| AC-NFR-37 | Auditability: Traceability of numbers | NFR-37 | Every forecast movement, quote and exported billing line links to its source document; every dashboard and report figure can be drilled to source documents. Verified by: Audit coverage test per event type. |
| AC-NFR-38 | Operability: Observability | NFR-38 | Structured JSON logs with request ID and tenant ID; Prometheus metrics (latency, error rate, queue depth, DB pool); dashboards and alerts for error rate > 2% over 5 minutes and p95 latency breaches. Verified by: Dashboard and alert test. |
| AC-NFR-39 | Operability: Health checks | NFR-39 | Liveness and readiness endpoints for API and workers; container restart on failed liveness; load balancer removes unready instances. Verified by: Dashboard and alert test. |
| AC-NFR-40 | Backup: Backup schedule | NFR-40 | Daily full logical/physical backup and continuous WAL archiving; object storage versioning; backups encrypted with AES-256 and stored in a separate location; retention 35 daily, 12 monthly. Verified by: Monthly restore test record. |
| AC-NFR-41 | Backup: Restore testing | NFR-41 | Monthly automated restore into an isolated environment with integrity checks (row counts, forecast balance reconciliation, quote balance check, audit chain verification). Verified by: Monthly restore test record. |
| AC-NFR-42 | Deployment: Containerization | NFR-42 | All services built as Docker images with pinned versions, non-root users and health checks; Docker Compose for single-server/on-premises; same images deployable to a container orchestrator for cloud. Verified by: Image scan and deployment rehearsal. |
| AC-NFR-43 | Deployment: Environment parity | NFR-43 | Development, test, staging and production use identical images; configuration only via environment variables and secrets (Appendix J). Verified by: Image scan and deployment rehearsal. |
| AC-NFR-44 | Portability: On-premises installation | NFR-44 | Single-server on-premises install on a Linux host with 8 vCPU, 32 GB RAM, 500 GB SSD (proposed minimum for one CRM with ≤ 50 users; 4 vCPU, 16 GB RAM for ≤ 15 users) completes from documented script in ≤ 2 hours. Verified by: On-premises install rehearsal. |
| AC-NFR-45 | Supportability: Error diagnostics | NFR-45 | Every error response includes a request_id; support can trace the request in logs without accessing business data. Verified by: Error trace exercise. |
| AC-SEC-01 | Authentication: Password hashing | SEC-01 | Passwords hashed with Argon2id (memory ≥ 64 MiB, iterations ≥ 3, parallelism 1, parameters reviewed annually per OWASP Password Storage Cheat Sheet); plaintext never logged or stored. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-02 | Authentication: Multi-factor authentication | SEC-02 | TOTP (RFC 6238) MFA enforced for Admin, Manager and Auditor (FR); recovery codes hashed; MFA reset requires administrator plus identity verification and is audited. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-03 | Authentication: Token lifecycle | SEC-03 | Access JWT lifetime ≤ 15 minutes signed with asymmetric keys (EdDSA or RS256) rotated at least every 90 days with key ID (kid); refresh tokens opaque, rotated on use, stored hashed, revocable; reuse detection revokes the family. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-04 | Authentication: Session security | SEC-04 | Refresh token cookie HttpOnly, Secure, SameSite=Strict, path-scoped; idle timeout 30 minutes (proposed), absolute 12 hours; concurrent session limit configurable. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-05 | Authentication: Brute-force protection | SEC-05 | Account lockout and IP throttling per FR; generic error messages; CAPTCHA after 3 failures from a new device (optional). Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-06 | Authorization: RBAC enforcement | SEC-06 | Every route declares a permission dependency; deny by default; automated test fails the build if a route lacks a permission; object-level checks verify tenant, branch and record scope (sellers: assigned only). Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-07 | Authorization: Data isolation | SEC-07 | PostgreSQL row-level security on all tenant tables using session variables set per transaction from the verified token; application DB role is not a superuser and cannot bypass RLS; cross-tenant access tests in CI. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-08 | Authorization: Field-level security | SEC-08 | Serialization layer removes restricted fields based on permissions (Section 16.4); exports and PDFs use the same serializers. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-09 | Authorization: Segregation of duties | SEC-09 | Reject all self-approvals including requests by dual-role users. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-10 | Transport: TLS encryption | SEC-10 | TLS 1.2 minimum, TLS 1.3 preferred, modern cipher suites only, HSTS max-age ≥ 1 year with includeSubDomains; HTTP redirected to HTTPS; internal service traffic on private networks, TLS for external databases. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-11 | Web: CORS configuration | SEC-11 | CORS allows only the configured frontend origins (CORS_ALLOWED_ORIGINS, no wildcard with credentials), allowed methods and headers explicitly listed; preflight cached ≤ 10 minutes. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-12 | Web: CSRF protection | SEC-12 | State-changing requests authenticated by bearer token in Authorization header; cookie-based refresh endpoint protected by SameSite=Strict plus a CSRF token (double-submit) and Origin header validation. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-13 | Web: XSS prevention | SEC-13 | React output encoding by default; no dangerouslySetInnerHTML except sanitized content via DOMPurify; Content-Security-Policy with nonces, no unsafe-inline scripts; templates for PDFs and e-mails rendered in sandboxed Jinja2 with autoescape. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-14 | Web: Security headers | SEC-14 | CSP, X-Content-Type-Options: nosniff, Referrer-Policy: strict-origin-when-cross-origin, Permissions-Policy, frame-ancestors none (except configured embedding). Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-15 | Data: SQL injection prevention | SEC-15 | All database access through SQLAlchemy parameterized queries; raw SQL only via text() with bound parameters and code review; dynamic sorting/filtering restricted to allow-listed columns. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-16 | Data: Encryption at rest | SEC-16 | Database volumes and object storage encrypted (AES-256); sensitive fields (channel addresses, MFA secrets, integration secrets) additionally encrypted at application level with AES-256-GCM and keys from the secrets manager; key rotation supported. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-17 | Data: Secrets management | SEC-17 | Secrets supplied via Docker secrets or a secrets manager (e.g. HashiCorp Vault or cloud KMS); never in images, repositories or logs; secret scanning in CI (gitleaks). Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-18 | Data: Backup encryption | SEC-18 | Backups encrypted before leaving the host; keys stored separately from backups; restore requires two-person approval in production. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-19 | API: Rate limiting | SEC-19 | Per-user and per-IP rate limits in Redis (proposed: 300 requests/minute per user, 30/minute for auth endpoints, 10/minute for exports); 429 responses with Retry-After. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-20 | API: Input validation | SEC-20 | All request bodies validated by Pydantic v2 schemas with strict types, length limits and enumerations; unknown fields rejected (extra="forbid"); maximum request size 10 MB (except uploads). Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-21 | API: Mass assignment protection | SEC-21 | Separate Create/Update/Read schemas; server-controlled fields (status, totals, taxes, balances, tenant_id, costs) never accepted from clients. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-22 | Files: Secure file uploads | SEC-22 | Allow-listed extensions and verified MIME by magic bytes; size limits; malware scan (ClamAV) before availability; files stored outside web root with random keys; downloads via short-lived signed URLs; image re-encoding to strip metadata. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-23 | Audit: Audit log protection | SEC-23 | INSERT-only audit table with hash chain (BR-AUD-01), replicated to write-once storage; daily verification; alerts on verification failure. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-24 | Audit: Security event monitoring | SEC-24 | Alerts for repeated login failures, privilege changes, MFA resets, exports of personal data above threshold, and RLS violations. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-25 | Supply chain: Dependency vulnerability management | SEC-25 | Automated scanning of Python (pip-audit), Node (npm audit / OSV) and container images (Trivy) on every build; critical vulnerabilities fixed within 7 days, high within 30 days; SBOM produced per release (CycloneDX). Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-26 | Supply chain: Secure SDLC | SEC-26 | Threat model per module before implementation; mandatory code review; SAST (Semgrep/Bandit) in CI; DAST (OWASP ZAP baseline) against staging before release. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-27 | Verification: OWASP alignment | SEC-27 | Controls verified against OWASP ASVS 5.0 Level 2 (released May 2025) and mapped to the OWASP Top 10:2025 categories (current edition per owasp.org), including A03 Software Supply Chain Failures and A10 Mishandling of Exceptional Conditions; penetration test by an independent party before production go-live. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-28 | Operations: Least privilege infrastructure | SEC-28 | Containers run as non-root with read-only filesystems where possible; database application role limited to DML on application schema; admin access via bastion with MFA. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-29 | Operations: Logging hygiene | SEC-29 | Logs exclude passwords, tokens, card numbers and bank account numbers; personal data masked; log retention 90 days online, 1 year archived (proposed). Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-30 | Web: Customer link security | SEC-30 | Quote acceptance links use signed, random tokens (≥ 128 bits), expire (default 7 days after delivery), expose only customer-visible data, are rate limited and log IP and time of approvals. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-31 | Payments: Payment data handling | SEC-31 | Reject card data in all billing handoff schemas. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-32 | Privacy: Personal data protection | SEC-32 | Personal data processed only for defined purposes; access restricted; data export and correction supported (FR); applicable Cambodian personal-data legislation to be confirmed by legal adviser (Appendix M). Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |
| AC-SEC-33 | Multi-tenancy: Tenant support access | SEC-33 | Platform operators cannot access tenant business data without a time-boxed, tenant-approved support grant; all actions under the grant are audited and visible to the tenant. Verified by: ASVS 5.0 L2 checklist item review, automated security tests and penetration test report. |

## Delivery phases

| Phase | Deliverable | Exit gate |
|---|---|---|
| 1 | Identity, accounts, integration and audit | Reconcile pilot migration and pass isolation tests |
| 2 | Leads, opportunities and activities | Demonstrate one atomic conversion under concurrent submissions |
| 3 | Preferences and quotes | Confirm approval threshold, suppression and bilingual offer |
| 4 | Campaigns, service and renewals | Exercise provider outage and overdue escalation |
| 5 | Reports and rollout | Reconcile forecasts, restore a backup and obtain signed UAT |

## Glossary

| Term | Meaning |
|---|---|
| Account | Organization or individual buying services |
| Contact | Person represented within an account |
| Lead | Enquiry awaiting an explicit qualification decision |
| Opportunity | Commercial pursuit with owner, expected close and amount |
| Revision | Immutable issued set of quote terms |
| SLA | Service level agreement defining response targets |
| RLS | Row-level security policy in PostgreSQL |

## Other tables (conventions, decisions, appendices)

### 2.2 Approvals
| Reviewer | Decision area | Status |
|---|---|---|
| Client sponsor | Scope and budget | Pending |
| Sales and support leads | Routing, discount authority and service targets | Pending |
| Technical lead | Data boundaries and deployment | Pending |
| Privacy and finance advisers | Retention, consent and quotation rules | Pending |

### 7.0 Requirement Summary by Module
| Module | Mandatory (M) | Optional (O) | Total | FR range |
|---|---|---|---|---|
| M01 Access | 12 | 0 | 12 | FR-001 – FR-012 |
| M02 Accounts | 12 | 0 | 12 | FR-013 – FR-024 |
| M03 Leads | 12 | 0 | 12 | FR-025 – FR-036 |
| M04 Pipeline | 12 | 0 | 12 | FR-037 – FR-048 |
| M05 Activities | 12 | 0 | 12 | FR-049 – FR-060 |
| M06 Quotations | 12 | 0 | 12 | FR-061 – FR-072 |
| M07 Preferences | 12 | 0 | 12 | FR-073 – FR-084 |
| M08 Campaigns | 12 | 0 | 12 | FR-085 – FR-096 |
| M09 Support | 12 | 0 | 12 | FR-097 – FR-108 |
| M10 Renewals | 12 | 0 | 12 | FR-109 – FR-120 |
| M11 Integration | 12 | 0 | 12 | FR-121 – FR-132 |
| M12 Governance | 12 | 0 | 12 | FR-133 – FR-144 |
| M13 Analytics | 12 | 0 | 12 | FR-145 – FR-156 |
| Total | 156 | 0 | 156 |  |

### 9.2 Localization
| ID | Area | Verification |
|---|---|---|
| LOC-01 | Language | Switch between English and Khmer without losing an unsaved note. |
| LOC-02 | Names | Round-trip សុខ ដារ៉ា through entry, CSV and PDF. Preserve original spelling. |
| LOC-03 | Time | Store UTC and group at midnight Asia/Phnom_Penh. Use inclusive start and exclusive end. |
| LOC-04 | Amounts | Display USD with two decimals and KHR with zero. Preserve the source currency and effective conversion rate. |
| LOC-05 | Telephone | Normalize a Cambodian local trunk prefix to +855 after explicit country selection. Preserve original input for review. |

### 14.1 Navigation
| Record | Context | Detail | Result | Action | Tabs |
|---|---|---|---|---|---|
| Tonle Training | Workspace | Phnom Penh | Active | Review access | Members,Branch,Role |
| Angkor Learning | Contact | Sok Dara | Verified | Add contact | People,Sites,Timeline |
| LEA-001 | Web enquiry | Two courses | Qualified | Convert | Qualification,Routing,Activity |
| OPP-001 | Proposal | USD 900 | 60% • USD 540 weighted | Change stage | Pipeline,Stakeholders,History |
| Discovery call | Sok Dara | 09:45 reminder | Due 10:00 | Complete | Tasks,Calls,Meetings |
| QTE-001 | Revision 01 | USD 990 | Approved | Issue quote | Lines,Approval,Acceptance |
| Sok Dara | Email | Promotions | Withdrawn | Review proof | Channels,Evidence,Requests |
| Course launch | 100 candidates | 12 suppressed | 88 eligible | Schedule | Audience,Template,Delivery |
| Onboarding | Opened 09:00 | Reply by 10:00 | Open | Reply | Conversation,Notes,Escalation |
| Angkor Learning | Expiry 31 Jan 2027 | 30 days | Due 1 Jan 2027 | Review renewal | Terms,Milestones,Survey |
| Contacts.csv | 50 rows | 2 errors | 48 valid | Commit valid rows | Mapping,Errors,History |
| Ownership change | OPP-001 | Chan Sreyneang | Recorded | Inspect | Events,Exports,Retention |
| Win rate | 8 won | 2 lost | 80% | Run report | Summary,Filters,Snapshots |

### 17. Data Validation Rules
| ID | Input | Rule | Failure |
|---|---|---|---|
| VR-01 | Probability and discount | Inclusive range 0 to 100 | Reject 101 |
| VR-02 | Quote line | Positive integer units and nonnegative decimal price in quote currency | Identify line |
| VR-03 | Meeting | End strictly after start | Keep draft |
| VR-04 | Survey | Integer 1 through 5 | Reject zero |
| VR-05 | Email | Trim, normalize domain and verify ownership before outreach | Block send |
| VR-06 | Rate | Positive, effective and frozen on issue | Block conversion of currency |
| VR-07 | Lead source | Active source and eligible branch owner | Queue for review |
| VR-08 | Segment | Allowlisted typed predicates only | Reject unknown fields |

### 21. Integration Requirements
| ID | Boundary | Contract and failure handling |
|---|---|---|
| INT-01 | Web enquiries | Validate source and external key. Deduplicate before assignment. |
| INT-02 | Email | Queue eligible destinations. Store provider reference and suppress permanent bounces. |
| INT-03 | Billing | Send accepted revision and currency once per won deal. Reconcile acknowledgement by event ID. |
| INT-04 | File import | UTF-8 CSV with header mapping, dry run and rejected row export. |
| INT-05 | Provider callbacks | Verify signature and timestamp before recording a unique event receipt. |

### 23.13 Analytics
| Scenario type | Count |
|---|---|
| Positive | 23 |
| Negative | 65 |
| Calculation | 3 |
| Total | 91 |

### 25. Risks and Mitigation
| ID | Risk | Owner | Trigger and response |
|---|---|---|---|
| RK-01 | Duplicate customers | Steward | Conflicting verified channels require manual review |
| RK-02 | Unauthorized outreach | Marketer | Any suppression miss stops the campaign pending investigation |
| RK-03 | Tenant exposure | Engineering | Any cross-tenant result blocks release and starts incident review |
| RK-04 | Incorrect quote | Finance | Any reconciliation variance holds issuance |
| RK-05 | Stale forecasts | Sales manager | Review overdue open deals weekly |
| RK-06 | Provider timeout | Operations | Reconcile receipts before resuming delivery |

### Appendix F. External billing reconciliation
| Code | Account | Type | Normal balance | Group | Example | Transaction | Trigger and transaction boundary | Debit | Credit | Balanced | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1100 | Receivable | Asset | Dr | No |  |  |  |  |  |  |  |
| 4100 | Services | Income | Cr | No |  |  |  |  |  |  |  |
| 2100 | Tax payable | Liability | Cr | No |  |  |  |  |  |  |  |
|  |  |  |  |  | EX-01 | External invoice | Only after external billing confirmation | 1100 Receivable 990.00 | 4100 Services 900.00; 2100 Tax payable 90.00 | Yes | Illustrative reconciliation only. |

### Appendix M. Outstanding Stakeholder Decisions and Assumptions
| ID | Owner | Decision required |
|---|---|---|
| OD-01 | Sponsor | Confirm modules, branch boundaries, volumes and hosting model. |
| OD-02 | Sales director | Confirm qualification fields, 5% approval threshold, probabilities and 30-day renewal window. |
| OD-03 | Finance adviser | Confirm tax applicability, rounding, rate source and account mapping. 10% VAT and KHR 4,100 per USD are examples only. |
| OD-04 | Privacy adviser | Confirm outreach evidence, retention periods, holds, erasure and residency. |
| OD-05 | Support lead | Confirm elapsed versus business hours, priority targets and escalation contacts. |
| OD-06 | IT lead | Select mail and billing providers, recovery objectives and authentication policy. |
