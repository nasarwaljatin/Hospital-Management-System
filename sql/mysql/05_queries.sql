-- Queries from the CSE200 project (1-20) plus extended reporting queries.
USE hospital_db;

-- 1. Show all patients
SELECT * FROM Patient;

-- 2. List all doctors with their departments
SELECT d.name AS doctor_name, d.specialization, dep.dept_name
FROM Doctor d
JOIN Department dep ON d.dept_id = dep.dept_id;

-- 3. Appointments scheduled for a specific date
SELECT a.appointment_id, p.name AS patient, d.name AS doctor, a.time_slot
FROM Appointment a
JOIN Patient p ON a.patient_id = p.patient_id
JOIN Doctor d ON a.doctor_id = d.doctor_id
WHERE a.appointment_date = '2025-01-11';

-- 4. List treatments of a particular patient
SELECT t.treatment_id, t.diagnosis, t.treatment_date
FROM Treatment t
JOIN Patient p ON t.patient_id = p.patient_id
WHERE p.name = 'Anita Verma';

-- 5. Show all medicines with price greater than 50
SELECT * FROM Medicine 
WHERE price > 50;

-- 6. Show all patients admitted in ICU
SELECT p.name, a.admit_date, a.discharge_date
FROM Admission a
JOIN Patient p ON a.patient_id = p.patient_id
JOIN Ward w ON a.ward_id = w.ward_id
WHERE w.ward_name = 'ICU';

-- 7. List nurses assigned to each ward
SELECT n.name AS nurse_name, w.ward_name
FROM Nurse n
JOIN Ward w ON n.ward_id = w.ward_id;

-- 8. Count number of patients treated by each doctor
SELECT d.name AS doctor_name, COUNT(t.treatment_id) AS total_patients
FROM Doctor d
LEFT JOIN Treatment t ON d.doctor_id = t.doctor_id
GROUP BY d.name;

-- 9. Find total revenue generated (sum of all bills)
SELECT SUM(total_amount) AS total_revenue
FROM Bill;

-- 10. Find the patient with the highest bill amount
SELECT p.name, b.total_amount
FROM Bill b
JOIN Patient p ON b.patient_id = p.patient_id
ORDER BY b.total_amount DESC
LIMIT 1;

-- 11. Show patients who have NOT been admitted
SELECT p.name
FROM Patient p
LEFT JOIN Admission a ON p.patient_id = a.patient_id
WHERE a.patient_id IS NULL;

-- 12. List appointments for doctors in the Cardiology department
SELECT p.name AS patient, d.name AS doctor, a.appointment_date
FROM Appointment a
JOIN Doctor d ON a.doctor_id = d.doctor_id
JOIN Patient p ON a.patient_id = p.patient_id
JOIN Department dep ON d.dept_id = dep.dept_id
WHERE dep.dept_name = 'Cardiology';

-- 13. Count number of patients in each ward
SELECT w.ward_name, COUNT(a.patient_id) AS total_patients
FROM Ward w
LEFT JOIN Admission a ON w.ward_id = a.ward_id
GROUP BY w.ward_name;

-- 14. Show all prescriptions with medicine names
SELECT pr.prescription_id, m.medicine_name, pr.quantity
FROM Prescription pr
JOIN Medicine m ON pr.medicine_id = m.medicine_id;

-- 15. List diagnosis given by Dr. Arjun Mehta
SELECT t.diagnosis, t.treatment_date
FROM Treatment t
JOIN Doctor d ON t.doctor_id = d.doctor_id
WHERE d.name = 'Dr. Arjun Mehta';

-- 16. Show patient, diagnosis, prescribed medicine, and quantity
SELECT p.name AS patient, t.diagnosis, m.medicine_name, pr.quantity
FROM Prescription pr
JOIN Treatment t ON pr.treatment_id = t.treatment_id
JOIN Patient p ON t.patient_id = p.patient_id
JOIN Medicine m ON pr.medicine_id = m.medicine_id;

-- 17. Find average consultation fee of all bills
SELECT AVG(consultation_fee) AS avg_consultation_fee
FROM Bill;

