"""
PostgreSQL persistence for BondEx orders, Ship&co shipment data, and order events.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import asyncpg

from app.config import get_settings

_pool: asyncpg.Pool | None = None

_SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def _ts_iso(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, datetime):
        s = val.isoformat()
        if val.tzinfo is None:
            return s + "Z"
        return s.replace("+00:00", "Z")
    return str(val)


def _jsonb_load(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (dict, list)):
        return val
    if isinstance(val, str):
        return json.loads(val)
    return val


def _jsonb_dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False)


def _split_sql_statements(sql: str) -> list[str]:
    """Split SQL file into executable statements (asyncpg runs one statement per execute)."""
    lines: list[str] = []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        lines.append(line)
    cleaned = "\n".join(lines)
    stmts: list[str] = []
    for part in cleaned.split(";"):
        s = part.strip()
        if s:
            stmts.append(s)
    return stmts


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        dsn = get_settings().postgres_dsn
        _pool = await asyncpg.create_pool(dsn, min_size=1, max_size=10)
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


async def init_db() -> None:
    """Create pool and apply SQL scripts from backend/sql in sorted order."""
    pool = await get_pool()
    if not _SQL_DIR.is_dir():
        raise FileNotFoundError(f"SQL scripts directory not found: {_SQL_DIR}")

    sql_files = sorted(_SQL_DIR.glob("*.sql"))
    async with pool.acquire() as conn:
        for path in sql_files:
            text = path.read_text(encoding="utf-8")
            for stmt in _split_sql_statements(text):
                await conn.execute(stmt)


async def order_upsert(
    order_id: str,
    status: str,
    destination: dict,
    delivery_date: str,
    items: list,
    contact: dict,
    payment: dict,
    messages: list,
    pickup: dict | None = None,
    flight_number: str = "",
    arrival_time: str = "",
    booking_doc: dict | None = None,
) -> None:
    now = datetime.now(timezone.utc)
    dest_json = _jsonb_dumps(destination)
    items_json = _jsonb_dumps(items)
    contact_json = _jsonb_dumps(contact)
    payment_json = _jsonb_dumps(payment)
    messages_json = _jsonb_dumps(messages)
    pickup_json = _jsonb_dumps(pickup or {})
    booking_doc_json = _jsonb_dumps(booking_doc or {})

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO orders (
                order_id, status, destination, delivery_date, items, contact, payment, messages,
                pickup, flight_number, arrival_time, booking_doc, created_at, updated_at
            )
            VALUES ($1, $2, $3::jsonb, $4, $5::jsonb, $6::jsonb, $7::jsonb, $8::jsonb, $9::jsonb, $10, $11, $12::jsonb, $13, $14)
            ON CONFLICT (order_id) DO UPDATE SET
                status = EXCLUDED.status,
                destination = EXCLUDED.destination,
                delivery_date = EXCLUDED.delivery_date,
                items = EXCLUDED.items,
                contact = EXCLUDED.contact,
                payment = EXCLUDED.payment,
                messages = EXCLUDED.messages,
                pickup = EXCLUDED.pickup,
                flight_number = EXCLUDED.flight_number,
                arrival_time = EXCLUDED.arrival_time,
                booking_doc = EXCLUDED.booking_doc,
                updated_at = EXCLUDED.updated_at
            """,
            order_id,
            status,
            dest_json,
            delivery_date,
            items_json,
            contact_json,
            payment_json,
            messages_json,
            pickup_json,
            flight_number or "",
            arrival_time or "",
            booking_doc_json,
            now,
            now,
        )


async def shipment_insert(
    order_id: str,
    shipandco_shipment_id: str,
    label_url: str | None,
    tracking_numbers: list,
    carrier: str | None,
) -> None:
    now = datetime.now(timezone.utc)
    tracking_json = _jsonb_dumps(tracking_numbers)

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO shipments (
                order_id, shipandco_shipment_id, label_url, tracking_numbers, carrier, created_at
            )
            VALUES ($1, $2, $3, $4::jsonb, $5, $6)
            """,
            order_id,
            shipandco_shipment_id,
            label_url or "",
            tracking_json,
            carrier or "",
            now,
        )


async def order_event_insert(
    order_id: str,
    event_type: str,
    actor_role: str | None = None,
    payload: dict | None = None,
) -> None:
    now = datetime.now(timezone.utc)
    payload_json = _jsonb_dumps(payload or {})
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO order_events (order_id, event_type, actor_role, payload, created_at)
            VALUES ($1, $2, $3, $4::jsonb, $5)
            """,
            order_id,
            event_type,
            actor_role,
            payload_json,
            now,
        )


