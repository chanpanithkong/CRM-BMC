"""list and search indexes

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-24 06:33:30.830290
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = '0006'
down_revision: Union[str, None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")  # part of PostgreSQL; the database owner may add it
    op.create_index('ix_access_events_recent', 'access_events', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_accounts_legal_name_search', 'accounts', ['legal_name'], unique=False, postgresql_using='gin', postgresql_ops={'legal_name': 'gin_trgm_ops'})
    op.create_index('ix_accounts_recent', 'accounts', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_calls_contact_recent', 'calls', ['tenant_id', 'contact_id', 'created_at', 'id'], unique=False)
    op.create_index('ix_calls_recent', 'calls', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_cases_doc_no_search', 'cases', ['doc_no'], unique=False, postgresql_using='gin', postgresql_ops={'doc_no': 'gin_trgm_ops'})
    op.create_index('ix_cases_recent', 'cases', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_cases_subject_search', 'cases', ['subject'], unique=False, postgresql_using='gin', postgresql_ops={'subject': 'gin_trgm_ops'})
    op.create_index('ix_channels_recent', 'channels', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_contacts_full_name_search', 'contacts', ['full_name'], unique=False, postgresql_using='gin', postgresql_ops={'full_name': 'gin_trgm_ops'})
    op.create_index('ix_contacts_name', 'contacts', ['tenant_id', 'full_name'], unique=False)
    op.create_index('ix_contacts_recent', 'contacts', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_leads_doc_no_search', 'leads', ['doc_no'], unique=False, postgresql_using='gin', postgresql_ops={'doc_no': 'gin_trgm_ops'})
    op.create_index('ix_leads_owner_recent', 'leads', ['tenant_id', 'owner_id', 'created_at'], unique=False)
    op.create_index('ix_leads_prospect_name_search', 'leads', ['prospect_name'], unique=False, postgresql_using='gin', postgresql_ops={'prospect_name': 'gin_trgm_ops'})
    op.create_index('ix_leads_recent', 'leads', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_leads_score', 'leads', ['tenant_id', sa.text('score DESC'), 'id'], unique=False)
    op.create_index('ix_leads_owner_queue', 'leads', ['tenant_id', 'owner_id', 'status', sa.text('score DESC'), 'id'], unique=False)
    op.create_index('ix_meetings_recent', 'meetings', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_notes_recent', 'notes', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_opportunities_doc_no_search', 'opportunities', ['doc_no'], unique=False, postgresql_using='gin', postgresql_ops={'doc_no': 'gin_trgm_ops'})
    op.create_index('ix_opportunities_recent', 'opportunities', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_quotes_doc_no_search', 'quotes', ['doc_no'], unique=False, postgresql_using='gin', postgresql_ops={'doc_no': 'gin_trgm_ops'})
    op.create_index('ix_quotes_recent', 'quotes', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_recipients_recent', 'recipients', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_replies_recent', 'replies', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_tasks_doc_no_search', 'tasks', ['doc_no'], unique=False, postgresql_using='gin', postgresql_ops={'doc_no': 'gin_trgm_ops'})
    op.create_index('ix_tasks_due', 'tasks', ['tenant_id', 'due'], unique=False)
    op.create_index('ix_tasks_owner_due', 'tasks', ['tenant_id', 'owner_id', 'due'], unique=False)
    op.create_index('ix_tasks_recent', 'tasks', ['tenant_id', 'created_at'], unique=False)
    op.create_index('ix_tasks_subject_search', 'tasks', ['subject'], unique=False, postgresql_using='gin', postgresql_ops={'subject': 'gin_trgm_ops'})


def downgrade() -> None:
    op.drop_index('ix_tasks_subject_search', table_name='tasks', postgresql_using='gin', postgresql_ops={'subject': 'gin_trgm_ops'})
    op.drop_index('ix_tasks_owner_due', table_name='tasks')
    op.drop_index('ix_tasks_due', table_name='tasks')
    op.drop_index('ix_tasks_recent', table_name='tasks')
    op.drop_index('ix_tasks_doc_no_search', table_name='tasks', postgresql_using='gin', postgresql_ops={'doc_no': 'gin_trgm_ops'})
    op.drop_index('ix_replies_recent', table_name='replies')
    op.drop_index('ix_recipients_recent', table_name='recipients')
    op.drop_index('ix_quotes_recent', table_name='quotes')
    op.drop_index('ix_quotes_doc_no_search', table_name='quotes', postgresql_using='gin', postgresql_ops={'doc_no': 'gin_trgm_ops'})
    op.drop_index('ix_opportunities_recent', table_name='opportunities')
    op.drop_index('ix_opportunities_doc_no_search', table_name='opportunities', postgresql_using='gin', postgresql_ops={'doc_no': 'gin_trgm_ops'})
    op.drop_index('ix_notes_recent', table_name='notes')
    op.drop_index('ix_meetings_recent', table_name='meetings')
    op.drop_index('ix_leads_owner_queue', table_name='leads')
    op.drop_index('ix_leads_score', table_name='leads')
    op.drop_index('ix_leads_recent', table_name='leads')
    op.drop_index('ix_leads_prospect_name_search', table_name='leads', postgresql_using='gin', postgresql_ops={'prospect_name': 'gin_trgm_ops'})
    op.drop_index('ix_leads_owner_recent', table_name='leads')
    op.drop_index('ix_leads_doc_no_search', table_name='leads', postgresql_using='gin', postgresql_ops={'doc_no': 'gin_trgm_ops'})
    op.drop_index('ix_contacts_recent', table_name='contacts')
    op.drop_index('ix_contacts_name', table_name='contacts')
    op.drop_index('ix_contacts_full_name_search', table_name='contacts', postgresql_using='gin', postgresql_ops={'full_name': 'gin_trgm_ops'})
    op.drop_index('ix_channels_recent', table_name='channels')
    op.drop_index('ix_cases_subject_search', table_name='cases', postgresql_using='gin', postgresql_ops={'subject': 'gin_trgm_ops'})
    op.drop_index('ix_cases_recent', table_name='cases')
    op.drop_index('ix_cases_doc_no_search', table_name='cases', postgresql_using='gin', postgresql_ops={'doc_no': 'gin_trgm_ops'})
    op.drop_index('ix_calls_contact_recent', table_name='calls')
    op.drop_index('ix_calls_recent', table_name='calls')
    op.drop_index('ix_accounts_recent', table_name='accounts')
    op.drop_index('ix_accounts_legal_name_search', table_name='accounts', postgresql_using='gin', postgresql_ops={'legal_name': 'gin_trgm_ops'})
    op.drop_index('ix_access_events_recent', table_name='access_events')
