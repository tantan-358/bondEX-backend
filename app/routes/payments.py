from fastapi import APIRouter, HTTPException

from app.config import get_settings

try:
    import stripe
except Exception:  # pragma: no cover
    stripe = None


router = APIRouter(prefix="/payments", tags=["payments"])


@router.post("/create-intent")
async def create_intent(payload: dict):
    """
    Create a Stripe PaymentIntent (test mode when using test keys).

    Expects:
      - orderId: string
      - amount: integer (JPY)
      - currency: string (default: jpy)
    """
    settings = get_settings()
    if not settings.STRIPE_SECRET_KEY:
        raise HTTPException(status_code=500, detail="Stripe is not configured (missing STRIPE_SECRET_KEY)")
    if stripe is None:
        raise HTTPException(status_code=500, detail="Stripe dependency not installed")

    order_id = payload.get("orderId")
    amount = payload.get("amount")
    currency = (payload.get("currency") or "jpy").lower()

    if not isinstance(order_id, str) or not order_id.strip():
        raise HTTPException(status_code=400, detail="orderId is required")
    if not isinstance(amount, int) or amount <= 0:
        raise HTTPException(status_code=400, detail="amount must be a positive integer")
    if currency != "jpy":
        raise HTTPException(status_code=400, detail="only jpy is supported")

    stripe.api_key = settings.STRIPE_SECRET_KEY

    try:
        intent = stripe.PaymentIntent.create(
            amount=amount,
            currency=currency,
            automatic_payment_methods={
                "enabled": True,
                # Required for redirect-based methods (PayPay, WeChat Pay, etc.)
                "allow_redirects": "always",
            },
            metadata={"order_id": order_id},
        )
    except stripe.error.StripeError as e:
        message = getattr(e, "user_message", None) or str(e)
        raise HTTPException(status_code=400, detail=message)

    return {
        "clientSecret": intent.get("client_secret"),
        "paymentIntentId": intent.get("id"),
    }

