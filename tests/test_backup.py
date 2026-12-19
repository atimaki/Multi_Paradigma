"""Restore verification behavior."""
from datetime import UTC, datetime
from pathlib import Path

import pytest

from maintenance.backup import verify_restore


def test_restore_verification_rejects_missing_content():
    source = {
        "count": 1,
        "records": [
            {
                "id": 1,
                "room": "Aqua",
                "title": "x",
                "owner": "y",
                "starts_at": 1,
                "ends_at": 2,
            }
        ],
    }
    assert not verify_restore(source, {"count": 0, "records": []}, "proof")


def test_restore_rejects_missing_backup_before_invoking_pg_restore(tmp_path):
    from maintenance.backup import restore_backup

    missing = tmp_path / "missing.dump"
    with pytest.raises(FileNotFoundError, match="nem található"):
        restore_backup("postgresql://user:password@example.invalid/db", missing)


def test_maintenance_url_uses_installed_psycopg_driver():
    from maintenance.backup import normalize_database_url

    assert normalize_database_url(
        "postgresql://user:password@example.invalid/db"
    ) == "postgresql+psycopg://user:password@example.invalid/db"


def test_rotation_state_round_trips_postgresql_datetimes(tmp_path):
    from maintenance.state_store import StateStore

    path = tmp_path / "rotation.json"
    store = StateStore(path)
    state = {
        "step": "backed_up",
        "source_snapshot": {
            "count": 1,
            "records": [
                {
                    "id": 1,
                    "room": "Aqua",
                    "title": "Teszt",
                    "owner": "Teszt",
                    "starts_at": datetime(2026, 1, 1, 9, tzinfo=UTC),
                    "ends_at": datetime(2026, 1, 1, 10, tzinfo=UTC),
                }
            ],
        },
    }

    store.save(state)
    restored = store.load()

    assert restored == state
    assert "postgresql://" not in path.read_text(encoding="utf-8")
    assert "2026-01-01T09:00:00+00:00" in path.read_text(encoding="utf-8")

