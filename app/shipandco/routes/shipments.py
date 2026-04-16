import logging

from fastapi import APIRouter, Request

from app import db
from app.config import get_settings
from app.shipandco.routes._helpers import response_from_shipandco

router = APIRouter(prefix="/shipments", tags=["shipments"])
logger = logging.getLogger("bondex.shipments")


def _carrier_type_from_service(service: str) -> str:
    """Derive carrier type from service (e.g. yamato_regular -> yamato)."""
    if not service or not isinstance(service, str):
        return ""
    return service.split("_")[0].lower()


@router.post("")
async def create_shipment(request: Request):
    """POST /v1/shipments — create shipment. Optional body.bondex_order is stored in PostgreSQL; omitted from Ship&co request. Test mode from SHIPANDCO_TEST."""
    client = request.app.state.shipandco_client
    body = await request.json()
    shipandco_body = {k: v for k, v in body.items() if k != "bondex_order"}
    # Force Ship&co test flag from backend env (single source of truth)
    setup = shipandco_body.get("setup")
    if isinstance(setup, dict):
        setup = {**setup, "test": get_settings().SHIPANDCO_TEST}
    else:
        setup = {"test": get_settings().SHIPANDCO_TEST}
    shipandco_body["setup"] = setup

    # Resolve carrier_id only when neither carrier (by name) nor carrier_id is set (avoids MISMATCH_CARRIER)
    setup_dict = setup or {}
    carrier_id = setup_dict.get("carrier_id")
    carrier_name = setup_dict.get("carrier")
    if (not carrier_name or (isinstance(carrier_name, str) and not carrier_name.strip())) and (
        not carrier_id or (isinstance(carrier_id, str) and not carrier_id.strip())
    ):
        service = setup_dict.get("service") or "yamato_regular"
        want_type = _carrier_type_from_service(service)
        if want_type:
            carriers_resp = await client.request("GET", "/carriers")
            if 200 <= carriers_resp.status_code < 300:
                try:
                    carriers_data = carriers_resp.json()
                    carriers = carriers_data if isinstance(carriers_data, list) else (carriers_data.get("carriers") or [])
                    for c in carriers:
                        if isinstance(c, dict) and (c.get("type") or "").lower() == want_type:
                            cid = c.get("id")
                            if cid:
                                setup["carrier_id"] = str(cid)
                                break
                except Exception:
                    pass
    shipandco_body["setup"] = setup
    print("shipandco_body", shipandco_body)
    resp = await client.request("POST", "/shipments", json=shipandco_body)

    # Always log upstream response (helpful when Ship&co rejects the request).
    try:
        logger.info("Ship&co POST /shipments -> %s %s", resp.status_code, resp.text)
    except Exception:
        logger.info("Ship&co POST /shipments -> %s (no body)", resp.status_code)

    if 200 <= resp.status_code < 300:
        try:
            data = resp.json()
        except Exception:
            data = {}
        order_id = (body.get("setup") or {}).get("ref_number") or (body.get("bondex_order") or {}).get("orderId")
        bondex = body.get("bondex_order")

        order_id_for_upsert = (bondex or {}).get("orderId") if isinstance(bondex, dict) else None
        order_id_for_upsert = order_id_for_upsert or order_id
        source_role = body.get("source_role") or body.get("sourceRole") or "hotel_staff"
        if source_role not in ("traveler", "hotel_staff", "admin", "system"):
            source_role = "hotel_staff"
        # Persistence is best-effort; never fail the API call if PostgreSQL fails.
        try:
            if bondex and isinstance(bondex, dict) and order_id_for_upsert:
                await db.order_upsert(
                    order_id=order_id_for_upsert,
                    status=bondex.get("status") or "checked_in",
                    destination=bondex.get("destination") or {},
                    delivery_date=bondex.get("deliveryDate") or "",
                    items=bondex.get("items") or [],
                    contact=bondex.get("contact") or {},
                    payment=bondex.get("payment") or {},
                    messages=bondex.get("messages") or [],
                )
                await db.order_event_insert(
                    order_id_for_upsert,
                    "order_updated",
                    actor_role=source_role,
                    payload={"status": bondex.get("status") or "checked_in", "via": "shipment_create"},
                )

            if order_id:
                delivery = data.get("delivery") or {}
                await db.shipment_insert(
                    order_id=order_id,
                    shipandco_shipment_id=data.get("id") or "",
                    label_url=delivery.get("label"),
                    tracking_numbers=delivery.get("tracking_numbers") or [],
                    carrier=delivery.get("carrier"),
                )
                await db.shipment_event_insert(
                    order_id=order_id,
                    shipment_id=data.get("id") or "",
                    event_type="shipment_created",
                    actor_role=source_role,
                    payload={
                        "carrier": delivery.get("carrier"),
                        "tracking_numbers": delivery.get("tracking_numbers") or [],
                        "status_code": resp.status_code,
                    },
                )
                await db.order_event_insert(
                    order_id,
                    "shipment_created",
                    actor_role="system",
                    payload={
                        "shipandco_shipment_id": data.get("id") or "",
                        "carrier": delivery.get("carrier"),
                        "tracking_numbers": delivery.get("tracking_numbers") or [],
                    },
                )
        except Exception:
            logger.exception(
                "PostgreSQL persistence failed for create_shipment (order_id=%s)",
                order_id_for_upsert or order_id,
            )

    return response_from_shipandco(resp)


