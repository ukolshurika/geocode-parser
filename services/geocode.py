import hashlib
import hmac
import json
import logging

from services.yandex_gpt import geocode_places

logger = logging.getLogger(__name__)

_cache: dict[str, dict] = {}


def _normalize(place: str) -> str:
    return place.lower().strip()


def _sign_response(body: str, secret: str) -> str:
    return hmac.new(
        secret.encode(),
        body.encode(),
        hashlib.sha256
    ).hexdigest()


async def geocode(places: list[str], secret: str) -> dict:
    """
    Geocode a list of place names into coordinates using YandexGPT with in-memory cache.

    Args:
        places: List of place name strings to geocode
        secret: HMAC secret for signing the response

    Returns:
        Dict with 'results' key containing list of geocode results
        and 'signature' key for HMAC verification.
    """
    normalized = [_normalize(p) for p in places]
    unique = list(dict.fromkeys(normalized))

    uncached = [u for u in unique if u not in _cache]

    if uncached:
        try:
            llm_results = await geocode_places(uncached)
        except Exception:
            logger.exception("Failed to geocode places via LLM, skipping batch")
            llm_results = None

        if llm_results is not None:
            for r in llm_results:
                key = _normalize(r.get("place", ""))
                if key:
                    _cache[key] = {
                        "place": r.get("place", ""),
                        "latitude": r.get("latitude"),
                        "longitude": r.get("longitude"),
                        "confidence": r.get("confidence", 0.0),
                    }
            for p in uncached:
                if p not in _cache:
                    _cache[p] = {
                        "place": p,
                        "latitude": None,
                        "longitude": None,
                        "confidence": 0.0,
                    }

    results = []
    for n in normalized:
        entry = _cache.get(n, {
            "place": n,
            "latitude": None,
            "longitude": None,
            "confidence": 0.0,
        })
        results.append(entry)

    body = json.dumps({"results": results}, separators=(",", ":"))
    signature = _sign_response(body, secret)

    return {
        "results": results,
        "signature": signature,
    }
