# Security checklist

Requirement SEC-27. **A self-check by the developer on 24 December 2026, not an independent review.** The penetration test and the approval by a person responsible for security are still to do.

| Checked by | Date | Result |
|---|---|---|
| | | |

## OWASP Top 10:2025
| Risk | What protects this app | What remains |
|---|---|---|
| A01 Broken access control | A permission on every address, limits by branch and owner, row-level security | Review the roles given to people regularly |
| A02 Security misconfiguration | Production refuses published secrets and demo data; strict page policy; containers with few rights | Use `nginx.tls.conf` with a real certificate |
| A03 Software supply chain failures | Scans of packages, images and secrets in every build; images pinned; list of parts | New weaknesses between two builds |
| A04 Cryptographic failures | Argon2id, AES-256-GCM, Ed25519, encrypted backups | No encryption between containers on the same server |
| A05 Injection | Bound SQL values, escaped pages, harmless spreadsheet cells | |
| A06 Insecure design | [Threat analysis](THREAT_MODEL.md), second person for approvals, fixed state changes | Approval of that document by a person |
| A07 Authentication failures | Second factor, lockout, common passwords refused, short sessions | Second factor is asked from three roles only |
| A08 Software or data integrity failures | Signed calls, audit trail linked by checksums, checked imports | Write-once storage depends on `BACKUP_REMOTE` |
| A09 Logging and alerting failures | Access events, alerts to administrators, dashboards | Sending alerts by email or chat needs an Alertmanager |
| A10 Mishandling of exceptional conditions | One transaction per request, closed when in doubt, retries with waits, general error texts | |

## OWASP ASVS 5.0, levels 1 and 2
217 rules: **157 met, 24 partly, 3 open, 33 about things this app does not use.** The numbers are those of ASVS 5.0.0. Rules of level 3 are left out.

### V1 Encoding and sanitization
| Rules | Result | How, or what is missing |
|---|---|---|
| 1.1.1, 1.1.2, 1.2.1, 1.2.2, 1.2.3 | Met | React escapes every text when it is shown; the API answers JSON made by the framework |
| 1.2.4 | Met | SQLAlchemy with bound values; no SQL is put together from input |
| 1.2.5, 1.3.2 | Met | No shell command, no `eval`; the page policy blocks scripts without the one-time code |
| 1.2.9, 1.3.3, 1.3.7 | Met | Templates only replace known `{{names}}` with plain text; spreadsheet cells cannot become formulas |
| 1.3.6 | Met | Connectors may call public `https` addresses only, checked again at connection; redirects are not followed. `test_a_public_name_cannot_lead_into_the_own_network` |
| 1.3.11 | Met | Python's `EmailMessage` refuses line breaks in headers |
| 1.4.1, 1.4.2, 1.4.3 | Met | Python and TypeScript manage memory; numbers have limits in the schemas and the database |
| 1.2.6, 1.2.7, 1.2.8, 1.3.1, 1.3.4, 1.3.5, 1.3.8, 1.3.9, 1.3.10, 1.5.1, 1.5.2 | Not used | No LDAP, XPath, LaTeX, rich text, SVG upload, Markdown, JNDI, memcache, format strings, XML or object deserialization |

### V2 Validation and business logic
| Rules | Result | How, or what is missing |
|---|---|---|
| 2.1.1, 2.1.2, 2.1.3 | Met | SRS rules per requirement, the API description (`python -m app.cli openapi`), limits in `config.py` |
| 2.2.1, 2.2.2, 2.2.3 | Met | Pydantic on the server; unknown fields are refused; combinations are checked in the services |
| 2.3.1, 2.3.2, 2.3.3, 2.3.4 | Met | Fixed state changes, one transaction per request, row locks and version numbers. Tests with two requests at once |
| 2.4.1 | Met | Limits per address, person and export |

