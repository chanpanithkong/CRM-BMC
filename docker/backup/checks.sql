-- One line per problem; nothing means the restored data holds together (NFR-41).
SELECT 'no workspace found' WHERE NOT EXISTS (SELECT FROM tenants);
SELECT 'quote ' || doc_no || ': total is not net plus tax' FROM quotes WHERE total <> net + tax;
SELECT 'quote ' || q.doc_no || ': subtotal differs from its lines' FROM quotes q
  LEFT JOIN (SELECT parent_id, sum(quantity * unit_price) AS s FROM quote_lines GROUP BY 1) l ON l.parent_id = q.id
  WHERE q.status <> 'DRAFT' AND q.subtotal <> coalesce(l.s, 0);
SELECT 'audit trail broken at event ' || seq FROM (
  SELECT seq, prev_hash, row_number() OVER w AS n, lag(row_hash, 1, repeat('0', 64)) OVER w AS expected
  FROM audit_events WINDOW w AS (PARTITION BY tenant_id ORDER BY seq)) e
  WHERE seq <> n OR prev_hash <> expected;
SELECT 'audit trail is shorter than its counter' FROM audit_heads h
  WHERE h.seq <> (SELECT count(*) FROM audit_events e WHERE e.tenant_id = h.tenant_id);
SELECT 'table ' || relname || ' lost its row-level security' FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'tenant_id'
  WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace AND NOT (c.relrowsecurity AND c.relforcerowsecurity);
