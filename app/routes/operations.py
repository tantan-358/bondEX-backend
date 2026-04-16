from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import db

router = APIRouter(prefix="/orders", tags=["operations"])

_VALID_ROLES = {"traveler", "hotel_staff", "admin", "system"}


def _normalize_role(role: str) -> str:
    role_s = (role or "").strip()
    if role_s in _VALID_ROLES:
        return role_s
    return "admin"


class AuditActionBody(BaseModel):
    actionType: str = Field(..., min_length=1)
    actorRole: str = "admin"
    actorId: str | None = None
    payload: dict = Field(default_factory=dict)


@router.post("/{order_id}/audit-actions")
async def create_audit_action(order_id: str, body: AuditActionBody):
    order = await db.order_get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    await db.audit_action_insert(
        order_id=order_id,
        action_type=body.actionType,
        actor_role=_normalize_role(body.actorRole),
        actor_id=body.actorId,
        payload=body.payload,
    )
    await db.order_event_insert(
        order_id,
        "audit_action",
        actor_role=_normalize_role(body.actorRole),
        payload={"actionType": body.actionType},
    )
    return {"ok": True}


@router.get("/{order_id}/audit-actions")
async def list_audit_actions(order_id: str, limit: int = 200):
    return await db.audit_actions_list(order_id=order_id, limit=limit)


@router.get("/{order_id}/shipment-events")
async def list_shipment_events(order_id: str, limit: int = 200):
    return await db.shipment_events_list(order_id=order_id, limit=limit)


@router.get("/{order_id}/payments")
async def list_payments(order_id: str, limit: int = 50):
    return await db.payment_intents_list(order_id=order_id, limit=limit)


@router.get("/{order_id}/photos")
async def list_photos(order_id: str, limit: int = 200):
    return await db.order_photos_list(order_id=order_id, limit=limit)
