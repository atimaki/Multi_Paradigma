"""Reusable PostgreSQL backup, restore, and content verification operations."""

from collections.abc import Iterable
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import uuid

from sqlalchemy import create_engine, text

from backend.database import normalize_database_url


def require_tool(command: str) -> str:
    found = shutil.which(command)
    if not found:
        raise RuntimeError(f"A(z) {command} program nem érhető el a PATH-ban")
    return found


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup(
    source_url: str, backup_dir: Path, source_id: str
) -> tuple[Path, dict]:
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = backup_dir / f"{source_id}-{timestamp}.dump"
    metadata_path = path.with_suffix(".json")
    subprocess.run(
        [
            require_tool("pg_dump"),
            "--format=custom",
            "--no-owner",
            "--no-acl",
            f"--file={path}",
            source_url,
        ],
        check=True,
        timeout=600,
    )
    metadata = {
        "source_database_id": source_id,
        "created_at_utc": timestamp,
        "backup_file": path.name,
        "sha256": sha256_file(path),
        "verification_id": uuid.uuid4().hex,
    }
    metadata_path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return path, metadata


def restore_backup(target_url: str, backup_path: Path) -> None:
    if not backup_path.is_file():
        raise FileNotFoundError(f"A mentési fájl nem található: {backup_path}")
    subprocess.run(
        [
            require_tool("pg_restore"),
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-acl",
            f"--dbname={target_url}",
            str(backup_path),
        ],
        check=True,
        timeout=600,
    )


def collect_snapshot(database_url: str) -> dict:
    engine = create_engine(normalize_database_url(database_url))
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT id, room, title, owner, starts_at, ends_at "
                "FROM reservations ORDER BY id"
            )
        ).mappings()
        records = [dict(row) for row in rows]
    engine.dispose()
    return {"count": len(records), "records": records}


def verify_restore(
    source_snapshot: dict,
    restored_snapshot: dict,
    verification_id: str | None = None,
) -> bool:
    """Compare exact records and rule outcomes rather than only record counts."""
    if source_snapshot != restored_snapshot:
        return False
    for record in restored_snapshot["records"]:
        if record["ends_at"] <= record["starts_at"]:
            return False
    source_conflicts = {
        (left["id"], right["id"])
        for left_index, left in enumerate(restored_snapshot["records"])
        for right in restored_snapshot["records"][left_index + 1 :]
        if left["room"] == right["room"]
        and left["starts_at"] < right["ends_at"]
        and right["starts_at"] < left["ends_at"]
    }
    expected_conflicts = {
        (left["id"], right["id"])
        for left_index, left in enumerate(source_snapshot["records"])
        for right in source_snapshot["records"][left_index + 1 :]
        if left["room"] == right["room"]
        and left["starts_at"] < right["ends_at"]
        and right["starts_at"] < left["ends_at"]
    }
    if source_conflicts != expected_conflicts:
        return False
    return verification_id is None or bool(verification_id)

