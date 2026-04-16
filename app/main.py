from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import db
from app.config import get_settings
from app.routes import orders_router
from app.routes import operations_router
from app.routes import payments_router
from app.routes import photos_router
from app.shipandco.client import ShipAndCoClient
from app.shipandco.routes import (
    addresses_router,
    carriers_router,
    rates_router,
    shipments_router,
    tracking_router,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.init_db()
    client = ShipAndCoClient()
    app.state.shipandco_client = client
    try:
        yield
    finally:
        await db.close_pool()
        await client.close()


app = FastAPI(
    title="BondEx Backend",
    description="Ship&co API proxy for BondEx luggage delivery.",
    lifespan=lifespan,
)

settings = get_settings()
cors_origins = [o.strip() for o in (settings.CORS_ORIGINS or "").split(",") if o.strip()]
cors_origin_regex = (getattr(settings, "CORS_ORIGIN_REGEX", "") or "").strip() or None

allow_all_origins = any(o == "*" for o in cors_origins)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allow_all_origins else (cors_origins or ["http://localhost:3000"]),
    allow_origin_regex=None if allow_all_origins else cors_origin_regex,
    # `allow_credentials=True` is invalid with wildcard origins per the CORS spec.
    allow_credentials=False if allow_all_origins else True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(orders_router, prefix="/api")
app.include_router(operations_router, prefix="/api")
app.include_router(payments_router, prefix="/api")
app.include_router(photos_router, prefix="/api")
app.include_router(shipments_router, prefix="/api")
app.include_router(rates_router, prefix="/api")
app.include_router(tracking_router, prefix="/api")
app.include_router(addresses_router, prefix="/api")
app.include_router(carriers_router, prefix="/api")
