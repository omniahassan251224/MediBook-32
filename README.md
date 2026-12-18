# MediBook-32 — Clinic Appointment System

IS434 Service-Oriented Architecture project: **one JSP/Servlet web app** (Apache Tomcat 10) acting as the
UI and API gateway, **five Flask microservices** (ports 5001–5005) and **one MySQL 8.0 database**
(`clinic_system`).

**Approach:** the official one — `mysql-connector-python` with hand-written, parameterized SQL
(`cursor.execute(sql, params)`). No ORM, no SQLAlchemy, no Flask-RESTful. Each service owns its own
tables and reaches other services only through their HTTP APIs (never their tables).

---

## Team members and ownership (Team 32)

| Name | Student ID | Main ownership |
|---|---|---|
| Omnia Hassan Sayed | 20231027 | Initial repository & `database/` (`schema.sql`, `sample_data.sql`, `create_user.sql`), **Doctor & Schedule Service**, **Patient Service** (register, login, profile, visits), Appointment booking flow, Patient `GET /api/patients/{id}/appointments`, F1 appointment date filter |
| Rawan Khaled Atia | 20231062 | **Notification Service** + its Postman collection, web app base (Maven project, `ApiClient`, `Config`, `AuthFilter`, `LoginServlet`, `RegisterServlet`, `LogoutServlet`, `login.jsp`, `register.jsp`, CSS), booking compensation hardening |
| Nima Galal Abdelrahman | 20220742 | **Billing Service** (plans, quote, invoices, invoice cancel), initial Appointment service, `myappointments.jsp`, `MyAppointmentsServlet`, `CancelServlet` |
| Abdalla Ayman El Sayed | 20230226 | `book.jsp`, `confirmation.jsp`, `QuoteServlet`, `BookServlet`, unified Postman collection (`postman/medibook-32.postman_collection.json`), `127.0.0.1` service URLs |
| Abd El Rahman Saber | 20230208 | Appointment `cancel` and `complete` flows, Billing invoice cancel endpoint, F1 **Doctor Dashboard** (`doctor.jsp`, `DoctorDashboardServlet`), `error.jsp`, `ApiClient` helpers |
| Mohamed Kamal | 20230349 | Doctor browsing pages (`DoctorServlet`, `SlotServlet`, `index.jsp`, `slots.jsp`), Appointment `GET` endpoints, **F2 Reschedule** (service + web UI + Postman), **README, final documentation & demo** |

### Phase 3 task division

| # | Task | Owner |
|---|---|---|
| 1 | Compensation & 503 handling in `book` | Rawan Khaled Atia |
| 2 | Cancel & Complete in Appointment | Abd El Rahman Saber |
| 3 | Patient `GET /{id}/appointments` + Appointment `GET /api/appointments?doctor_id=&date=` | Omnia Hassan Sayed |
| 4 | `myappointments.jsp`, `MyAppointmentsServlet`, `CancelServlet` | Nima Galal Abdelrahman |
| 5 | `doctor.jsp`, `DoctorDashboardServlet` (F1), `error.jsp` | Abd El Rahman Saber |
| 6 | README, F2 Reschedule, Full Documentation & Final Demo | Mohamed Kamal |

---

## Team parameters (T = 32)

| Parameter | Formula | Value |
|---|---|---|
| Clinic name | `MediBook-T` | **MediBook-32** |
| Booking fee (never covered by insurance) | `20 + T` | **52.00 EGP** |
| Loyalty threshold (completed visits) | `3 + (T mod 3)` | **5** |
| Loyalty discount | fixed | **10%** |

The team number lives in exactly one place per component: `TEAM_NUMBER = 32` in each service's
`config.py` (values are derived from it) and `team.number=32` in
`webapp/src/main/resources/config.properties`.

**Worked price examples (T = 32):**

- GOLD patient with **5 completed visits** seeing Dr. Mona Khaled (600.00):
  `600 − 60 (10% loyalty) = 540`; insurance 80% of 540 = 432 (under the 500 cap);
  total `540 − 432 + 52 = **160.00 EGP**`.
- GOLD patient with **0 completed visits** seeing Dr. Salma Adel (400.00):
  no loyalty discount; insurance 80% of 400 = 320 (under the 500 cap);
  total `400 − 320 + 52 = **132.00 EGP**`.
