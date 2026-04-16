# BondEx Backend

Python API that proxies [Ship&co](https://developer.shipandco.com/en/) so the frontend can call the backend instead of Ship&co directly; the API token stays server-side. **PostgreSQL** (default database name `travelbag`) stores orders, shipment rows/events, payment intents, photo metadata, and audit actions.

## Prerequisites

- Python 3.10+ (or match the existing venv)
- PostgreSQL 14+ with a database named `travelbag` (or set `POSTGRES_DB` / `DATABASE_URL`)
- [Ship&co API token](https://developer.shipandco.com/en/auth) from the [dashboard](https://app.shipandco.com/) (API → Create a new token)

## Setup

1. Use the existing virtual environment in this folder:

   **Windows (PowerShell):**
   ```powershell
   cd backend
   .venv\Scripts\Activate.ps1
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set your token:
   ```bash
   copy .env.example .env
   ```
   Edit `.env` and set `SHIPANDCO_API_TOKEN=your_token`.

**Database (PostgreSQL):**

- Create the database once (example):
  ```sql
  CREATE DATABASE travelbag;
  ```
- Configure connection via `DATABASE_URL` **or** `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB` (default `travelbag`), `POSTGRES_USER`, `POSTGRES_PASSWORD`.
- Schema: SQL scripts live in [`sql/`](sql/). On startup, `init_db()` applies all `*.sql` files in order (idempotent DDL). You can also run the same files manually with `psql` if needed.
- Operational tables:
  - `shipment_events`
  - `payment_intents`
  - `order_photos`
  - `order_audit_actions`

**Ship&co test mode:** Set `SHIPANDCO_TEST=true` (default) for dummy labels (no charge), or `SHIPANDCO_TEST=false` for live labels. The backend forces this on every create-shipment request.

**CORS (for Vercel frontend):** Set `CORS_ORIGINS` to a comma-separated list of allowed origins (default is `http://localhost:3000`).

## Run

```bash
uvicorn app.main:app --reload
```

- API: [http://localhost:8000](http://localhost:8000)
- OpenAPI docs: [http://localhost:8000/docs](http://localhost:8000/docs)

Optional: `--host 0.0.0.0 --port 8000` to bind all interfaces or change port.

## Tests

```bash
cd backend
pytest
```

- Unit tests run without a database.
- Integration tests in `tests/test_orders_integration.py` run only when `DATABASE_URL` or `TEST_DATABASE_URL` is set.

## API routes

| Backend route | Method | Description |
|---------------|--------|-------------|
| `/api/orders` | GET | List orders from PostgreSQL (query: `limit`, `offset`, optional `status`, `updated_after`, `updated_before`) |
| `/api/orders` | POST | Upsert full order snapshot (`orderId`, `status`, `destination`, …; optional `sourceRole`: `traveler` \| `hotel_staff` \| `admin` \| `system`; optional `pickup`, `flightNumber`, `arrivalTime`, `bookingDoc`) |
| `/api/orders/{order_id}` | GET | Get one order (includes latest shipment if any); 404 if not found |
| `/api/orders/{order_id}/events` | GET | Order event timeline |
| `/api/orders/{order_id}/audit-actions` | POST, GET | Persist/list admin or hotel audit actions |
| `/api/orders/{order_id}/shipment-events` | GET | List shipment lifecycle events for the order |
| `/api/orders/{order_id}/payments` | GET | List payment intents tracked for the order |
| `/api/orders/{order_id}/photos` | GET | List uploaded photo metadata for the order |
| `/api/shipments` | POST | `POST /v1/shipments`; optional body `bondex_order` is stored in PostgreSQL (omitted from Ship&co); optional `sourceRole` / `source_role` for event attribution |
| `/api/shipments` | GET | `GET /v1/shipments` (query: carrier, scope, state, pagination) |
| `/api/shipments/{id}` | GET | `GET /v1/shipments/:id` |
| `/api/shipments/{id}` | DELETE | `DELETE /v1/shipments/:id` |
| `/api/rates` | POST | `POST /v1/rates` |
| `/api/tracking/{carrier}/{tracking_number}` | GET | `GET /v1/tracking/:carrier/:trackingNumber` |
| `/api/addresses` | POST, GET | `POST /v1/addresses`, `GET /v1/addresses` |
| `/api/carriers` | GET | `GET /v1/carriers` |

`/api/photos/upload` accepts multipart file with optional form fields: `order_id`, `photo_type`, `uploaded_by`.

Request/response bodies and errors for Ship&co routes are forwarded from Ship&co. Rate-limit headers (`X-Api-Call-Limit`, `X-Api-Call-Reset`) are forwarded when present.

## Reference

- [Ship&co API documentation](https://developer.shipandco.com/en/)
- [Ship&co Authentication](https://developer.shipandco.com/en/auth) — token in header `x-access-token`
