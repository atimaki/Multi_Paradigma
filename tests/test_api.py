"""Integration coverage for API -> service -> SQLAlchemy -> response."""


def test_render_postgresql_url_uses_installed_psycopg_driver():
    from backend.database import normalize_database_url

    assert normalize_database_url(
        "postgresql://user:secret@host/database?sslmode=require"
    ) == "postgresql+psycopg://user:secret@host/database?sslmode=require"
    assert normalize_database_url(
        "postgres://user:secret@host/database"
    ) == "postgresql+psycopg://user:secret@host/database"


def reservation_payload():
    return {
        "room": "Aqua",
        "title": "Sprint tervezés",
        "owner": "Teszt Aliz",
        "starts_at": "2026-01-10T09:00:00+00:00",
        "ends_at": "2026-01-10T10:00:00+00:00",
    }


def test_reservation_api_persists_and_reads_content(client):
    created = client.post("/reservations", json=reservation_payload())
    assert created.status_code == 201
    body = created.json()
    assert body["id"] == 1
    assert body["title"] == "Sprint tervezés"

    listed = client.get("/reservations?room=Aqua")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [1]

    fetched = client.get("/reservations/1")
    assert fetched.status_code == 200
    assert fetched.json()["owner"] == "Teszt Aliz"

    statistics = client.get("/statistics")
    assert statistics.json() == {
        "total": 1,
        "total_hours": 1.0,
        "by_room": {"Aqua": 1},
    }


def test_conflicting_api_reservation_returns_conflict(client):
    assert client.post("/reservations", json=reservation_payload()).status_code == 201
    duplicate = reservation_payload()
    duplicate["title"] = "Ütköző megbeszélés"
    response = client.post("/reservations", json=duplicate)
    assert response.status_code == 409
    assert "foglalt" in response.json()["detail"]


def test_public_write_is_blocked_during_maintenance(client, tmp_path, monkeypatch):
    from backend.config import get_settings

    lock = tmp_path / "write_lock"
    lock.write_text("active", encoding="utf-8")
    settings = get_settings()
    monkeypatch.setattr(settings, "maintenance_lock_file", lock)

    response = client.post("/reservations", json=reservation_payload())
    assert response.status_code == 503
    assert "Karbantartás" in response.json()["detail"]

