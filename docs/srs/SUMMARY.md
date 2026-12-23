# SRS extraction summary — ICT_BMC_Customer_Relationship_Management_SRS_v1.0

- Source: `ICT_BMC_Customer_Relationship_Management_SRS_v1.0.md`

## Record counts
- acceptance_criterion: 234
- api_endpoint: 307
- api_summary: 13
- business_rule: 26
- db_columns: 272
- db_table_index: 65
- env_var: 6
- error_code: 7
- functional_requirement: 156
- glossary: 7
- module_summary: 13
- navigation: 66
- nfr: 45
- other: 163
- phase: 5
- rbac_matrix: 8
- report: 17
- report_logic: 17
- role: 8
- security: 33
- state_transition: 9
- traceability: 156
- ui_mapping: 66
- ui_screen: 66
- ui_sitemap: 66
- workflow: 169

## Modules (build briefs in `modules/`)
- **M01 Access** → `modules/M01-access.md` (12 functional requirements, 2 business rules, 5 db tables (16 columns), 23 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M02 Accounts** → `modules/M02-accounts.md` (12 functional requirements, 2 business rules, 5 db tables (21 columns), 24 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M03 Leads** → `modules/M03-leads.md` (12 functional requirements, 2 business rules, 5 db tables (22 columns), 1 status transitions, 25 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M04 Pipeline** → `modules/M04-pipeline.md` (12 functional requirements, 2 business rules, 5 db tables (23 columns), 1 status transitions, 25 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M05 Activities** → `modules/M05-activities.md` (12 functional requirements, 2 business rules, 5 db tables (21 columns), 1 status transitions, 25 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M06 Quotations** → `modules/M06-quotations.md` (12 functional requirements, 2 business rules, 5 db tables (25 columns), 1 status transitions, 23 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M07 Preferences** → `modules/M07-preferences.md` (12 functional requirements, 2 business rules, 5 db tables (21 columns), 1 status transitions, 24 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M08 Campaigns** → `modules/M08-campaigns.md` (12 functional requirements, 2 business rules, 5 db tables (20 columns), 1 status transitions, 23 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M09 Support** → `modules/M09-support.md` (12 functional requirements, 2 business rules, 5 db tables (22 columns), 1 status transitions, 24 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M10 Renewals** → `modules/M10-renewals.md` (12 functional requirements, 2 business rules, 5 db tables (21 columns), 1 status transitions, 23 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M11 Integration** → `modules/M11-integration.md` (12 functional requirements, 2 business rules, 5 db tables (20 columns), 1 status transitions, 20 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M12 Governance** → `modules/M12-governance.md` (12 functional requirements, 2 business rules, 5 db tables (19 columns), 24 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)
- **M13 Analytics** → `modules/M13-analytics.md` (12 functional requirements, 2 business rules, 5 db tables (21 columns), 24 api endpoints, 5 ui screens, 12 acceptance criteria, 12 traceability)

- Roles: Admin=Tenant administrator, Steward=Data steward, Seller=Sales representative, Manager=Sales manager, Marketer=Campaign manager, Agent=Support agent, Auditor=Audit reviewer, Analyst=Business analyst
- RBAC matrix rows: 8; column codes → modules: {"IAM": "M01", "ACC": "M02", "LEA": "M03", "OPP": "M04", "ACT": "M05", "QTE": "M06", "CNS": "M07", "MKT": "M08", "SUP": "M09", "REN": "M10", "INT": "M11", "AUD": "M12", "RPT": "M13"}
- 163 rows in unrecognised tables (kind 'other') — see full.md