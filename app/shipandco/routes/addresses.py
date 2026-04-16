from fastapi import APIRouter ,Request 
from app .shipandco .routes ._helpers import response_from_shipandco 

router =APIRouter (prefix ="/addresses",tags =["addresses"])


@router .post ("")
async def create_address (request :Request ):
    """POST /v1/addresses — register shipping address."""
    client =request .app .state .shipandco_client 
    body =await request .json ()
    resp =await client .request ("POST","/addresses",json =body )
    return response_from_shipandco (resp )


@router .get ("")
async def list_addresses (request :Request ):
    """GET /v1/addresses — list registered addresses."""
    client =request .app .state .shipandco_client 
    resp =await client .request ("GET","/addresses")
    return response_from_shipandco (resp )
