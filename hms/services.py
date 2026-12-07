"""Business rules. Mirrors the triggers/procedures in sql/mysql/04_procedures_triggers.sql
so the same guarantees hold when the app runs on SQLite."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import (
    LIVE_STATUSES,
    PAYMENT_MODES,
    Admission,
    Appointment,
    Bill,
    Department,
    Doctor,
    Medicine,
    Patient,
    Prescription,
    Treatment,
    Ward,
)


class DomainError(Exception):
    """A business-rule violation. `status` maps onto an HTTP status code."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def _get(db: Session, model, pk: int, label: str):
    obj = db.get(model, pk)
    if obj is None:
        raise DomainError(f"{label} {pk} not found", 404)
    return obj


# ---------------------------------------------------------------- appointments
# Allowed status transitions; Completed and Cancelled are final.
_TRANSITIONS = {
    "Booked": {"In-Consultation", "Cancelled"},
    "In-Consultation": {"Completed", "Cancelled"},
    "Completed": set(),
    "Cancelled": set(),
}


def _slot_taken(db: Session, doctor_id: int, date: dt.date, slot: str, exclude: int | None = None) -> bool:
    q = select(Appointment.appointment_id).where(
        Appointment.doctor_id == doctor_id,
        Appointment.appointment_date == date,
        Appointment.time_slot == slot,
        Appointment.status.in_(LIVE_STATUSES),
    )
    if exclude is not None:
        q = q.where(Appointment.appointment_id != exclude)
    return db.scalar(q.limit(1)) is not None


def book_appointment(db: Session, patient_id: int, doctor_id: int, date: dt.date, slot: str) -> Appointment:
    _get(db, Patient, patient_id, "Patient")
    _get(db, Doctor, doctor_id, "Doctor")
    if _slot_taken(db, doctor_id, date, slot):
        raise DomainError("Doctor already has an appointment in this slot", 409)
    appt = Appointment(patient_id=patient_id, doctor_id=doctor_id, appointment_date=date, time_slot=slot)
    db.add(appt)
    db.commit()
    return appt


def set_appointment_status(db: Session, appointment_id: int, new_status: str) -> Appointment:
    appt = _get(db, Appointment, appointment_id, "Appointment")
    if new_status not in _TRANSITIONS:
        raise DomainError(f"Unknown status '{new_status}'")
    if new_status not in _TRANSITIONS[appt.status]:
        raise DomainError(f"Cannot move appointment from {appt.status} to {new_status}", 409)
    appt.status = new_status
    db.commit()
    return appt


def reschedule_appointment(db: Session, appointment_id: int, date: dt.date, slot: str) -> Appointment:
    appt = _get(db, Appointment, appointment_id, "Appointment")
    if appt.status not in LIVE_STATUSES:
        raise DomainError("Only live appointments can be rescheduled", 409)
    if _slot_taken(db, appt.doctor_id, date, slot, exclude=appt.appointment_id):
        raise DomainError("Doctor already has an appointment in this slot", 409)
    appt.appointment_date, appt.time_slot = date, slot
    db.commit()
    return appt


def available_slots(db: Session, doctor_id: int, date: dt.date, all_slots: list[str]) -> list[str]:
    _get(db, Doctor, doctor_id, "Doctor")
    taken = set(
        db.scalars(
            select(Appointment.time_slot).where(
                Appointment.doctor_id == doctor_id,
                Appointment.appointment_date == date,
                Appointment.status.in_(LIVE_STATUSES),
            )
        )
    )
    return [s for s in all_slots if s not in taken]


# ------------------------------------------------------- treatments & billing
def medicine_cost(db: Session, treatment_id: int) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(Prescription.quantity * Medicine.price), 0))
        .join(Medicine, Medicine.medicine_id == Prescription.medicine_id)
        .where(Prescription.treatment_id == treatment_id)
    )
    return Decimal(str(total)).quantize(Decimal("0.01"))


def _refresh_unpaid_bill(db: Session, treatment_id: int) -> None:
    bill = db.scalar(select(Bill).where(Bill.treatment_id == treatment_id))
    if bill is not None and not bill.is_paid:
        bill.medicine_cost = medicine_cost(db, treatment_id)


def record_treatment(db: Session, patient_id: int, doctor_id: int, diagnosis: str, date: dt.date) -> Treatment:
    _get(db, Patient, patient_id, "Patient")
    _get(db, Doctor, doctor_id, "Doctor")
    t = Treatment(patient_id=patient_id, doctor_id=doctor_id, diagnosis=diagnosis, treatment_date=date)
    db.add(t)
    db.commit()
    return t


def add_prescription(db: Session, treatment_id: int, medicine_id: int, quantity: int) -> Prescription:
    _get(db, Treatment, treatment_id, "Treatment")
    _get(db, Medicine, medicine_id, "Medicine")
    if quantity <= 0:
        raise DomainError("Quantity must be positive")
    p = Prescription(treatment_id=treatment_id, medicine_id=medicine_id, quantity=quantity)
    db.add(p)
    db.flush()
    _refresh_unpaid_bill(db, treatment_id)
    db.commit()
    return p


def remove_prescription(db: Session, prescription_id: int) -> None:
    p = _get(db, Prescription, prescription_id, "Prescription")
    tid = p.treatment_id
    db.delete(p)
    db.flush()
    _refresh_unpaid_bill(db, tid)
    db.commit()


def generate_bill(db: Session, treatment_id: int) -> Bill:
    t = _get(db, Treatment, treatment_id, "Treatment")
    bill = db.scalar(select(Bill).where(Bill.treatment_id == treatment_id))
    if bill is None:
        bill = Bill(
            patient_id=t.patient_id,
            treatment_id=t.treatment_id,
            consultation_fee=t.doctor.consultation_fee,
            medicine_cost=medicine_cost(db, treatment_id),
        )
        db.add(bill)
    elif not bill.is_paid:
        bill.medicine_cost = medicine_cost(db, treatment_id)
    db.commit()
    return bill


