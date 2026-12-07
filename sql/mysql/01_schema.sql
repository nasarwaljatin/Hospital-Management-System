-- =====================================================================
-- Hospital Management System - MySQL 8.0 schema
-- Based on the CSE200 end-semester project (docs/PROJECT-CSE200.docx),
-- extended with NOT NULL / CHECK / UNIQUE constraints, appointment
-- status tracking, itemised bills and application users (RBAC).
-- =====================================================================

DROP DATABASE IF EXISTS hospital_db;
CREATE DATABASE hospital_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE hospital_db;

-- 1) DEPARTMENT
CREATE TABLE Department (
    dept_id     INT PRIMARY KEY AUTO_INCREMENT,
    dept_name   VARCHAR(100) NOT NULL UNIQUE,
    floor_no    INT NOT NULL CHECK (floor_no >= 0)
);

-- 2) DOCTOR
CREATE TABLE Doctor (
    doctor_id        INT PRIMARY KEY AUTO_INCREMENT,
    name             VARCHAR(100) NOT NULL,
    specialization   VARCHAR(100) NOT NULL,
    contact          VARCHAR(20)  NOT NULL,
    consultation_fee DECIMAL(10,2) NOT NULL DEFAULT 500.00 CHECK (consultation_fee >= 0),
    dept_id          INT NOT NULL,
    FOREIGN KEY (dept_id) REFERENCES Department(dept_id)
);

-- 3) PATIENT
CREATE TABLE Patient (
    patient_id  INT PRIMARY KEY AUTO_INCREMENT,
    name        VARCHAR(100) NOT NULL,
    age         INT NOT NULL CHECK (age BETWEEN 0 AND 130),
    gender      ENUM('Male','Female','Other') NOT NULL,
    contact     VARCHAR(20) NOT NULL,
    address     VARCHAR(200),
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 4) APPOINTMENT
--    A doctor can hold only one live appointment per (date, slot).
CREATE TABLE Appointment (
    appointment_id   INT PRIMARY KEY AUTO_INCREMENT,
    patient_id       INT NOT NULL,
    doctor_id        INT NOT NULL,
    appointment_date DATE NOT NULL,
    time_slot        VARCHAR(20) NOT NULL,
    status           ENUM('Booked','In-Consultation','Completed','Cancelled') NOT NULL DEFAULT 'Booked',
    FOREIGN KEY (patient_id) REFERENCES Patient(patient_id),
    FOREIGN KEY (doctor_id)  REFERENCES Doctor(doctor_id),
    INDEX idx_appt_doctor_date (doctor_id, appointment_date)
);

-- 5) TREATMENT
CREATE TABLE Treatment (
    treatment_id   INT PRIMARY KEY AUTO_INCREMENT,
    patient_id     INT NOT NULL,
    doctor_id      INT NOT NULL,
    diagnosis      VARCHAR(200) NOT NULL,
    treatment_date DATE NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES Patient(patient_id),
    FOREIGN KEY (doctor_id)  REFERENCES Doctor(doctor_id)
);

-- 6) MEDICINE
CREATE TABLE Medicine (
    medicine_id   INT PRIMARY KEY AUTO_INCREMENT,
    medicine_name VARCHAR(100) NOT NULL UNIQUE,
    price         DECIMAL(10,2) NOT NULL CHECK (price >= 0)
);

-- 7) PRESCRIPTION
CREATE TABLE Prescription (
    prescription_id INT PRIMARY KEY AUTO_INCREMENT,
    treatment_id    INT NOT NULL,
    medicine_id     INT NOT NULL,
    quantity        INT NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (treatment_id) REFERENCES Treatment(treatment_id) ON DELETE CASCADE,
    FOREIGN KEY (medicine_id)  REFERENCES Medicine(medicine_id)
);

-- 8) BILL  (one bill per treatment; total is always fee + medicine cost)
CREATE TABLE Bill (
    bill_id          INT PRIMARY KEY AUTO_INCREMENT,
    patient_id       INT NOT NULL,
    treatment_id     INT NOT NULL UNIQUE,
    consultation_fee DECIMAL(10,2) NOT NULL CHECK (consultation_fee >= 0),
    medicine_cost    DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (medicine_cost >= 0),
    total_amount     DECIMAL(10,2) AS (consultation_fee + medicine_cost) STORED,
    payment_date     DATE,
    payment_mode     ENUM('Cash','Card','UPI','Insurance'),
    FOREIGN KEY (patient_id)   REFERENCES Patient(patient_id),
    FOREIGN KEY (treatment_id) REFERENCES Treatment(treatment_id)
);

-- 9) WARD
CREATE TABLE Ward (
    ward_id   INT PRIMARY KEY AUTO_INCREMENT,
    ward_name VARCHAR(50) NOT NULL UNIQUE,
    capacity  INT NOT NULL CHECK (capacity > 0)
);

-- 10) ADMISSION
CREATE TABLE Admission (
    admission_id   INT PRIMARY KEY AUTO_INCREMENT,
    patient_id     INT NOT NULL,
    ward_id        INT NOT NULL,
    admit_date     DATE NOT NULL,
    discharge_date DATE,
    FOREIGN KEY (patient_id) REFERENCES Patient(patient_id),
    FOREIGN KEY (ward_id)    REFERENCES Ward(ward_id),
    CHECK (discharge_date IS NULL OR discharge_date >= admit_date)
);

-- 11) NURSE
CREATE TABLE Nurse (
    nurse_id INT PRIMARY KEY AUTO_INCREMENT,
    name     VARCHAR(100) NOT NULL,
    contact  VARCHAR(20) NOT NULL,
    ward_id  INT NOT NULL,
    FOREIGN KEY (ward_id) REFERENCES Ward(ward_id)
);

-- 12) APP_USER  (application-level RBAC; see 06_rbac.sql for DB-level roles)
CREATE TABLE App_User (
    user_id       INT PRIMARY KEY AUTO_INCREMENT,
    username      VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('admin','doctor','receptionist','patient') NOT NULL,
    doctor_id     INT NULL,
    patient_id    INT NULL,
    FOREIGN KEY (doctor_id)  REFERENCES Doctor(doctor_id),
    FOREIGN KEY (patient_id) REFERENCES Patient(patient_id)
);
