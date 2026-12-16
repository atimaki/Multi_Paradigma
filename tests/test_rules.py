"""Unit tests for the topic-specific decision and statistics."""

from datetime import UTC, datetime

import pytest

from backend.rules import has_reservation_conflict, intervals_overlap


def at(hour: int) -> datetime:
    return datetime(2026, 1, 10, hour, tzinfo=UTC)


@pytest.mark.parametrize(
    ("candidate_start", "candidate_end", "existing", "expected"),
    [
        (at(9), at(10), [(at(10), at(11))], False),
        (at(9), at(11), [(at(10), at(12))], True),
        (at(10), at(11), [(at(9), at(12))], True),
        (at(12), at(13), [(at(9), at(10)), (at(10), at(11))], False),
    ],
)
def test_conflict_rule_with_normal_boundaries(
    candidate_start, candidate_end, existing, expected
):
    assert (
        has_reservation_conflict(candidate_start, candidate_end, existing) is expected
    )


def test_conflict_rule_rejects_an_invalid_interval():
    with pytest.raises(ValueError, match="végének"):
        intervals_overlap(at(11), at(10), at(9), at(12))

