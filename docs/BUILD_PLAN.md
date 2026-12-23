# Build plan — Customer Relationship Management (CRM)

Order: platform foundation (done by the template) → modules phase by phase, respecting `Depends on`.
Inside a phase build master-data modules before transactional ones.

## Phase 1
- [x] **M01 Access** — depends on: Tenant provisioning; type: Core; brief: `docs/srs/modules/M01-*.md`
- [x] **M02 Accounts** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M02-*.md`
- [x] **M11 Integration** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M11-*.md`
- [x] **M12 Governance** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M12-*.md`

## Phase 2
- [x] **M03 Leads** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M03-*.md`
- [x] **M04 Pipeline** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M04-*.md`
- [x] **M05 Activities** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M05-*.md`

## Phase 3
- [x] **M06 Quotations** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M06-*.md`
- [x] **M07 Preferences** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M07-*.md`

## Phase 4
- [ ] **M08 Campaigns** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M08-*.md` (also finishes FR-073 and FR-080: call `consent.allowed` before each send)
- [ ] **M09 Support** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M09-*.md`
- [ ] **M10 Renewals** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M10-*.md`

## Phase 5
- [ ] **M13 Analytics** — depends on: Identity and branch scope; type: Core; brief: `docs/srs/modules/M13-*.md`

## SRS delivery phases (reference)
- **1**:  — 
- **2**:  — 
- **3**:  — 
- **4**:  — 
- **5**:  — 