async def order_get(order_id: str) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT order_id, status, destination, delivery_date, items, contact, payment, messages,
                   pickup, flight_number, arrival_time, booking_doc,
                   created_at, updated_at
            FROM orders WHERE order_id = $1
            """,
            order_id,
        )
    if row is None:
        return None
    return {
        "orderId": row["order_id"],
        "status": row["status"],
        "destination": _jsonb_load(row["destination"]),
        "deliveryDate": row["delivery_date"],
        "items": _jsonb_load(row["items"]),
        "contact": _jsonb_load(row["contact"]),
        "payment": _jsonb_load(row["payment"]),
        "messages": _jsonb_load(row["messages"]),
        "pickup": _jsonb_load(row["pickup"]) or {},
        "flightNumber": row["flight_number"] or "",
        "arrivalTime": row["arrival_time"] or "",
        "bookingDoc": _jsonb_load(row["booking_doc"]) or {},
        "createdAt": _ts_iso(row["created_at"]),
        "updatedAt": _ts_iso(row["updated_at"]),
    }


async def order_list(
    limit: int = 100,
    offset: int = 0,
    status: str | None = None,
    updated_after: datetime | None = None,
    updated_before: datetime | None = None,
) -> list[dict]:
    pool = await get_pool()
    conditions: list[str] = []
    params: list[Any] = []
    i = 1

    if status is not None and status.strip():
        conditions.append(f"status = ${i}")
        params.append(status.strip())
        i += 1

    if updated_after is not None:
        conditions.append(f"updated_at >= ${i}")
        params.append(updated_after)
        i += 1

    if updated_before is not None:
        conditions.append(f"updated_at <= ${i}")
        params.append(updated_before)
        i += 1

    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
    lim_p = i
    off_p = i + 1
    params.extend([limit, offset])

    sql = f"""
        SELECT order_id, status, destination, delivery_date, items, contact, payment, messages,
               pickup, flight_number, arrival_time, booking_doc,
               created_at, updated_at
        FROM orders{where}
        ORDER BY updated_at DESC
        LIMIT ${lim_p} OFFSET ${off_p}
    """

    async with pool.acquire() as conn:
        rows = await conn.fetch(sql, *params)

    return [
        {
            "orderId": r["order_id"],
            "status": r["status"],
            "destination": _jsonb_load(r["destination"]),
            "deliveryDate": r["delivery_date"],
            "items": _jsonb_load(r["items"]),
            "contact": _jsonb_load(r["contact"]),
            "payment": _jsonb_load(r["payment"]),
            "messages": _jsonb_load(r["messages"]),
            "pickup": _jsonb_load(r["pickup"]) or {},
            "flightNumber": r["flight_number"] or "",
            "arrivalTime": r["arrival_time"] or "",
            "bookingDoc": _jsonb_load(r["booking_doc"]) or {},
            "createdAt": _ts_iso(r["created_at"]),
            "updatedAt": _ts_iso(r["updated_at"]),
        }
        for r in rows
    ]


async def shipment_get_latest_for_order(order_id: str) -> dict | None:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT shipandco_shipment_id, label_url, tracking_numbers, carrier, created_at
            FROM shipments
            WHERE order_id = $1
            ORDER BY created_at DESC
            LIMIT 1
            """,
            order_id,
        )
    if row is None:
        return None
    tn = _jsonb_load(row["tracking_numbers"])
    return {
        "shipmentId": row["shipandco_shipment_id"],
        "labelUrl": row["label_url"] or None,
        "trackingNumbers": tn if isinstance(tn, list) else [],
        "carrier": row["carrier"] or None,
        "createdAt": _ts_iso(row["created_at"]),
    }


