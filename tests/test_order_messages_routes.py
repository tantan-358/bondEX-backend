import pytest

from app.routes import orders as orders_route


@pytest.mark.asyncio
async def test_create_order_message_calls_db_and_normalizes_actor_role(monkeypatch):
    calls = {}

    async def fake_order_get(order_id: str):
        return {"orderId": order_id}

    async def fake_order_message_insert(
        order_id: str,
        message_type: str,
        issue_type: str | None,
        title: str,
        body: str,
        actor_role: str | None = None,
    ):
        calls.update(
            {
                "orderId": order_id,
                "messageType": message_type,
                "issueType": issue_type,
                "title": title,
                "body": body,
                "actorRole": actor_role,
            }
        )
        return {"messageId": "m1", "createdAt": "2026-01-01T00:00:00Z"}

    monkeypatch.setattr(orders_route.db, "order_get", fake_order_get)
    monkeypatch.setattr(orders_route.db, "order_message_insert", fake_order_message_insert)

    body = orders_route.OrderMessageCreateBody(
        type="info",
        issueType="other",
        title="t",
        body="b",
        actorRole="admin",
    )
    out = await orders_route.create_order_message("order-1", body)

    assert out["ok"] is True
    assert out["messageId"] == "m1"
    assert calls["orderId"] == "order-1"
    assert calls["messageType"] == "info"
    assert calls["issueType"] == "other"
    assert calls["title"] == "t"
    assert calls["body"] == "b"
    assert calls["actorRole"] == "admin"


@pytest.mark.asyncio
async def test_list_order_messages_unread_only(monkeypatch):
    async def fake_order_get(order_id: str):
        return {"orderId": order_id}

    captured = {}

    async def fake_order_messages_list(order_id: str, limit: int = 200, unread_only: bool = False):
        captured["orderId"] = order_id
        captured["unreadOnly"] = unread_only
        return []

    monkeypatch.setattr(orders_route.db, "order_get", fake_order_get)
    monkeypatch.setattr(orders_route.db, "order_messages_list", fake_order_messages_list)

    out = await orders_route.list_order_messages("order-1", limit=10, unreadOnly=True)
    assert out == []
    assert captured["orderId"] == "order-1"
    assert captured["unreadOnly"] is True


@pytest.mark.asyncio
async def test_update_order_status_calls_db(monkeypatch):
    async def fake_order_get(order_id: str):
        return {"orderId": order_id}

    captured = {}

    async def fake_order_status_update(order_id: str, status: str, actor_role: str | None = None, payload=None):
        captured["orderId"] = order_id
        captured["status"] = status
        captured["actorRole"] = actor_role
        captured["payload"] = payload

    monkeypatch.setattr(orders_route.db, "order_get", fake_order_get)
    monkeypatch.setattr(orders_route.db, "order_status_update", fake_order_status_update)

    body = orders_route.OrderStatusUpdateBody(status="delivered", actorRole="system", payload={"k": "v"})
    out = await orders_route.update_order_status("order-1", body)

    assert out["ok"] is True
    assert captured["orderId"] == "order-1"
    assert captured["status"] == "delivered"
    assert captured["actorRole"] == "system"
    assert captured["payload"] == {"k": "v"}


@pytest.mark.asyncio
async def test_mark_order_message_read_calls_db(monkeypatch):
    async def fake_order_get(order_id: str):
        return {"orderId": order_id}

    captured = {}

    async def fake_order_message_mark_read(order_id: str, message_id: str, read_at=None):
        captured["orderId"] = order_id
        captured["messageId"] = message_id

    monkeypatch.setattr(orders_route.db, "order_get", fake_order_get)
    monkeypatch.setattr(orders_route.db, "order_message_mark_read", fake_order_message_mark_read)

    out = await orders_route.mark_order_message_read("order-1", "m1")
    assert out["ok"] is True
    assert captured["orderId"] == "order-1"
    assert captured["messageId"] == "m1"

