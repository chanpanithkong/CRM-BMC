"""imports invoices support access

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-24 14:34:22.309890
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from app.core.pg_policies import protect

revision: str = '0007'
down_revision: Union[str, None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('support_grants',
    sa.Column('operator', sa.String(length=255), nullable=False),
    sa.Column('reason', sa.String(length=500), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('branch_id', sa.Uuid(), nullable=True),
    sa.Column('role', sa.String(length=40), nullable=True),
    sa.Column('may_change', sa.Boolean(), nullable=False),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('decided_by', sa.Uuid(), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('token_hash', sa.String(length=64), nullable=True),
    sa.Column('token_expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("status IN ('REQUESTED', 'ACTIVE', 'DECLINED', 'ENDED')", name='ck_support_grants_status'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_hash')
    )
    op.create_index(op.f('ix_support_grants_branch_id'), 'support_grants', ['branch_id'], unique=False)
    op.create_index(op.f('ix_support_grants_status'), 'support_grants', ['status'], unique=False)
    op.create_index(op.f('ix_support_grants_tenant_id'), 'support_grants', ['tenant_id'], unique=False)
    op.create_table('imported_records',
    sa.Column('import_id', sa.Uuid(), nullable=True),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('source', sa.String(length=255), nullable=False),
    sa.Column('source_key', sa.String(length=255), nullable=False),
    sa.Column('record_id', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['import_id'], ['imports.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'kind', 'source', 'source_key', name='uq_imported_records_key')
    )
    op.create_index(op.f('ix_imported_records_import_id'), 'imported_records', ['import_id'], unique=False)
    op.create_index(op.f('ix_imported_records_tenant_id'), 'imported_records', ['tenant_id'], unique=False)
    op.create_table('external_invoices',
    sa.Column('connector_id', sa.Uuid(), nullable=False),
    sa.Column('external_id', sa.String(length=255), nullable=False),
    sa.Column('reference', sa.String(length=255), nullable=False),
    sa.Column('revision', sa.Integer(), nullable=False),
    sa.Column('currency', sa.String(length=3), nullable=False),
    sa.Column('total', sa.Numeric(precision=18, scale=4), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('problems', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=False),
    sa.Column('quote_id', sa.Uuid(), nullable=True),
    sa.Column('opportunity_id', sa.Uuid(), nullable=True),
    sa.Column('branch_id', sa.Uuid(), nullable=True),
    sa.Column('resolution', sa.String(length=500), nullable=True),
    sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('resolved_by', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("status IN ('MATCHED', 'QUARANTINED', 'RESOLVED')", name='ck_external_invoices_status'),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['connector_id'], ['connectors.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['opportunity_id'], ['opportunities.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['quote_id'], ['quotes.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['resolved_by'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'connector_id', 'external_id', name='uq_external_invoices_id')
    )
    op.create_index(op.f('ix_external_invoices_branch_id'), 'external_invoices', ['branch_id'], unique=False)
    op.create_index(op.f('ix_external_invoices_connector_id'), 'external_invoices', ['connector_id'], unique=False)
    op.create_index(op.f('ix_external_invoices_opportunity_id'), 'external_invoices', ['opportunity_id'], unique=False)
    op.create_index(op.f('ix_external_invoices_quote_id'), 'external_invoices', ['quote_id'], unique=False)
    op.create_index(op.f('ix_external_invoices_resolved_by'), 'external_invoices', ['resolved_by'], unique=False)
    op.create_index(op.f('ix_external_invoices_status'), 'external_invoices', ['status'], unique=False)
    op.create_index(op.f('ix_external_invoices_tenant_id'), 'external_invoices', ['tenant_id'], unique=False)
    op.add_column('imports', sa.Column('kind', sa.String(length=20), server_default='CONTACTS', nullable=False))
    op.add_column('imports', sa.Column('expected', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=True))
    op.add_column('imports', sa.Column('totals', postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), 'sqlite'), nullable=True))
    op.add_column('users', sa.Column('support_grant_id', sa.Uuid(), nullable=True))
    op.create_index(op.f('ix_users_support_grant_id'), 'users', ['support_grant_id'], unique=False)
    op.create_foreign_key('users_support_grant_id_fkey', 'users', 'support_grants', ['support_grant_id'], ['id'], ondelete='RESTRICT')
    for table in ('support_grants', 'imported_records', 'external_invoices'):
        protect(op, table)


def downgrade() -> None:
    op.drop_constraint('users_support_grant_id_fkey', 'users', type_='foreignkey')
    op.drop_index(op.f('ix_users_support_grant_id'), table_name='users')
    op.drop_column('users', 'support_grant_id')
    op.drop_column('imports', 'totals')
    op.drop_column('imports', 'expected')
    op.drop_column('imports', 'kind')
    op.drop_index(op.f('ix_external_invoices_tenant_id'), table_name='external_invoices')
    op.drop_index(op.f('ix_external_invoices_status'), table_name='external_invoices')
    op.drop_index(op.f('ix_external_invoices_resolved_by'), table_name='external_invoices')
    op.drop_index(op.f('ix_external_invoices_quote_id'), table_name='external_invoices')
    op.drop_index(op.f('ix_external_invoices_opportunity_id'), table_name='external_invoices')
    op.drop_index(op.f('ix_external_invoices_connector_id'), table_name='external_invoices')
    op.drop_index(op.f('ix_external_invoices_branch_id'), table_name='external_invoices')
    op.drop_table('external_invoices')
    op.drop_index(op.f('ix_imported_records_tenant_id'), table_name='imported_records')
    op.drop_index(op.f('ix_imported_records_import_id'), table_name='imported_records')
    op.drop_table('imported_records')
    op.drop_index(op.f('ix_support_grants_tenant_id'), table_name='support_grants')
    op.drop_index(op.f('ix_support_grants_status'), table_name='support_grants')
    op.drop_index(op.f('ix_support_grants_branch_id'), table_name='support_grants')
    op.drop_table('support_grants')
