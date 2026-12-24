# Threat analysis

**Draft, written during development. A person responsible for security must review and approve it (SEC-26).** Look at it again when a module changes, and before each release.

| Reviewed by | Date | Result |
|---|---|---|
| | | |

## What needs protecting
1. Contact details of customers, and proof of what they agreed to.
2. Prices, discounts, internal margins and accepted quotes.
3. The separation between workspaces: one company must never see another's data.
4. The audit trail.
5. Keys and passwords: the sign-in key, the field keys, the backup key and connector secrets.

## Where someone could come in
| Entrance | Who can reach it |
|---|---|
| The web app and its API, through nginx | Anyone on the network; everything except sign-in needs an account |
| Links for quotes and for stopping messages | Anyone who has the link |
| Addresses for enquiries and provider callbacks | Outside systems with a shared secret |
| Uploaded files | Signed-in people allowed to import |
| Calls from the CRM to billing and message systems | The CRM itself, to addresses an administrator set |
| The server, its backups and `.env` | Operators |

## Threats that concern every module
| Threat | What stops it | What remains |
|---|---|---|
| Reading another workspace | Filter in the application, row-level security in PostgreSQL behind it, alert when a write is stopped | A forbidden read simply finds nothing, so it raises no alert |
| Doing more than the role allows | Permission check on every address, limits by branch and owner | Roles that are given too widely; review them regularly |
| Changing a request to set protected values | Unknown fields are refused; totals and states are set on the server | |
| Script injection in the browser | React escapes text, content policy with one-time codes | |
| Requests forged by another site | Token in the header, a second check on refresh, strict cookies | |
| Repeating or racing a request | Idempotency keys, version numbers, row locks | |
| Overloading | Limits per address and person, page limits | A large attack needs protection in front of the server |
| Weak code from others | Pinned versions, vulnerability and secret scans in CI | New weaknesses between two builds |

## By module
| Module | Main threats | What stops them | What remains |
|---|---|---|---|
| M01 Access | Guessing passwords, stolen sessions, an intruder raising their own role | Argon2id, second factor, lockout, short tokens, reuse of a refresh token ends the session, alerts on role changes | A person tricked into giving away password and code (phishing) |
| M02 Accounts | Copying the customer list, a wrong or malicious merge | Masked addresses, encrypted fields, limits on exports and an alert from 1,000 rows, merges only by the steward and audited | Someone with permission reading contacts one by one |
| M03 Leads | False enquiries, taking a colleague's lead | Signed enquiries, limits, checks for owner and branch | A real website form that is filled with junk |
| M04 Pipeline | Marking a deal won without agreement | Needs an accepted, current quote of the same account | |
| M05 Activities | Reading a colleague's notes, sending reminders twice | Scope by owner, one reminder per task and time | People writing sensitive data in free text |
| M06 Quotations | Changing the price after approval, approving one's own discount, guessing a customer link | Calculated on the server, frozen after issue, a second person approves, long random link that expires | A customer who forwards the link; anyone holding it can accept |
| M07 Preferences | Contacting someone who said no, erasing data to hide something | Checked again just before sending, evidence is only added, a second person approves erasure | Wrong retention periods, until they are decided (OD-04) |
| M08 Campaigns | Sending to the wrong people, spam in the company's name | Permission check per message just before sending, no address twice in a campaign | No second person approves a campaign, so a stolen marketing account can send one |
| M09 Support | A private note reaching the customer, reading other queues | Notes and replies are separate types, scope by queue | An agent who writes a private note as a reply |
| M10 Renewals | Changed dates or values, survey answers from others | Tied to a won deal, audited changes | |
| M11 Integration | Forged callbacks, harmful files, the CRM used to reach internal systems | Signature with time, virus scan, formulas made harmless, private addresses refused | A leaked connector secret; replace it at once |
| M12 Governance | Changing or deleting the audit trail, export for a wrong purpose | Add-only, linked by checksums and verified daily, purpose and period required | A database owner can delete rows; the checksums and the backups show it |
| M13 Analytics | Learning about one person from totals, copying data through reports | Figures follow the role's scope, analysts see no customer names, snapshots are frozen | Small groups in a report may point to one person |

## Operators and the server
| Threat | What stops it | What remains |
|---|---|---|
| Stolen backups | Encrypted for a key that is kept elsewhere | Leaving the private key on the server |
| Ransomware or a lost server | Copies in another place with object lock | Only when `BACKUP_REMOTE` is set |
| Leaked `.env` | Not in the repository; keys can be replaced (RUNBOOK, Changing secrets) | `DATA_ENCRYPTION_KEY` cannot be replaced |
| An operator reading customer data | Support access needs the approval of the customer's administrator, ends by itself and is audited (SEC-33) | An operator with the database password can still read the database. Limit who has it |
| Listening on the network | HTTPS only with `nginx/nginx.tls.conf`; the certificate of the mail server is checked | Must be set up before go-live |
| One large customer slowing or stopping the others | A database of its own (NFR-18); if it fails, only that customer waits | Its backups must be set up separately |

## Still to do before go-live
- Review of this document by a person.
- A penetration test, and an automatic scan (OWASP ZAP baseline) of the test server.
- HTTPS, the backup key and the second backup place.
