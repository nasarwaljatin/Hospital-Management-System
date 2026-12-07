# 🏥 Hospital Management System

A hospital administration and patient records system for clinical workflows: patient registration, doctor rosters, appointment booking with conflict detection, treatments and prescriptions, itemised billing, and ward admissions. Access is controlled by role.

It has two layers:

1. **A MySQL 8 database** (`sql/mysql/`). This is the CSE200 end-semester schema ([docs/PROJECT-CSE200.docx](docs/PROJECT-CSE200.docx)), extended with constraints, views, triggers, stored procedures and database-level roles.
2. **A FastAPI application** (`hms/`) with token auth and RBAC, plus a small web dashboard. It runs on SQLite with no setup, or on MySQL by changing one environment variable.

---

## 📌 Features & Functional Modules

- **Patient management**: registration, profile updates, search, and full medical history (treatments, prescriptions, admissions).
- **Doctor & department roster**: doctors by department and floor, consultation fees.
- **Appointment booking engine**: free-slot lookup, real-time **double-booking prevention**, rescheduling, and a status workflow `Booked → In-Consultation → Completed`. Live appointments can also move to `Cancelled`; a cancelled slot frees up for rebooking.
- **Treatments & prescriptions**: doctors record diagnoses and prescribe medicines, only on their own treatments.
- **Billing & invoices**: a bill is the doctor's consultation fee plus the cost of the prescribed medicines. Unpaid bills update automatically when prescriptions change; paid bills are frozen. Itemised invoice lines; payment by Cash, Card, UPI or Insurance.
- **Ward admissions**: capacity enforcement, one open admission per patient, discharge with a summary and length of stay.
- **Reports**: dashboard KPIs, ward occupancy, revenue by department, and monthly revenue (SQL view).
- **Role-based access control**:

| Role | Can do |
|---|---|
| `admin` | Everything, including adding doctors and revenue reports |
| `receptionist` | Register/update patients, book/reschedule/cancel, admit/discharge, generate and settle bills |
| `doctor` | See own appointments, update their status, record treatments, prescribe |
| `patient` | See own profile, history, appointments and bills; book or cancel own appointments |

---

## 🗂️ Project structure

```
sql/mysql/
  01_schema.sql               11 tables + App_User, keys, CHECK/UNIQUE constraints, indexes
  02_seed.sql                 sample data from the CSE200 project
  03_views.sql                roster, upcoming appointments, ward occupancy, invoice lines, monthly revenue
  04_procedures_triggers.sql  conflict detection, capacity checks, bill generation/payment
  05_queries.sql              the 20 original queries + 10 advanced ones (CTEs, window functions)
  06_rbac.sql                 MySQL roles: hms_admin, hms_doctor, hms_receptionist, hms_reporting
hms/
  models.py     SQLAlchemy models mirroring the SQL schema
  services.py   business rules (same guarantees as the triggers, so they also hold on SQLite)
  security.py   PBKDF2 password hashing, HMAC-signed bearer tokens, role checks
  main.py       REST API
  seed.py       sample data + demo accounts
static/index.html   web dashboard
tests/              pytest suite (services + API + RBAC)
docs/               original CSE200 project report
```

---

## 🚀 Running the app

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
uvicorn hms.main:app --reload
```

Open <http://127.0.0.1:8000> for the dashboard and <http://127.0.0.1:8000/docs> for interactive API docs. On first start the database (`hms.db`) is created and seeded.

Demo accounts (local use only; change them before any real deployment):

| Username | Password | Role |
|---|---|---|
| `admin` | `admin123` | admin |
| `reception` | `reception123` | receptionist |
| `dr.mehta` | `doctor123` | doctor (Dr. Arjun Mehta) |
| `rohan` | `patient123` | patient (Rohan Shah) |

### Configuration

| Variable | Default | Meaning |
|---|---|---|
| `HMS_DATABASE_URL` | `sqlite:///./hms.db` | e.g. `mysql+pymysql://user:pass@localhost/hospital_db` |
| `HMS_SECRET_KEY` | random per process | key that signs login tokens; set it so tokens survive restarts |
| `HMS_TOKEN_TTL` | `28800` | token lifetime in seconds |
| `HMS_SEED` | `1` | seed sample data on an empty database |

### API example

```bash
TOKEN=$(curl -s -X POST localhost:8000/auth/login -H "Content-Type: application/json" \
  -d '{"username":"reception","password":"reception123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl -s "localhost:8000/doctors/1/slots?date=2026-06-01" -H "Authorization: Bearer $TOKEN"
curl -s -X POST localhost:8000/appointments -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"patient_id":2,"doctor_id":1,"appointment_date":"2026-06-01","time_slot":"10:00 AM"}'
```

---

## 🗄️ Using the MySQL scripts

```bash
for f in sql/mysql/0*.sql; do mysql -u root -p < "$f"; done
```

The triggers enforce the rules inside MySQL itself:

```sql
CALL sp_book_appointment(3, 1, '2025-03-01', '10:00 AM');
CALL sp_book_appointment(4, 1, '2025-03-01', '10:00 AM');
-- ERROR 1644 (45000): Doctor already has an appointment in this slot

CALL sp_generate_bill(5);            -- fee + prescribed medicines
SELECT * FROM v_invoice_lines WHERE bill_id = 5;
SELECT * FROM v_ward_occupancy;
```

Changes from the original coursework schema:
- `NOT NULL`, `CHECK` and `UNIQUE` constraints; `ENUM`s for gender, appointment status and payment mode.
- `Doctor.consultation_fee`: bills take the fee from the doctor instead of entering it by hand.
- `Bill.total_amount` is a generated column, and `Bill.treatment_id` is unique (one bill per treatment).
- Sample bills are generated from the prescriptions. In the original data, `medicine_cost` did not always match what was prescribed.

---

## 🧪 Tests

```bash
pip install -r requirements-dev.txt
ruff check .
pytest -q
```

CI runs the Python tests. It also loads every SQL script into a real MySQL 8 container and checks the triggers there.

## 🛠️ Tech Stack
- **Database**: MySQL 8 (scripts, triggers, procedures, roles) · SQLite for local/dev
- **Backend**: Python, FastAPI, SQLAlchemy 2, Pydantic 2
- **Frontend**: vanilla HTML/CSS/JS dashboard
- **Quality**: pytest, ruff, GitHub Actions
