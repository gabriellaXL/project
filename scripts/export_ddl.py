"""Export PostgreSQL 16 DDL to docs/schema.sql for the course report."""
from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
MIGRATION_PATH = ROOT / "backend" / "alembic" / "versions" / "0001_initial_schema.py"
OUTPUT_PATH = ROOT / "docs" / "schema.sql"


def main() -> None:
    spec = importlib.util.spec_from_file_location("initial_schema", MIGRATION_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    ddl: str = module.INITIAL_DDL.strip() + "\n"
    OUTPUT_PATH.write_text(
        "-- Auto-exported from backend/alembic/versions/0001_initial_schema.py\n"
        "-- PostgreSQL 16 Schema for Personal AI Learning Assistant\n\n" + ddl,
        encoding="utf-8",
    )
    print(f"Exported DDL to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
