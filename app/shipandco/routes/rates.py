from fastapi import APIRouter ,Request 
from app .shipandco .routes ._helpers import response_from_shipandco 

router =APIRouter (prefix ="/rates",tags =["rates"])


@router .post ("")
async def list_rates (request :Request ):
    """POST /v1/rates — get shipping rates for given address/parcel/setup."""
    client =request .app .state .shipandco_client 
    body =await request .json ()
    resp =await client .request ("POST","/rates",json =body )
    return response_from_shipandco (resp )
