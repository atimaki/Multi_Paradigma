"""Create the application schema and insert idempotent demonstration records."""

from datetime import UTC, datetime

from sqlalchemy import select

from backend.database import Base, SessionLocal, engine
from backend.models import Reservation


SEED = (
    ("Aqua", "Sprint tervezés", "Minta Aliz", 17, 9, 10),
    ("Amber", "Szerződés egyeztetés", "Minta Bence", 17, 11, 13),
    ("Jade", "Interjú", "Minta Csilla", 18, 14, 15),
)


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as session:
        if session.scalar(select(Reservation).limit(1)) is not None:
            print("Az adatbázis már tartalmaz foglalásokat; nincs újratelepítés.")
            return
        for room, title, owner, day, start_hour, end_hour in SEED:
            session.add(
                Reservation(
                    room=room,
                    title=title,
                    owner=owner,
                    starts_at=datetime(2026, 12, day, start_hour, tzinfo=UTC),
                    ends_at=datetime(2026, 12, day, end_hour, tzinfo=UTC),
                )
            )
    print("Az adatbázis elkészült, három fiktív foglalás betöltve.")


if __name__ == "__main__":
    main()