- BASIC patient with **0 visits** seeing Dr. Hany Fawzy (350.00):
  insurance 50% of 350 = 175 (under the 200 cap); total `350 − 175 + 52 = **227.00 EGP**`.

---

## Architecture

```
 Browser
    │  HTTP (JSP pages, session cookie)
    ▼
 ┌──────────────────────────────────────────────────────┐
 │  Tomcat 10.1  /  medibook.war  (port 8080)           │
 │  JSP pages + Jakarta Servlets + AuthFilter           │
 │  Every Flask call goes through ApiClient (HttpClient)│
 └───────┬───────────────┬───────────────┬──────────────┘
         │               │               │
         ▼               ▼               ▼
  Appointment :5001  Doctor & Schedule :5002  Billing :5003
         │  ▲              ▲                    │  ▲
         │  │              │                    │  │
         ▼  │              │                    ▼  │
  Patient :5004 ◄──────────┼─────────── Notification :5005
         │                 │                    │
         └─────────────────┴────────────────────┘
                    MySQL 8.0  clinic_system :3306
```

| Service | Folder | Port | Owns tables | Calls |
|---|---|---|---|---|
| Appointment | `services/appointment` | 5001 | `appointments` | Patient, Doctor & Schedule, Billing, Notification |
| Doctor & Schedule | `services/doctor` | 5002 | `doctors`, `slots` | — (calls no one) |
| Billing | `services/billing` | 5003 | `insurance_plans`, `invoices` | Doctor & Schedule (fee), Patient (plan, visits) |
| Patient | `services/patient` | 5004 | `patients` | Billing (plan check on register), Appointment (`/appointments`) |
| Notification | `services/notification` | 5005 | `notification_log` | Appointment, Patient, Doctor & Schedule, Billing (`CONFIRMED` only) |
| Web app | `webapp` | 8080 | — (no database access) | all five services via HTTP |

### Project structure

```
MediBook-32/
├── README.md
├── database/
│   ├── schema.sql          tables, keys, ENUMs
│   ├── sample_data.sql     5 doctors, 4 slots each, 3 insurance plans
│   └── create_user.sql     clinic_user with SELECT/INSERT/UPDATE only
├── services/
│   ├── appointment/  app.py config.py db.py errors.py requirements.txt
│   ├── doctor/       app.py config.py db.py errors.py requirements.txt
│   ├── billing/      app.py config.py db.py errors.py requirements.txt
│   ├── patient/      app.py config.py db.py errors.py requirements.txt
│   └── notification/ app.py config.py db.py errors.py requirements.txt
├── webapp/
│   ├── pom.xml             Maven WAR build (finalName = medibook)
│   └── src/main/
│       ├── java/com/medibook/   servlets + ApiClient + Config + AuthFilter
│       ├── resources/config.properties
│       └── webapp/              JSP pages, css/, WEB-INF/web.xml
└── postman/
    ├── medibook-32.postman_collection.json      all endpoints, one folder per service
    ├── appointment-service.postman_collection.json
    ├── doctor-service.postman_collection.json
    ├── patient-service.postman_collection.json
    └── notification-service.postman_collection.json
```

---

## Prerequisites

- **Python 3.8+** (tested with Python 3.13)
- **MySQL 8.0** (port 3306)
- **JDK 17** and **Apache Maven 3.9+** (to build the WAR)
- **Apache Tomcat 10.1** (Jakarta EE 10 / Servlet 6.0 — Tomcat 9 will not work)
- **Postman** (optional, for the collections)

---

## 1. Database setup

Run the three SQL files as the MySQL root user, in this order, from the `database/` folder:

```bash
mysql -u root -p < schema.sql
mysql -u root -p < sample_data.sql
mysql -u root -p < create_user.sql
```

- `create_user.sql` creates `clinic_user` (password `Clinic@2026`) with only `SELECT, INSERT, UPDATE`
  on `clinic_system.*`. The same credentials are in `DB_CONFIG` in every service's `config.py`.
- Run the files once on an empty server. To start over:
  `DROP DATABASE clinic_system; DROP USER 'clinic_user'@'localhost';`, then run the three files again.
