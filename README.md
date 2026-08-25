# Event Registration System — Backend

Django + Django REST Framework backend for the CodeAlpha Backend Development internship — **Task 2**.

A REST API that lets organizers publish events and lets users browse, register for, and manage event registrations. Paid events are settled via **M-Pesa STK Push** through Safaricom's Daraja API, with an asynchronous callback that confirms payment.

---

## Features

- Public event browsing; organizer-scoped event creation/editing
- Registration with capacity limits, duplicate prevention, and soft-cancel
- Free events auto-confirm; paid events require M-Pesa payment before confirming
- Full M-Pesa (Daraja) integration: OAuth token fetch, STK Push trigger, async payment callback, status polling
- Token-based authentication, including a public sign-up endpoint
- Django admin panel for organizers/admins to manage events, registrations, and payment transactions
- Class-based DRF views with `serializer_class` set, so the browsable API renders proper labeled input forms instead of raw JSON textareas

---

## Project structure

```
event_registration_system/
├── event_registration_system/   # project settings, urls
├── events/                      # Event & Registration models, API, admin
├── payments/                    # M-Pesa integration: PaymentTransaction, Daraja client, STK push, callback
├── manage.py
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Create and activate a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the project root (same folder as `manage.py`):

```env
# Database (optional — omit entirely to fall back to SQLite)
POSTGRES_DB=event_registration
POSTGRES_USER=postgres
POSTGRES_PASSWORD=yourpassword
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

# M-Pesa / Daraja (sandbox)
MPESA_ENV=sandbox
MPESA_CONSUMER_KEY=your_consumer_key_from_daraja_dashboard
MPESA_CONSUMER_SECRET=your_consumer_secret_from_daraja_dashboard
MPESA_SHORTCODE=174379
MPESA_PASSKEY=bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919
MPESA_CALLBACK_URL=https://your-ngrok-url.ngrok-free.app/api/mpesa/callback/
```

> `MPESA_SHORTCODE` and `MPESA_PASSKEY` above are Safaricom's publicly documented **shared sandbox values** — every developer testing against the sandbox uses these same two values. Only your Consumer Key/Secret are unique to your app, generated when you register at [developer.safaricom.co.ke](https://developer.safaricom.co.ke).

`settings.py` loads `.env` automatically via `python-dotenv`. Without a `.env` file (or without the `POSTGRES_*` / `MPESA_*` values set), the project still runs — it falls back to SQLite for the database, and M-Pesa calls will simply fail with a clear `DarajaError` until credentials are supplied.

**Never commit `.env`** — make sure it's in `.gitignore`.

### 4. Run migrations

```bash
python manage.py migrate
```

### 5. Create a superuser (for the admin panel)

```bash
python manage.py createsuperuser
```

### 6. Run the server

```bash
python manage.py runserver
```

API root: `http://127.0.0.1:8000/api/`
Admin panel: `http://127.0.0.1:8000/admin/`

---

## Authentication

Token-based auth (DRF `TokenAuthentication`).

**Sign up** (creates a user and returns a token immediately):
```bash
curl -X POST http://127.0.0.1:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"username":"jane","email":"jane@example.com","password":"StrongPass123!"}'
```

**Log in** (existing users):
```bash
curl -X POST http://127.0.0.1:8000/api/auth/token/ \
  -d "username=jane&password=StrongPass123!"
```

Both return a `token`. Pass it on protected requests:
```
Authorization: Token <your_token>
```

---

## API Endpoints

