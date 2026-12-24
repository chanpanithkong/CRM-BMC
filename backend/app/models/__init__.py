"""Import every model module so Base.metadata sees all tables (create_all, Alembic, RLS policies)."""
from sqlalchemy import Index

from app.core import tenancy
from app.core.database import ScopedSession
from app.models.access import AccessEvent, Branch, Membership, RecoveryCode, RefreshToken, SupportGrant, Tenant, User, UserSession
from app.models.accounts import Account, Call, Channel, Contact, Hold, Merge, Site
from app.models.governance import AuditEvent, AuditHead, Export, RateCard, RetentionRule, TaxCode
from app.models.integration import Connector, Import, ImportedRecord, ImportRow, OutboxEvent, Receipt, StoredFile
from app.models.privacy import PrivacyRequest, Preference, Proof, Withdrawal
from app.models.quotes import Acceptance, Approval, ExternalInvoice, Product, Quote, QuoteLine, QuoteLink
from app.models.platform import BackgroundJobRun, DocumentSequence, IdempotencyKey, JobFailure, Notification
from app.models.sales import (
    Conversion, Lead, Loss, Meeting, Note, Opportunity, Qualification, Reminder, RoutingRule, Source, Stage, StageEvent, Stakeholder, Task,
)

from app.models.campaigns import Campaign, Recipient, Response, Segment, Template
from app.models.support import Case, CaseMessage, Escalation, Queue, Reply, Target
from app.models.renewals import Agreement, AgreementMilestone, Handoff, Renewal, Survey
from app.models.analytics import Attribution, Report, SalesTarget, Snapshot, Subscription

# __MODULE_MODEL_IMPORTS__

tenancy.install(ScopedSession)

# NFR-06, 07: lists are read newest first and searched by any part of a name.
for _model in (Account, Contact, Channel, Lead, Opportunity, Task, Call, Meeting, Note, Quote, Recipient, Case, Reply, AccessEvent):
    Index(f"ix_{_model.__tablename__}_recent", _model.tenant_id, _model.created_at)
Index("ix_leads_owner_recent", Lead.tenant_id, Lead.owner_id, Lead.created_at)
Index("ix_tasks_due", Task.tenant_id, Task.due)
Index("ix_tasks_owner_due", Task.tenant_id, Task.owner_id, Task.due)
Index("ix_calls_contact_recent", Call.tenant_id, Call.contact_id, Call.created_at, Call.id)
Index("ix_leads_score", Lead.tenant_id, Lead.score.desc(), Lead.id)
Index("ix_leads_owner_queue", Lead.tenant_id, Lead.owner_id, Lead.status, Lead.score.desc(), Lead.id)
Index("ix_contacts_name", Contact.tenant_id, Contact.full_name)
for _column in (Account.legal_name, Contact.full_name, Lead.prospect_name, Lead.doc_no, Opportunity.doc_no, Quote.doc_no, Task.doc_no, Task.subject, Case.doc_no, Case.subject):
    Index(f"ix_{_column.table.name}_{_column.key}_search", _column, postgresql_using="gin", postgresql_ops={_column.key: "gin_trgm_ops"})

__all__ = [
    "AccessEvent", "Account", "AuditEvent", "AuditHead", "BackgroundJobRun", "Branch", "Call", "Channel", "Connector",
    "Contact", "DocumentSequence", "Export", "Hold", "IdempotencyKey", "Import", "ImportedRecord", "ImportRow", "Membership", "Merge",
    "Notification", "OutboxEvent", "RateCard", "Receipt", "RefreshToken", "RetentionRule", "Site", "StoredFile",
    "TaxCode", "SupportGrant", "Tenant", "User", "UserSession",
    "Conversion", "Lead", "Loss", "Meeting", "Note", "Opportunity", "Qualification", "Reminder", "RoutingRule", "Source", "Stage",
    "StageEvent", "Stakeholder", "Task",
    "JobFailure", "QuoteLink", "RecoveryCode", "Acceptance", "Approval", "ExternalInvoice", "Preference", "PrivacyRequest", "Product", "Proof", "Quote", "QuoteLine", "Withdrawal",
    "Campaign", "Recipient", "Response", "Segment", "Template", "Case", "CaseMessage", "Escalation", "Queue", "Reply", "Target",
    "Agreement", "AgreementMilestone", "Handoff", "Renewal", "Survey", "Attribution", "Report", "SalesTarget", "Snapshot", "Subscription",
]
