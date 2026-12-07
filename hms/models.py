"""ORM models mirroring sql/mysql/01_schema.sql."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

APPOINTMENT_STATUSES = ("Booked", "In-Consultation", "Completed", "Cancelled")
LIVE_STATUSES = ("Booked", "In-Consultation")
PAYMENT_MODES = ("Cash", "Card", "UPI", "Insurance")
ROLES = ("admin", "doctor", "receptionist", "patient")
GENDERS = ("Male", "Female", "Other")

Money = Numeric(10, 2)


class Department(Base):
    __tablename__ = "Department"
    dept_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dept_name: Mapped[str] = mapped_column(String(100), unique=True)
    floor_no: Mapped[int] = mapped_column(Integer)
    doctors: Mapped[list[Doctor]] = relationship(back_populates="department")
    __table_args__ = (CheckConstraint("floor_no >= 0"),)


class Doctor(Base):
    __tablename__ = "Doctor"
    doctor_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    specialization: Mapped[str] = mapped_column(String(100))
    contact: Mapped[str] = mapped_column(String(20))
    consultation_fee: Mapped[Decimal] = mapped_column(Money, default=Decimal("500.00"))
    dept_id: Mapped[int] = mapped_column(ForeignKey("Department.dept_id"))
    department: Mapped[Department] = relationship(back_populates="doctors")
    __table_args__ = (CheckConstraint("consultation_fee >= 0"),)


class Patient(Base):
    __tablename__ = "Patient"
    patient_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    age: Mapped[int] = mapped_column(Integer)
    gender: Mapped[str] = mapped_column(Enum(*GENDERS, name="gender"))
    contact: Mapped[str] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())
    __table_args__ = (CheckConstraint("age BETWEEN 0 AND 130"),)


class Appointment(Base):
    __tablename__ = "Appointment"
    appointment_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("Patient.patient_id"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("Doctor.doctor_id"))
    appointment_date: Mapped[dt.date] = mapped_column(Date)
    time_slot: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(
        Enum(*APPOINTMENT_STATUSES, name="appointment_status"), default="Booked"
    )
    patient: Mapped[Patient] = relationship()
    doctor: Mapped[Doctor] = relationship()
    __table_args__ = (
        Index("idx_appt_doctor_date", "doctor_id", "appointment_date"),
        # Race-proof double-booking guard where partial indexes are supported.
        Index(
            "uq_live_slot",
            "doctor_id",
            "appointment_date",
            "time_slot",
            unique=True,
            sqlite_where=text("status IN ('Booked','In-Consultation')"),
            postgresql_where=text("status IN ('Booked','In-Consultation')"),
        ),
    )


class Treatment(Base):
    __tablename__ = "Treatment"
    treatment_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("Patient.patient_id"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("Doctor.doctor_id"))
    diagnosis: Mapped[str] = mapped_column(String(200))
    treatment_date: Mapped[dt.date] = mapped_column(Date)
    patient: Mapped[Patient] = relationship()
    doctor: Mapped[Doctor] = relationship()
    prescriptions: Mapped[list[Prescription]] = relationship(
        back_populates="treatment", cascade="all, delete-orphan"
    )


class Medicine(Base):
    __tablename__ = "Medicine"
    medicine_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    medicine_name: Mapped[str] = mapped_column(String(100), unique=True)
    price: Mapped[Decimal] = mapped_column(Money)
    __table_args__ = (CheckConstraint("price >= 0"),)


class Prescription(Base):
    __tablename__ = "Prescription"
    prescription_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    treatment_id: Mapped[int] = mapped_column(
        ForeignKey("Treatment.treatment_id", ondelete="CASCADE")
    )
    medicine_id: Mapped[int] = mapped_column(ForeignKey("Medicine.medicine_id"))
    quantity: Mapped[int] = mapped_column(Integer)
    treatment: Mapped[Treatment] = relationship(back_populates="prescriptions")
    medicine: Mapped[Medicine] = relationship()
    __table_args__ = (CheckConstraint("quantity > 0"),)


class Bill(Base):
    __tablename__ = "Bill"
    bill_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("Patient.patient_id"))
    treatment_id: Mapped[int] = mapped_column(ForeignKey("Treatment.treatment_id"), unique=True)
    consultation_fee: Mapped[Decimal] = mapped_column(Money)
    medicine_cost: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    payment_date: Mapped[dt.date | None] = mapped_column(Date)
    payment_mode: Mapped[str | None] = mapped_column(Enum(*PAYMENT_MODES, name="payment_mode"))
    treatment: Mapped[Treatment] = relationship()
    patient: Mapped[Patient] = relationship()

    @property
    def total_amount(self) -> Decimal:
        return Decimal(self.consultation_fee) + Decimal(self.medicine_cost)

    @property
    def is_paid(self) -> bool:
        return self.payment_date is not None


class Ward(Base):
    __tablename__ = "Ward"
    ward_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ward_name: Mapped[str] = mapped_column(String(50), unique=True)
    capacity: Mapped[int] = mapped_column(Integer)
    __table_args__ = (CheckConstraint("capacity > 0"),)


class Admission(Base):
    __tablename__ = "Admission"
    admission_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("Patient.patient_id"))
    ward_id: Mapped[int] = mapped_column(ForeignKey("Ward.ward_id"))
    admit_date: Mapped[dt.date] = mapped_column(Date)
    discharge_date: Mapped[dt.date | None] = mapped_column(Date)
    patient: Mapped[Patient] = relationship()
    ward: Mapped[Ward] = relationship()
    __table_args__ = (
        CheckConstraint("discharge_date IS NULL OR discharge_date >= admit_date"),
    )


class Nurse(Base):
    __tablename__ = "Nurse"
    nurse_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    contact: Mapped[str] = mapped_column(String(20))
    ward_id: Mapped[int] = mapped_column(ForeignKey("Ward.ward_id"))
    ward: Mapped[Ward] = relationship()


class User(Base):
    __tablename__ = "App_User"
    user_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(Enum(*ROLES, name="user_role"))
    doctor_id: Mapped[int | None] = mapped_column(ForeignKey("Doctor.doctor_id"))
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("Patient.patient_id"))
