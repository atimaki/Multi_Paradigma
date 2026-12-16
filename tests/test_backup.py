"""Restore verification behavior."""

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

