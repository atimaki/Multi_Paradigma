"""Application services coordinating rules and persistence."""

from datetime import datetime
import logging

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.models import Reservation, Room
from backend.config import get_settings
from backend.rules import has_reservation_conflict, summarize_reservations
from backend.schemas import ReservationCreate

logger = logging.getLogger(__name__)


class ReservationService:
    """Object-oriented coordinator for reservation persistence and decisions."""

    def __init__(self, db: Session):
        self.db = db

    def list(self, room: Room | None = None) -> list[Reservation]:
        query = select(Reservation).order_by(Reservation.starts_at)
        if room is not None:
            query = query.where(Reservation.room == room.value)
        return list(self.db.scalars(query))

    def get(self, reservation_id: int) -> Reservation:
        item = self.db.get(Reservation, reservation_id)
        if item is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, f"Nem található foglalás: {reservation_id}"
            )
        return item

    def create(self, payload: ReservationCreate) -> Reservation:
        self._require_writes_enabled()
        existing = self.db.scalars(
            select(Reservation).where(Reservation.room == payload.room.value)
        )
        intervals = [(row.starts_at, row.ends_at) for row in existing]
        if has_reservation_conflict(payload.starts_at, payload.ends_at, intervals):
            logger.info("Reservation conflict for room %s", payload.room.value)
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "A kiválasztott időszakban a tárgyaló már foglalt",
            )

        reservation = Reservation(**payload.model_dump())
        self.db.add(reservation)
        try:
            self.db.commit()
            self.db.refresh(reservation)
        except (IntegrityError, SQLAlchemyError) as exc:
            self.db.rollback()
            logger.exception("Reservation could not be saved")
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, "Az adatbázis-művelet sikertelen"
            ) from exc
        return reservation

    @staticmethod
    def _require_writes_enabled() -> None:
        settings = get_settings()
        lock_file = settings.maintenance_lock_file
        if settings.maintenance_mode or lock_file.exists():
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "Karbantartás folyamatban; az alkalmazás jelenleg olvasható, de írni nem enged",
            )

    def statistics(self) -> tuple[int, float, dict[str, int]]:
        rows = self.db.execute(
            select(Reservation.room, Reservation.starts_at, Reservation.ends_at)
        )
        return summarize_reservations(rows.all())