### V3 Web pages
| Rules | Result | How, or what is missing |
|---|---|---|
| 3.2.1, 3.2.2, 3.4.4 | Met | `nosniff`, a content type on every answer, text shown as text |
| 3.3.1, 3.3.3 | Met | `__Secure-crm_refresh` and `__Host-crm_csrf` over HTTPS. `test_cookies_are_protected_by_their_name_over_https` |
| 3.3.2, 3.3.4 | Met | `SameSite=Strict`; the session cookie is `HttpOnly`. The other cookie must be readable by the page |
| 3.4.1 | Met | One year with subdomains, in `nginx.tls.conf` |
| 3.4.2, 3.5.1, 3.5.2, 3.5.3 | Met | Fixed list of origins, token in a header, changes only by POST or PATCH, an extra check on refresh |
| 3.4.3, 3.4.5, 3.4.6 | Met | `middleware.ts` for pages, `main.py` for the API |
| 3.5.4 | **Partly** | Give the CRM a host name of its own when you install it |
| 3.7.1 | Met | No plug-ins or outdated browser technology |
| 3.5.5, 3.7.2 | Not used | No messages between windows, no redirects to other sites |

### V4 API
| Rules | Result | How, or what is missing |
|---|---|---|
| 4.1.1, 4.2.1 | Met | Current nginx, gunicorn and uvicorn |
| 4.1.2 | Met | Pages are sent on to HTTPS; the API refuses plain HTTP |
| 4.1.3 | Met | nginx overwrites `X-Real-IP`; the API reads no other address header |
| 4.3.1, 4.3.2, 4.4.1, 4.4.2, 4.4.3, 4.4.4 | Not used | No GraphQL or WebSocket |

### V5 Files
| Rules | Result | How, or what is missing |
|---|---|---|
| 5.1.1, 5.2.1, 5.2.2 | Met | CSV in UTF-8 only, 10 MB and 10,000 rows. `test_renamed_files_are_refused` |
| 5.3.1, 5.3.2, 5.4.1, 5.4.2 | Met | Kept in object storage under random names; download names are made by the server |
| 5.4.3 | Met | ClamAV; refused while it cannot answer |
| 5.2.3 | Not used | No compressed files are accepted |

### V6 Signing in
| Rules | Result | How, or what is missing |
|---|---|---|
| 6.1.1, 6.3.1 | Met | Five failures lock an account for 15 minutes; 30 tries a minute per address. Somebody can lock another person out for that time |
| 6.1.2, 6.2.11 | Met | Refused as a password: the person's name, email name or workspace, the product name, `password`. `test_known_and_personal_passwords_are_refused` |
| 6.1.3, 6.3.4 | Met | Password with or without authenticator, recovery code, support link. All end in the same session |
| 6.2.1, 6.2.2, 6.2.3, 6.2.5, 6.2.6, 6.2.7, 6.2.8, 6.2.9, 6.2.10 | Met | 10 to 128 characters of any kind, no forced change |
| 6.2.4 | Met | Compared with 30,000 common passwords |
| 6.2.12 | **Partly** | The same 30,000 come from known leaks. The full lists of leaked passwords need an outside service |
| 6.3.2 | Met | Production does not start with demo accounts |
| 6.3.3 | **Partly** | The SRS asks for a second factor for administrators, managers and auditors only |
| 6.4.1 | **Partly** | A temporary password must be changed at the first sign-in and ends after 7 days, but the administrator chooses it; it is not random |
| 6.4.2, 6.4.3 | Met | No hints or secret questions. An administrator resets a password; the authenticator stays needed |
| 6.4.4 | **Partly** | An administrator resets an authenticator, audited. Checking who asks is a rule for people |
| 6.5.1, 6.5.3, 6.5.4, 6.5.5 | Met | Codes work once, 30 seconds with one step either side; recovery codes have 80 random bits |
| 6.5.2 | **Partly** | Recovery codes are stored as a keyed hash, not with a slow one. Without the server's key they cannot be tried |
| 6.6.1, 6.6.2, 6.6.3, 6.8.1, 6.8.2, 6.8.3, 6.8.4 | Not used | No codes by SMS or phone, no sign-in through another company |

### V7 Sessions
| Rules | Result | How, or what is missing |
|---|---|---|
| 7.1.1, 7.1.2, 7.3.1, 7.3.2 | Met | 30 minutes idle, 12 hours at most, five sessions per person; the oldest ends |
| 7.2.1, 7.2.2, 7.2.3, 7.4.1 | Met | 256 random bits, checked in the database at every request, so an ended session stops at once |
| 7.2.4 | **Partly** | Each sign-in gets a new session. An older one in the same browser is not ended, it runs out |
| 7.4.2, 7.4.5 | Met | Disabling a person or giving a new password ends all their sessions |
| 7.4.3 | Met | Changing a password ends the other sessions |
| 7.4.4, 7.6.2 | Met | Sign out is in the account menu; a session starts only by signing in |
| 7.5.1 | Met | Password change asks for the present one, new recovery codes for the authenticator |
| 7.5.2 | Met | My Account lists them; ending one asks for the password. `test_own_sessions_are_listed_and_ended_with_the_password` |
| 7.1.3, 7.6.1 | Not used | No shared sign-in with other systems |

