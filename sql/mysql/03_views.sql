-- Reporting views
USE hospital_db;

-- Doctor roster with department and floor
CREATE OR REPLACE VIEW v_doctor_roster AS
SELECT d.doctor_id, d.name AS doctor_name, d.specialization,
       dep.dept_name, dep.floor_no, d.consultation_fee
FROM Doctor d
JOIN Department dep ON dep.dept_id = d.dept_id;

-- Upcoming (live) appointments
CREATE OR REPLACE VIEW v_upcoming_appointments AS
SELECT a.appointment_id, a.appointment_date, a.time_slot, a.status,
       p.patient_id, p.name AS patient_name,
       d.doctor_id, d.name AS doctor_name
FROM Appointment a
JOIN Patient p ON p.patient_id = a.patient_id
JOIN Doctor  d ON d.doctor_id  = a.doctor_id
WHERE a.status IN ('Booked','In-Consultation')
  AND a.appointment_date >= CURRENT_DATE;

-- Current ward occupancy (patients not yet discharged)
CREATE OR REPLACE VIEW v_ward_occupancy AS
SELECT w.ward_id, w.ward_name, w.capacity,
       COUNT(a.admission_id)              AS occupied,
       w.capacity - COUNT(a.admission_id) AS free_beds
FROM Ward w
LEFT JOIN Admission a ON a.ward_id = w.ward_id AND a.discharge_date IS NULL
GROUP BY w.ward_id, w.ward_name, w.capacity;

-- Medicine cost actually prescribed per treatment
CREATE OR REPLACE VIEW v_treatment_medicine_cost AS
SELECT t.treatment_id, t.patient_id, t.doctor_id,
       COALESCE(SUM(pr.quantity * m.price), 0) AS medicine_cost
FROM Treatment t
LEFT JOIN Prescription pr ON pr.treatment_id = t.treatment_id
LEFT JOIN Medicine m      ON m.medicine_id   = pr.medicine_id
GROUP BY t.treatment_id, t.patient_id, t.doctor_id;

-- Itemised invoice lines (consultation + each medicine)
CREATE OR REPLACE VIEW v_invoice_lines AS
SELECT b.bill_id, 'Consultation' AS item, 1 AS quantity,
       b.consultation_fee AS unit_price, b.consultation_fee AS line_total
FROM Bill b
UNION ALL
SELECT b.bill_id, m.medicine_name, pr.quantity, m.price, pr.quantity * m.price
FROM Bill b
JOIN Prescription pr ON pr.treatment_id = b.treatment_id
JOIN Medicine m      ON m.medicine_id   = pr.medicine_id;

-- Monthly revenue ledger
CREATE OR REPLACE VIEW v_monthly_revenue AS
SELECT DATE_FORMAT(payment_date, '%Y-%m') AS month,
       COUNT(*)                            AS bills_paid,
       SUM(total_amount)                   AS revenue
FROM Bill
WHERE payment_date IS NOT NULL
GROUP BY DATE_FORMAT(payment_date, '%Y-%m');
