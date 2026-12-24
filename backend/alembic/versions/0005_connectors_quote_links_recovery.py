"""signed connectors quote links recovery codes

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-23 21:24:01.052308
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

from app.core.pg_policies import protect

revision: str = '0005'
down_revision: Union[str, None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('job_failures',
    sa.Column('job_name', sa.String(length=60), nullable=False),
    sa.Column('failures', sa.Integer(), nullable=False),
    sa.Column('last_error', sa.String(length=255), nullable=False),
    sa.Column('last_failed_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('next_attempt_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'job_name', name='uq_job_failures')
    )
    op.create_index(op.f('ix_job_failures_tenant_id'), 'job_failures', ['tenant_id'], unique=False)
    op.create_table('recovery_codes',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('code_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_recovery_codes_tenant_id'), 'recovery_codes', ['tenant_id'], unique=False)
    op.create_index(op.f('ix_recovery_codes_user_id'), 'recovery_codes', ['user_id'], unique=False)
    op.create_table('quote_links',
    sa.Column('quote_id', sa.Uuid(), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('viewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('row_version', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('tenant_id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['quote_id'], ['quotes.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_hash')
    )
    op.create_index(op.f('ix_quote_links_quote_id'), 'quote_links', ['quote_id'], unique=False)
    op.create_index(op.f('ix_quote_links_tenant_id'), 'quote_links', ['tenant_id'], unique=False)
    op.add_column('connectors', sa.Column('endpoint_url', sa.String(length=500), nullable=True))
    op.add_column('connectors', sa.Column('signing_secret', sa.Text(), nullable=True))
    op.add_column('connectors', sa.Column('source_id', sa.Uuid(), nullable=True))
    op.create_index(op.f('ix_connectors_source_id'), 'connectors', ['source_id'], unique=False)
    op.create_foreign_key('connectors_source_id_fkey', 'connectors', 'sources', ['source_id'], ['id'], ondelete='RESTRICT')
    for table in ('recipients', 'case_messages'):
        op.create_index(f'ix_{table}_provider_ref', table, ['provider_ref'], unique=False)
    protect(op, 'quote_links')
    protect(op, 'job_failures', deletable=True)
    protect(op, 'recovery_codes', deletable=True)


def downgrade() -> None:
    for table in ('recipients', 'case_messages'):
        op.drop_index(f'ix_{table}_provider_ref', table_name=table)
    op.drop_constraint('connectors_source_id_fkey', 'connectors', type_='foreignkey')
    op.drop_index(op.f('ix_connectors_source_id'), table_name='connectors')
    op.drop_column('connectors', 'source_id')
    op.drop_column('connectors', 'signing_secret')
    op.drop_column('connectors', 'endpoint_url')
    op.drop_index(op.f('ix_quote_links_tenant_id'), table_name='quote_links')
    op.drop_index(op.f('ix_quote_links_quote_id'), table_name='quote_links')
    op.drop_table('quote_links')
    op.drop_index(op.f('ix_recovery_codes_user_id'), table_name='recovery_codes')
    op.drop_index(op.f('ix_recovery_codes_tenant_id'), table_name='recovery_codes')
    op.drop_table('recovery_codes')
    op.drop_index(op.f('ix_job_failures_tenant_id'), table_name='job_failures')
    op.drop_table('job_failures')
