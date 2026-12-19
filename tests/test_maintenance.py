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


def test_non_destructive_check_does_not_require_rotation_confirmation():
    from maintenance.config import MaintenanceSettings
    from maintenance.controller import RotationController

    class Provider:
        async def get_database(self, database_id):
            assert database_id == "source"
            return {
                "id": database_id,
                "expiresAt": "2026-02-01T00:00:00Z",
            }

    settings = MaintenanceSettings(
        render_api_key="test-key",
        source_database_id="source",
        rotation_approved=False,
        rotation_resource_confirmation="",
    )

    import asyncio

    assert asyncio.run(RotationController(settings, Provider()).check()) is False


def test_interrupted_creation_does_not_create_second_resource(tmp_path):
    from maintenance.config import MaintenanceSettings
    from maintenance.controller import RotationController
    from maintenance.state_store import StateStore

    class StopAtReconnect(RuntimeError):
        pass

    class Provider:
        def __init__(self):
            self.ready_ids = []

        async def get_database(self, database_id):
            return {"id": database_id, "ipAllowList": [{"cidrBlock": "0.0.0.0/0"}]}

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


def test_provider_retries_transient_read_but_not_database_creation(monkeypatch):
    import asyncio

    import httpx

    from maintenance.provider import RenderProvider

    class FakeClient:
        def __init__(self):
            self.calls = []

        async def request(self, method, path, **kwargs):
            self.calls.append((method, path, kwargs))
            if method == "GET" and len(self.calls) < 3:
                return httpx.Response(503, request=httpx.Request(method, path))
            return httpx.Response(
                503,
                json={"detail": "still unavailable"},
                request=httpx.Request(method, path),
            )

    provider = RenderProvider("test-key")
    asyncio.run(provider.close())
    fake = FakeClient()
    monkeypatch.setattr(provider, "client", fake)

    async def exercise():
        read_calls = 0
        try:
            await provider.get_database("source")
        except Exception:
            read_calls = sum(method == "GET" for method, _, _ in fake.calls)

        before_create = len(fake.calls)
        try:
            await provider.create_database(
                owner_id="owner",
                name="new",
                plan="free",
                region="frankfurt",
                version="17",
            )
        except Exception:
            pass
        return read_calls, len(fake.calls) - before_create

    read_calls, create_calls = asyncio.run(exercise())

    assert read_calls == 3
    assert create_calls == 1


def test_render_deploy_request_uses_documented_clear_cache_value(monkeypatch):
    import asyncio

    import httpx

    from maintenance.provider import RenderProvider

    class FakeClient:
        def __init__(self):
            self.request_data = None

        async def request(self, method, path, **kwargs):
            self.request_data = (method, path, kwargs)
            return httpx.Response(
                201,
                json={"id": "deploy-id"},
                request=httpx.Request(method, path),
            )

    provider = RenderProvider("test-key")
    asyncio.run(provider.close())
    fake = FakeClient()
    monkeypatch.setattr(provider, "client", fake)

    result = asyncio.run(provider.create_deploy("service-id"))

    assert result == {"id": "deploy-id"}
    assert fake.request_data == (
        "POST",
        "/services/service-id/deploys",
        {"json": {"clearCache": "do_not_clear"}},
    )


def test_database_creation_allows_external_rotation_connection(monkeypatch):
    import asyncio

    import httpx

    from maintenance.provider import RenderProvider

    class FakeClient:
        def __init__(self):
            self.request_data = None

        async def request(self, method, path, **kwargs):
            self.request_data = (method, path, kwargs)
            return httpx.Response(
                201,
                json={"id": "database-id"},
                request=httpx.Request(method, path),
            )

    provider = RenderProvider("test-key")
    asyncio.run(provider.close())
    fake = FakeClient()
    monkeypatch.setattr(provider, "client", fake)

    asyncio.run(
        provider.create_database(
            owner_id="owner",
            name="booking",
            plan="free",
            region="frankfurt",
            version="18",
        )
    )

    assert fake.request_data[2]["json"]["ipAllowList"] == [
        {
            "cidrBlock": "0.0.0.0/0",
            "description": "Temporary external rotation access",
        }
    ]


def test_database_external_access_can_be_closed(monkeypatch):
    import asyncio

    import httpx

    from maintenance.provider import RenderProvider

    class FakeClient:
        async def request(self, method, path, **kwargs):
            self.request_data = (method, path, kwargs)
            return httpx.Response(
                200,
                json={"ipAllowList": []},
                request=httpx.Request(method, path),
            )

    provider = RenderProvider("test-key")
    asyncio.run(provider.close())
    fake = FakeClient()
    monkeypatch.setattr(provider, "client", fake)

    asyncio.run(provider.disable_database_external_access("database-id"))

    assert fake.request_data == (
        "PATCH",
        "/postgres/database-id",
        {"json": {"ipAllowList": []}},
    )

