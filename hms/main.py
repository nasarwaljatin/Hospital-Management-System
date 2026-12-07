"""FastAPI application.

Run:  uvicorn hms.main:app --reload     then open http://127.0.0.1:8000
"""
from __future__ import annotations

import datetime as dt
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import schemas as s
from . import services
from .db import Base, SessionLocal, engine, get_db
from .models import (
    Admission,
    Appointment,
    Bill,
    Department,
    Doctor,
    Medicine,
    Patient,
    Treatment,
    User,
)
from .security import create_token, current_user, require_roles, verify_password

STATIC = Path(__file__).resolve().parent.parent / "static"
DEFAULT_SLOTS = [
    "09:00 AM", "10:00 AM", "11:00 AM", "12:00 PM",
    "01:00 PM", "02:00 PM", "03:00 PM", "04:00 PM",
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    if os.getenv("HMS_SEED", "1") == "1":
        from .seed import seed

        with SessionLocal() as db:
            seed(db)
    yield


app = FastAPI(title="Hospital Management System", version="1.0.0", lifespan=lifespan)


@app.exception_handler(services.DomainError)
async def domain_error_handler(_: Request, exc: services.DomainError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.message})


# Role shortcuts (admin is always allowed by require_roles)
staff = require_roles("receptionist", "doctor")
front_desk = require_roles("receptionist")
doctor_only = require_roles("doctor")
admin_only = require_roles()


def _own_patient(user: User, patient_id: int) -> None:
    if user.role == "patient" and user.patient_id != patient_id:
        raise HTTPException(403, "Patients can only access their own records")


# ------------------------------------------------------------------- auth / ui
@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/auth/login", response_model=s.TokenOut, tags=["auth"])
def login(body: s.LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.username))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Invalid username or password")
    return s.TokenOut(access_token=create_token(user), role=user.role)


@app.get("/auth/me", tags=["auth"])
def me(user: User = Depends(current_user)):
    return {"user_id": user.user_id, "username": user.username, "role": user.role,
            "doctor_id": user.doctor_id, "patient_id": user.patient_id}