async def order_events_list_for_order(order_id: str, limit: int = 200) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, order_id, event_type, actor_role, payload, created_at
            FROM order_events
            WHERE order_id = $1
            ORDER BY created_at ASC
            LIMIT $2
            """,
            order_id,
            limit,
        )
    return [
        {
            "id": r["id"],
            "orderId": r["order_id"],
            "eventType": r["event_type"],
            "actorRole": r["actor_role"],
            "payload": _jsonb_load(r["payload"]) or {},
            "createdAt": _ts_iso(r["created_at"]),
        }
        for r in rows
    ]


async def shipment_event_insert(
    order_id: str,
    shipment_id: str | None,
    event_type: str,
    actor_role: str | None = None,
    payload: dict | None = None,
) -> None:
    now = datetime.now(timezone.utc)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO shipment_events (order_id, shipment_id, event_type, actor_role, payload, occurred_at)
            VALUES ($1, $2, $3, $4, $5::jsonb, $6)
            """,
            order_id,
            shipment_id or "",
            event_type,
            actor_role,
            _jsonb_dumps(payload or {}),
            now,
        )


async def shipment_events_list(order_id: str, limit: int = 200) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, order_id, shipment_id, event_type, actor_role, payload, occurred_at
            FROM shipment_events
            WHERE order_id = $1
            ORDER BY occurred_at ASC
            LIMIT $2
            """,
            order_id,
            limit,
        )
    return [
        {
            "id": r["id"],
            "orderId": r["order_id"],
            "shipmentId": r["shipment_id"] or None,
            "eventType": r["event_type"],
            "actorRole": r["actor_role"],
            "payload": _jsonb_load(r["payload"]) or {},
            "occurredAt": _ts_iso(r["occurred_at"]),
        }
        for r in rows
    ]


async def payment_intent_upsert(
    order_id: str,
    provider: str,
    provider_intent_id: str,
    amount: int,
    currency: str,
    status: str,
    payload: dict | None = None,
) -> None:
    now = datetime.now(timezone.utc)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO payment_intents (
                order_id, provider, provider_intent_id, amount, currency, status, payload, created_at, updated_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8, $9)
            ON CONFLICT (provider, provider_intent_id) DO UPDATE SET
                status = EXCLUDED.status,
                amount = EXCLUDED.amount,
                currency = EXCLUDED.currency,
                payload = EXCLUDED.payload,
                updated_at = EXCLUDED.updated_at
            """,
            order_id,
            provider,
            provider_intent_id,
            amount,
            currency,
            status,
            _jsonb_dumps(payload or {}),
            now,
            now,
        )


async def payment_intents_list(order_id: str, limit: int = 50) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, order_id, provider, provider_intent_id, amount, currency, status, payload, created_at, updated_at
            FROM payment_intents
            WHERE order_id = $1
            ORDER BY updated_at DESC
            LIMIT $2
            """,
            order_id,
            limit,
        )
    return [
        {
            "id": r["id"],
            "orderId": r["order_id"],
            "provider": r["provider"],
            "providerIntentId": r["provider_intent_id"],
            "amount": r["amount"],
            "currency": r["currency"],
            "status": r["status"],
            "payload": _jsonb_load(r["payload"]) or {},
            "createdAt": _ts_iso(r["created_at"]),
            "updatedAt": _ts_iso(r["updated_at"]),
        }
        for r in rows
    ]


async def order_photo_insert(
    order_id: str,
    photo_path: str,
    mime_type: str | None = None,
    size_bytes: int = 0,
    photo_type: str = "evidence",
    uploaded_by: str | None = None,
) -> None:
    now = datetime.now(timezone.utc)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO order_photos (order_id, photo_path, mime_type, size_bytes, photo_type, uploaded_by, created_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            order_id,
            photo_path,
            mime_type or "",
            max(0, int(size_bytes)),
            photo_type or "evidence",
            uploaded_by,
            now,
        )


async def order_photos_list(order_id: str, limit: int = 200) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, order_id, photo_path, mime_type, size_bytes, photo_type, uploaded_by, created_at
            FROM order_photos
            WHERE order_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            order_id,
            limit,
        )
    return [
        {
            "id": r["id"],
            "orderId": r["order_id"],
            "photoPath": r["photo_path"],
            "mimeType": r["mime_type"] or None,
            "sizeBytes": r["size_bytes"],
            "photoType": r["photo_type"],
            "uploadedBy": r["uploaded_by"] or None,
            "createdAt": _ts_iso(r["created_at"]),
        }
        for r in rows
    ]


async def audit_action_insert(
    order_id: str,
    action_type: str,
    actor_role: str,
    actor_id: str | None = None,
    payload: dict | None = None,
) -> None:
    now = datetime.now(timezone.utc)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO order_audit_actions (order_id, action_type, actor_role, actor_id, payload, created_at)
            VALUES ($1, $2, $3, $4, $5::jsonb, $6)
            """,
            order_id,
            action_type,
            actor_role,
            actor_id,
            _jsonb_dumps(payload or {}),
            now,
        )


