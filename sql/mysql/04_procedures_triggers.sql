-- Business rules enforced inside the database:
--   * appointment conflict detection (one live booking per doctor/date/slot)
--   * ward capacity and "already admitted" checks on admission
--   * bills generated from prescriptions, kept in sync while unpaid
-- Run with the mysql CLI (uses DELIMITER).
USE hospital_db;

DELIMITER $$

-- ---------------------------------------------------------------------
-- Appointment conflict detection
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_appointment_before_insert $$
CREATE TRIGGER trg_appointment_before_insert
BEFORE INSERT ON Appointment
FOR EACH ROW
BEGIN
    IF NEW.status IN ('Booked','In-Consultation') AND EXISTS (
        SELECT 1 FROM Appointment
        WHERE doctor_id = NEW.doctor_id
          AND appointment_date = NEW.appointment_date
          AND time_slot = NEW.time_slot
          AND status IN ('Booked','In-Consultation')
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Doctor already has an appointment in this slot';
    END IF;
END $$

DROP TRIGGER IF EXISTS trg_appointment_before_update $$
CREATE TRIGGER trg_appointment_before_update
BEFORE UPDATE ON Appointment
FOR EACH ROW
BEGIN
    IF NEW.status IN ('Booked','In-Consultation') AND EXISTS (
        SELECT 1 FROM Appointment
        WHERE appointment_id <> NEW.appointment_id
          AND doctor_id = NEW.doctor_id
          AND appointment_date = NEW.appointment_date
          AND time_slot = NEW.time_slot
          AND status IN ('Booked','In-Consultation')
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Doctor already has an appointment in this slot';
    END IF;
    -- Completed / Cancelled are final states
    IF OLD.status IN ('Completed','Cancelled') AND NEW.status <> OLD.status THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Completed or cancelled appointments cannot change status';
    END IF;
END $$

-- ---------------------------------------------------------------------
-- Admission: capacity + single open admission per patient
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_admission_before_insert $$
CREATE TRIGGER trg_admission_before_insert
BEFORE INSERT ON Admission
FOR EACH ROW
BEGIN
    DECLARE v_capacity INT;
    DECLARE v_occupied INT;

    IF NEW.discharge_date IS NULL THEN
        IF EXISTS (SELECT 1 FROM Admission
                   WHERE patient_id = NEW.patient_id AND discharge_date IS NULL) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Patient is already admitted';
        END IF;

        SELECT capacity INTO v_capacity FROM Ward WHERE ward_id = NEW.ward_id;
        SELECT COUNT(*) INTO v_occupied FROM Admission
        WHERE ward_id = NEW.ward_id AND discharge_date IS NULL;

        IF v_occupied >= v_capacity THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Ward is at full capacity';
        END IF;
    END IF;
END $$

-- ---------------------------------------------------------------------
-- Keep unpaid bills in sync with prescriptions
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_refresh_bill $$
CREATE PROCEDURE sp_refresh_bill(IN p_treatment_id INT)
BEGIN
    UPDATE Bill b
    JOIN v_treatment_medicine_cost c ON c.treatment_id = b.treatment_id
    SET b.medicine_cost = c.medicine_cost
    WHERE b.treatment_id = p_treatment_id
      AND b.payment_date IS NULL;
END $$

DROP TRIGGER IF EXISTS trg_prescription_after_insert $$
CREATE TRIGGER trg_prescription_after_insert
AFTER INSERT ON Prescription FOR EACH ROW
BEGIN
    CALL sp_refresh_bill(NEW.treatment_id);
END $$

DROP TRIGGER IF EXISTS trg_prescription_after_update $$
CREATE TRIGGER trg_prescription_after_update
AFTER UPDATE ON Prescription FOR EACH ROW
BEGIN
    CALL sp_refresh_bill(NEW.treatment_id);
    IF OLD.treatment_id <> NEW.treatment_id THEN
        CALL sp_refresh_bill(OLD.treatment_id);
    END IF;
END $$

DROP TRIGGER IF EXISTS trg_prescription_after_delete $$
CREATE TRIGGER trg_prescription_after_delete
AFTER DELETE ON Prescription FOR EACH ROW
BEGIN
    CALL sp_refresh_bill(OLD.treatment_id);
END $$

-- ---------------------------------------------------------------------
-- Stored procedures used by the front desk
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_book_appointment $$
CREATE PROCEDURE sp_book_appointment(
    IN p_patient_id INT, IN p_doctor_id INT, IN p_date DATE, IN p_slot VARCHAR(20))
BEGIN
    INSERT INTO Appointment (patient_id, doctor_id, appointment_date, time_slot)
    VALUES (p_patient_id, p_doctor_id, p_date, p_slot);
    SELECT LAST_INSERT_ID() AS appointment_id;
END $$

DROP PROCEDURE IF EXISTS sp_admit_patient $$
CREATE PROCEDURE sp_admit_patient(IN p_patient_id INT, IN p_ward_id INT, IN p_date DATE)
BEGIN
    INSERT INTO Admission (patient_id, ward_id, admit_date)
    VALUES (p_patient_id, p_ward_id, p_date);
    SELECT LAST_INSERT_ID() AS admission_id;
END $$

DROP PROCEDURE IF EXISTS sp_discharge_patient $$
CREATE PROCEDURE sp_discharge_patient(IN p_admission_id INT, IN p_date DATE)
BEGIN
    DECLARE v_admit DATE;
    SELECT admit_date INTO v_admit FROM Admission
    WHERE admission_id = p_admission_id AND discharge_date IS NULL;

    IF v_admit IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No open admission with this id';
    END IF;
    IF p_date < v_admit THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Discharge date is before admit date';
    END IF;

    UPDATE Admission SET discharge_date = p_date WHERE admission_id = p_admission_id;
END $$

-- Creates (or refreshes) the bill for a treatment: doctor's fee + prescribed medicines.
DROP PROCEDURE IF EXISTS sp_generate_bill $$
CREATE PROCEDURE sp_generate_bill(IN p_treatment_id INT)
BEGIN
    DECLARE v_patient INT;
    DECLARE v_fee DECIMAL(10,2);
    DECLARE v_med DECIMAL(10,2);

    SELECT t.patient_id, d.consultation_fee INTO v_patient, v_fee
    FROM Treatment t JOIN Doctor d ON d.doctor_id = t.doctor_id
    WHERE t.treatment_id = p_treatment_id;

    IF v_patient IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Unknown treatment';
    END IF;

    SELECT medicine_cost INTO v_med FROM v_treatment_medicine_cost
    WHERE treatment_id = p_treatment_id;

    INSERT INTO Bill (patient_id, treatment_id, consultation_fee, medicine_cost)
    VALUES (v_patient, p_treatment_id, v_fee, v_med)
    ON DUPLICATE KEY UPDATE
        medicine_cost = IF(payment_date IS NULL, VALUES(medicine_cost), medicine_cost);

    SELECT * FROM Bill WHERE treatment_id = p_treatment_id;
END $$

DROP PROCEDURE IF EXISTS sp_pay_bill $$
CREATE PROCEDURE sp_pay_bill(IN p_bill_id INT, IN p_mode VARCHAR(20), IN p_date DATE)
BEGIN
    IF NOT EXISTS (SELECT 1 FROM Bill WHERE bill_id = p_bill_id AND payment_date IS NULL) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bill not found or already paid';
    END IF;
    UPDATE Bill SET payment_mode = p_mode, payment_date = p_date WHERE bill_id = p_bill_id;
END $$

DELIMITER ;

-- Generate and settle the sample bills (same payment modes as the original project)
CALL sp_generate_bill(1); CALL sp_pay_bill(1, 'UPI',  '2025-01-10');
CALL sp_generate_bill(2); CALL sp_pay_bill(2, 'Card', '2025-01-11');
CALL sp_generate_bill(3); CALL sp_pay_bill(3, 'Cash', '2025-01-12');
CALL sp_generate_bill(4); CALL sp_pay_bill(4, 'UPI',  '2025-01-13');
CALL sp_generate_bill(5); CALL sp_pay_bill(5, 'Cash', '2025-01-14');
CALL sp_generate_bill(6); CALL sp_pay_bill(6, 'UPI',  '2025-01-15');
CALL sp_generate_bill(7); CALL sp_pay_bill(7, 'Card', '2025-01-16');
CALL sp_generate_bill(8); CALL sp_pay_bill(8, 'UPI',  '2025-01-17');
