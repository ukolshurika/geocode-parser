import json
import logging

import httpx

from config import get_yandex_api_key, get_yandex_folder_id

logger = logging.getLogger(__name__)


async def geocode_places(places: list[str]) -> list[dict]:
    """
    Sends place names to YandexGPT API to geocode into lat/lng coordinates.

    Args:
        places: List of place name strings

    Returns:
        List of dicts with structure: [{place: str, latitude: float, longitude: float, confidence: float}]
    """
    api_key = get_yandex_api_key()
    folder_id = get_yandex_folder_id()

    if not api_key or not folder_id:
        logger.warning("YandexGPT API credentials not configured")
        return []

    if not places:
        return []

    url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"

    places_list = "\n".join(f"- {p}" for p in places)

    prompt = f"""Ты — геокодер. Для каждого места из списка ниже верни его географические координаты (широту и долготу) и уверенность в определении.

Если место не удаётся однозначно идентифицировать, укажи наиболее вероятные координаты и confidence < 0.5.

Список мест:
{places_list}

Примеры:
- "Москва" → {{"place": "Москва", "latitude": 55.7558, "longitude": 37.6173, "confidence": 0.99}}
- "Paris" → {{"place": "Paris", "latitude": 48.8566, "longitude": 2.3522, "confidence": 0.99}}
- "Неизвестное Место XYZ" → {{"place": "Неизвестное Место XYZ", "latitude": null, "longitude": null, "confidence": 0.0}}
- "Лондон" → {{"place": "Лондон", "latitude": 51.5074, "longitude": -0.1278, "confidence": 0.99}}
- "д. Петровка" → {{"place": "д. Петровка", "latitude": null, "longitude": null, "confidence": 0.2}}

Верни ТОЛЬКО JSON-массив объектов, по одному на каждое место из списка, в том же порядке.
Каждый объект должен содержать поля: place (строка), latitude (число или null), longitude (число или null), confidence (число от 0 до 1).
Не добавляй пояснений, комментариев или markdown-разметки."""

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Api-Key {api_key}"
    }

    payload = {
        "modelUri": f"gpt://{folder_id}/yandexgpt-lite/latest",
        "completionOptions": {
            "stream": False,
            "temperature": 0,
            "maxTokens": 8000
        },
        "messages": [
            {
                "role": "user",
                "text": prompt
            }
        ]
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()

            result = response.json()

            if "result" in result and "alternatives" in result["result"]:
                alternatives = result["result"]["alternatives"]
                if alternatives and len(alternatives) > 0:
                    message_text = alternatives[0].get("message", {}).get("text", "")
                    message_text = message_text.strip()

                    start_idx = message_text.find("[")
                    end_idx = message_text.rfind("]")

                    if start_idx != -1 and end_idx != -1:
                        json_str = message_text[start_idx:end_idx + 1]
                        results = json.loads(json_str)
                        logger.info(f"Geocoded {len(results)} places")
                        return results
                    else:
                        logger.warning("No JSON array found in YandexGPT response")
                        return []

            logger.warning("Unexpected response format from YandexGPT")
            return []

    except httpx.HTTPError as e:
        logger.error(f"HTTP error calling YandexGPT API: {e}")
        raise
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing JSON from YandexGPT response: {e}")
        return []
    except Exception as e:
        logger.error(f"Error calling YandexGPT API: {e}")
        raise
