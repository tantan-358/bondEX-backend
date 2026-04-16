-- Indexes for list/filter and timelines (idempotent)

CREATE INDEX IF NOT EXISTS idx_orders_updated_at ON orders (updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_orders_status ON orders (status);

CREATE INDEX IF NOT EXISTS idx_shipments_order_id_created ON shipments (order_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_order_events_order_id_created ON order_events (order_id, created_at DESC);
