"""
Explicit Database Administration CLI for ApataIQ

Provides safe, separated commands for:
- `migrate`: Apply pending schema migrations non-destructively.
- `seed`: Idempotently seed demo/benchmark data (never overwrites existing records).
- `reset`: Clear a disposable test database (requires `--confirm-test-db`).
- `import-json`: Idempotently import legacy `plan_boq_history.json` revisions into DB.
- `migrate-sqlite-to-mysql`: Copy data from SQLite into the configured MySQL DB.
- `backup`: Create a SQLite hot backup or MySQL JSON snapshot.
- `status`: Print active backend and table row counts.
"""

import os
import sys
import json
import argparse

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


def load_dotenv_file(env_path: str):
    """Load key=value pairs from a local .env file without overriding existing env vars."""
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


def main():
    load_dotenv_file(os.path.join(ROOT_DIR, ".env"))

    from app.services.database import DatabaseEngine

    parser = argparse.ArgumentParser(description="ApataIQ Database Management CLI")
    parser.add_argument("--db-path", default=None, help="Optional SQLite database path override")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Show active backend and table row counts")
    sub.add_parser("migrate", help="Apply pending schema migrations non-destructively")

    seed_p = sub.add_parser("seed", help="Idempotently seed demo/benchmark data")
    seed_p.add_argument("--project-id", type=int, default=1)

    reset_p = sub.add_parser("reset", help="Reset a disposable test database only")
    reset_p.add_argument("--confirm-test-db", action="store_true", required=True, help="Explicit confirmation for disposable test DB")

    imp_p = sub.add_parser("import-json", help="Import legacy plan_boq_history.json into DB")
    imp_p.add_argument("--path", default=os.path.join(BACKEND_DIR, "data", "plan_boq_history.json"))
    imp_p.add_argument("--project-id", type=int, default=1)

    mig_p = sub.add_parser("migrate-sqlite-to-mysql", help="Migrate SQLite data into active MySQL DB")
    mig_p.add_argument("--source", default=os.path.join(BACKEND_DIR, "data", "apataiq.db"))
    mig_p.add_argument("--overwrite", action="store_true", help="Clear target tables before importing")

    sub.add_parser("backup", help="Create a backup snapshot")

    args = parser.parse_args()
    db = DatabaseEngine(db_path=args.db_path, auto_init=False)

    if args.command == "status":
        db.apply_migrations()
        print(json.dumps(db.get_database_status(include_paths=False), indent=2))
    elif args.command == "migrate":
        applied = db.apply_migrations()
        locs = db.seed_location_reference_data()
        print(json.dumps({"applied_migrations": applied, "location_mmdas_seeded": locs}, indent=2))
    elif args.command == "seed":
        db.apply_migrations()
        counts = db.seed_demo_data(project_id=args.project_id)
        print(json.dumps({"seeded": counts}, indent=2))
    elif args.command == "reset":
        db.apply_migrations()
        deleted = db.reset_test_database(confirm_disposable=args.confirm_test_db)
        print(json.dumps({"reset_deleted_rows": deleted}, indent=2))
    elif args.command == "import-json":
        db.apply_migrations()
        count = db.import_legacy_history_json(args.path, project_id=args.project_id)
        print(json.dumps({"imported_revisions": count}, indent=2))
    elif args.command == "migrate-sqlite-to-mysql":
        if db.backend != "mysql":
            raise SystemExit("Active backend is not MySQL. Set DB_BACKEND=mysql and MYSQL_* env vars first.")
        db.apply_migrations()
        counts = db.migrate_from_sqlite(source_db_path=args.source, overwrite=args.overwrite)
        print(json.dumps({"migrated_rows": counts}, indent=2))
    elif args.command == "backup":
        path = db.backup_database()
        print(json.dumps({"backup_file": os.path.basename(path)}, indent=2))


if __name__ == "__main__":
    main()