# ------------------------------------------------------------ reference data
@app.get("/departments", response_model=list[s.DepartmentOut], tags=["reference"])
def list_departments(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return db.scalars(select(Department).order_by(Department.dept_id)).all()


@app.get("/doctors", response_model=list[s.DoctorOut], tags=["doctors"])
def list_doctors(dept_id: int | None = None, db: Session = Depends(get_db), _: User = Depends(current_user)):
    q = select(Doctor).order_by(Doctor.doctor_id)
    if dept_id is not None:
        q = q.where(Doctor.dept_id == dept_id)
    return db.scalars(q).all()


@app.post("/doctors", response_model=s.DoctorOut, status_code=201, tags=["doctors"])
def create_doctor(body: s.DoctorIn, db: Session = Depends(get_db), _: User = Depends(admin_only)):
    if db.get(Department, body.dept_id) is None:
        raise HTTPException(404, "Department not found")
    doc = Doctor(**body.model_dump())
    db.add(doc)
    db.commit()
    return doc


@app.get("/doctors/{doctor_id}/slots", tags=["doctors"])
def doctor_slots(doctor_id: int, date: dt.date, db: Session = Depends(get_db), _: User = Depends(current_user)):
    return {"doctor_id": doctor_id, "date": date,
            "available": services.available_slots(db, doctor_id, date, DEFAULT_SLOTS)}


@app.get("/medicines", response_model=list[s.MedicineOut], tags=["reference"])
def list_medicines(db: Session = Depends(get_db), _: User = Depends(staff)):
    return db.scalars(select(Medicine).order_by(Medicine.medicine_id)).all()


@app.get("/wards", tags=["admissions"])
def list_wards(db: Session = Depends(get_db), _: User = Depends(staff)):
    return services.ward_occupancy(db)


# -------------------------------------------------------------------- patients
@app.get("/patients", response_model=list[s.PatientOut], tags=["patients"])
def list_patients(q: str | None = Query(None, description="search by name"),
                  db: Session = Depends(get_db), _: User = Depends(staff)):
    stmt = select(Patient).order_by(Patient.patient_id)
    if q:
        stmt = stmt.where(Patient.name.ilike(f"%{q}%"))
    return db.scalars(stmt).all()


@app.post("/patients", response_model=s.PatientOut, status_code=201, tags=["patients"])
def register_patient(body: s.PatientIn, db: Session = Depends(get_db), _: User = Depends(front_desk)):
    p = Patient(**body.model_dump())
    db.add(p)
    db.commit()
    return p


@app.get("/patients/{patient_id}", response_model=s.PatientOut, tags=["patients"])
def get_patient(patient_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _own_patient(user, patient_id)
    p = db.get(Patient, patient_id)
    if p is None:
        raise HTTPException(404, "Patient not found")
    return p


@app.patch("/patients/{patient_id}", response_model=s.PatientOut, tags=["patients"])
def update_patient(patient_id: int, body: s.PatientUpdate, db: Session = Depends(get_db),
                   _: User = Depends(front_desk)):
    p = db.get(Patient, patient_id)
    if p is None:
        raise HTTPException(404, "Patient not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    return p


@app.get("/patients/{patient_id}/history", tags=["patients"])
def patient_history(patient_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _own_patient(user, patient_id)
    p = db.get(Patient, patient_id)
    if p is None:
        raise HTTPException(404, "Patient not found")
    treatments = db.scalars(select(Treatment).where(Treatment.patient_id == patient_id)
                            .order_by(Treatment.treatment_date)).all()
    return {
        "patient": s.PatientOut.model_validate(p),
        "treatments": [{
            "treatment_id": t.treatment_id, "date": t.treatment_date, "diagnosis": t.diagnosis,
            "doctor": t.doctor.name,
            "prescriptions": [{"medicine": pr.medicine.medicine_name, "quantity": pr.quantity}
                              for pr in t.prescriptions],
        } for t in treatments],
        "admissions": [s.AdmissionOut.model_validate(a) for a in
                       db.scalars(select(Admission).where(Admission.patient_id == patient_id))],
    }


# ---------------------------------------------------------------- appointments
@app.get("/appointments", response_model=list[s.AppointmentOut], tags=["appointments"])
def list_appointments(date: dt.date | None = None, doctor_id: int | None = None, status: str | None = None,
                      db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = select(Appointment).order_by(Appointment.appointment_date, Appointment.time_slot)
    if user.role == "patient":
        q = q.where(Appointment.patient_id == user.patient_id)
    elif user.role == "doctor":
        q = q.where(Appointment.doctor_id == user.doctor_id)
    if date:
        q = q.where(Appointment.appointment_date == date)
    if doctor_id:
        q = q.where(Appointment.doctor_id == doctor_id)
    if status:
        q = q.where(Appointment.status == status)
    return db.scalars(q).all()


@app.post("/appointments", response_model=s.AppointmentOut, status_code=201, tags=["appointments"])
def book(body: s.AppointmentIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if user.role == "doctor":
        raise HTTPException(403, "Doctors cannot book appointments")
    _own_patient(user, body.patient_id)
    return services.book_appointment(db, body.patient_id, body.doctor_id, body.appointment_date, body.time_slot)


@app.patch("/appointments/{appointment_id}/status", response_model=s.AppointmentOut, tags=["appointments"])
def change_status(appointment_id: int, body: s.AppointmentStatusIn, db: Session = Depends(get_db),
                  user: User = Depends(current_user)):
    appt = db.get(Appointment, appointment_id)
    if appt is None:
        raise HTTPException(404, "Appointment not found")
    if user.role == "patient":
        _own_patient(user, appt.patient_id)
        if body.status != "Cancelled":
            raise HTTPException(403, "Patients can only cancel their appointments")
    if user.role == "doctor" and appt.doctor_id != user.doctor_id:
        raise HTTPException(403, "Not your appointment")
    return services.set_appointment_status(db, appointment_id, body.status)


@app.patch("/appointments/{appointment_id}/reschedule", response_model=s.AppointmentOut, tags=["appointments"])
def reschedule(appointment_id: int, body: s.RescheduleIn, db: Session = Depends(get_db),
               _: User = Depends(front_desk)):
    return services.reschedule_appointment(db, appointment_id, body.appointment_date, body.time_slot)


# ------------------------------------------------------ treatments / prescriptions
@app.post("/treatments", response_model=s.TreatmentOut, status_code=201, tags=["treatments"])
def create_treatment(body: s.TreatmentIn, db: Session = Depends(get_db), user: User = Depends(doctor_only)):
    doctor_id = user.doctor_id if user.role == "doctor" else body.doctor_id
    if doctor_id is None:
        raise HTTPException(422, "doctor_id is required")
    return services.record_treatment(db, body.patient_id, doctor_id, body.diagnosis, body.treatment_date)


@app.post("/treatments/{treatment_id}/prescriptions", response_model=s.PrescriptionOut, status_code=201,
          tags=["treatments"])
def prescribe(treatment_id: int, body: s.PrescriptionIn, db: Session = Depends(get_db),
              user: User = Depends(doctor_only)):
    t = db.get(Treatment, treatment_id)
    if t is None:
        raise HTTPException(404, "Treatment not found")
    if user.role == "doctor" and t.doctor_id != user.doctor_id:
        raise HTTPException(403, "Not your treatment")
    return services.add_prescription(db, treatment_id, body.medicine_id, body.quantity)


# ----------------------------------------------------------------------- bills
@app.get("/bills", response_model=list[s.BillOut], tags=["billing"])
def list_bills(unpaid: bool = False, db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = select(Bill).order_by(Bill.bill_id)
    if user.role == "patient":
        q = q.where(Bill.patient_id == user.patient_id)
    elif user.role == "doctor":
        raise HTTPException(403, "Doctors do not access billing")
    if unpaid:
        q = q.where(Bill.payment_date.is_(None))
    return db.scalars(q).all()


@app.post("/treatments/{treatment_id}/bill", response_model=s.BillOut, tags=["billing"])
def make_bill(treatment_id: int, db: Session = Depends(get_db), _: User = Depends(front_desk)):
    return services.generate_bill(db, treatment_id)


@app.get("/bills/{bill_id}/invoice", tags=["billing"])
def get_invoice(bill_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    bill = db.get(Bill, bill_id)
    if bill is None:
        raise HTTPException(404, "Bill not found")
    if user.role == "doctor":
        raise HTTPException(403, "Doctors do not access billing")
    _own_patient(user, bill.patient_id)
    return services.invoice(db, bill_id)


@app.post("/bills/{bill_id}/pay", response_model=s.BillOut, tags=["billing"])
def pay(bill_id: int, body: s.PaymentIn, db: Session = Depends(get_db), _: User = Depends(front_desk)):
    return services.pay_bill(db, bill_id, body.payment_mode, body.payment_date)


# ------------------------------------------------------------------ admissions
@app.get("/admissions", response_model=list[s.AdmissionOut], tags=["admissions"])
def list_admissions(current: bool = False, db: Session = Depends(get_db), _: User = Depends(staff)):
    q = select(Admission).order_by(Admission.admission_id)
    if current:
        q = q.where(Admission.discharge_date.is_(None))
    return db.scalars(q).all()


@app.post("/admissions", response_model=s.AdmissionOut, status_code=201, tags=["admissions"])
def admit(body: s.AdmissionIn, db: Session = Depends(get_db), _: User = Depends(front_desk)):
    return services.admit_patient(db, body.patient_id, body.ward_id, body.admit_date)


@app.post("/admissions/{admission_id}/discharge", tags=["admissions"])
def discharge(admission_id: int, body: s.DischargeIn, db: Session = Depends(get_db),
              _: User = Depends(front_desk)):
    services.discharge_patient(db, admission_id, body.discharge_date)
    return services.discharge_summary(db, admission_id)


# --------------------------------------------------------------------- reports
@app.get("/reports/dashboard", tags=["reports"])
def dashboard(db: Session = Depends(get_db), _: User = Depends(staff)):
    return services.dashboard_stats(db)


@app.get("/reports/revenue-by-department", tags=["reports"])
def revenue(db: Session = Depends(get_db), _: User = Depends(admin_only)):
    return services.revenue_by_department(db)
