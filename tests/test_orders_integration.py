"""
Integration tests against a real PostgreSQL database.
Set DATABASE_URL or TEST_DATABASE_URL before running (e.g. postgresql://user:pass@localhost:5432/travelbag).
"""
import os

import pytest

INTEGRATION = os.getenv("DATABASE_URL") or os.getenv("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not INTEGRATION,
    reason="Set DATABASE_URL or TEST_DATABASE_URL to run PostgreSQL integration tests",
)


@pytest.mark.asyncio
async def test_order_upsert_events_shipment_roundtrip():
    from app import db

    await db.close_pool()
    await db.init_db()
    pool = await db.get_pool()
    oid = "pytest-order-integration-1"
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM orders WHERE order_id = $1", oid)

    try:
        await db.order_upsert(
            oid,
            "confirmed",
            {"name": "Test Dest"},
            "2025-01-01",
            [{"size": "M", "weight": 15}],
            {"email": "a@b.com", "phone": "+8100"},
            {"method": "card", "amount": 1000},
            [],
            pickup={"name": "Hotel A"},
            flight_number="NH100",
            arrival_time="15:30",
            booking_doc={"type": "pdf"},
        )
        await db.order_event_insert(
            oid,
            "pytest_marker",
            actor_role="system",
            payload={"k": "v"},
        )
        row = await db.order_get(oid)
        assert row is not None
        assert row["orderId"] == oid
        assert row["status"] == "confirmed"

        events = await db.order_events_list_for_order(oid)
        assert any(e["eventType"] == "pytest_marker" for e in events)

        await db.shipment_insert(
            oid,
            "shipandco-test-id",
            "https://example.com/label.pdf",
            ["TRACK1"],
            "yamato",
        )
        ship = await db.shipment_get_latest_for_order(oid)
        assert ship is not None
        assert ship["shipmentId"] == "shipandco-test-id"
        assert ship["trackingNumbers"] == ["TRACK1"]

        listed = await db.order_list(limit=10, status="confirmed")
        assert any(o["orderId"] == oid for o in listed)

        await db.shipment_event_insert(
            order_id=oid,
            shipment_id="shipandco-test-id",
            event_type="shipment_test_event",
            actor_role="system",
            payload={"k": "v"},
        )
        shipment_events = await db.shipment_events_list(oid)
        assert any(e["eventType"] == "shipment_test_event" for e in shipment_events)

        await db.payment_intent_upsert(
            order_id=oid,
            provider="stripe",
            provider_intent_id="pi_test_123",
            amount=1000,
            currency="jpy",
            status="created",
            payload={"source": "pytest"},
        )
        payments = await db.payment_intents_list(oid)
        assert any(p["providerIntentId"] == "pi_test_123" for p in payments)

        await db.order_photo_insert(
            order_id=oid,
            photo_path="/api/photos/photo-test.jpg",
            mime_type="image/jpeg",
            size_bytes=10,
            photo_type="evidence",
            uploaded_by="hotel_staff",
        )
        photos = await db.order_photos_list(oid)
        assert any(ph["photoPath"] == "/api/photos/photo-test.jpg" for ph in photos)

        await db.audit_action_insert(
            order_id=oid,
            action_type="status_override",
            actor_role="admin",
            actor_id="admin-1",
            payload={"to": "in_transit"},
        )
        actions = await db.audit_actions_list(oid)
        assert any(a["actionType"] == "status_override" for a in actions)

        msg = await db.order_message_insert(
            order_id=oid,
            message_type="action_required",
            issue_type="payment_failure",
            title="Payment issue",
            body="pytest body",
            actor_role="admin",
        )
        messages = await db.order_messages_list(oid, limit=10)
        assert any(m["id"] == msg["messageId"] for m in messages)

        unread = await db.order_messages_list(oid, limit=10, unread_only=True)
        assert any(m["id"] == msg["messageId"] for m in unread)

        await db.order_message_mark_read(oid, msg["messageId"])
        unread_after = await db.order_messages_list(oid, limit=10, unread_only=True)
        assert not any(m["id"] == msg["messageId"] for m in unread_after)

        await db.order_status_update(
            order_id=oid,
            status="in_transit",
            actor_role="system",
            payload={"via": "pytest"},
        )
        row2 = await db.order_get(oid)
        assert row2 is not None
        assert row2["status"] == "in_transit"

        events2 = await db.order_events_list_for_order(oid)
        assert any(e["eventType"] == "status_updated" for e in events2)
    finally:
        p = await db.get_pool()
        async with p.acquire() as conn:
            await conn.execute("DELETE FROM orders WHERE order_id = $1", oid)
        await db.close_pool()
