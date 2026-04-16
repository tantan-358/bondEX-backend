from fastapi import APIRouter ,Request 
from app .shipandco .routes ._helpers import response_from_shipandco 

router =APIRouter (prefix ="/carriers",tags =["carriers"])


@router .get ("")
async def list_carriers (request :Request ):
    """GET /v1/carriers — list registered carriers."""
    client =request .app .state .shipandco_client 
    resp =await client .request ("GET","/carriers")
    return response_from_shipandco (resp )
