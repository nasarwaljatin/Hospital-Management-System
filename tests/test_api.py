def test_login_rejects_bad_password(client):
    assert client.post("/auth/login", json={"username": "admin", "password": "nope"}).status_code == 401


def test_requires_token(client):
    assert client.get("/patients").status_code == 401
    assert client.get("/patients", headers={"Authorization": "Bearer junk.sig"}).status_code == 401


def test_reception_flow(client, reception):
    r = client.post("/patients", headers=reception,
                    json={"name": "Meera Iyer", "age": 41, "gender": "Female", "contact": "9876501234"})
    assert r.status_code == 201
    pid = r.json()["patient_id"]
    slots = client.get("/doctors/1/slots", params={"date": "2026-06-01"}, headers=reception).json()["available"]
    r = client.post("/appointments", headers=reception,
                    json={"patient_id": pid, "doctor_id": 1, "appointment_date": "2026-06-01", "time_slot": slots[0]})
    assert r.status_code == 201
    r = client.post("/appointments", headers=reception,
                    json={"patient_id": 2, "doctor_id": 1, "appointment_date": "2026-06-01", "time_slot": slots[0]})
    assert r.status_code == 409
    assert "already has an appointment" in r.json()["detail"]


def test_doctor_records_treatment_and_reception_bills(client, doctor, reception):
    t = client.post("/treatments", headers=doctor, json={"patient_id": 3, "diagnosis": "Palpitations"})
    assert t.status_code == 201
    tid = t.json()["treatment_id"]
    assert t.json()["doctor_id"] == 1
    assert client.post(f"/treatments/{tid}/prescriptions", headers=doctor,
                       json={"medicine_id": 6, "quantity": 2}).status_code == 201
    # Doctors cannot bill; reception can
    assert client.post(f"/treatments/{tid}/bill", headers=doctor).status_code == 403
    bill = client.post(f"/treatments/{tid}/bill", headers=reception).json()
    assert bill["total_amount"] == "680.00"
    paid = client.post(f"/bills/{bill['bill_id']}/pay", headers=reception, json={"payment_mode": "UPI"})
    assert paid.status_code == 200 and paid.json()["payment_mode"] == "UPI"
    assert client.post(f"/bills/{bill['bill_id']}/pay", headers=reception,
                       json={"payment_mode": "UPI"}).status_code == 409


def test_doctor_cannot_prescribe_on_others_treatment(client, doctor):
    # Treatment 2 belongs to Dr. Neha Sinha
    r = client.post("/treatments/2/prescriptions", headers=doctor, json={"medicine_id": 1, "quantity": 1})
    assert r.status_code == 403


def test_patient_sees_only_own_data(client, patient):
    assert client.get("/patients/1", headers=patient).status_code == 200
    assert client.get("/patients/2", headers=patient).status_code == 403
    assert client.get("/patients", headers=patient).status_code == 403
    bills = client.get("/bills", headers=patient).json()
    assert bills and all(b["patient_id"] == 1 for b in bills)
    assert client.get("/bills/2/invoice", headers=patient).status_code == 403
    r = client.post("/appointments", headers=patient,
                    json={"patient_id": 2, "doctor_id": 1, "appointment_date": "2026-07-01", "time_slot": "09:00 AM"})
    assert r.status_code == 403


def test_admission_capacity_via_api(client, reception):
    r = client.post("/admissions", headers=reception, json={"patient_id": 6, "ward_id": 1})
    assert r.status_code == 409
    r = client.post("/admissions/4/discharge", headers=reception, json={"discharge_date": "2025-02-08"})
    assert r.status_code == 200 and r.json()["length_of_stay_days"] == 2


def test_admin_only_report(client, admin, reception):
    assert client.get("/reports/revenue-by-department", headers=admin).status_code == 200
    assert client.get("/reports/revenue-by-department", headers=reception).status_code == 403


def test_index_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "Hospital Management System" in r.text