- If MySQL runs in Docker and the services connect from the host (e.g. `127.0.0.1:3306` mapped to the
  container), grant the same user for the host you connect from, e.g.
  `CREATE USER IF NOT EXISTS 'clinic_user'@'%' IDENTIFIED BY 'Clinic@2026';`
  `GRANT SELECT, INSERT, UPDATE ON clinic_system.* TO 'clinic_user'@'%'; FLUSH PRIVILEGES;`
- **Do not insert patients with SQL** — the password must be hashed. Create them through
  `POST /api/patients/register` (or the Register page).

Sample data: 5 doctors, 4 slots per doctor (20 slots total, dates 2026-12-27 and 2026-12-28), and the
insurance plans `BASIC` (50%, cap 200), `GOLD` (80%, cap 500), `STAFF` (100%, cap 300).

---

## 2. Run the five services

Open one terminal per service (or run them in the background):

```bash
cd services/<service>          # appointment, doctor, billing, patient, notification
pip install -r requirements.txt
python app.py
```

Check that each one is up:

```bash
curl http://localhost:5001/health   # {"service":"appointment","status":"UP"}
curl http://localhost:5002/health   # {"service":"doctor","status":"UP"}
curl http://localhost:5003/health   # {"service":"billing","status":"UP"}
curl http://localhost:5004/health   # {"service":"patient","status":"UP"}
curl http://localhost:5005/health   # {"service":"notification","status":"UP"}
```

Service URLs and database settings live only in each service's `config.py`; the web app reads its
service URLs and team number from `webapp/src/main/resources/config.properties`.

---

## 3. Build and run the JSP web app

```bash
cd webapp
mvn clean package
# produces webapp/target/medibook.war
```

Deploy the WAR to Tomcat 10.1:

```bash
cp target/medibook.war "$CATALINA_HOME/webapps/"
"$CATALINA_HOME/bin/startup.sh"
```

Open **http://localhost:8080/medibook/** — unauthenticated requests redirect to `login.jsp`.
To stop Tomcat: `"$CATALINA_HOME/bin/shutdown.sh"`.

The web app calls the services on `127.0.0.1:5001–5005` (see `config.properties`). If a service is
down, the page shows a friendly message instead of a stack trace.

---

## 4. Using the system (final demo walkthrough)

1. **Register** at `/medibook/register.jsp` — name, email, phone (`01` + 9 digits), password (6+
   characters) and optional insurance plan (none / BASIC / GOLD / STAFF). Then **log in**.
2. **Browse doctors** (`/medibook/doctors`, `index.jsp`): all doctors with specialty filter.
3. **Pick a free slot** (`/medibook/slots?doctor_id=1`, `slots.jsp`): only `AVAILABLE` slots, grouped
   by date. Click **Book**.
4. **Review the price** (`book.jsp`): consultation fee, loyalty discount, insurance coverage, booking
   fee (52.00 EGP) and total. Enter the reason and **Confirm booking**.
5. **Confirmation** (`confirmation.jsp`): appointment number, doctor, room, date, time, total to pay
   and notification status. The Notification service prints the EMAIL and SMS to its console.
6. **My appointments** (`/medibook/my-appointments`, `myappointments.jsp`): the patient's
   appointments with doctor, date, time, reason and status. Every `CONFIRMED` row has:
   - **Cancel** → appointment `CANCELLED`, slot released (can be booked again), invoice cancelled,
     `CANCELLED` notification sent.
   - **Reschedule (F2)** → `/medibook/reschedule?appointment_id=N`: pick another free slot of the
     **same doctor**; the appointment moves to the new slot, the old slot is released, the invoice
     does **not** change, and a `RESCHEDULED` notification is sent.
7. **Doctor dashboard (F1)** (`/medibook/doctor`): choose a doctor and a date → that day's
   appointments with patient names and times → **Mark completed** (calls `complete`):
   the appointment becomes `COMPLETED`, the patient's `completed_visits` increases by 1 (loyalty
   progress) and a `COMPLETED` notification is sent.
8. **Logout** from the top bar.

**Failure demo:** stop any service (Ctrl+C) and use the app or call the dependent endpoint: the
callers answer with HTTP 503 and `{"error":{"code":"SERVICE_UNAVAILABLE","message":"..."}}`, and the
web app shows a clean message (never a Java stack trace). Example: stop Billing and try to book — the
slot is released again, the appointment is marked `CANCELLED` and no invoice exists.

