import hashlib
import hmac
import logging

from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel, Field, field_validator
from dotenv import load_dotenv

from services.geocode import geocode

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

load_dotenv()

app = FastAPI()

MAX_PLACES = 100
MAX_PLACE_LENGTH = 500


class GeocodeRequest(BaseModel):
    places: list[str] = Field(..., min_length=1, max_length=MAX_PLACES)

    @field_validator("places")
    @classmethod
    def validate_places(cls, v):
        for i, place in enumerate(v):
            stripped = place.strip()
            if not stripped:
                raise ValueError(f"places[{i}] must not be blank")
            if len(stripped) > MAX_PLACE_LENGTH:
                raise ValueError(f"places[{i}] exceeds {MAX_PLACE_LENGTH} characters")
        return v


class GeocodeResult(BaseModel):
    place: str
    latitude: float | None
    longitude: float | None
    confidence: float


class GeocodeResponse(BaseModel):
    results: list[GeocodeResult]


@app.post("/geocode")
async def geocode_endpoint(request: Request, body: GeocodeRequest):
    places = body.places

    from config import get_callback_secret
    secret = get_callback_secret()

    if secret:
        signature_header = request.headers.get("X-Signature", "")
        body_bytes = await request.body()
        expected_signature = hmac.new(
            secret.encode(),
            body_bytes,
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(signature_header, expected_signature):
            logger.warning("Invalid request signature")
            raise HTTPException(status_code=403, detail="Invalid signature")

    result = await geocode(places, secret or "")

    return {
        "results": result["results"],
        "signature": result.get("signature", ""),
    }