async def audit_actions_list(order_id: str, limit: int = 200) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, order_id, action_type, actor_role, actor_id, payload, created_at
            FROM order_audit_actions
            WHERE order_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            order_id,
            limit,
        )
    return [
        {
            "id": r["id"],
            "orderId": r["order_id"],
            "actionType": r["action_type"],
            "actorRole": r["actor_role"],
            "actorId": r["actor_id"] or None,
            "payload": _jsonb_load(r["payload"]) or {},
            "createdAt": _ts_iso(r["created_at"]),
        }
        for r in rows
    ]


async def order_message_insert(
    order_id: str,
    message_type: str,
    issue_type: str | None,
    title: str,
    body: str,
    actor_role: str | None = None,
) -> dict:
    now = datetime.now(timezone.utc)
    message_id = uuid.uuid4().hex

    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO order_messages (id, order_id, type, issue_type, title, body, created_at, read_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, NULL)
            """,
            message_id,
            order_id,
            message_type,
            issue_type,
            title,
            body,
            now,
        )

    # Also write to the order timeline as a best-effort audit trail.
    try:
        await order_event_insert(
            order_id=order_id,
            event_type="message_created",
            actor_role=actor_role,
            payload={"messageId": message_id, "type": message_type, "issueType": issue_type},
        )
    except Exception:
        # Never fail the main insert if timeline write fails.
        pass

    return {"messageId": message_id, "createdAt": _ts_iso(now)}


async def order_messages_list(
    order_id: str,
    limit: int = 200,
    unread_only: bool = False,
) -> list[dict]:
    pool = await get_pool()
    async with pool.acquire() as conn:
        if unread_only:
            rows = await conn.fetch(
                """
                SELECT id, type, issue_type, title, body, created_at, read_at
                FROM order_messages
                WHERE order_id = $1 AND read_at IS NULL
                ORDER BY created_at DESC
                LIMIT $2
                """,
                order_id,
                limit,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT id, type, issue_type, title, body, created_at, read_at
                FROM order_messages
                WHERE order_id = $1
                ORDER BY created_at DESC
                LIMIT $2
                """,
                order_id,
                limit,
            )

    return [
        {
            "id": r["id"],
            "type": r["type"],
            "issueType": r["issue_type"],
            "title": r["title"],
            "body": r["body"],
            "createdAt": _ts_iso(r["created_at"]),
            "readAt": _ts_iso(r["read_at"]) if r["read_at"] else None,
        }
        for r in rows
    ]


async def order_message_mark_read(
    order_id: str,
    message_id: str,
    read_at: datetime | None = None,
) -> None:
    now = read_at or datetime.now(timezone.utc)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE order_messages
            SET read_at = $3
            WHERE order_id = $1 AND id = $2
            """,
            order_id,
            message_id,
            now,
        )


async def order_status_update(
    order_id: str,
    status: str,
    actor_role: str | None = None,
    payload: dict | None = None,
) -> None:
    now = datetime.now(timezone.utc)
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            UPDATE orders
            SET status = $2, updated_at = $3
            WHERE order_id = $1
            """,
            order_id,
            status,
            now,
        )

    try:
        await order_event_insert(
            order_id=order_id,
            event_type="status_updated",
            actor_role=actor_role,
            payload={**(payload or {}), "status": status},
        )
    except Exception:
        pass
