-- Guarded bulk update for PostgreSQL (psql). Usage and limits: references/sql.md
-- Reads change-set.csv (id,old_value,new_value) from the current folder.
-- Edit the lines marked EDIT: table, key and column, and their types.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL lock_timeout = '5s';
SELECT set_config('guard.expected_db', :'expected_db', true) AS expected_db;

CREATE TEMP TABLE change_set (
  id        bigint PRIMARY KEY,  -- EDIT type
  old_value numeric,             -- EDIT type
  new_value numeric              -- EDIT type
) ON COMMIT DROP;
\copy change_set FROM 'change-set.csv' WITH (FORMAT csv, HEADER true)
\if :undo
UPDATE change_set SET old_value = new_value, new_value = old_value;
\endif
CREATE TEMP VIEW target AS
  SELECT id, weight AS value FROM product;  -- EDIT key, column, table

DO $guard$
DECLARE
  expected integer;
  touched  integer;
  problem  text;
BEGIN
  IF current_database() <> current_setting('guard.expected_db') THEN
    RAISE EXCEPTION 'wrong database: % (expected %)', current_database(), current_setting('guard.expected_db');
  END IF;
  SELECT count(*) INTO expected FROM change_set;
  IF expected = 0 THEN RAISE EXCEPTION 'empty change set'; END IF;

  PERFORM 1 FROM target t JOIN change_set c USING (id) FOR UPDATE OF t;
  SELECT string_agg(format('%s (expected %s, found %s)', c.id, coalesce(c.old_value::text, 'NULL'),
           CASE WHEN t.id IS NULL THEN 'no row' ELSE coalesce(t.value::text, 'NULL') END), '; ' ORDER BY c.id)
    INTO problem
    FROM change_set c LEFT JOIN target t USING (id)
   WHERE t.id IS NULL OR t.value IS DISTINCT FROM c.old_value;
  IF problem IS NOT NULL THEN RAISE EXCEPTION 'nothing written, rows moved: %', problem; END IF;

  UPDATE target t SET value = c.new_value FROM change_set c WHERE t.id = c.id;
  GET DIAGNOSTICS touched = ROW_COUNT;
  IF touched <> expected THEN RAISE EXCEPTION 'nothing written: % rows touched, % expected', touched, expected; END IF;

  SELECT string_agg(c.id::text, ', ' ORDER BY c.id) INTO problem
    FROM change_set c JOIN target t USING (id) WHERE t.value IS DISTINCT FROM c.new_value;
  IF problem IS NOT NULL THEN RAISE EXCEPTION 'nothing written, stored value differs from the one sent: %', problem; END IF;
  RAISE NOTICE 'expected % = written % = read back', expected, touched;
END
$guard$;
DROP VIEW target;
:finish;
\echo finished with :finish
