import httpx 
from app .config import get_settings 


class ShipAndCoClient :
    """Async HTTP client for Ship&co API with x-access-token auth."""

    def __init__ (self ,token :str |None =None ,base_url :str |None =None )->None :
        settings =get_settings ()
        self ._token =token or settings .SHIPANDCO_API_TOKEN 
        self ._base_url =(base_url or settings .SHIPANDCO_BASE_URL ).rstrip ("/")
        self ._client :httpx .AsyncClient |None =None 

    async def _get_client (self )->httpx .AsyncClient :
        if self ._client is None or self ._client .is_closed :
            self ._client =httpx .AsyncClient (
            base_url =f"{self._base_url}/v1",
            headers ={
            "x-access-token":self ._token ,
            "Content-Type":"application/json",
            },
            timeout =30.0 ,
            )
        return self ._client 

    async def close (self )->None :
        if self ._client and not self ._client .is_closed :
            await self ._client .aclose ()
            self ._client =None 

    async def request (
    self ,
    method :str ,
    path :str ,
    *,
    json :dict |None =None ,
    params :dict |None =None ,
    )->httpx .Response :
        client =await self ._get_client ()
        response =await client .request (method ,path ,json =json ,params =params )
        return response 
