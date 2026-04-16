from .operations import router as operations_router
from .orders import router as orders_router
from .payments import router as payments_router
from .photos import router as photos_router

__all__ = ["orders_router", "payments_router", "photos_router", "operations_router"]
