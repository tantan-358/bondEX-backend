from fastapi import APIRouter ,Request 
from app .shipandco .routes ._helpers import response_from_shipandco 

router =APIRouter (prefix ="/tracking",tags =["tracking"])


@router .get ("/{carrier}/{tracking_number:path}")
async def get_tracking (request :Request ,carrier :str ,tracking_number :str ):
    """GET /v1/tracking/:carrier/:trackingNumber — get tracking info."""
    client =request .app .state .shipandco_client 
    resp =await client .request (
    "GET",f"/tracking/{carrier}/{tracking_number}"
    )
    return response_from_shipandco (resp )
