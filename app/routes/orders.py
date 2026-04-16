from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import db

router = APIRouter(prefix="/orders", tags=["orders"])

_VALID_ROLES = frozenset({"traveler", "hotel_staff", "admin", "system"})


def _normalize_role(role: str | None) -> str:
    if role and role.strip() and role.strip() in _VALID_ROLES:
        return role.strip()
    return "traveler"


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if value is None or not str(value).strip():
        return None
    s = str(value).strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


class OrderUpsertBody(BaseModel):
    """Same shape as frontend BondexOrderSnapshot (+ optional sourceRole)."""

    orderId: str = Field(..., min_length=1)
    status: str = ""
    destination: dict = Field(default_factory=dict)
    deliveryDate: str = ""
    items: list = Field(default_factory=list)
    contact: dict = Field(default_factory=dict)
    payment: dict = Field(default_factory=dict)
    messages: list = Field(default_factory=list)
    pickup: dict = Field(default_factory=dict)
    flightNumber: str = ""
    arrivalTime: str = ""
    bookingDoc: dict = Field(default_factory=dict)
    sourceRole: str | None = None


@router.get("")
async def list_orders(
    limit: int = 100,
    offset: int = 0,
    status: str | None = None,
    updated_after: str | None = None,
    updated_before: str | None = None,
):
    """List orders from PostgreSQL (newest first). Optional filters for admin."""
    ua = _parse_iso_datetime(updated_after)
    ub = _parse_iso_datetime(updated_before)
    orders = await db.order_list(
        limit=limit,
        offset=offset,
        status=status,
        updated_after=ua,
        updated_before=ub,
    )
    return orders


@router.post("")
async def upsert_order(body: OrderUpsertBody):
    """Persist or update a full order snapshot (traveler, hotel staff, or admin)."""
    await db.order_upsert(
        order_id=body.orderId,
        status=body.status or "waiting",
        destination=body.destination,
        delivery_date=body.deliveryDate or "",
        items=body.items,
        contact=body.contact,
        payment=body.payment,
        messages=body.messages,
        pickup=body.pickup,
        flight_number=body.flightNumber or "",
        arrival_time=body.arrivalTime or "",
        booking_doc=body.bookingDoc,
    )
    role = _normalize_role(body.sourceRole)
    await db.order_event_insert(
        body.orderId,
        "order_snapshot",
        actor_role=role,
        payload={"status": body.status},
    )

    pay = body.payment if isinstance(body.payment, dict) else {}
    intent_id = pay.get("paymentIntentId")
    if isinstance(intent_id, str) and intent_id.strip():
        try:
            amount = int(pay.get("amount") or 0)
            await db.payment_intent_upsert(
                order_id=body.orderId,
                provider="stripe",
                provider_intent_id=intent_id.strip(),
                amount=amount if amount > 0 else 1,
                currency="jpy",
                status="succeeded",
                payload={"source": "order_snapshot"},
            )
            await db.order_event_insert(
                body.orderId,
                "payment_intent_recorded",
                actor_role=role,
                payload={"provider": "stripe", "paymentIntentId": intent_id.strip()},
            )
        except Exception:
            pass

    return {"ok": True, "orderId": body.orderId}


@router.get("/{order_id}/events")
async def get_order_events(order_id: str, limit: int = 200):
    """Append-only timeline for an order."""
    order = await db.order_get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    events = await db.order_events_list_for_order(order_id, limit=limit)
    return events


@router.get("/{order_id}")
async def get_order(order_id: str):
    """Get one order by id; includes latest shipment if any."""
    order = await db.order_get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    shipment = await db.shipment_get_latest_for_order(order_id)
    if shipment:
        order["shipment"] = shipment
    return order


class OrderStatusUpdateBody(BaseModel):
    status: str = Field(..., min_length=1)
    actorRole: str | None = None
    payload: dict[str, Any] | None = None


def _normalize_actor_role(role: str | None, default_role: str = "system") -> str:
    if role and role.strip() and role.strip() in _VALID_ROLES:
        return role.strip()
    return default_role


@router.post("/{order_id}/status")
async def update_order_status(order_id: str, body: OrderStatusUpdateBody):
    order = await db.order_get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    await db.order_status_update(
        order_id=order_id,
        status=body.status,
        actor_role=_normalize_actor_role(body.actorRole),
        payload=body.payload or {},
    )
    return {"ok": True}


class OrderMessageCreateBody(BaseModel):
    type: str = Field(..., min_length=1, description="info | warning | action_required")
    issueType: str | None = None
    title: str = Field(..., min_length=0)
    body: str = Field(..., min_length=0)
    actorRole: str | None = None


@router.get("/{order_id}/messages")
async def list_order_messages(order_id: str, limit: int = 200, unreadOnly: bool = False):
    order = await db.order_get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    return await db.order_messages_list(
        order_id=order_id,
        limit=limit,
        unread_only=unreadOnly,
    )


@router.post("/{order_id}/messages")
async def create_order_message(order_id: str, body: OrderMessageCreateBody):
    order = await db.order_get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    msg = await db.order_message_insert(
        order_id=order_id,
        message_type=body.type,
        issue_type=body.issueType,
        title=body.title,
        body=body.body,
        actor_role=_normalize_actor_role(body.actorRole, default_role="admin"),
    )
    return {"ok": True, "messageId": msg.get("messageId")}


@router.patch("/{order_id}/messages/{message_id}/read")
async def mark_order_message_read(order_id: str, message_id: str):
    order = await db.order_get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    await db.order_message_mark_read(order_id=order_id, message_id=message_id)
    return {"ok": True}