---

## 5. Postman collections

Import `postman/medibook-32.postman_collection.json` for **all endpoints in one collection** (folders:
Doctor & Schedule, Patient, Billing, Appointment, Notification), error cases included with test
scripts asserting status and `error.code`. Collection variables default to `http://localhost:5001` …
`5005`.

Per-service collections are also provided:
`appointment-service`, `doctor-service`, `patient-service`, `notification-service`.

Notes:
- Run the Doctor & Schedule and Patient requests first so sample doctors/slots and a patient exist;
  later requests reference records created earlier in the collection (e.g. "Book OK" creates the
  appointment used by "Get/Cancel/Reschedule appointment 1").
- An appointment must be `CONFIRMED` for cancel, complete and reschedule. After "Book OK" (slot 1),
  the F2 requests reschedule appointment 1 to slot 3 and then validate the error cases; reschedule
  additionally requires a free slot of the same doctor (slot 3) and an appointment in `CONFIRMED` state.
- `cancel` and `complete` must be tested from Postman first as required by section 6; F1 also calls
  `complete` from the dashboard.

---

## 6. Ground rules implemented everywhere

1. **Each service owns its tables** — cross-service data is fetched only through APIs.
2. **JSON everywhere** — money is a number with 2 decimals (`160.0`), dates `YYYY-MM-DD`, times `HH:MM`.
3. **One error format**:
   ```json
   {"error": {"code": "SLOT_NOT_AVAILABLE", "message": "Slot 2 is already booked"}}
   ```
   | Status | Code | When |
   |---|---|---|
   | 400 | `VALIDATION_ERROR` | missing or invalid input |
   | 401 | `INVALID_CREDENTIALS` | wrong email or password |
   | 404 | `NOT_FOUND` | ID not found |
   | 409 | `SLOT_NOT_AVAILABLE`, `EMAIL_EXISTS`, `INVALID_STATUS`, `INVOICE_EXISTS` | conflict with current state |
   | 503 | `SERVICE_UNAVAILABLE` | a dependent service is down or timed out, or the database is down |
4. **Health check** on every service: `GET /health` → `{"service": "<name>", "status": "UP"}`.
5. **Calls between services** use `requests` with `timeout=3`; a down/timeout dependency gives
   `503 SERVICE_UNAVAILABLE` (never a crash or HTML error page).
6. **No scattered URLs** — all service URLs and DB settings live in `config.py` per service and
   `config.properties` in the web app.
7. **Parameterized SQL only** — every query uses `%s` placeholders.
8. **Passwords are hashed** with `werkzeug.security.generate_password_hash` and never returned.

---

## 7. API reference

### 7.1 Appointment Service (port 5001)

Owns `appointments`. Coordinates booking, cancellation, completion and rescheduling.

| Method | Path | Body / returns | Errors |
|---|---|---|---|
| GET | `/health` | `{"service":"appointment","status":"UP"}` | — |
| POST | `/api/appointments/book` | Body: `patient_id`, `doctor_id`, `slot_id`, `reason`. Returns 201 with appointment id, doctor, slot, invoice summary and notification status (below). | 400, 404, 409 `SLOT_NOT_AVAILABLE`, 503 |
| GET | `/api/appointments/{appointment_id}` | One appointment (shape below). Also used by Notification. | 404 |
| GET | `/api/appointments?patient_id=3` | That patient's appointments, newest first. | 400 if `patient_id` missing/invalid |
| GET | `/api/appointments?doctor_id=1&date=2026-12-27` | **F1:** that doctor's appointments on that date (the slot's date comes from Doctor & Schedule); each item also has `slot_date` and `start_time`. | 400 (bad/missing `doctor_id` or `date`), 404 doctor not found, 503 |
| PUT | `/api/appointments/{id}/cancel` | Cancels a `CONFIRMED` appointment. Returns 200 with the updated appointment + `notification` (`SENT`/`FAILED`). | 404, 409 `INVALID_STATUS`, 503 |
| PUT | `/api/appointments/{id}/complete` | Marks a `CONFIRMED` appointment `COMPLETED`. Returns 200 with the updated appointment + `notification`. | 404, 409 `INVALID_STATUS`, 503 |
| PUT | `/api/appointments/{id}/reschedule` | **F2:** Body `{"new_slot_id": 3}`. Moves a `CONFIRMED` appointment to a free slot of the **same doctor**. Returns 200 with the updated appointment + `notification`. | 400, 404, 409 `INVALID_STATUS` / `SLOT_NOT_AVAILABLE`, 503 |

