"""Loads the CSE200 sample data plus demo login accounts.

Run:  python -m hms.seed            (creates tables and seeds an empty database)
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import services
from .db import Base, SessionLocal, engine
from .models import (
    Admission,
    Appointment,
    Department,
    Doctor,
    Medicine,
    Nurse,
    Patient,
    Prescription,
    Treatment,
    User,
    Ward,
)
from .security import hash_password

D = dt.date.fromisoformat

# Demo accounts for local use only - change or delete them for any real deployment.
DEMO_USERS = [
    ("admin", "admin123", "admin", None, None),
    ("reception", "reception123", "receptionist", None, None),
    ("dr.mehta", "doctor123", "doctor", 1, None),
    ("rohan", "patient123", "patient", None, 1),
]


def _add(db: Session, rows) -> None:
    """Insert one table's rows and flush, so foreign keys always see their parents."""
    db.add_all(list(rows))
    db.flush()


def seed(db: Session) -> bool:
    """Seed an empty database. Returns False if data already exists."""
    if db.scalar(select(Department.dept_id).limit(1)) is not None:
        return False

    _add(db, (Department(dept_name=n, floor_no=f) for n, f in [
        ("Cardiology", 2), ("Orthopedics", 3), ("Neurology", 4), ("Pediatrics", 1), ("General Medicine", 1),
    ]))
    _add(db, (Doctor(name=n, specialization=s, contact=c, consultation_fee=Decimal(fee), dept_id=d)
              for n, s, c, fee, d in [
        ("Dr. Arjun Mehta", "Cardiologist", "9876543210", 500, 1),
        ("Dr. Neha Sinha", "Orthopedic Surgeon", "9988776655", 600, 2),
        ("Dr. Rakesh Rao", "Neurologist", "9123456789", 700, 3),
        ("Dr. Priya Sharma", "Pediatrician", "9090909090", 400, 4),
        ("Dr. Karan Kapoor", "General Physician", "9000000001", 300, 5),
    ]))
    _add(db, (Patient(name=n, age=a, gender=g, contact=c, address=ad) for n, a, g, c, ad in [
        ("Rohan Shah", 45, "Male", "9001112222", "Mumbai"),
        ("Anita Verma", 32, "Female", "9003334444", "Delhi"),
        ("Kunal Patil", 60, "Male", "9005556666", "Pune"),
        ("Pooja Sen", 12, "Female", "9007778888", "Kolkata"),
        ("Vikram Singh", 28, "Male", "9009991111", "Bangalore"),
        ("Sara Khan", 50, "Female", "9012345678", "Hyderabad"),
    ]))
    _add(db, (Appointment(patient_id=p, doctor_id=d, appointment_date=D(day), time_slot=s, status="Completed")
               for p, d, day, s in [
        (1, 1, "2025-01-10", "10:00 AM"), (2, 2, "2025-01-11", "11:00 AM"),
        (3, 3, "2025-01-12", "02:00 PM"), (4, 4, "2025-01-13", "12:00 PM"),
        (5, 5, "2025-01-14", "03:00 PM"), (6, 1, "2025-01-15", "01:00 PM"),
        (2, 3, "2025-01-16", "04:00 PM"), (5, 2, "2025-01-17", "09:00 AM"),
    ]))
    _add(db, (Treatment(patient_id=p, doctor_id=d, diagnosis=x, treatment_date=D(day)) for p, d, x, day in [
        (1, 1, "High Blood Pressure", "2025-01-10"), (2, 2, "Knee Pain", "2025-01-11"),
        (3, 3, "Migraine", "2025-01-12"), (4, 4, "Flu & Cold", "2025-01-13"),
        (5, 5, "General Checkup", "2025-01-14"), (6, 1, "Chest Pain", "2025-01-15"),
        (2, 3, "Nerve Compression", "2025-01-16"), (5, 2, "Fracture", "2025-01-17"),
    ]))
    _add(db, (Medicine(medicine_name=n, price=Decimal(p)) for n, p in [
        ("Paracetamol", 20), ("Aspirin", 30), ("Antibiotics", 100), ("Pain Relief Gel", 80),
        ("Cough Syrup", 60), ("Blood Pressure Tablet", 90), ("Vitamin Supplements", 150),
    ]))
    _add(db, (Prescription(treatment_id=t, medicine_id=m, quantity=q) for t, m, q in [
        (1, 6, 2), (1, 7, 1), (2, 4, 1), (3, 1, 2), (4, 5, 1), (5, 7, 1), (6, 6, 2), (7, 3, 1), (8, 4, 2),
    ]))
    _add(db, (Ward(ward_name=n, capacity=c) for n, c in [
        ("General Ward", 20), ("ICU", 10), ("Emergency", 15), ("Private Room", 5),
    ]))
    _add(db, (Admission(patient_id=p, ward_id=w, admit_date=D(a), discharge_date=D(d) if d else None)
               for p, w, a, d in [
        (1, 2, "2025-02-01", "2025-02-05"), (3, 1, "2025-02-03", "2025-02-10"),
        (4, 4, "2025-02-05", "2025-02-07"), (6, 3, "2025-02-06", None),
    ]))
    _add(db, (Nurse(name=n, contact=c, ward_id=w) for n, c, w in [
        ("Nurse Lata", "9001234567", 1), ("Nurse Riya", "9002345678", 2),
        ("Nurse John", "9003456789", 3), ("Nurse Amit", "9004567890", 4),
    ]))
    _add(db, (User(username=u, password_hash=hash_password(p), role=r, doctor_id=d, patient_id=pt)
               for u, p, r, d, pt in DEMO_USERS))
    db.commit()

    for tid, mode, day in [
        (1, "UPI", "2025-01-10"), (2, "Card", "2025-01-11"), (3, "Cash", "2025-01-12"),
        (4, "UPI", "2025-01-13"), (5, "Cash", "2025-01-14"), (6, "UPI", "2025-01-15"),
        (7, "Card", "2025-01-16"), (8, "UPI", "2025-01-17"),
    ]:
        bill = services.generate_bill(db, tid)
        services.pay_bill(db, bill.bill_id, mode, D(day))
    return True


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        print("Seeded sample data." if seed(db) else "Database already has data; nothing to do.")


if __name__ == "__main__":
    main()
