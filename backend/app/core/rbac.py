"""Role and permission catalogue, from SRS section 16.

The matrix is a ceiling: record scope (16.3) and the restrictions in 16.4 narrow it further in the
module routers. It lives in code, not in the database, so no tenant can widen its own access.

Flags: V view, C create, U update, M manage, A approve, E export. M does not imply the others:
the administrator holds VCUM on governance but only the auditor may export evidence.
"""
from typing import Dict, Tuple

# Permission key (SRS code, lower case) -> SRS module name
MODULES: Dict[str, str] = {
    "iam": "Access",
    "acc": "Accounts",
    "lea": "Leads",
    "opp": "Pipeline",
    "act": "Activities",
    "qte": "Quotations",
    "cns": "Preferences",
    "mkt": "Campaigns",
    "sup": "Support",
    "ren": "Renewals",
    "int": "Integration",
    "aud": "Governance",
    "rpt": "Analytics",
}

ACTIONS: Dict[str, str] = {"view": "V", "create": "C", "update": "U", "manage": "M", "approve": "A", "export": "E"}

ADMIN = "TENANT_ADMINISTRATOR"
STEWARD = "DATA_STEWARD"
SELLER = "SALES_REPRESENTATIVE"
MANAGER = "SALES_MANAGER"
MARKETER = "CAMPAIGN_MANAGER"
AGENT = "SUPPORT_AGENT"
AUDITOR = "AUDIT_REVIEWER"
ANALYST = "BUSINESS_ANALYST"

# Role code -> (name EN, name KM, description)
ROLE_DEFINITIONS: Dict[str, Tuple[str, str, str]] = {
    ADMIN: ("Tenant administrator", "អ្នកគ្រប់គ្រងកន្លែងការងារ", "Provision identities and connectors"),
    STEWARD: ("Data steward", "អ្នកថែទាំទិន្នន័យ", "Review duplicates and privacy requests"),
    SELLER: ("Sales representative", "ភ្នាក់ងារលក់", "Manage assigned deals and activities"),
    MANAGER: ("Sales manager", "អ្នកគ្រប់គ្រងផ្នែកលក់", "Approve discounts and supervise branch pipeline"),
    MARKETER: ("Campaign manager", "អ្នកគ្រប់គ្រងយុទ្ធនាការ", "Manage eligible audiences and outreach"),
    AGENT: ("Support agent", "ភ្នាក់ងារគាំទ្រ", "Handle assigned queues and onboarding"),
    AUDITOR: ("Audit reviewer", "អ្នកត្រួតពិនិត្យសវនកម្ម", "Inspect masked evidence and controlled exports"),
    ANALYST: ("Business analyst", "អ្នកវិភាគអាជីវកម្ម", "Run scoped performance reports"),
}

# SEC-02: these roles cannot receive an access token without a second factor.
MFA_ROLES = frozenset({ADMIN, MANAGER, AUDITOR})

MATRIX: Dict[str, Dict[str, str]] = {
    ADMIN: {"iam": "VCUM", "int": "VCUM", "aud": "VCUM", "rpt": "V"},
    STEWARD: {"acc": "VCUM", "cns": "VCUM", "rpt": "V"},
    SELLER: {
        "acc": "VCU", "lea": "VCUM", "opp": "VCUM", "act": "VCUM", "qte": "VCUM", "cns": "V", "ren": "VCUM", "rpt": "V",
    },
    MANAGER: {
        "acc": "VCUMAE", "lea": "VCUM", "opp": "VCUMAE", "act": "VCUMAE", "qte": "VCUMAE", "cns": "V", "sup": "VU",
        "ren": "VCUMAE", "rpt": "VCUMAE",
    },
    MARKETER: {"acc": "V", "cns": "V", "mkt": "VCUM", "rpt": "V"},
    AGENT: {"acc": "V", "qte": "V", "cns": "V", "sup": "VCUM", "rpt": "V"},
    AUDITOR: {"aud": "VE", "rpt": "V"},
    ANALYST: {"rpt": "VCUM"},
}


def is_allowed(role: str, module: str, action: str) -> bool:
    return ACTIONS[action] in MATRIX.get(role, {}).get(module, "")


def permissions_for(role: str) -> Dict[str, Dict[str, bool]]:
    return {m: {a: is_allowed(role, m, a) for a in ACTIONS} for m in MATRIX.get(role, {})}
