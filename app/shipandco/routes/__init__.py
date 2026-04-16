from .addresses import router as addresses_router 
from .carriers import router as carriers_router 
from .rates import router as rates_router 
from .shipments import router as shipments_router 
from .tracking import router as tracking_router 

__all__ =[
"addresses_router",
"carriers_router",
"rates_router",
"shipments_router",
"tracking_router",
]