### V8 Permissions
| Rules | Result | How, or what is missing |
|---|---|---|
| 8.1.1, 8.1.2 | Met | Role table and field rules in the SRS and `rbac.py` |
| 8.2.1, 8.3.1 | Met | Each address names its permission; a test fails when one does not |
| 8.2.2, 8.2.3 | Met | Limits by branch and owner; masked addresses, hidden margins |
| 8.4.1 | Met | Filter in the application and row-level security in PostgreSQL. `test_isolation.py`, `test_postgres.py` |

### V9 Tokens
| Rules | Result | How, or what is missing |
|---|---|---|
| 9.1.1, 9.1.2, 9.1.3, 9.2.1, 9.2.2, 9.2.3 | Met | EdDSA only, own keys, expiry, kind and audience are checked. `test_a_token_for_something_else_is_refused` |
| 9.2.4 | Not used | The keys serve this service only |

### V10 OAuth
| Rules | Result | How, or what is missing |
|---|---|---|
| V10 | Not used | No OAuth or OIDC |

### V11 Cryptography
| Rules | Result | How, or what is missing |
|---|---|---|
| 11.1.1 | **Partly** | Replacing keys is described in the runbook; a written policy with responsible people is missing |
| 11.1.2 | Met | The table of keys below |
| 11.2.1, 11.2.3, 11.3.1, 11.3.2, 11.3.3, 11.4.1, 11.4.3 | Met | `cryptography` library: AES-256-GCM, Ed25519, SHA-256. SHA-1 only inside authenticator codes, as their standard asks |
| 11.2.2 | **Partly** | Keys can be replaced, except `DATA_ENCRYPTION_KEY`; the algorithms are fixed in the code |
| 11.4.2 | Met | Argon2id, 64 MB, 3 rounds |
| 11.5.1, 11.6.1 | Met | The system's secure random source for keys, links, sessions and page codes |
| 11.4.4 | Not used | No key is made from a password |

### V12 Connections
| Rules | Result | How, or what is missing |
|---|---|---|
| 12.1.1, 12.1.2, 12.2.1 | **Partly** | TLS 1.2 and 1.3 with modern ciphers in `nginx.tls.conf`, tried in a container. It only counts once that file is in use |
| 12.2.2 | **Open** | Needs the real host name and its certificate |
| 12.3.1, 12.3.3 | **Open** | Inside the Docker network the API, database, Redis and MinIO talk without encryption. Turn on TLS when any of them moves to another server |
| 12.3.2 | Met | Checked for connectors and for the mail server. `test_mail_server_with_an_unknown_certificate_gets_nothing` |
| 12.1.3, 12.3.4 | Not used | No client certificates, no internal certificate authority |

### V13 Settings
| Rules | Result | How, or what is missing |
|---|---|---|
| 13.1.1 | Met | The table of connections below |
| 13.2.1 | **Partly** | Every part has its own account, with fixed passwords from `.env` |
| 13.2.2, 13.2.3 | Met | The API uses `crm_app`, which cannot change tables, skip row security or delete business records; empty secrets stop the start. Grafana, if used, starts with `admin`/`admin` until `GRAFANA_PASSWORD` is set, on this computer only |
| 13.2.4, 13.2.5 | **Partly** | Private addresses need `CONNECTOR_PRIVATE_HOSTS`; public ones are chosen by an administrator, without a fixed list |
| 13.3.1, 13.3.2 | **Partly** | Secrets are in `.env`, never in the code or images. A secrets manager is not used |
| 13.4.1, 13.4.2, 13.4.3, 13.4.4, 13.4.5 | Met | No `.git`, debug mode, folder lists, TRACE or API pages in production; figures are not passed on by nginx |

