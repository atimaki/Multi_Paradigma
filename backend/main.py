"""FastAPI application entry point."""

import logging

from datetime import UTC, datetime, timedelta

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.database import Base, SessionLocal, engine, get_db
from backend.config import get_settings
from backend.models import Reservation, Room
from backend.schemas import ReservationCreate, ReservationResponse, StatisticsResponse
from backend.services import ReservationService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

app = FastAPI(title="Tárgyaló-foglaló API", version="1.0.0")


@app.on_event("startup")
def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get(
    "/reservations", response_model=list[ReservationResponse], tags=["reservations"]
)
def list_reservations(
    room: Room | None = Query(default=None), db: Session = Depends(get_db)
) -> list[ReservationResponse]:
    return [ReservationResponse.model_validate(x) for x in ReservationService(db).list(room)]


@app.post(
    "/reservations",
    response_model=ReservationResponse,
    status_code=201,
    tags=["reservations"],
)
def create_reservation(
    payload: ReservationCreate, db: Session = Depends(get_db)
) -> ReservationResponse:
    created = ReservationService(db).create(payload)
    return ReservationResponse.model_validate(created)


@app.get(
    "/reservations/{reservation_id}",
    response_model=ReservationResponse,
    tags=["reservations"],
)
def get_reservation(
    reservation_id: int, db: Session = Depends(get_db)
) -> ReservationResponse:
    return ReservationResponse.model_validate(
        ReservationService(db).get(reservation_id)
    )


@app.get("/statistics", response_model=StatisticsResponse, tags=["reports"])
def get_statistics(db: Session = Depends(get_db)) -> StatisticsResponse:
    total, hours, by_room = ReservationService(db).statistics()
    return StatisticsResponse(total=total, total_hours=round(hours, 2), by_room=by_room)


@app.post(
    "/internal/maintenance/probe", tags=["maintenance"], include_in_schema=False
)
def verified_probe_write(
    x_maintenance_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Perform and remove a write while the public write lock remains active."""
    expected = get_settings().maintenance_key
    if not x_maintenance_key or x_maintenance_key != expected:
        raise HTTPException(status_code=403, detail="Karbantartói kulcs szükséges")
    now = datetime.now(UTC)
    probe = Reservation(
        room=Room.AQUA.value,
        title="ROTATION_PROBE",
        owner="maintenance",
        starts_at=now + timedelta(days=3650),
        ends_at=now + timedelta(days=3650, hours=1),
    )
    db.add(probe)
    db.commit()
    db.refresh(probe)
    probe_id = probe.id
    db.delete(probe)
    db.commit()
    return JSONResponse({"status": "writable", "probe_id": probe_id})

