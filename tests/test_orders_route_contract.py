import pytest

from app.routes import orders as orders_route


@pytest.mark.asyncio
async def test_upsert_order_accepts_optional_operational_fields(monkeypatch):
    captured: dict = {}

    async def fake_order_upsert(**kwargs):
        captured.update(kwargs)

    async def fake_order_event_insert(*args, **kwargs):
        return None

    monkeypatch.setattr(orders_route.db, "order_upsert", fake_order_upsert)
    monkeypatch.setattr(orders_route.db, "order_event_insert", fake_order_event_insert)

    body = orders_route.OrderUpsertBody(
        orderId="order-1",
        status="confirmed",
        destination={"name": "Kyoto"},
        deliveryDate="2026-04-02",
        items=[],
        contact={"email": "a@b.com"},
        payment={"amount": 1000},
        messages=[],
        pickup={"name": "Hotel"},
        flightNumber="NH001",
        arrivalTime="16:00",
        bookingDoc={"id": "doc-1"},
        sourceRole="traveler",
    )
    out = await orders_route.upsert_order(body)
    assert out["ok"] is True
    assert captured["pickup"] == {"name": "Hotel"}
    assert captured["flight_number"] == "NH001"
    assert captured["arrival_time"] == "16:00"
    assert captured["booking_doc"] == {"id": "doc-1"}
