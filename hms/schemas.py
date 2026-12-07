"""Request/response models."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class DepartmentOut(ORM):
    dept_id: int
    dept_name: str
    floor_no: int


class DoctorIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    specialization: str = Field(min_length=2, max_length=100)
    contact: str = Field(min_length=6, max_length=20)
    consultation_fee: Decimal = Field(ge=0, default=Decimal("500"))
    dept_id: int


class DoctorOut(ORM):
    doctor_id: int
    name: str
    specialization: str
    contact: str
    consultation_fee: Decimal
    dept_id: int


class PatientIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    age: int = Field(ge=0, le=130)
    gender: Literal["Male", "Female", "Other"]
    contact: str = Field(min_length=6, max_length=20)
    address: str | None = Field(default=None, max_length=200)


class PatientUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    age: int | None = Field(default=None, ge=0, le=130)
    contact: str | None = Field(default=None, min_length=6, max_length=20)
    address: str | None = Field(default=None, max_length=200)


class PatientOut(ORM):
    patient_id: int
    name: str
    age: int
    gender: str
    contact: str
    address: str | None


class AppointmentIn(BaseModel):
    patient_id: int
    doctor_id: int
    appointment_date: dt.date
    time_slot: str = Field(min_length=3, max_length=20)


class AppointmentStatusIn(BaseModel):
    status: Literal["Booked", "In-Consultation", "Completed", "Cancelled"]


class RescheduleIn(BaseModel):
    appointment_date: dt.date
    time_slot: str = Field(min_length=3, max_length=20)


class AppointmentOut(ORM):
    appointment_id: int
    patient_id: int
    doctor_id: int
    appointment_date: dt.date
    time_slot: str
    status: str


class TreatmentIn(BaseModel):
    patient_id: int
    doctor_id: int | None = None  # doctors default to themselves
    diagnosis: str = Field(min_length=2, max_length=200)
    treatment_date: dt.date = Field(default_factory=dt.date.today)


class TreatmentOut(ORM):
    treatment_id: int
    patient_id: int
    doctor_id: int
    diagnosis: str
    treatment_date: dt.date


class PrescriptionIn(BaseModel):
    medicine_id: int
    quantity: int = Field(gt=0)


class PrescriptionOut(ORM):
    prescription_id: int
    treatment_id: int
    medicine_id: int
    quantity: int


class MedicineOut(ORM):
    medicine_id: int
    medicine_name: str
    price: Decimal


class BillOut(ORM):
    bill_id: int
    patient_id: int
    treatment_id: int
    consultation_fee: Decimal
    medicine_cost: Decimal
    total_amount: Decimal
    payment_date: dt.date | None
    payment_mode: str | None


class PaymentIn(BaseModel):
    payment_mode: Literal["Cash", "Card", "UPI", "Insurance"]
    payment_date: dt.date | None = None


class WardOut(ORM):
    ward_id: int
    ward_name: str
    capacity: int


class AdmissionIn(BaseModel):
    patient_id: int
    ward_id: int
    admit_date: dt.date = Field(default_factory=dt.date.today)


class DischargeIn(BaseModel):
    discharge_date: dt.date = Field(default_factory=dt.date.today)


class AdmissionOut(ORM):
    admission_id: int
    patient_id: int
    ward_id: int
    admit_date: dt.date
    discharge_date: dt.date | None