**Booking response (201):**

```json
{
  "appointment_id": 15,
  "status": "CONFIRMED",
  "doctor": {"doctor_id": 1, "name": "Dr. Mona Khaled", "room": "A-101"},
  "slot": {"slot_id": 2, "slot_date": "2026-12-27", "start_time": "10:30"},
  "invoice": {"total": 160.0, "insurance_covered": 432.0, "booking_fee": 52.0},
  "notification": "SENT"
}
```

**Appointment JSON** (single GET, lists, cancel/complete/reschedule responses):

```json
{
  "appointment_id": 1,
  "patient_id": 1,
  "doctor_id": 1,
  "slot_id": 1,
  "reason": "checkup",
  "status": "CONFIRMED",
  "created_at": "2026-12-18 20:00:00",
  "updated_at": "2026-12-18 20:00:00"
}
```

**Book flow (section 6.1):** validate body → Patient exists → slot exists and belongs to the doctor →
reserve slot atomically → insert appointment `CONFIRMED` → Billing creates invoice → notify
`CONFIRMED`.
- If Billing fails (down, timeout or non-201), **compensation** runs: release the slot, cancel any
  invoice that may have been saved, set the appointment to `CANCELLED`, return **503**. No booking
  ever leaves a slot `BOOKED` with no usable appointment, or an appointment with no invoice.
- If Notification fails, the booking **still succeeds** with `"notification": "FAILED"`.

**Cancel flow (section 6.2):** load (404 / 409 `INVALID_STATUS`) → status `CONFIRMED→CANCELLED`
atomically → release slot → cancel invoice (`PUT /api/billing/invoices/{id}/cancel`) → notify
`CANCELLED` → 200.
- If Doctor & Schedule cannot release the slot, or Billing cannot cancel the invoice, the earlier
  steps are undone (re-reserve slot if needed, status back to `CONFIRMED`) and **503** is returned.
  A notification failure never undoes a cancellation (`notification: "FAILED"`).

**Complete flow (section 6.3):** load (404 / 409) → status `CONFIRMED→COMPLETED` atomically →
Patient `PUT /api/patients/{patient_id}/visits` → notify `COMPLETED` → 200.
- If Patient is down, status is rolled back to `CONFIRMED` and **503** is returned.
  A notification failure never undoes completion.

**Reschedule flow — F2 (section 5.6):**
1. Validate body (`new_slot_id` positive integer; must differ from the current slot) and that the
   appointment is `CONFIRMED` (404 / 409 `INVALID_STATUS`).
2. Get the new slot from Doctor & Schedule; it must exist (404) and belong to the **same doctor**
   (else 400).