@router.get("")
async def list_shipments(
    request: Request,
    carrier: str | None = None,
    scope: str | None = None,
    state: str | None = None,
    page: int | None = None,
    per_page: int | None = None,
):
    """GET /v1/shipments — list shipments (query: carrier, scope, state, pagination)."""
    client = request.app.state.shipandco_client
    params = {}
    if carrier is not None:
        params["carrier"] = carrier
    if scope is not None:
        params["scope"] = scope
    if state is not None:
        params["state"] = state
    if page is not None:
        params["page"] = page
    if per_page is not None:
        params["per_page"] = per_page
    resp = await client.request("GET", "/shipments", params=params or None)
    try:
        for row in (resp.json() if 200 <= resp.status_code < 300 else []):
            if isinstance(row, dict):
                setup = row.get("setup") or {}
                order_id = setup.get("ref_number")
                if order_id:
                    await db.shipment_event_insert(
                        order_id=order_id,
                        shipment_id=str(row.get("id") or ""),
                        event_type="shipment_listed",
                        actor_role="system",
                        payload={"status_code": resp.status_code},
                    )
    except Exception:
        pass
    return response_from_shipandco(resp)


@router.get("/{shipment_id}")
async def get_shipment(request: Request, shipment_id: str):
    """GET /v1/shipments/:id — get shipment by id."""
    client = request.app.state.shipandco_client
    resp = await client.request("GET", f"/shipments/{shipment_id}")
    try:
        if 200 <= resp.status_code < 300:
            data = resp.json()
            setup = (data or {}).get("setup") or {}
            order_id = setup.get("ref_number")
            if order_id:
                await db.shipment_event_insert(
                    order_id=order_id,
                    shipment_id=shipment_id,
                    event_type="shipment_fetched",
                    actor_role="system",
                    payload={"status_code": resp.status_code},
                )
    except Exception:
        pass
    return response_from_shipandco(resp)


@router.delete("/{shipment_id}")
async def delete_shipment(request: Request, shipment_id: str):
    """DELETE /v1/shipments/:id — delete shipment."""
    client = request.app.state.shipandco_client
    pre = await client.request("GET", f"/shipments/{shipment_id}")
    order_id = None
    try:
        if 200 <= pre.status_code < 300:
            data = pre.json()
            order_id = ((data or {}).get("setup") or {}).get("ref_number")
    except Exception:
        order_id = None
    resp = await client.request("DELETE", f"/shipments/{shipment_id}")
    try:
        if order_id:
            await db.shipment_event_insert(
                order_id=order_id,
                shipment_id=shipment_id,
                event_type="shipment_deleted",
                actor_role="system",
                payload={"status_code": resp.status_code},
            )
    except Exception:
        pass
    return response_from_shipandco(resp)
