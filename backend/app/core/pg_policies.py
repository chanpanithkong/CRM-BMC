"""PostgreSQL protections that every migration adding a tenant table must apply (NFR-31, SEC-10).

    from app.core.pg_policies import protect
    protect(op, "leads")                     # master or document table
    protect(op, "consents", ledger=True)     # append-only table
"""
APP_ROLE = "crm_app"


def create_role(op) -> None:
    """The API's own role: no login until the operator sets a password, and never able to skip row security."""
    op.execute(f"""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{APP_ROLE}') THEN
                CREATE ROLE {APP_ROLE} NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
            END IF;
        END $$""")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {APP_ROLE}")
    op.execute("""
        CREATE FUNCTION crm_reject_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
        END $$""")


def protect(op, table: str, ledger: bool = False, deletable: bool = False) -> None:
    """Rows are visible and writable only while app.tenant_id names their tenant; unset means no rows."""
    match = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid"
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({match}) WITH CHECK ({match})")
    rights = "SELECT, INSERT" if ledger else "SELECT, INSERT, UPDATE" + (", DELETE" if deletable else "")
    op.execute(f"GRANT {rights} ON {table} TO {APP_ROLE}")
    if ledger:
        op.execute(f"CREATE TRIGGER append_only BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION crm_reject_change()")
        op.execute(f"CREATE TRIGGER no_truncate BEFORE TRUNCATE ON {table} FOR EACH STATEMENT EXECUTE FUNCTION crm_reject_change()")