3. **Reserve the new slot first** (409 `SLOT_NOT_AVAILABLE` if taken; nothing else changed).
4. Release the old slot. If Doctor & Schedule fails, give the new slot back and return 503.
5. Update the appointment's `slot_id` in one atomic `UPDATE ... WHERE appointment_id=%s AND
   slot_id=%s AND status='CONFIRMED'`. If the database fails, re-reserve the old slot, release the
   new one and return 503; if the row changed meanwhile (409), release the new slot and return 409.
6. Notify with type `RESCHEDULED`; a notification failure still returns 200 with
   `"notification": "FAILED"`.
7. Return 200 with the updated appointment. **The invoice does not change** — doctor and fee stay
   the same.

Reschedule errors: 400 `VALIDATION_ERROR` (missing/invalid `new_slot_id`, same slot, slot of another
doctor), 404 `NOT_FOUND` (appointment or slot), 409 `INVALID_STATUS` (appointment not `CONFIRMED`),
409 `SLOT_NOT_AVAILABLE` (new slot already booked), 503 `SERVICE_UNAVAILABLE`.

### 7.2 Doctor & Schedule Service (port 5002)

Owns `doctors` and `slots`; calls no other service.

| Method | Path | Returns | Errors |
|---|---|---|---|
| GET | `/health` | health JSON | — |
| GET | `/api/doctors?specialty=ENT` | list of doctors (`specialty` optional) | — |
| GET | `/api/doctors/{doctor_id}` | one doctor | 404 |
| GET | `/api/doctors/{doctor_id}/slots?date=2026-12-27` | **available** slots only, sorted by date and time (`date` optional, `YYYY-MM-DD`) | 400 bad date, 404 doctor not found |
| GET | `/api/slots/{slot_id}` | one slot with its status | 404 |
| PUT | `/api/slots/{slot_id}/reserve` | slot becomes `BOOKED` | 404, 409 `SLOT_NOT_AVAILABLE` |
| PUT | `/api/slots/{slot_id}/release` | slot becomes `AVAILABLE` | 404, 409 `INVALID_STATUS` |

Doctor JSON: `{"doctor_id": 1, "name": "Dr. Mona Khaled", "specialty": "Cardiology",
"consultation_fee": 600.0, "room": "A-101"}`

Slot JSON: `{"slot_id": 1, "doctor_id": 1, "slot_date": "2026-12-27", "start_time": "10:00",
"status": "AVAILABLE"}`

Reserve and release are each **one atomic** `UPDATE ... WHERE slot_id=%s AND status=...` followed by a
`rowcount` check, so two patients booking the same slot simultaneously cannot both get it.

### 7.3 Billing Service (port 5003)

Owns `insurance_plans` and `invoices`. Calls Doctor & Schedule (fee) and Patient (plan, visits).

| Method | Path | Body / returns | Errors |
|---|---|---|---|
| GET | `/health` | health JSON | — |
| GET | `/api/billing/plans/{plan_code}` | one insurance plan | 404 |
| POST | `/api/billing/quote` | Body `patient_id`, `doctor_id`. Returns the price breakdown. **Saves nothing.** | 400, 404, 503 |
| POST | `/api/billing/invoices` | Body `appointment_id`, `patient_id`, `doctor_id`. Same calculation, saved as an invoice (`status: ISSUED`). Returns 201. | 400, 404, 409 `INVOICE_EXISTS`, 503 |
| GET | `/api/billing/invoices/{appointment_id}` | the invoice | 404 |
| PUT | `/api/billing/invoices/{appointment_id}/cancel` | invoice status becomes `CANCELLED` (atomic `ISSUED→CANCELLED`) | 404, 409 `INVALID_STATUS` |

Calculation (Python `Decimal`, rounded to 2 decimals):

1. `consultation_fee` = doctor's fee
2. `loyalty_discount` = 10% of fee if `completed_visits >= 5`, else 0
3. `after_discount = fee − loyalty_discount`
4. `insurance_covered = after_discount × coverage_percent / 100`, capped at `max_coverage` (0 if no plan)
5. `booking_fee = 52.00` (never covered by insurance)
6. `total = after_discount − insurance_covered + booking_fee`

Quote/invoice JSON: `{"patient_id", "doctor_id", "consultation_fee", "loyalty_discount",
"insurance_plan", "insurance_covered", "booking_fee", "total"}` (an invoice adds `invoice_id`,
`appointment_id`, `status`).

### 7.4 Patient Service (port 5004)

Owns `patients`. Calls Billing (plan validation on register) and Appointment (`/appointments`).

| Method | Path | Body / returns | Errors |
|---|---|---|---|
| GET | `/health` | health JSON | — |
| POST | `/api/patients/register` | Body `name`, `email`, `phone`, `password`, `insurance_plan_code` (optional). Returns 201 with message, `patient_id`, `name`, `email`. | 400, 409 `EMAIL_EXISTS`, 503 |
| POST | `/api/patients/login` | Body `email`, `password`. Returns `{"patient_id": 3, "name": "..."}`. | 400, 401 `INVALID_CREDENTIALS` |
| GET | `/api/patients/{patient_id}` | Profile: `patient_id`, `name`, `email`, `phone`, `insurance_plan_code`, `completed_visits`. | 404 |
| GET | `/api/patients/{patient_id}/appointments` | Profile + that patient's appointment list, **by calling the Appointment Service**: `{"patient": {...}, "appointments": [...]}`. | 404, 503 |
| PUT | `/api/patients/{patient_id}/visits` | Adds 1 to `completed_visits` (called by Appointment `complete`). | 404 |

Validation on register: name not empty; email contains `@`; phone is 11 digits starting with `01`;
password at least 6 characters; if `insurance_plan_code` is given it must exist in Billing (else 400).
`password_hash` is stored hashed and never returned.

### 7.5 Notification Service (port 5005)

Owns `notification_log`. Simulates EMAIL and SMS by printing to the console, and logs every message
(2 rows per send: one `EMAIL`, one `SMS`).

| Method | Path | Body / returns | Errors |
|---|---|---|---|
| GET | `/health` | health JSON | — |
| POST | `/api/notifications/send` | Body `appointment_id`, `type` (`CONFIRMED`, `CANCELLED`, `COMPLETED` or `RESCHEDULED`). Returns 201 `{"logged": 2}`. | 400, 404, 503 |
| GET | `/api/notifications?patient_id=3` | That patient's logged messages, newest first. | 400 if `patient_id` missing/invalid |

For one `send` the service:
1. Calls **Appointment** for `patient_id`, `doctor_id`, `slot_id`.
2. Calls **Patient** for name, email, phone.
3. Calls **Doctor & Schedule** twice: doctor name + room, and slot date + time.
4. For `CONFIRMED` only, calls **Billing** for the invoice total.
5. Prints EMAIL and SMS and inserts the 2 `notification_log` rows in one transaction.

Example output:

```
EMAIL TO: sara@example.com
Subject: [MediBook-32] Appointment #15 confirmed
Body: Dear Sara, your appointment with Dr. Mona Khaled is on 2026-12-27 at 10:30, room A-101. Amount due: 160.00 EGP.

