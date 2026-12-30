from pathlib import Path


def test_migration_enables_rls_for_user_data_tables() -> None:
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "supabase"
        / "migrations"
        / "202612300001_initial.sql"
    )
    migration = migration_path.read_text(encoding="utf-8").lower()

    tables = [
        "profiles",
        "playbooks",
        "playbook_rules",
        "contracts",
        "analysis_runs",
        "clauses",
        "findings",
        "review_decisions",
        "audit_logs",
    ]
    for table in tables:
        assert f"alter table public.{table} enable row level security;" in migration

    assert "user_id = (select auth.uid())" in migration
    assert "auth.uid()" in migration
