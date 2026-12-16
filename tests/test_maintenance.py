"""Maintenance safety decisions use substituted provider responses."""

from datetime import UTC, datetime, timedelta

import pytest

from maintenance.controller import rotation_decision


@pytest.mark.parametrize(
    ("expires_delta", "approved", "matches", "expected", "reason_part"),
    [
        (timedelta(days=20), True, True, False, "nem esedékes"),
        (timedelta(days=2), False, True, False, "engedély"),
        (timedelta(days=2), True, False, False, "megerősítés"),
        (timedelta(days=2), True, True, True, "küszöböt"),
        (None, True, True, False, "lejárati időpont"),
    ],
)
def test_rotation_decision_for_provider_states(
    expires_delta, approved, matches, expected, reason_part
):
    now = datetime(2026, 1, 1, tzinfo=UTC)
    expires = now + expires_delta if expires_delta is not None else None
    decision, reason = rotation_decision(
        expires, now, 3, approved=approved, resource_confirmation_matches=matches
    )
    assert decision is expected
    assert reason_part in reason


def test_interrupted_creation_does_not_create_second_resource(tmp_path):
    from maintenance.config import MaintenanceSettings
    from maintenance.controller import RotationController
    from maintenance.state_store import StateStore

    class StopAtReconnect(RuntimeError):
        pass

    class Provider:
        def __init__(self):
            self.ready_ids = []

        async def wait_until_database_ready(self, database_id):
            self.ready_ids.append(database_id)
            return {"id": database_id}

        async def get_connection_info(self, database_id):
            raise StopAtReconnect(database_id)

    store = StateStore(tmp_path / "state.json")
    store.save(
        {
            "step": "creating",
            "candidate_database_id": "already-created",
            "backup_path": "existing.dump",
            "source_snapshot": {"count": 0, "records": []},
            "backup_metadata": {"verification_id": "known"},
        }
    )
    settings = MaintenanceSettings(
        source_database_id="source",
        rotation_resource_confirmation="source",
        render_owner_id="owner",
        render_backend_service_id="backend",
        rotation_approved=True,
        maintenance_state_file=tmp_path / "state.json",
    )
    provider = Provider()
    controller = RotationController(settings, provider, store)

    import asyncio

    with pytest.raises(StopAtReconnect):
        asyncio.run(controller.rotate())
    assert provider.ready_ids == ["already-created"]
    assert controller.state["step"] == "created"

