-- Sample data (from the CSE200 project). Bills are generated from the
-- prescriptions by sp_generate_bill in 04_procedures_triggers.sql, so
-- medicine_cost always matches what was actually prescribed.
USE hospital_db;

INSERT INTO Department (dept_name, floor_no) VALUES
('Cardiology', 2),
('Orthopedics', 3),
('Neurology', 4),
('Pediatrics', 1),
('General Medicine', 1);

INSERT INTO Doctor (name, specialization, contact, consultation_fee, dept_id) VALUES
('Dr. Arjun Mehta',  'Cardiologist',       '9876543210', 500, 1),
('Dr. Neha Sinha',   'Orthopedic Surgeon', '9988776655', 600, 2),
('Dr. Rakesh Rao',   'Neurologist',        '9123456789', 700, 3),
('Dr. Priya Sharma', 'Pediatrician',       '9090909090', 400, 4),
('Dr. Karan Kapoor', 'General Physician',  '9000000001', 300, 5);

INSERT INTO Patient (name, age, gender, contact, address) VALUES
('Rohan Shah',   45, 'Male',   '9001112222', 'Mumbai'),
('Anita Verma',  32, 'Female', '9003334444', 'Delhi'),
('Kunal Patil',  60, 'Male',   '9005556666', 'Pune'),
('Pooja Sen',    12, 'Female', '9007778888', 'Kolkata'),
('Vikram Singh', 28, 'Male',   '9009991111', 'Bangalore'),
('Sara Khan',    50, 'Female', '9012345678', 'Hyderabad');

INSERT INTO Appointment (patient_id, doctor_id, appointment_date, time_slot, status) VALUES
(1, 1, '2025-01-10', '10:00 AM', 'Completed'),
(2, 2, '2025-01-11', '11:00 AM', 'Completed'),
(3, 3, '2025-01-12', '02:00 PM', 'Completed'),
(4, 4, '2025-01-13', '12:00 PM', 'Completed'),
(5, 5, '2025-01-14', '03:00 PM', 'Completed'),
(6, 1, '2025-01-15', '01:00 PM', 'Completed'),
(2, 3, '2025-01-16', '04:00 PM', 'Completed'),
(5, 2, '2025-01-17', '09:00 AM', 'Completed');

INSERT INTO Treatment (patient_id, doctor_id, diagnosis, treatment_date) VALUES
(1, 1, 'High Blood Pressure', '2025-01-10'),
(2, 2, 'Knee Pain',           '2025-01-11'),
(3, 3, 'Migraine',            '2025-01-12'),
(4, 4, 'Flu & Cold',          '2025-01-13'),
(5, 5, 'General Checkup',     '2025-01-14'),
(6, 1, 'Chest Pain',          '2025-01-15'),
(2, 3, 'Nerve Compression',   '2025-01-16'),
(5, 2, 'Fracture',            '2025-01-17');

INSERT INTO Medicine (medicine_name, price) VALUES
('Paracetamol', 20),
('Aspirin', 30),
('Antibiotics', 100),
('Pain Relief Gel', 80),
('Cough Syrup', 60),
('Blood Pressure Tablet', 90),
('Vitamin Supplements', 150);

INSERT INTO Prescription (treatment_id, medicine_id, quantity) VALUES
(1, 6, 2),
(1, 7, 1),
(2, 4, 1),
(3, 1, 2),
(4, 5, 1),
(5, 7, 1),
(6, 6, 2),
(7, 3, 1),
(8, 4, 2);

INSERT INTO Ward (ward_name, capacity) VALUES
('General Ward', 20),
('ICU', 10),
('Emergency', 15),
('Private Room', 5);

INSERT INTO Admission (patient_id, ward_id, admit_date, discharge_date) VALUES
(1, 2, '2025-02-01', '2025-02-05'),
(3, 1, '2025-02-03', '2025-02-10'),
(4, 4, '2025-02-05', '2025-02-07'),
(6, 3, '2025-02-06', NULL);

INSERT INTO Nurse (name, contact, ward_id) VALUES
('Nurse Lata', '9001234567', 1),
('Nurse Riya', '9002345678', 2),
('Nurse John', '9003456789', 3),
('Nurse Amit', '9004567890', 4);
