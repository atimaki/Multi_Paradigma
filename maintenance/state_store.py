"""Durable, atomic controller state independent of the managed database."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any


class StateStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"step": "idle", "active_database_id": None}
        return json.loads(
            self.path.read_text(encoding="utf-8"),
            object_hook=self._restore_datetime,
        )

    def save(self, state: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(
                state,
                indent=2,
                ensure_ascii=False,
                default=self._serialize_datetime,
            ),
            encoding="utf-8",
        )
        temporary.replace(self.path)

    @staticmethod
    def _serialize_datetime(value: Any) -> str:
        if isinstance(value, datetime):
            return value.isoformat()
        raise TypeError(f"JSON szerializálás nem támogatott: {type(value).__name__}")

    @staticmethod
    def _restore_datetime(value: dict[str, Any]) -> dict[str, Any]:
        for key in ("starts_at", "ends_at", "created_at"):
            serialized = value.get(key)
            if isinstance(serialized, str):
                try:
                    value[key] = datetime.fromisoformat(
                        serialized.replace("Z", "+00:00")
                    )
                except ValueError:
                    pass
        return value