SMS TO: 01098765432 | MediBook-32: Appt #15 confirmed 2026-12-27 10:30. Pay 160.00 EGP.
```

For `RESCHEDULED` (F2) the text mentions the new slot (the appointment has already been updated when
the notification is sent): `Appointment #15 rescheduled to 2026-12-28 11:30`.

---

## 8. Web app pages and servlets

JSP pages never call Flask directly; every call goes through a servlet using `java.net.http.HttpClient`
and `ApiClient` (Gson for JSON), and the logged-in `patient_id` is kept in the `HttpSession`.
`AuthFilter` redirects every page except login/register to `login.jsp` when there is no session.

| Page | What it shows | Servlet → service |
|---|---|---|
| `register.jsp` | Registration form with insurance plan dropdown (none, BASIC, GOLD, STAFF) | `RegisterServlet` → Patient `register` |
| `login.jsp` | Email + password | `LoginServlet` → Patient `login`, stores `patient_id` and `patient_name` in session |
| `index.jsp` | Doctors, with specialty filter | `DoctorServlet` → Doctor `GET /api/doctors` |
| `slots.jsp` | Available slots for one doctor, grouped by date | `SlotServlet` → Doctor `.../slots` |
| `book.jsp` | Booking summary + price breakdown, with a reason field | `QuoteServlet` → Billing `quote` (+ Doctor & Schedule) |
| `confirmation.jsp` | Appointment number, doctor, room, date, time, total to pay, notification status | `BookServlet` → Appointment `book` |
| `myappointments.jsp` | Patient's appointments with status, **Cancel** and **(F2) Reschedule** buttons on `CONFIRMED` ones | `MyAppointmentsServlet` → Patient `.../appointments` (doctor name/date/time filled from Doctor & Schedule for display); `CancelServlet` → Appointment `cancel` |
| `reschedule.jsp` (F2) | Free slots of the same doctor for moving a `CONFIRMED` appointment | `RescheduleServlet` → Appointment `reschedule` (+ Doctor & Schedule slots) |
| `doctor.jsp` (F1) | A doctor's appointments for one date with patient names, and **Mark completed** | `DoctorDashboardServlet` → Appointment `?doctor_id=&date=`, Patient profile, Appointment `complete` |
| `error.jsp` | Friendly message built from the service's `error.message` | used by every servlet and by `web.xml` for 404/500 |

Rules followed: JSON is built with Gson (never string concatenation); every non-2xx reply goes to a
friendly error message/handling; connection refused shows
"This service is temporarily unavailable, please try again"; money is displayed with 2 decimals and
`EGP` (e.g. `160.00 EGP`).

