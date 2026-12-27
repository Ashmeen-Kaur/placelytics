"""Store a fresh readiness snapshot for every student with the currently trained model."""
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Student
from app.services import readiness_service, student_service


def main():
    with SessionLocal() as db:
        ids = list(db.scalars(select(Student.id)))
        for i, sid in enumerate(ids, 1):
            readiness_service.build_detail(db, student_service.load_student(db, sid), persist=True)
        print(f"Stored {len(ids)} new snapshots.")


if __name__ == "__main__":
    main()
