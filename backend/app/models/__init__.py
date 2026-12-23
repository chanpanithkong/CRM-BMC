"""Import every model module so Base.metadata sees all tables (create_all, Alembic, RLS policies)."""
from app.core import tenancy
from app.core.database import ScopedSession
from app.models.access import AccessEvent, Branch, Membership, RefreshToken, Tenant, User, UserSession
from app.models.accounts import Account, Call, Channel, Contact, Hold, Merge, Site
from app.models.governance import AuditEvent, AuditHead, Export, RateCard, RetentionRule, TaxCode
from app.models.integration import Connector, Import, ImportRow, OutboxEvent, Receipt, StoredFile
from app.models.privacy import PrivacyRequest, Preference, Proof, Withdrawal
from app.models.quotes import Acceptance, Approval, Product, Quote, QuoteLine
from app.models.platform import BackgroundJobRun, DocumentSequence, IdempotencyKey, Notification
from app.models.sales import (
    Conversion, Lead, Loss, Meeting, Note, Opportunity, Qualification, Reminder, RoutingRule, Source, Stage, StageEvent, Stakeholder, Task,
)

# __MODULE_MODEL_IMPORTS__

tenancy.install(ScopedSession)

__all__ = [
    "AccessEvent", "Account", "AuditEvent", "AuditHead", "BackgroundJobRun", "Branch", "Call", "Channel", "Connector",
    "Contact", "DocumentSequence", "Export", "Hold", "IdempotencyKey", "Import", "ImportRow", "Membership", "Merge",
    "Notification", "OutboxEvent", "RateCard", "Receipt", "RefreshToken", "RetentionRule", "Site", "StoredFile",
    "TaxCode", "Tenant", "User", "UserSession",
    "Conversion", "Lead", "Loss", "Meeting", "Note", "Opportunity", "Qualification", "Reminder", "RoutingRule", "Source", "Stage",
    "StageEvent", "Stakeholder", "Task",
    "Acceptance", "Approval", "Preference", "PrivacyRequest", "Product", "Proof", "Quote", "QuoteLine", "Withdrawal",
]
