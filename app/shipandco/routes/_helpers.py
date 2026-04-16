import httpx 
from fastapi import Response 


RATE_LIMIT_HEADERS =("x-api-call-limit","x-api-call-reset")


def response_from_shipandco (resp :httpx .Response )->Response :
    """Build FastAPI Response from Ship&co httpx response, forwarding status, body, and rate-limit headers."""
    headers ={
    k :v for k ,v in resp .headers .items ()if k .lower ()in RATE_LIMIT_HEADERS 
    }
    media_type =resp .headers .get ("content-type","application/json")
    return Response (
    content =resp .content ,
    status_code =resp .status_code ,
    media_type =media_type ,
    headers =headers ,
    )
