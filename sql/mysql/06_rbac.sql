-- Database-level role-based access control (MySQL 8.0 roles).
-- Change the passwords before using this anywhere real.
USE hospital_db;

DROP ROLE IF EXISTS hms_admin, hms_doctor, hms_receptionist, hms_reporting;
CREATE ROLE hms_admin, hms_doctor, hms_receptionist, hms_reporting;

-- Administrators: everything in the schema
GRANT ALL PRIVILEGES ON hospital_db.* TO hms_admin;

-- Doctors: read patients/appointments, record treatments and prescriptions
GRANT SELECT ON hospital_db.Patient      TO hms_doctor;
GRANT SELECT ON hospital_db.Medicine     TO hms_doctor;
GRANT SELECT, UPDATE (status) ON hospital_db.Appointment TO hms_doctor;
GRANT SELECT, INSERT ON hospital_db.Treatment    TO hms_doctor;
GRANT SELECT, INSERT, UPDATE, DELETE ON hospital_db.Prescription TO hms_doctor;
GRANT SELECT ON hospital_db.v_doctor_roster TO hms_doctor;
GRANT SELECT ON hospital_db.v_upcoming_appointments TO hms_doctor;

-- Reception: registration, booking, admissions, billing
GRANT SELECT, INSERT, UPDATE ON hospital_db.Patient     TO hms_receptionist;
GRANT SELECT, INSERT, UPDATE ON hospital_db.Appointment TO hms_receptionist;
GRANT SELECT, INSERT, UPDATE ON hospital_db.Admission   TO hms_receptionist;
GRANT SELECT ON hospital_db.Doctor     TO hms_receptionist;
GRANT SELECT ON hospital_db.Department TO hms_receptionist;
GRANT SELECT ON hospital_db.Ward       TO hms_receptionist;
GRANT SELECT ON hospital_db.Bill       TO hms_receptionist;
GRANT SELECT ON hospital_db.v_ward_occupancy        TO hms_receptionist;
GRANT SELECT ON hospital_db.v_upcoming_appointments TO hms_receptionist;
GRANT SELECT ON hospital_db.v_invoice_lines         TO hms_receptionist;
GRANT EXECUTE ON PROCEDURE hospital_db.sp_book_appointment  TO hms_receptionist;
GRANT EXECUTE ON PROCEDURE hospital_db.sp_admit_patient     TO hms_receptionist;
GRANT EXECUTE ON PROCEDURE hospital_db.sp_discharge_patient TO hms_receptionist;
GRANT EXECUTE ON PROCEDURE hospital_db.sp_generate_bill     TO hms_receptionist;
GRANT EXECUTE ON PROCEDURE hospital_db.sp_pay_bill          TO hms_receptionist;

-- Reporting / analytics: read-only views
GRANT SELECT ON hospital_db.v_monthly_revenue          TO hms_reporting;
GRANT SELECT ON hospital_db.v_ward_occupancy           TO hms_reporting;
GRANT SELECT ON hospital_db.v_treatment_medicine_cost  TO hms_reporting;

-- Example accounts
DROP USER IF EXISTS 'hms_admin_user'@'%', 'hms_doctor_user'@'%', 'hms_frontdesk'@'%';
CREATE USER 'hms_admin_user'@'%' IDENTIFIED BY 'change-me-admin';
CREATE USER 'hms_doctor_user'@'%' IDENTIFIED BY 'change-me-doctor';
CREATE USER 'hms_frontdesk'@'%'  IDENTIFIED BY 'change-me-frontdesk';

GRANT hms_admin        TO 'hms_admin_user'@'%';
GRANT hms_doctor       TO 'hms_doctor_user'@'%';
GRANT hms_receptionist TO 'hms_frontdesk'@'%';

SET DEFAULT ROLE ALL TO 'hms_admin_user'@'%', 'hms_doctor_user'@'%', 'hms_frontdesk'@'%';
