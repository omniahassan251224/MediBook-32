# MediBook-32

Clinic appointment system: one JSP web app plus five Flask services, IS434.

Approach: the official one (mysql-connector-python with SQL written by hand).

## Team parameters (T = 32)

| Parameter | Formula | Value |
|---|---|---|
| Clinic name | MediBook-T | MediBook-32 |
| Booking fee (never covered by insurance) | 20 + T | 52.00 EGP |
| Loyalty threshold (completed visits) | 3 + (T mod 3) | 5 |
| Loyalty discount | fixed | 10% |

Check with T = 32: a GOLD patient with 5 completed visits seeing Dr. Mona Khaled (600.00) pays
600 - 60 = 540, insurance 80% of 540 = 432 (under the 500 cap), total 540 - 432 + 52 = **160.00**.
A BASIC patient with 0 visits seeing Dr. Hany Fawzy (350.00) pays 350 - 175 + 52 = **227.00**.

## Database setup

From the `database/` folder, run these as the MySQL root user, in this order:

```
mysql -u root -p < schema.sql
mysql -u root -p < sample_data.sql
mysql -u root -p < create_user.sql
```

`create_user.sql` creates `clinic_user` with the password `Clinic@2026`. The same password is in `DB_CONFIG` in each service's `config.py`. If you change it, change it in all of them.

Run the files once on an empty server. To start again: `DROP DATABASE clinic_system; DROP USER 'clinic_user'@'localhost';`, then run the three files again.

Do not insert patients with SQL. Create them through `POST /api/patients/register`.

## Rules for every service

- **Team number:** set `TEAM_NUMBER` in `config.py`. It is the only place T appears.
- **Errors:** copy `services/notification/errors.py` into your service unchanged, then call `register_error_handlers(app)` and return every error with `error_response(status, code, message)`.
- **Health check:** every service has `GET /health`, which returns `{"service": "<name>", "status": "UP"}`.

## Running a service

```
cd services/<service>
pip install -r requirements.txt
python app.py
```

## Services

| Service | Folder | Port | Phase 1 status |
|---|---|---|---|
| Appointment | `services/appointment` | 5001 | `/health` |
| Doctor & Schedule | `services/doctor` | 5002 | all endpoints done |
| Billing | `services/billing` | 5003 | `/health`, `GET /api/billing/plans/{plan_code}` |
| Patient | `services/patient` | 5004 | register, login, profile, visits |
| Notification | `services/notification` | 5005 | `/health` (send + list are Phase 2) |

### Doctor & Schedule Service (5002)

| Method | Path | Errors |
|---|---|---|
| GET | `/api/doctors?specialty=ENT` | none |
| GET | `/api/doctors/{doctor_id}` | 404 |
| GET | `/api/doctors/{doctor_id}/slots?date=2026-12-27` | 400 (bad date), 404 |
| GET | `/api/slots/{slot_id}` | 404 |
| PUT | `/api/slots/{slot_id}/reserve` | 404, 409 `SLOT_NOT_AVAILABLE` |
| PUT | `/api/slots/{slot_id}/release` | 404, 409 `INVALID_STATUS` |

Reserve and release are each one `UPDATE ... WHERE slot_id=%s AND status=...` followed by a `rowcount` check, so two patients booking the same slot at the same moment cannot both get it.

Postman: `postman/doctor-service.postman_collection.json`. Run the requests in order.
