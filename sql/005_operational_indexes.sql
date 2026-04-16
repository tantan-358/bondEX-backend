-- Indexes for operational table access patterns.

CREATE INDEX IF NOT EXISTS idx_shipment_events_order_id_occurred
    ON shipment_events (order_id, occurred_at DESC);

CREATE INDEX IF NOT EXISTS idx_shipment_events_event_type
    ON shipment_events (event_type);

CREATE INDEX IF NOT EXISTS idx_payment_intents_order_id_updated
    ON payment_intents (order_id, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_payment_intents_status
    ON payment_intents (status);

CREATE INDEX IF NOT EXISTS idx_order_photos_order_id_created
    ON order_photos (order_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_order_audit_actions_order_id_created
    ON order_audit_actions (order_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_order_audit_actions_action_type
    ON order_audit_actions (action_type);
