-- Normalized order message storage for admin/hotel notifications.

CREATE TABLE IF NOT EXISTS order_messages (
    id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,

    type TEXT NOT NULL,
    issue_type TEXT,
    title TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',

    created_at TIMESTAMPTZ NOT NULL DEFAULT (timezone('utc', now())),
    read_at TIMESTAMPTZ NULL
);

CREATE INDEX IF NOT EXISTS idx_order_messages_order_id_created_at_desc
    ON order_messages (order_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_order_messages_order_id_read_at
    ON order_messages (order_id, read_at);