-- 18. Show all doctors who treated more than 1 patient
SELECT d.name, COUNT(t.treatment_id) AS total_treated
FROM Doctor d
JOIN Treatment t ON d.doctor_id = t.doctor_id
GROUP BY d.name
HAVING COUNT(t.treatment_id) > 1;

-- 19. Find patients who have taken more than one appointment
SELECT p.name, COUNT(a.appointment_id) AS total_appointments
FROM Patient p
JOIN Appointment a ON p.patient_id = a.patient_id
GROUP BY p.name
HAVING COUNT(a.appointment_id) > 1;

-- 20. Get total medicine cost per treatment
SELECT t.treatment_id, p.name AS patient,
SUM(pr.quantity * m.price) AS total_medicine_cost
FROM Prescription pr
JOIN Treatment t ON pr.treatment_id = t.treatment_id
JOIN Patient p ON t.patient_id = p.patient_id
JOIN Medicine m ON pr.medicine_id = m.medicine_id
GROUP BY t.treatment_id, p.name;

-- =====================================================================
-- Extended queries (views, window functions, CTEs)
-- =====================================================================

-- 21. Current ward occupancy and free beds
SELECT * FROM v_ward_occupancy ORDER BY free_beds;

-- 22. Revenue by department
SELECT dep.dept_name, SUM(b.total_amount) AS revenue
FROM Bill b
JOIN Treatment t   ON t.treatment_id = b.treatment_id
JOIN Doctor d      ON d.doctor_id    = t.doctor_id
JOIN Department dep ON dep.dept_id   = d.dept_id
GROUP BY dep.dept_name
ORDER BY revenue DESC;

-- 23. Rank doctors by revenue inside their department (window function)
SELECT dep.dept_name, d.name AS doctor_name,
       SUM(b.total_amount) AS revenue,
       RANK() OVER (PARTITION BY dep.dept_name ORDER BY SUM(b.total_amount) DESC) AS dept_rank
FROM Bill b
JOIN Treatment t    ON t.treatment_id = b.treatment_id
JOIN Doctor d       ON d.doctor_id    = t.doctor_id
JOIN Department dep ON dep.dept_id    = d.dept_id
GROUP BY dep.dept_name, d.name;

-- 24. Running total of revenue by payment date
SELECT payment_date, total_amount,
       SUM(total_amount) OVER (ORDER BY payment_date, bill_id) AS running_revenue
FROM Bill
WHERE payment_date IS NOT NULL;

-- 25. Patients whose bill exceeds the average bill (CTE)
WITH avg_bill AS (SELECT AVG(total_amount) AS avg_amt FROM Bill)
SELECT p.name, b.total_amount
FROM Bill b
JOIN Patient p ON p.patient_id = b.patient_id
CROSS JOIN avg_bill
WHERE b.total_amount > avg_bill.avg_amt
ORDER BY b.total_amount DESC;

-- 26. Average length of stay per ward (discharged patients only)
SELECT w.ward_name, AVG(DATEDIFF(a.discharge_date, a.admit_date)) AS avg_stay_days
FROM Admission a
JOIN Ward w ON w.ward_id = a.ward_id
WHERE a.discharge_date IS NOT NULL
GROUP BY w.ward_name;

-- 27. Most prescribed medicine
SELECT m.medicine_name, SUM(pr.quantity) AS units
FROM Prescription pr
JOIN Medicine m ON m.medicine_id = pr.medicine_id
GROUP BY m.medicine_name
ORDER BY units DESC
LIMIT 1;

-- 28. Itemised invoice for bill 1
SELECT * FROM v_invoice_lines WHERE bill_id = 1;

-- 29. Payment mode split
SELECT payment_mode, COUNT(*) AS bills, SUM(total_amount) AS amount
FROM Bill
WHERE payment_mode IS NOT NULL
GROUP BY payment_mode;

-- 30. Book an appointment, then try to double-book the same slot (second call fails)
-- CALL sp_book_appointment(3, 1, '2025-03-01', '10:00 AM');
-- CALL sp_book_appointment(4, 1, '2025-03-01', '10:00 AM');  -- ERROR 1644: Doctor already has an appointment in this slot