### Events & Registrations

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/api/events/` | Public | List all events |
| GET | `/api/events/<id>/` | Public | Event detail |
| POST | `/api/events/` | Authenticated | Create an event (creator becomes organizer) |
| PUT/PATCH/DELETE | `/api/events/<id>/` | Organizer or staff only | Update/delete own event |
| POST | `/api/events/<id>/register/` | Authenticated | Register for an event — free events confirm immediately; paid events are created as `pending` |
| GET | `/api/registrations/` | Authenticated | List **your own** registrations |
| DELETE | `/api/registrations/<id>/` | Authenticated (owner) | Cancel a registration (soft delete — sets status to `cancelled`) |

### Authentication

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| POST | `/api/auth/register/` | Public | Sign up (creates user, returns token) |
| POST | `/api/auth/token/` | Public | Log in (existing user, returns token) |

### Payments (M-Pesa)

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| POST | `/api/registrations/<id>/pay/` | Authenticated (owner) | Trigger an M-Pesa STK Push for a pending paid registration. Body: `{"phone_number": "2547XXXXXXXX"}` |
| GET | `/api/registrations/<id>/payment-status/` | Authenticated (owner) | Poll the current payment/registration status |
| POST | `/api/mpesa/callback/` | Public (Safaricom only) | Receives the async payment result from Daraja |

---

## Data Models

### `Event` (`events/models.py`)
| Field | Type | Notes |
|---|---|---|
| title, description, location | Char/Text | |
| start_time, end_time | DateTime | `end_time` must be after `start_time` |
| capacity | PositiveInteger | Max **confirmed** attendees |
| organizer | FK → User | |
| is_paid | Boolean | |
| price | Decimal, nullable | Required if `is_paid=True`; must be null otherwise |

### `Registration` (`events/models.py`)
| Field | Type | Notes |
|---|---|---|
| event, user | FK | `unique_together` — one registration per user per event |
| status | choice | `pending` / `confirmed` / `cancelled` |
| payment_status | choice | `not_required` / `pending` / `paid` / `failed` / `refunded` |
| amount_paid, payment_reference | Decimal / Char | Populated once payment succeeds |
| mpesa_checkout_request_id, mpesa_merchant_request_id | Char | Set when an STK push is triggered; used to match the async callback |

### `PaymentTransaction` (`payments/models.py`)
Audit log of every M-Pesa STK Push request/response/callback for a registration — kept separate from `Registration` so a user can retry a failed payment without losing history.

| Field | Type | Notes |
|---|---|---|
| registration | FK → Registration | |
| phone_number, amount | Char / Decimal | |
| checkout_request_id, merchant_request_id | Char | Returned when STK push is initiated |
| result_code, result_description | Integer / Char | Set by the callback (`0` = success) |
| mpesa_receipt_number | Char | Set on success |
| raw_callback_payload | JSON | Full callback body, for debugging/audit |

---

## M-Pesa Payment Flow

1. User registers for a paid event → `Registration` created with `status=pending`, `payment_status=pending`.
2. User calls `POST /api/registrations/<id>/pay/` with their phone number.
3. Server fetches a Daraja OAuth token, then sends an STK Push request. A `PaymentTransaction` is created with the returned `CheckoutRequestID`.
4. Safaricom sends a PIN prompt to the phone (in the **sandbox**, this is simulated — no real device is contacted; see note below).
5. Once resolved, Safaricom POSTs the result to `MPESA_CALLBACK_URL` (`/api/mpesa/callback/`).
6. The callback handler matches the `CheckoutRequestID` to the pending `PaymentTransaction`, and:
   - **Success** → `Registration` set to `paid` + `confirmed` (unless the event filled up in the meantime — see *Known limitation* below).
   - **Failure/timeout** → `Registration.payment_status` set to `failed`; `status` stays `pending` so the user can retry.
7. The client polls `GET /api/registrations/<id>/payment-status/` for the outcome.

### Testing locally

Safaricom's servers can't reach `localhost`, so local testing requires a public tunnel:

```bash
ngrok http 8000
```

Set `MPESA_CALLBACK_URL` to the ngrok HTTPS URL + `/api/mpesa/callback/`, and add your ngrok domain to `ALLOWED_HOSTS` in `settings.py`:

```python
ALLOWED_HOSTS = ['127.0.0.1', 'localhost', '.ngrok-free.app']
```

**Sandbox note:** Safaricom's sandbox does not send real prompts to real phones, regardless of the number used — it simulates the flow internally using the shared test number `254708374149`. This system has been tested end-to-end against the live sandbox, including both the success path and real failure codes (e.g. `1037` — DS timeout, user unreachable). Sandbox callback delivery is also known to be inconsistent; if a callback never arrives, the registration will remain `pending` indefinitely (see *Known limitations*).

---

## Known limitations / next steps

- **Paid-but-event-full race condition:** if an event fills up while a payment is in flight, the payment is still recorded as `paid` (so no money goes unaccounted for) but the seat is *not* auto-confirmed. There's currently no automatic refund — this needs a separate Daraja B2C integration and is flagged for future work.
- **Lost callbacks:** if Safaricom's callback never arrives (dropped network, server down, etc.), the registration stays `pending` indefinitely. A fallback using Daraja's STK Push Query API (to manually ask "what happened to this CheckoutRequestID?") would resolve this and is a natural next addition.
- **No production M-Pesa access:** this integration is built and tested against the Daraja **sandbox** only. Going live requires Safaricom's "Go Live" business verification process and a real Paybill/Till number.

---

## Running tests manually

No automated test suite is included yet. The flows below have been verified manually against the API:

- Event CRUD + validation (paid/price consistency, `end_time > start_time`)
- Registration: free auto-confirm, paid → pending, duplicate prevention, capacity limits, cancellation, per-user data isolation
- Sign-up: success, duplicate username/email rejection, weak-password rejection
- M-Pesa: successful STK push + callback (payment confirmed), failed/timeout callback, duplicate callback (idempotency), unknown `CheckoutRequestID`, capacity race condition
