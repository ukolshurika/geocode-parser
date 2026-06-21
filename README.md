# geocode-parser

FastAPI microservice for LLM-based geocoding using YandexGPT. Converts text place names into lat/lng coordinates.

## Endpoints

### `POST /geocode`

Accepts a list of place names, returns coordinates with confidence scores.

**Request:**

```json
{
  "places": ["Moscow", "Paris", "London"]
}
```

**Response:**

```json
{
  "results": [
    { "place": "Moscow", "latitude": 55.7558, "longitude": 37.6173, "confidence": 0.99 },
    { "place": "Paris", "latitude": 48.8566, "longitude": 2.3522, "confidence": 0.99 },
    { "place": "London", "latitude": 51.5074, "longitude": -0.1278, "confidence": 0.99 }
  ],
  "signature": "<HMAC-SHA256>"
}
```

- Max 100 places per request
- Max 500 characters per place name
- HMAC-SHA256 signature verification on requests (header `X-Signature`)
- In-memory cache by normalized place name

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `YANDEX_API_KEY` | yes | YandexGPT API key |
| `YANDEX_FOLDER_ID` | yes | YandexGPT folder ID |
| `GEOCODE_CALLBACK_SECRET` | no | HMAC secret for request/response signing |

Copy `.env.example` to `.env` and fill in the values.

## Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run locally
uvicorn main:app --host 0.0.0.0 --port 8002 --reload

# Run tests
pytest -v
```

## Docker

```bash
docker build -t geocode-parser .
docker run -p 8002:8002 --env-file .env geocode-parser
```
