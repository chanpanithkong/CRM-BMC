"""Phase 4 and 5 campaigns support renewals analytics

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-23 20:45:03.978857
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from app.core.pg_policies import protect

revision: str = '0004'
down_revision: Union[str, None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

LEDGERS = ('responses', 'replies', 'escalations', 'snapshots')
TABLES = (
    'segments', 'templates', 'campaigns', 'recipients', 'queues', 'targets', 'cases', 'case_messages',
    'agreements', 'milestones', 'renewals', 'surveys', 'handoffs', 'reports', 'subscriptions', 'targets_sales', 'attributions',
)


def upgrade() -> None:
    op.create_table('reports',
    sa.Column('title', sa.String(length=255), nullable=False),
    sa.Column('metric', sa.String(length=255), nullable=False),
    sa.Column('filters', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'title', name='uq_reports_title')
    )
    op.create_index(op.f('ix_reports_tenant_id'), 'reports', ['tenant_id'], unique=False)
    op.create_table('segments',
    sa.Column('label', sa.String(length=255), nullable=False),
    sa.Column('filter_json', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'label', name='uq_segments_label')
    )
    op.create_index(op.f('ix_segments_tenant_id'), 'segments', ['tenant_id'], unique=False)
    op.create_table('templates',
    sa.Column('locale', sa.String(length=255), nullable=False),
    sa.Column('subject', sa.String(length=255), nullable=False),
    sa.Column('body', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("locale IN ('en', 'km')", name='ck_templates_locale'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_templates_tenant_id'), 'templates', ['tenant_id'], unique=False)
    op.create_table('campaigns',
    sa.Column('segment_id', sa.Uuid(), nullable=False),
    sa.Column('template_id', sa.Uuid(), nullable=False),
    sa.Column('launch_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('budget', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('locale', sa.String(length=5), nullable=True),
    sa.Column('subject', sa.String(length=255), nullable=True),
    sa.Column('body', sa.String(length=255), nullable=True),
    sa.Column('branch_id', sa.Uuid(), nullable=False),
    sa.Column('doc_no', sa.String(length=60), nullable=False),
    sa.Column('doc_date', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=25), nullable=False),
    sa.Column('currency_code', sa.String(length=3), nullable=True),
    sa.Column('exchange_rate', sa.Numeric(precision=18, scale=8), nullable=True),
    sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('submitted_by', sa.Uuid(), nullable=True),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('approved_by', sa.Uuid(), nullable=True),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('completed_by', sa.Uuid(), nullable=True),
    sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cancelled_by', sa.Uuid(), nullable=True),
    sa.Column('cancel_reason', sa.Text(), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("status IN ('DRAFT', 'SCHEDULED', 'RUNNING', 'COMPLETED')", name='ck_campaigns_status'),
    sa.CheckConstraint('budget >= 0', name='ck_campaigns_budget'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['segment_id'], ['segments.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['template_id'], ['templates.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'doc_no', name='uq_campaigns_doc_no')
    )
    op.create_index(op.f('ix_campaigns_branch_id'), 'campaigns', ['branch_id'], unique=False)
    op.create_index('ix_campaigns_list', 'campaigns', ['tenant_id', 'branch_id', 'status', 'doc_date'], unique=False)
    op.create_index(op.f('ix_campaigns_segment_id'), 'campaigns', ['segment_id'], unique=False)
    op.create_index(op.f('ix_campaigns_status'), 'campaigns', ['status'], unique=False)
    op.create_index(op.f('ix_campaigns_template_id'), 'campaigns', ['template_id'], unique=False)
    op.create_index(op.f('ix_campaigns_tenant_id'), 'campaigns', ['tenant_id'], unique=False)
    op.create_table('queues',
    sa.Column('branch_id', sa.Uuid(), nullable=False),
    sa.Column('label', sa.String(length=255), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'branch_id', 'label', name='uq_queues_label')
    )
    op.create_index(op.f('ix_queues_branch_id'), 'queues', ['branch_id'], unique=False)
    op.create_index(op.f('ix_queues_owner_id'), 'queues', ['owner_id'], unique=False)
    op.create_index(op.f('ix_queues_tenant_id'), 'queues', ['tenant_id'], unique=False)
    op.create_table('snapshots',
    sa.Column('report_id', sa.Uuid(), nullable=False),
    sa.Column('as_of', sa.DateTime(timezone=True), nullable=False),
    sa.Column('totals', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('branch_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['report_id'], ['reports.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_snapshots_created_at'), 'snapshots', ['created_at'], unique=False)
    op.create_index(op.f('ix_snapshots_report_id'), 'snapshots', ['report_id'], unique=False)
    op.create_index(op.f('ix_snapshots_tenant_id'), 'snapshots', ['tenant_id'], unique=False)
    op.create_table('subscriptions',
    sa.Column('branch_id', sa.Uuid(), nullable=False),
    sa.Column('report_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('cadence', sa.String(length=255), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('last_sent_on', sa.Date(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("cadence IN ('DAILY', 'WEEKLY', 'MONTHLY')", name='ck_subscriptions_cadence'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['report_id'], ['reports.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'report_id', 'user_id', 'branch_id', name='uq_subscriptions_user')
    )
    op.create_index(op.f('ix_subscriptions_branch_id'), 'subscriptions', ['branch_id'], unique=False)
    op.create_index(op.f('ix_subscriptions_report_id'), 'subscriptions', ['report_id'], unique=False)
    op.create_index(op.f('ix_subscriptions_tenant_id'), 'subscriptions', ['tenant_id'], unique=False)
    op.create_index(op.f('ix_subscriptions_user_id'), 'subscriptions', ['user_id'], unique=False)
    op.create_table('targets_sales',
    sa.Column('branch_id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('period', sa.Date(), nullable=False),
    sa.Column('quota', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('currency', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint('quota > 0', name='ck_targets_sales_quota'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'owner_id', 'currency', 'period', name='uq_targets_sales_month')
    )
    op.create_index(op.f('ix_targets_sales_branch_id'), 'targets_sales', ['branch_id'], unique=False)
    op.create_index(op.f('ix_targets_sales_owner_id'), 'targets_sales', ['owner_id'], unique=False)
    op.create_index(op.f('ix_targets_sales_tenant_id'), 'targets_sales', ['tenant_id'], unique=False)
    op.create_table('targets',
    sa.Column('queue_id', sa.Uuid(), nullable=False),
    sa.Column('priority', sa.String(length=255), nullable=False),
    sa.Column('minutes', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("priority IN ('LOW', 'NORMAL', 'HIGH', 'URGENT')", name='ck_targets_priority'),
    sa.CheckConstraint('minutes > 0', name='ck_targets_minutes'),
    sa.ForeignKeyConstraint(['queue_id'], ['queues.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'queue_id', 'priority', name='uq_targets_priority')
    )
    op.create_index(op.f('ix_targets_queue_id'), 'targets', ['queue_id'], unique=False)
    op.create_index(op.f('ix_targets_tenant_id'), 'targets', ['tenant_id'], unique=False)
    op.create_table('cases',
    sa.Column('contact_id', sa.Uuid(), nullable=False),
    sa.Column('queue_id', sa.Uuid(), nullable=False),
    sa.Column('assignee_id', sa.Uuid(), nullable=True),
    sa.Column('priority', sa.String(length=255), nullable=False),
    sa.Column('subject', sa.String(length=255), nullable=False),
    sa.Column('target_minutes', sa.Integer(), nullable=True),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('first_reply', sa.DateTime(timezone=True), nullable=True),
    sa.Column('response_minutes', sa.Integer(), nullable=True),
    sa.Column('resolution_code', sa.String(length=40), nullable=True),
    sa.Column('times_resolved', sa.Integer(), nullable=False),
    sa.Column('text_key', sa.Text(), nullable=True),
    sa.Column('branch_id', sa.Uuid(), nullable=False),
    sa.Column('doc_no', sa.String(length=60), nullable=False),
    sa.Column('doc_date', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=25), nullable=False),
    sa.Column('currency_code', sa.String(length=3), nullable=True),
    sa.Column('exchange_rate', sa.Numeric(precision=18, scale=8), nullable=True),
    sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('submitted_by', sa.Uuid(), nullable=True),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('approved_by', sa.Uuid(), nullable=True),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('completed_by', sa.Uuid(), nullable=True),
    sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cancelled_by', sa.Uuid(), nullable=True),
    sa.Column('cancel_reason', sa.Text(), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("priority IN ('LOW', 'NORMAL', 'HIGH', 'URGENT')", name='ck_cases_priority'),
    sa.CheckConstraint("status IN ('OPEN', 'RESOLVED', 'CLOSED')", name='ck_cases_status'),
    sa.ForeignKeyConstraint(['assignee_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['contact_id'], ['contacts.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['queue_id'], ['queues.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'doc_no', name='uq_cases_doc_no')
    )
    op.create_index(op.f('ix_cases_assignee_id'), 'cases', ['assignee_id'], unique=False)
    op.create_index(op.f('ix_cases_branch_id'), 'cases', ['branch_id'], unique=False)
    op.create_index(op.f('ix_cases_contact_id'), 'cases', ['contact_id'], unique=False)
    op.create_index('ix_cases_due', 'cases', ['tenant_id', 'status', 'due_at'], unique=False)
    op.create_index('ix_cases_list', 'cases', ['tenant_id', 'branch_id', 'status', 'doc_date'], unique=False)
    op.create_index(op.f('ix_cases_queue_id'), 'cases', ['queue_id'], unique=False)
    op.create_index(op.f('ix_cases_status'), 'cases', ['status'], unique=False)
    op.create_index(op.f('ix_cases_tenant_id'), 'cases', ['tenant_id'], unique=False)
    op.create_table('agreements',
    sa.Column('opportunity_id', sa.Uuid(), nullable=False),
    sa.Column('starts', sa.Date(), nullable=False),
    sa.Column('ends', sa.Date(), nullable=False),
    sa.Column('annual_amount', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('branch_id', sa.Uuid(), nullable=False),
    sa.Column('doc_no', sa.String(length=60), nullable=False),
    sa.Column('doc_date', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=25), nullable=False),
    sa.Column('currency_code', sa.String(length=3), nullable=True),
    sa.Column('exchange_rate', sa.Numeric(precision=18, scale=8), nullable=True),
    sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('submitted_by', sa.Uuid(), nullable=True),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('approved_by', sa.Uuid(), nullable=True),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('completed_by', sa.Uuid(), nullable=True),
    sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('cancelled_by', sa.Uuid(), nullable=True),
    sa.Column('cancel_reason', sa.Text(), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("status IN ('DRAFT', 'ACTIVE', 'EXPIRED')", name='ck_agreements_status'),
    sa.CheckConstraint('annual_amount >= 0', name='ck_agreements_amount'),
    sa.CheckConstraint('ends >= starts', name='ck_agreements_dates'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['opportunity_id'], ['opportunities.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'doc_no', name='uq_agreements_doc_no'),
    sa.UniqueConstraint('tenant_id', 'opportunity_id', name='uq_agreements_opportunity')
    )
    op.create_index(op.f('ix_agreements_branch_id'), 'agreements', ['branch_id'], unique=False)
    op.create_index('ix_agreements_list', 'agreements', ['tenant_id', 'branch_id', 'status', 'doc_date'], unique=False)
    op.create_index(op.f('ix_agreements_opportunity_id'), 'agreements', ['opportunity_id'], unique=False)
    op.create_index(op.f('ix_agreements_status'), 'agreements', ['status'], unique=False)
    op.create_index(op.f('ix_agreements_tenant_id'), 'agreements', ['tenant_id'], unique=False)
    op.create_table('attributions',
    sa.Column('opportunity_id', sa.Uuid(), nullable=False),
    sa.Column('campaign_id', sa.Uuid(), nullable=False),
    sa.Column('weight', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint('weight BETWEEN 1 AND 100', name='ck_attributions_weight'),
    sa.ForeignKeyConstraint(['campaign_id'], ['campaigns.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['opportunity_id'], ['opportunities.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'opportunity_id', 'campaign_id', name='uq_attributions_campaign')
    )
    op.create_index(op.f('ix_attributions_campaign_id'), 'attributions', ['campaign_id'], unique=False)
    op.create_index(op.f('ix_attributions_opportunity_id'), 'attributions', ['opportunity_id'], unique=False)
    op.create_index(op.f('ix_attributions_tenant_id'), 'attributions', ['tenant_id'], unique=False)
    op.create_table('escalations',
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('level', sa.Integer(), nullable=False),
    sa.Column('branch_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['case_id'], ['cases.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('case_id', 'level', name='uq_escalations_level')
    )
    op.create_index(op.f('ix_escalations_case_id'), 'escalations', ['case_id'], unique=False)
    op.create_index(op.f('ix_escalations_created_at'), 'escalations', ['created_at'], unique=False)
    op.create_index(op.f('ix_escalations_tenant_id'), 'escalations', ['tenant_id'], unique=False)
    op.create_table('recipients',
    sa.Column('campaign_id', sa.Uuid(), nullable=False),
    sa.Column('channel_id', sa.Uuid(), nullable=False),
    sa.Column('address_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.Column('delivery_state', sa.String(length=255), nullable=False),
    sa.Column('claimed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('provider_ref', sa.String(length=255), nullable=True),
    sa.Column('last_error', sa.String(length=255), nullable=True),
    sa.CheckConstraint("delivery_state IN ('PENDING', 'SENDING', 'SENT', 'DELIVERED', 'BOUNCED', 'FAILED', 'SUPPRESSED', 'STOPPED')", name='ck_recipients_state'),
    sa.ForeignKeyConstraint(['campaign_id'], ['campaigns.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['channel_id'], ['channels.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'campaign_id', 'address_hash', name='uq_recipients_destination')
    )
    op.create_index(op.f('ix_recipients_address_hash'), 'recipients', ['address_hash'], unique=False)
    op.create_index(op.f('ix_recipients_campaign_id'), 'recipients', ['campaign_id'], unique=False)
    op.create_index(op.f('ix_recipients_channel_id'), 'recipients', ['channel_id'], unique=False)
    op.create_index('ix_recipients_queue', 'recipients', ['tenant_id', 'campaign_id', 'delivery_state'], unique=False)
    op.create_index(op.f('ix_recipients_tenant_id'), 'recipients', ['tenant_id'], unique=False)
    op.create_table('replies',
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('author_id', sa.Uuid(), nullable=False),
    sa.Column('message', sa.Text(), nullable=False),
    sa.Column('visibility', sa.String(length=255), nullable=False),
    sa.Column('branch_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("visibility IN ('PUBLIC', 'PRIVATE')", name='ck_replies_visibility'),
    sa.ForeignKeyConstraint(['author_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['case_id'], ['cases.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_replies_author_id'), 'replies', ['author_id'], unique=False)
    op.create_index(op.f('ix_replies_case_id'), 'replies', ['case_id'], unique=False)
    op.create_index(op.f('ix_replies_created_at'), 'replies', ['created_at'], unique=False)
    op.create_index(op.f('ix_replies_tenant_id'), 'replies', ['tenant_id'], unique=False)
    op.create_table('case_messages',
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('reply_id', sa.Uuid(), nullable=True),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('event_key', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.Column('delivery_state', sa.String(length=255), nullable=False),
    sa.Column('claimed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('provider_ref', sa.String(length=255), nullable=True),
    sa.Column('last_error', sa.String(length=255), nullable=True),
    sa.CheckConstraint("delivery_state IN ('PENDING', 'SENDING', 'SENT', 'DELIVERED', 'BOUNCED', 'FAILED', 'SUPPRESSED', 'STOPPED')", name='ck_case_messages_state'),
    sa.ForeignKeyConstraint(['case_id'], ['cases.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['reply_id'], ['replies.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'event_key', name='uq_case_messages_event_key')
    )
    op.create_index(op.f('ix_case_messages_case_id'), 'case_messages', ['case_id'], unique=False)
    op.create_index(op.f('ix_case_messages_reply_id'), 'case_messages', ['reply_id'], unique=False)
    op.create_index(op.f('ix_case_messages_tenant_id'), 'case_messages', ['tenant_id'], unique=False)
    op.create_table('handoffs',
    sa.Column('agreement_id', sa.Uuid(), nullable=False),
    sa.Column('agent_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('acknowledged', sa.Boolean(), nullable=False),
    sa.Column('acknowledged_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['agent_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['agreement_id'], ['agreements.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['case_id'], ['cases.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'agreement_id', name='uq_handoffs_agreement')
    )
    op.create_index(op.f('ix_handoffs_agent_id'), 'handoffs', ['agent_id'], unique=False)
    op.create_index(op.f('ix_handoffs_agreement_id'), 'handoffs', ['agreement_id'], unique=False)
    op.create_index(op.f('ix_handoffs_case_id'), 'handoffs', ['case_id'], unique=False)
    op.create_index(op.f('ix_handoffs_tenant_id'), 'handoffs', ['tenant_id'], unique=False)
    op.create_table('milestones',
    sa.Column('agreement_id', sa.Uuid(), nullable=False),
    sa.Column('label', sa.String(length=255), nullable=True),
    sa.Column('due_on', sa.Date(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('notified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['agreement_id'], ['agreements.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_milestones_agreement_id'), 'milestones', ['agreement_id'], unique=False)
    op.create_index(op.f('ix_milestones_owner_id'), 'milestones', ['owner_id'], unique=False)
    op.create_index(op.f('ix_milestones_tenant_id'), 'milestones', ['tenant_id'], unique=False)
    op.create_table('renewals',
    sa.Column('agreement_id', sa.Uuid(), nullable=False),
    sa.Column('opportunity_id', sa.Uuid(), nullable=False),
    sa.Column('cycle', sa.Date(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['agreement_id'], ['agreements.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['opportunity_id'], ['opportunities.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'agreement_id', 'cycle', name='uq_renewals_cycle'),
    sa.UniqueConstraint('tenant_id', 'opportunity_id', name='uq_renewals_opportunity')
    )
    op.create_index(op.f('ix_renewals_agreement_id'), 'renewals', ['agreement_id'], unique=False)
    op.create_index(op.f('ix_renewals_opportunity_id'), 'renewals', ['opportunity_id'], unique=False)
    op.create_index(op.f('ix_renewals_tenant_id'), 'renewals', ['tenant_id'], unique=False)
    op.create_table('responses',
    sa.Column('recipient_id', sa.Uuid(), nullable=False),
    sa.Column('event_key', sa.String(length=255), nullable=False),
    sa.Column('outcome', sa.String(length=255), nullable=False),
    sa.Column('branch_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("outcome IN ('DELIVERED', 'BOUNCED', 'OPENED', 'CLICKED')", name='ck_responses_outcome'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['recipient_id'], ['recipients.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'event_key', name='uq_responses_event_key')
    )
    op.create_index(op.f('ix_responses_created_at'), 'responses', ['created_at'], unique=False)
    op.create_index(op.f('ix_responses_recipient_id'), 'responses', ['recipient_id'], unique=False)
    op.create_index(op.f('ix_responses_tenant_id'), 'responses', ['tenant_id'], unique=False)
    op.create_table('surveys',
    sa.Column('agreement_id', sa.Uuid(), nullable=False),
    sa.Column('rating', sa.Integer(), nullable=False),
    sa.Column('comment', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint('rating BETWEEN 1 AND 5', name='ck_surveys_rating'),
    sa.ForeignKeyConstraint(['agreement_id'], ['agreements.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_surveys_agreement_id'), 'surveys', ['agreement_id'], unique=False)
    op.create_index(op.f('ix_surveys_tenant_id'), 'surveys', ['tenant_id'], unique=False)
    op.alter_column('audit_events', 'actor_id',
               nullable=True)
    op.add_column('branches', sa.Column('renewal_notice_days', sa.Integer(), server_default='30', nullable=False))
    for name in TABLES:
        protect(op, name)
    for name in LEDGERS:
        protect(op, name, ledger=True)


def downgrade() -> None:
    op.drop_column('branches', 'renewal_notice_days')
    op.alter_column('audit_events', 'actor_id',
               nullable=False)
    op.drop_index(op.f('ix_surveys_tenant_id'), table_name='surveys')
    op.drop_index(op.f('ix_surveys_agreement_id'), table_name='surveys')
    op.drop_table('surveys')
    op.drop_index(op.f('ix_responses_tenant_id'), table_name='responses')
    op.drop_index(op.f('ix_responses_recipient_id'), table_name='responses')
    op.drop_index(op.f('ix_responses_created_at'), table_name='responses')
    op.drop_table('responses')
    op.drop_index(op.f('ix_renewals_tenant_id'), table_name='renewals')
    op.drop_index(op.f('ix_renewals_opportunity_id'), table_name='renewals')
    op.drop_index(op.f('ix_renewals_agreement_id'), table_name='renewals')
    op.drop_table('renewals')
    op.drop_index(op.f('ix_milestones_tenant_id'), table_name='milestones')
    op.drop_index(op.f('ix_milestones_owner_id'), table_name='milestones')
    op.drop_index(op.f('ix_milestones_agreement_id'), table_name='milestones')
    op.drop_table('milestones')
    op.drop_index(op.f('ix_handoffs_tenant_id'), table_name='handoffs')
    op.drop_index(op.f('ix_handoffs_case_id'), table_name='handoffs')
    op.drop_index(op.f('ix_handoffs_agreement_id'), table_name='handoffs')
    op.drop_index(op.f('ix_handoffs_agent_id'), table_name='handoffs')
    op.drop_table('handoffs')
    op.drop_index(op.f('ix_case_messages_tenant_id'), table_name='case_messages')
    op.drop_index(op.f('ix_case_messages_reply_id'), table_name='case_messages')
    op.drop_index(op.f('ix_case_messages_case_id'), table_name='case_messages')
    op.drop_table('case_messages')
    op.drop_index(op.f('ix_replies_tenant_id'), table_name='replies')
    op.drop_index(op.f('ix_replies_created_at'), table_name='replies')
    op.drop_index(op.f('ix_replies_case_id'), table_name='replies')
    op.drop_index(op.f('ix_replies_author_id'), table_name='replies')
    op.drop_table('replies')
    op.drop_index(op.f('ix_recipients_tenant_id'), table_name='recipients')
    op.drop_index('ix_recipients_queue', table_name='recipients')
    op.drop_index(op.f('ix_recipients_channel_id'), table_name='recipients')
    op.drop_index(op.f('ix_recipients_campaign_id'), table_name='recipients')
    op.drop_index(op.f('ix_recipients_address_hash'), table_name='recipients')
    op.drop_table('recipients')
    op.drop_index(op.f('ix_escalations_tenant_id'), table_name='escalations')
    op.drop_index(op.f('ix_escalations_created_at'), table_name='escalations')
    op.drop_index(op.f('ix_escalations_case_id'), table_name='escalations')
    op.drop_table('escalations')
    op.drop_index(op.f('ix_attributions_tenant_id'), table_name='attributions')
    op.drop_index(op.f('ix_attributions_opportunity_id'), table_name='attributions')
    op.drop_index(op.f('ix_attributions_campaign_id'), table_name='attributions')
    op.drop_table('attributions')
    op.drop_index(op.f('ix_agreements_tenant_id'), table_name='agreements')
    op.drop_index(op.f('ix_agreements_status'), table_name='agreements')
    op.drop_index(op.f('ix_agreements_opportunity_id'), table_name='agreements')
    op.drop_index('ix_agreements_list', table_name='agreements')
    op.drop_index(op.f('ix_agreements_branch_id'), table_name='agreements')
    op.drop_table('agreements')
    op.drop_index(op.f('ix_cases_tenant_id'), table_name='cases')
    op.drop_index(op.f('ix_cases_status'), table_name='cases')
    op.drop_index(op.f('ix_cases_queue_id'), table_name='cases')
    op.drop_index('ix_cases_list', table_name='cases')
    op.drop_index('ix_cases_due', table_name='cases')
    op.drop_index(op.f('ix_cases_contact_id'), table_name='cases')
    op.drop_index(op.f('ix_cases_branch_id'), table_name='cases')
    op.drop_index(op.f('ix_cases_assignee_id'), table_name='cases')
    op.drop_table('cases')
    op.drop_index(op.f('ix_targets_tenant_id'), table_name='targets')
    op.drop_index(op.f('ix_targets_queue_id'), table_name='targets')
    op.drop_table('targets')
    op.drop_index(op.f('ix_targets_sales_tenant_id'), table_name='targets_sales')
    op.drop_index(op.f('ix_targets_sales_owner_id'), table_name='targets_sales')
    op.drop_index(op.f('ix_targets_sales_branch_id'), table_name='targets_sales')
    op.drop_table('targets_sales')
    op.drop_index(op.f('ix_subscriptions_user_id'), table_name='subscriptions')
    op.drop_index(op.f('ix_subscriptions_tenant_id'), table_name='subscriptions')
    op.drop_index(op.f('ix_subscriptions_report_id'), table_name='subscriptions')
    op.drop_index(op.f('ix_subscriptions_branch_id'), table_name='subscriptions')
    op.drop_table('subscriptions')
    op.drop_index(op.f('ix_snapshots_tenant_id'), table_name='snapshots')
    op.drop_index(op.f('ix_snapshots_report_id'), table_name='snapshots')
    op.drop_index(op.f('ix_snapshots_created_at'), table_name='snapshots')
    op.drop_table('snapshots')
    op.drop_index(op.f('ix_queues_tenant_id'), table_name='queues')
    op.drop_index(op.f('ix_queues_owner_id'), table_name='queues')
    op.drop_index(op.f('ix_queues_branch_id'), table_name='queues')
    op.drop_table('queues')
    op.drop_index(op.f('ix_campaigns_tenant_id'), table_name='campaigns')
    op.drop_index(op.f('ix_campaigns_template_id'), table_name='campaigns')
    op.drop_index(op.f('ix_campaigns_status'), table_name='campaigns')
    op.drop_index(op.f('ix_campaigns_segment_id'), table_name='campaigns')
    op.drop_index('ix_campaigns_list', table_name='campaigns')
    op.drop_index(op.f('ix_campaigns_branch_id'), table_name='campaigns')
    op.drop_table('campaigns')
    op.drop_index(op.f('ix_templates_tenant_id'), table_name='templates')
    op.drop_table('templates')
    op.drop_index(op.f('ix_segments_tenant_id'), table_name='segments')
    op.drop_table('segments')
    op.drop_index(op.f('ix_reports_tenant_id'), table_name='reports')
    op.drop_table('reports')
