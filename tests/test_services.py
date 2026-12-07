import datetime as dt
from decimal import Decimal

import pytest

from hms import services
from hms.models import Bill
from hms.services import DomainError

D = dt.date.fromisoformat


def test_seed_bills_match_prescriptions(db):
    # Treatment 1: 2 x BP tablet (90) + 1 x vitamins (150) = 330, fee 500
    bill = db.query(Bill).filter_by(treatment_id=1).one()
    assert bill.medicine_cost == Decimal("330.00")
    assert bill.total_amount == Decimal("830.00")
    assert bill.payment_mode == "UPI"


def test_double_booking_rejected_and_cancel_frees_slot(db):
    a = services.book_appointment(db, 3, 1, D("2026-03-01"), "10:00 AM")
    with pytest.raises(DomainError) as e:
        services.book_appointment(db, 4, 1, D("2026-03-01"), "10:00 AM")
    assert e.value.status == 409
    services.set_appointment_status(db, a.appointment_id, "Cancelled")
    b = services.book_appointment(db, 4, 1, D("2026-03-01"), "10:00 AM")
    assert b.status == "Booked"


def test_status_transitions(db):
    a = services.book_appointment(db, 3, 2, D("2026-03-02"), "09:00 AM")
    with pytest.raises(DomainError):
        services.set_appointment_status(db, a.appointment_id, "Completed")  # must consult first
    services.set_appointment_status(db, a.appointment_id, "In-Consultation")
    services.set_appointment_status(db, a.appointment_id, "Completed")
    with pytest.raises(DomainError):
        services.set_appointment_status(db, a.appointment_id, "Cancelled")  # final


def test_reschedule_conflict(db):
    services.book_appointment(db, 1, 3, D("2026-03-03"), "10:00 AM")
    b = services.book_appointment(db, 2, 3, D("2026-03-03"), "11:00 AM")
    with pytest.raises(DomainError):
        services.reschedule_appointment(db, b.appointment_id, D("2026-03-03"), "10:00 AM")
    moved = services.reschedule_appointment(db, b.appointment_id, D("2026-03-04"), "10:00 AM")
    assert moved.appointment_date == D("2026-03-04")


def test_available_slots(db):
    services.book_appointment(db, 1, 5, D("2026-04-01"), "09:00 AM")
    free = services.available_slots(db, 5, D("2026-04-01"), ["09:00 AM", "10:00 AM"])
    assert free == ["10:00 AM"]


def test_unpaid_bill_tracks_prescriptions_paid_bill_frozen(db):
    t = services.record_treatment(db, 2, 1, "Arrhythmia", D("2026-05-01"))
    bill = services.generate_bill(db, t.treatment_id)
    assert bill.total_amount == Decimal("500.00")
    p = services.add_prescription(db, t.treatment_id, 2, 3)  # 3 x aspirin (30)
    db.refresh(bill)
    assert bill.medicine_cost == Decimal("90.00")
    services.remove_prescription(db, p.prescription_id)
    db.refresh(bill)
    assert bill.medicine_cost == Decimal("0.00")
    services.add_prescription(db, t.treatment_id, 1, 1)
    services.pay_bill(db, bill.bill_id, "Cash", D("2026-05-02"))
    services.add_prescription(db, t.treatment_id, 3, 1)  # after payment: bill unchanged
    db.refresh(bill)
    assert bill.medicine_cost == Decimal("20.00")
    with pytest.raises(DomainError):
        services.pay_bill(db, bill.bill_id, "Cash")


def test_invoice_lines_sum_to_total(db):
    inv = services.invoice(db, 1)
    assert sum(line["line_total"] for line in inv["lines"]) == inv["total_amount"]


def test_admission_rules(db):
    # Patient 6 is still admitted in the seed data
    with pytest.raises(DomainError, match="already admitted"):
        services.admit_patient(db, 6, 1, D("2026-01-01"))
    # Private Room has capacity 5
    for pid in (1, 2, 3, 4, 5):
        services.admit_patient(db, pid, 4, D("2026-01-01"))
    from hms.models import Patient

    extra = Patient(name="New Person", age=30, gender="Other", contact="9999999999")
    db.add(extra)
    db.commit()
    with pytest.raises(DomainError, match="full capacity"):
        services.admit_patient(db, extra.patient_id, 4, D("2026-01-01"))


def test_discharge(db):
    with pytest.raises(DomainError):
        services.discharge_patient(db, 4, D("2025-01-01"))  # before admit date
    services.discharge_patient(db, 4, D("2025-02-09"))
    summary = services.discharge_summary(db, 4)
    assert summary["length_of_stay_days"] == 3
    with pytest.raises(DomainError):
        services.discharge_patient(db, 4, D("2025-02-10"))


def test_reports(db):
    occ = {w["ward_name"]: w for w in services.ward_occupancy(db)}
    assert occ["Emergency"]["occupied"] == 1
    rev = services.revenue_by_department(db)
    assert sum(r["revenue"] for r in rev) == services.dashboard_stats(db)["revenue"]
