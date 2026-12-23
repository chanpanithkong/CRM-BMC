"""Phase 3 quotations and preferences

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-23 13:42:21.717565
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

from app.core.pg_policies import protect
from sqlalchemy.dialects import postgresql

revision: str = '0003'
down_revision: Union[str, None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

LEDGERS = ('approvals', 'acceptances', 'proofs', 'withdrawals')
TABLES = ('products', 'quotes', 'preferences', 'privacy_requests')


def upgrade() -> None:
    op.create_table('products',
    sa.Column('sku', sa.String(length=255), nullable=False),
    sa.Column('label', sa.String(length=255), nullable=False),
    sa.Column('unit_price', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('currency', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint('unit_price >= 0', name='ck_products_price'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'sku', name='uq_products_sku')
    )
    op.create_index(op.f('ix_products_tenant_id'), 'products', ['tenant_id'], unique=False)
    op.create_table('privacy_requests',
    sa.Column('contact_id', sa.Uuid(), nullable=False),
    sa.Column('request_type', sa.String(length=255), nullable=False),
    sa.Column('deadline', sa.Date(), nullable=False),
    sa.Column('identity_check', sa.String(length=255), nullable=True),
    sa.Column('deferred_at', sa.DateTime(timezone=True), nullable=True),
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
    sa.CheckConstraint("request_type IN ('ACCESS', 'CORRECTION', 'ERASURE')", name='ck_privacy_requests_type'),
    sa.CheckConstraint("status IN ('OPEN', 'VERIFIED', 'COMPLETED')", name='ck_privacy_requests_status'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['contact_id'], ['contacts.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'doc_no', name='uq_privacy_requests_doc_no')
    )
    op.create_index(op.f('ix_privacy_requests_branch_id'), 'privacy_requests', ['branch_id'], unique=False)
    op.create_index(op.f('ix_privacy_requests_contact_id'), 'privacy_requests', ['contact_id'], unique=False)
    op.create_index('ix_privacy_requests_list', 'privacy_requests', ['tenant_id', 'branch_id', 'status', 'doc_date'], unique=False)
    op.create_index(op.f('ix_privacy_requests_status'), 'privacy_requests', ['status'], unique=False)
    op.create_index(op.f('ix_privacy_requests_tenant_id'), 'privacy_requests', ['tenant_id'], unique=False)
    op.create_table('preferences',
    sa.Column('channel_id', sa.Uuid(), nullable=False),
    sa.Column('purpose', sa.String(length=255), nullable=False),
    sa.Column('decision', sa.String(length=255), nullable=False),
    sa.Column('effective', sa.DateTime(timezone=True), nullable=False),
    sa.Column('erasure', sa.String(length=20), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("decision IN ('GRANTED', 'DENIED', 'WITHDRAWN')", name='ck_preferences_decision'),
    sa.CheckConstraint("erasure IN ('REDACTED', 'DEFERRED')", name='ck_preferences_erasure'),
    sa.ForeignKeyConstraint(['channel_id'], ['channels.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'channel_id', 'purpose', name='uq_preferences_purpose')
    )
    op.create_index(op.f('ix_preferences_channel_id'), 'preferences', ['channel_id'], unique=False)
    op.create_index(op.f('ix_preferences_tenant_id'), 'preferences', ['tenant_id'], unique=False)
    op.create_table('quotes',
    sa.Column('opportunity_id', sa.Uuid(), nullable=False),
    sa.Column('account_id', sa.Uuid(), nullable=False),
    sa.Column('revision', sa.Integer(), nullable=False),
    sa.Column('expires', sa.Date(), nullable=False),
    sa.Column('discount_pct', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('tax_label', sa.String(length=255), nullable=False),
    sa.Column('tax_pct', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('subtotal', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('net', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('tax', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('total', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('effective_discount_pct', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('authors', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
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
    sa.CheckConstraint("status IN ('DRAFT', 'APPROVED', 'ISSUED', 'ACCEPTED', 'EXPIRED', 'DECLINED')", name='ck_quotes_status'),
    sa.CheckConstraint('discount_pct BETWEEN 0 AND 100', name='ck_quotes_discount'),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['opportunity_id'], ['opportunities.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'doc_no', name='uq_quotes_doc_no'),
    sa.UniqueConstraint('tenant_id', 'opportunity_id', 'revision', name='uq_quotes_revision')
    )
    op.create_index(op.f('ix_quotes_account_id'), 'quotes', ['account_id'], unique=False)
    op.create_index(op.f('ix_quotes_branch_id'), 'quotes', ['branch_id'], unique=False)
    op.create_index('ix_quotes_list', 'quotes', ['tenant_id', 'branch_id', 'status', 'doc_date'], unique=False)
    op.create_index(op.f('ix_quotes_opportunity_id'), 'quotes', ['opportunity_id'], unique=False)
    op.create_index(op.f('ix_quotes_status'), 'quotes', ['status'], unique=False)
    op.create_index(op.f('ix_quotes_tenant_id'), 'quotes', ['tenant_id'], unique=False)
    op.create_table('acceptances',
    sa.Column('quote_id', sa.Uuid(), nullable=False),
    sa.Column('signer', sa.String(length=255), nullable=False),
    sa.Column('evidence_ref', sa.String(length=255), nullable=False),
    sa.Column('branch_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['quote_id'], ['quotes.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'quote_id', name='uq_acceptances_quote')
    )
    op.create_index(op.f('ix_acceptances_created_at'), 'acceptances', ['created_at'], unique=False)
    op.create_index(op.f('ix_acceptances_quote_id'), 'acceptances', ['quote_id'], unique=False)
    op.create_index(op.f('ix_acceptances_tenant_id'), 'acceptances', ['tenant_id'], unique=False)
    op.create_table('approvals',
    sa.Column('quote_id', sa.Uuid(), nullable=False),
    sa.Column('reviewer_id', sa.Uuid(), nullable=False),
    sa.Column('decision', sa.String(length=255), nullable=False),
    sa.Column('reason', sa.String(length=255), nullable=True),
    sa.Column('discount_pct', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('total', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('branch_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("decision IN ('APPROVED', 'REJECTED')", name='ck_approvals_decision'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['quote_id'], ['quotes.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['reviewer_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_approvals_created_at'), 'approvals', ['created_at'], unique=False)
    op.create_index(op.f('ix_approvals_quote_id'), 'approvals', ['quote_id'], unique=False)
    op.create_index(op.f('ix_approvals_reviewer_id'), 'approvals', ['reviewer_id'], unique=False)
    op.create_index(op.f('ix_approvals_tenant_id'), 'approvals', ['tenant_id'], unique=False)
    op.create_table('proofs',
    sa.Column('preference_id', sa.Uuid(), nullable=False),
    sa.Column('evidence_ref', sa.String(length=255), nullable=False),
    sa.Column('captured', sa.DateTime(timezone=True), nullable=False),
    sa.Column('branch_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['preference_id'], ['preferences.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_proofs_created_at'), 'proofs', ['created_at'], unique=False)
    op.create_index(op.f('ix_proofs_preference_id'), 'proofs', ['preference_id'], unique=False)
    op.create_index(op.f('ix_proofs_tenant_id'), 'proofs', ['tenant_id'], unique=False)
    op.create_table('quote_lines',
    sa.Column('parent_id', sa.Uuid(), nullable=False),
    sa.Column('line_no', sa.Integer(), nullable=False),
    sa.Column('product_id', sa.Uuid(), nullable=False),
    sa.Column('label', sa.String(length=255), nullable=False),
    sa.Column('quantity', sa.Integer(), nullable=False),
    sa.Column('unit_price', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('list_price', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint('quantity > 0', name='ck_quote_lines_quantity'),
    sa.CheckConstraint('unit_price >= 0', name='ck_quote_lines_price'),
    sa.ForeignKeyConstraint(['parent_id'], ['quotes.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('parent_id', 'line_no', name='uq_quote_lines_line_no')
    )
    op.create_index(op.f('ix_quote_lines_parent_id'), 'quote_lines', ['parent_id'], unique=False)
    op.create_index(op.f('ix_quote_lines_product_id'), 'quote_lines', ['product_id'], unique=False)
    op.create_index(op.f('ix_quote_lines_tenant_id'), 'quote_lines', ['tenant_id'], unique=False)
    op.create_table('withdrawals',
    sa.Column('preference_id', sa.Uuid(), nullable=False),
    sa.Column('received', sa.DateTime(timezone=True), nullable=False),
    sa.Column('origin', sa.String(length=255), nullable=False),
    sa.Column('branch_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['preference_id'], ['preferences.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_withdrawals_created_at'), 'withdrawals', ['created_at'], unique=False)
    op.create_index(op.f('ix_withdrawals_preference_id'), 'withdrawals', ['preference_id'], unique=False)
    op.create_index(op.f('ix_withdrawals_tenant_id'), 'withdrawals', ['tenant_id'], unique=False)
    op.add_column('branches', sa.Column('discount_limit_pct', sa.Numeric(precision=18, scale=4), server_default='5', nullable=False))
    op.add_column('channels', sa.Column('redacted_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('connectors', sa.Column('purpose', sa.String(length=20), server_default='OTHER', nullable=False))
    op.add_column('contacts', sa.Column('redacted_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('holds', sa.Column('released_at', sa.DateTime(timezone=True), nullable=True))
    for name in TABLES:
        protect(op, name)
    protect(op, 'quote_lines', deletable=True)
    for name in LEDGERS:
        protect(op, name, ledger=True)


def downgrade() -> None:
    op.drop_column('holds', 'released_at')
    op.drop_column('contacts', 'redacted_at')
    op.drop_column('connectors', 'purpose')
    op.drop_column('channels', 'redacted_at')
    op.drop_column('branches', 'discount_limit_pct')
    op.drop_index(op.f('ix_withdrawals_tenant_id'), table_name='withdrawals')
    op.drop_index(op.f('ix_withdrawals_preference_id'), table_name='withdrawals')
    op.drop_index(op.f('ix_withdrawals_created_at'), table_name='withdrawals')
    op.drop_table('withdrawals')
    op.drop_index(op.f('ix_quote_lines_tenant_id'), table_name='quote_lines')
    op.drop_index(op.f('ix_quote_lines_product_id'), table_name='quote_lines')
    op.drop_index(op.f('ix_quote_lines_parent_id'), table_name='quote_lines')
    op.drop_table('quote_lines')
    op.drop_index(op.f('ix_proofs_tenant_id'), table_name='proofs')
    op.drop_index(op.f('ix_proofs_preference_id'), table_name='proofs')
    op.drop_index(op.f('ix_proofs_created_at'), table_name='proofs')
    op.drop_table('proofs')
    op.drop_index(op.f('ix_approvals_tenant_id'), table_name='approvals')
    op.drop_index(op.f('ix_approvals_reviewer_id'), table_name='approvals')
    op.drop_index(op.f('ix_approvals_quote_id'), table_name='approvals')
    op.drop_index(op.f('ix_approvals_created_at'), table_name='approvals')
    op.drop_table('approvals')
    op.drop_index(op.f('ix_acceptances_tenant_id'), table_name='acceptances')
    op.drop_index(op.f('ix_acceptances_quote_id'), table_name='acceptances')
    op.drop_index(op.f('ix_acceptances_created_at'), table_name='acceptances')
    op.drop_table('acceptances')
    op.drop_index(op.f('ix_quotes_tenant_id'), table_name='quotes')
    op.drop_index(op.f('ix_quotes_status'), table_name='quotes')
    op.drop_index(op.f('ix_quotes_opportunity_id'), table_name='quotes')
    op.drop_index('ix_quotes_list', table_name='quotes')
    op.drop_index(op.f('ix_quotes_branch_id'), table_name='quotes')
    op.drop_index(op.f('ix_quotes_account_id'), table_name='quotes')
    op.drop_table('quotes')
    op.drop_index(op.f('ix_preferences_tenant_id'), table_name='preferences')
    op.drop_index(op.f('ix_preferences_channel_id'), table_name='preferences')
    op.drop_table('preferences')
    op.drop_index(op.f('ix_privacy_requests_tenant_id'), table_name='privacy_requests')
    op.drop_index(op.f('ix_privacy_requests_status'), table_name='privacy_requests')
    op.drop_index('ix_privacy_requests_list', table_name='privacy_requests')
    op.drop_index(op.f('ix_privacy_requests_contact_id'), table_name='privacy_requests')
    op.drop_index(op.f('ix_privacy_requests_branch_id'), table_name='privacy_requests')
    op.drop_table('privacy_requests')
    op.drop_index(op.f('ix_products_tenant_id'), table_name='products')
    op.drop_table('products')
