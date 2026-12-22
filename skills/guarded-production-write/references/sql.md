# SQL writes — load when the live change is made of table rows

`../templates/guarded-update.postgres.sql` applies a CSV change set (`id,old_value,new_value`) in one transaction and refuses to write if the database, a row or an old value is not the expected one. Copy it, set table and column in the marked lines, then:

```bash
F=guarded-update.sql; DB=shop
psql "$URL" -v expected_db=$DB -v undo=0 -v finish=ROLLBACK -f $F   # rehearsal: full write path, nothing kept
psql "$URL" -v expected_db=$DB -v undo=0 -v finish=COMMIT   -f $F   # after the user's yes
psql "$URL" -v expected_db=$DB -v undo=1 -v finish=COMMIT   -f $F   # undo: refuses rows edited since
```

Run it from the folder that holds `change-set.csv`. In CSV an empty field is NULL; quote it (`""`) for an empty string. The whole-table backup is separate: the change set does not protect against a wrong `WHERE`.

`finish=ROLLBACK` still fires triggers, takes locks and consumes sequences. Rehearse on a copy; on the live database even the `ROLLBACK` run needs the user's yes.

## Before trusting a transaction

- **SQLite:** the template does not apply. Make the same checks: right database, non-empty change set, every row present with its old value, rows written = rows expected, stored value = value sent. Start with `BEGIN IMMEDIATE`, so nobody can write between check and update. Back up with `VACUUM INTO 'file'` or the backup API: copying the file alone misses changes still in `-wal`. Identity is the path shown by `PRAGMA database_list`. In Python open with `isolation_level=None` and avoid `executescript`, which commits first.
- **MySQL/MariaDB:** `ROLLBACK` only covers transactional tables. Check `SELECT table_name, engine FROM information_schema.tables WHERE table_schema = DATABASE();` and refuse anything that is not InnoDB. `ALTER`, `CREATE`, `DROP` and `TRUNCATE` commit implicitly: keep them out of the data change.
- **Web consoles and some clients** open a new session or commit per statement. Send the whole transaction in one submission.
- **Oracle** stores `''` as NULL: compare with `IS NULL`, and treat an empty search value as an error.
- **Shared hosts:** the name `localhost`, `db` or `postgres` does not prove a database is disposable. Compare a value only that environment has.

## Side effects to check

Triggers, `ON DELETE`/`ON UPDATE` cascades, unique keys used as login names, `updated_at` columns read by sync jobs, caches. Compare row counts of the related tables before and after.