def pay_bill(db: Session, bill_id: int, mode: str, date: dt.date | None = None) -> Bill:
    bill = _get(db, Bill, bill_id, "Bill")
    if bill.is_paid:
        raise DomainError("Bill is already paid", 409)
    if mode not in PAYMENT_MODES:
        raise DomainError(f"Payment mode must be one of {', '.join(PAYMENT_MODES)}")
    bill.payment_mode = mode
    bill.payment_date = date or dt.date.today()
    db.commit()
    return bill


def invoice(db: Session, bill_id: int) -> dict:
    bill = _get(db, Bill, bill_id, "Bill")
    lines = [
        {"item": "Consultation", "quantity": 1, "unit_price": bill.consultation_fee,
         "line_total": bill.consultation_fee}
    ]
    for p in bill.treatment.prescriptions:
        lines.append({
            "item": p.medicine.medicine_name,
            "quantity": p.quantity,
            "unit_price": p.medicine.price,
            "line_total": (p.medicine.price * p.quantity).quantize(Decimal("0.01")),
        })
    return {
        "bill_id": bill.bill_id,
        "patient": bill.patient.name,
        "doctor": bill.treatment.doctor.name,
        "diagnosis": bill.treatment.diagnosis,
        "lines": lines,
        "total_amount": bill.total_amount,
        "paid": bill.is_paid,
        "payment_mode": bill.payment_mode,
        "payment_date": bill.payment_date,
    }


# ------------------------------------------------------------------ admissions
def occupied_beds(db: Session, ward_id: int) -> int:
    return db.scalar(
        select(func.count(Admission.admission_id)).where(
            Admission.ward_id == ward_id, Admission.discharge_date.is_(None)
        )
    ) or 0


def admit_patient(db: Session, patient_id: int, ward_id: int, date: dt.date) -> Admission:
    _get(db, Patient, patient_id, "Patient")
    ward = _get(db, Ward, ward_id, "Ward")
    open_adm = db.scalar(
        select(Admission.admission_id).where(
            Admission.patient_id == patient_id, Admission.discharge_date.is_(None)
        )
    )
    if open_adm is not None:
        raise DomainError("Patient is already admitted", 409)
    if occupied_beds(db, ward_id) >= ward.capacity:
        raise DomainError("Ward is at full capacity", 409)
    adm = Admission(patient_id=patient_id, ward_id=ward_id, admit_date=date)
    db.add(adm)
    db.commit()
    return adm


def discharge_patient(db: Session, admission_id: int, date: dt.date) -> Admission:
    adm = _get(db, Admission, admission_id, "Admission")
    if adm.discharge_date is not None:
        raise DomainError("Patient already discharged", 409)
    if date < adm.admit_date:
        raise DomainError("Discharge date is before admit date")
    adm.discharge_date = date
    db.commit()
    return adm


def discharge_summary(db: Session, admission_id: int) -> dict:
    adm = _get(db, Admission, admission_id, "Admission")
    end = adm.discharge_date or dt.date.today()
    treatments = db.scalars(
        select(Treatment).where(
            Treatment.patient_id == adm.patient_id,
            Treatment.treatment_date >= adm.admit_date,
            Treatment.treatment_date <= end,
        )
    ).all()
    return {
        "admission_id": adm.admission_id,
        "patient": adm.patient.name,
        "ward": adm.ward.ward_name,
        "admit_date": adm.admit_date,
        "discharge_date": adm.discharge_date,
        "length_of_stay_days": (end - adm.admit_date).days,
        "treatments": [
            {"date": t.treatment_date, "diagnosis": t.diagnosis, "doctor": t.doctor.name} for t in treatments
        ],
    }


# --------------------------------------------------------------------- reports
def ward_occupancy(db: Session) -> list[dict]:
    rows = []
    for w in db.scalars(select(Ward).order_by(Ward.ward_id)):
        occ = occupied_beds(db, w.ward_id)
        rows.append({"ward_id": w.ward_id, "ward_name": w.ward_name, "capacity": w.capacity,
                     "occupied": occ, "free_beds": w.capacity - occ})
    return rows


def revenue_by_department(db: Session) -> list[dict]:
    bills = db.scalars(select(Bill).where(Bill.payment_date.is_not(None))).all()
    totals: dict[str, Decimal] = {}
    for b in bills:
        dept = b.treatment.doctor.department.dept_name
        totals[dept] = totals.get(dept, Decimal("0")) + b.total_amount
    return [{"department": d, "revenue": v} for d, v in sorted(totals.items(), key=lambda kv: -kv[1])]


def dashboard_stats(db: Session) -> dict:
    paid = db.scalars(select(Bill).where(Bill.payment_date.is_not(None))).all()
    return {
        "patients": db.scalar(select(func.count(Patient.patient_id))),
        "doctors": db.scalar(select(func.count(Doctor.doctor_id))),
        "departments": db.scalar(select(func.count(Department.dept_id))),
        "live_appointments": db.scalar(
            select(func.count(Appointment.appointment_id)).where(Appointment.status.in_(LIVE_STATUSES))
        ),
        "admitted_now": db.scalar(
            select(func.count(Admission.admission_id)).where(Admission.discharge_date.is_(None))
        ),
        "revenue": sum((b.total_amount for b in paid), Decimal("0")),
        "unpaid_bills": db.scalar(select(func.count(Bill.bill_id)).where(Bill.payment_date.is_(None))),
    }