### V14 Data
| Rules | Result | How, or what is missing |
|---|---|---|
| 14.1.1, 14.1.2 | Met | The table of data below |
| 14.2.1 | **Partly** | Tokens and links are never in the address. Words typed in a search are, and may be a name or email; no log keeps them |
| 14.2.2, 14.2.3 | Met | Redis holds counters only; no trackers or outside scripts |
| 14.2.4 | **Partly** | Built as in the table below; the retention periods are not decided (OD-04) |
| 14.3.1, 14.3.3 | Met | Browser storage holds the language, theme, workspace name and user number; the token is in memory only |
| 14.3.2 | Met | `no-store` on every API answer |

### V15 Code
| Rules | Result | How, or what is missing |
|---|---|---|
| 15.1.1, 15.2.1 | **Partly** | Critical within 7 days, high within 30 (SEC-25). The three images had no known critical or high weakness with a fix on 24 December 2026; somebody must watch the alerts |
| 15.1.2 | Met | List of parts (CycloneDX) with every build |
| 15.1.3, 15.2.2 | Met | Page limits, export limits, background jobs, time limits on calls |
| 15.2.3 | Met | Tests and demo data are not used in production |
| 15.3.1, 15.3.2, 15.3.3, 15.3.4, 15.3.5, 15.3.6, 15.3.7 | Met | Separate schemas for reading and writing, strict types, unknown fields refused, redirects not followed |

### V16 Logs and errors
| Rules | Result | How, or what is missing |
|---|---|---|
| 16.1.1 | Met | The table of logs below |
| 16.2.1, 16.2.2, 16.2.3, 16.2.4, 16.2.5, 16.4.1 | Met | JSON lines in UTC with request number and workspace, without names, addresses or tokens |
| 16.3.1, 16.3.3, 16.3.4 | Met | Access events, alerts to administrators, errors with their request number |
| 16.3.2 | **Partly** | A refused request is in the log with its number and workspace, not with the person |
| 16.4.2, 16.4.3 | **Partly** | The audit trail is linked by checksums. The other logs stay on the server and go encrypted into the backups; there is no separate log system |
| 16.5.1, 16.5.2, 16.5.3 | Met | General messages only; no scanner means no upload, no Redis means counting in the process |

### V17 WebRTC
| Rules | Result | How, or what is missing |
|---|---|---|
| V17 | Not used | No calls through the browser |

## Keys (11.1.2)
| Key | For | Replace |
|---|---|---|
| `JWT_SECRET_KEY` | Ed25519, signs access tokens | Every 90 days |
| `FIELD_KEYS`, `DATA_ENCRYPTION_KEY` | AES-256-GCM for addresses, authenticator and connector secrets; also the index that finds addresses | `FIELD_KEYS` at any time; the other one never |
| Connector secrets | HMAC-SHA256 of calls | With **Make signing secret** |
| Backup key pair | AES-256 for a public key | When someone who had the private key leaves |
| TLS certificate | HTTPS | Before it runs out |

## Data (14.1.1)
| Level | Data | Rules |
|---|---|---|
| Secret | Passwords, keys, tokens, codes | Hashed or encrypted, never shown again, never in a log |
| Personal | Contact names, addresses, consent, messages, calls and notes | Addresses encrypted and masked, showing one is audited, limits on exports, erased on request |
| Business | Quotes, prices, margins, forecasts | By role, branch and owner; margins hidden from customers |
| Internal | Products, settings, templates | Signed-in people of the workspace |

## Connections (13.1.1)
| From | To | |
|---|---|---|
| Browser | nginx | HTTPS |
| nginx | Website, API | Docker network |
| API | PostgreSQL, Redis, MinIO, ClamAV | Docker network |
| API | Mail server | STARTTLS, certificate checked |
| API | Connectors chosen by an administrator | HTTPS, signed |
| Backup | Storage elsewhere (`BACKUP_REMOTE`) | Encrypted before it leaves |
| Prometheus, Grafana (optional) | API figures | Docker network, screens on this computer only |

## Logs (16.1.1)
| Log | Holds | Kept |
|---|---|---|
| Audit trail | Who changed what, addresses masked | In the database, only added to |
| Access events | Sign-ins, failures, locks, ended sessions | In the database |
| API log | Time, request number, workspace, path, result | 90 days, then one year encrypted |
| Other services | Their own messages | The last 500 MB |

## Next, in this order
1. Real host name, certificate and `nginx.tls.conf` (12.x).
2. Decide whether everyone needs a second factor (6.3.3).
3. A secrets manager, and TLS between services, when the system grows beyond one server.
4. Penetration test.
