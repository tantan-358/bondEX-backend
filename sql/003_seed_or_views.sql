-- Reserved for seeds or admin-friendly views. Safe empty / idempotent.

-- Example (uncomment when needed):
-- CREATE OR REPLACE VIEW orders_with_latest_shipment AS
-- SELECT o.*, s.shipandco_shipment_id AS latest_shipment_id
-- FROM orders o
-- LEFT JOIN LATERAL (
--   SELECT * FROM shipments WHERE order_id = o.order_id ORDER BY created_at DESC LIMIT 1
-- ) s ON true;
