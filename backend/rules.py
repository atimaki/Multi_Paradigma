"""Pure, topic-specific reservation rules."""

from collections.abc import Iterable
from datetime import UTC, datetime


def as_utc(value: datetime) -> datetime:
    """Normalize a stored naive timestamp or an aware input to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def intervals_overlap(
    start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime
) -> bool:
    """Return whether two valid half-open intervals overlap.

    Inputs are never mutated. Equal endpoints are allowed, because
    [start, end) intervals can follow one another directly.
    """
    start_a, end_a = as_utc(start_a), as_utc(end_a)
    start_b, end_b = as_utc(start_b), as_utc(end_b)
    if end_a <= start_a or end_b <= start_b:
        raise ValueError("Minden intervallum végének a kezdete után kell lennie")
    return start_a < end_b and start_b < end_a


def has_reservation_conflict(
    requested_start: datetime,
    requested_end: datetime,
    existing: Iterable[tuple[datetime, datetime]],
) -> bool:
    """Decide whether a requested interval collides with any existing interval."""
    return any(
        intervals_overlap(requested_start, requested_end, start, end)
        for start, end in existing
    )


def summarize_reservations(
    records: Iterable[tuple[str, datetime, datetime]],
) -> tuple[int, float, dict[str, int]]:
    """Calculate aggregate reservation statistics without side effects."""
    rows = tuple(records)
    by_room: dict[str, int] = {}
    hours = 0.0
    for room, start, end in rows:
        by_room[room] = by_room.get(room, 0) + 1
        hours += (end - start).total_seconds() / 3600
    return len(rows), hours, by_room

