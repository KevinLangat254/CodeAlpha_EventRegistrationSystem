# Event Registration System — Backend (Task 2)

Django + Django REST Framework backend for the CodeAlpha internship.

## Setup

```bash
pip install -r requirements.txt

# Optional: connect to PostgreSQL instead of the SQLite fallback
export POSTGRES_DB=event_registration
export POSTGRES_USER=postgres
export POSTGRES_PASSWORD=yourpassword
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Without the `POSTGRES_*` env vars set, the project falls back to SQLite automatically so it runs out of the box.

## Auth

Token auth is enabled. Get a token:

```bash
curl -X POST http://127.0.0.1:8000/api/auth/token/ \
  -d "username=<user>&password=<pass>"
```

Then pass it as a header on protected endpoints:

```
Authorization: Token <your_token>
```

## Endpoints implemented so far

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/api/events/` | Public | List events |
| GET | `/api/events/<id>/` | Public | Event detail |
| POST | `/api/events/` | Authenticated | Create event (becomes organizer) |
| PUT/PATCH/DELETE | `/api/events/<id>/` | Organizer/staff only | Update/delete own event |
| POST | `/api/events/<id>/register/` | Authenticated | Register for an event (free → confirmed, paid → pending) |
| GET | `/api/registrations/` | Authenticated | List **your own** registrations |
| DELETE | `/api/registrations/<id>/` | Authenticated (owner) | Cancel a registration (soft delete) |
| POST/GET | `/api/auth/token/` | — | Obtain auth token |

Admin panel: `/admin/` (register a superuser with `createsuperuser`).

## Not yet built (next steps)

- M-Pesa STK Push trigger endpoint (`/api/registrations/<id>/pay/`)
- M-Pesa callback endpoint (`/api/mpesa/callback/`)
- `PaymentTransaction` model + payments app