---

## 9. Extra features

- **F1 — Doctor dashboard (required in Phase 3):** `doctor.jsp` + `DoctorDashboardServlet` at
  `/medibook/doctor`, backed by `GET /api/appointments?doctor_id=<id>&date=<YYYY-MM-DD>`. The
  appointment table has no date column, so Appointment fetches each slot from Doctor & Schedule and
  keeps the ones on the chosen date. **Mark completed** calls `PUT /api/appointments/{id}/complete`.
- **F2 — Reschedule (optional bonus, built):** `PUT /api/appointments/{id}/reschedule` with
  `{"new_slot_id": ...}` for `CONFIRMED` appointments, same doctor only; reserve new slot first,
  release old, update appointment, notify `RESCHEDULED`; invoice unchanged; button and page in the
  web app (`/medibook/reschedule?appointment_id=N`); Postman requests included.

---

## 10. Failure handling summary

| Scenario | Behaviour |
|---|---|
| `book`: Billing down / returns non-201 | slot released, invoice cancelled if created, appointment `CANCELLED`, **503** |
| `book`: Notification down | booking succeeds 201, `"notification": "FAILED"` |
| `book`: Patient or Doctor down / not found | 503 / 404 before anything is reserved |
| `cancel`: Doctor down or Billing down | rollback to `CONFIRMED` (slot re-reserved, invoice kept `ISSUED`), **503** |
| `cancel`: Notification down | cancellation succeeds 200, `"notification": "FAILED"` |
| `complete`: Patient down | rollback to `CONFIRMED`, **503** |
| `complete`: Notification down | visit still `COMPLETED`, `"notification": "FAILED"` |
| `reschedule`: Doctor down | **503**, nothing changed |
| `reschedule`: new slot taken | **409 `SLOT_NOT_AVAILABLE`**, nothing changed |
| `reschedule`: release old / DB update fails | new slot released (old re-reserved on DB failure), **503** |
| `reschedule`: Notification down | reschedule succeeds 200, `"notification": "FAILED"` |
| Service down from the web app | friendly message on page/`error.jsp`, never a stack trace |
| Database down | service returns **503 `SERVICE_UNAVAILABLE`** JSON, never a crash |
| Unknown URL | Tomcat shows `error.jsp` with a friendly 404 message |

---

## 11. Final demo checklist (Discussion week)

Before the slot starts, have **MySQL, all 5 services and Tomcat running**:

- [ ] `mysql` has `clinic_system` with schema + sample data + `clinic_user`.
- [ ] `GET /health` on ports 5001–5005 returns `{"service":"...","status":"UP"}`.
- [ ] `http://localhost:8080/medibook/` shows `login.jsp`.
- [ ] Register a new patient (e.g. GOLD) → login.
- [ ] Browse doctors → filter by specialty → open slots of a doctor → Book a slot.
- [ ] `book.jsp` shows the correct breakdown with booking fee `52.00 EGP`; confirmation shows the
      appointment number, room, date, time, total and "Email and SMS sent".
- [ ] Notification console printed the EMAIL and SMS; `notification_log` has 2 rows; `invoices` has
      the invoice (status `ISSUED`).
- [ ] My appointments shows doctor/date/time/status with **Cancel** and **Reschedule**.
- [ ] **F2:** Reschedule to another free slot of the same doctor → time/date update, old slot is free
      again, invoice total unchanged, `RESCHEDULED` notification logged.
- [ ] **Cancel:** appointment becomes `CANCELLED`, slot can be booked again; invoice `CANCELLED`.
- [ ] **F1:** Doctor dashboard for the booked date shows the appointment + patient name; **Mark
      completed** changes it to `COMPLETED` and increments the patient's `completed_visits`
      (5 completed visits trigger the 10% loyalty discount on the next quote).
- [ ] Stop one service (e.g. Billing) → dependent actions return clean **503** JSON / friendly page;
      restart it and continue.
- [ ] Postman: run the unified collection (`postman/medibook-32.postman_collection.json`) and show
      the error cases (`400`, `404`, `409`, `503`) with the unified error body.

Note for the live demo: every team member should be able to explain any part of the system, not
only their own.
