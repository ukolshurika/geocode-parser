import hmac
import hashlib
import json
import pytest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient

from main import app


@pytest.fixture
def client():
    with patch.dict("os.environ", {"GEOCODE_CALLBACK_SECRET": "test_secret"}):
        with TestClient(app) as c:
            yield c


def _sign(body: str, secret: str) -> str:
    return hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()


class TestGeocodeEndpoint:
    def test_post_geocode_success(self, client):
        """Test successful POST /geocode returns results."""
        mock_results = [
            {"place": "Moscow", "latitude": 55.75, "longitude": 37.62, "confidence": 0.95},
            {"place": "paris", "latitude": 48.85, "longitude": 2.35, "confidence": 0.95},
        ]

        with patch("main.geocode", new_callable=AsyncMock) as mock_geocode:
            mock_geocode.return_value = {"results": mock_results, "signature": "abc123"}

            body = json.dumps({"places": ["Moscow", "Paris"]})
            sig = _sign(body, "test_secret")

            response = client.post(
                "/geocode",
                content=body,
                headers={"Content-Type": "application/json", "X-Signature": sig}
            )

            assert response.status_code == 200
            data = response.json()
            assert len(data["results"]) == 2
            assert data["results"][0]["place"] == "Moscow"
            assert data["results"][0]["latitude"] == 55.75
            assert data["results"][0]["longitude"] == 37.62
            assert data["results"][0]["confidence"] == 0.95

    def test_post_geocode_empty_places(self, client):
        """Test POST /geocode with empty places returns 422."""
        body = json.dumps({"places": []})
        sig = _sign(body, "test_secret")

        response = client.post(
            "/geocode",
            content=body,
            headers={"Content-Type": "application/json", "X-Signature": sig}
        )

        assert response.status_code == 422

    def test_post_geocode_missing_places(self, client):
        """Test POST /geocode with missing places field returns 422."""
        response = client.post(
            "/geocode",
            content=json.dumps({}),
            headers={"Content-Type": "application/json"}
        )

        assert response.status_code == 422

    def test_post_geocode_invalid_json(self, client):
        """Test POST /geocode with invalid JSON returns 422."""
        response = client.post(
            "/geocode",
            content="not json",
            headers={"Content-Type": "application/json"}
        )

        assert response.status_code == 422

    def test_post_geocode_invalid_signature(self, client):
        """Test POST /geocode with invalid signature returns 403."""
        body = json.dumps({"places": ["Moscow"]})
        wrong_sig = _sign("wrong body", "test_secret")

        response = client.post(
            "/geocode",
            content=body,
            headers={"Content-Type": "application/json", "X-Signature": wrong_sig}
        )

        assert response.status_code == 403

    def test_post_geocode_no_secret_configured(self, client):
        """Test POST /geocode works without signature when no secret configured."""
        mock_results = [
            {"place": "Moscow", "latitude": 55.75, "longitude": 37.62, "confidence": 0.95},
        ]

        with patch("main.geocode", new_callable=AsyncMock) as mock_geocode, \
             patch("config.get_callback_secret", return_value=""):
            mock_geocode.return_value = {"results": mock_results, "signature": ""}

            response = client.post(
                "/geocode",
                content=json.dumps({"places": ["Moscow"]}),
                headers={"Content-Type": "application/json"}
            )

            assert response.status_code == 200
            assert len(response.json()["results"]) == 1

    def test_post_geocode_multiple_places(self, client):
        """Test POST /geocode with many places returns results for all."""
        mock_results = [
            {"place": "Moscow", "latitude": 55.75, "longitude": 37.62, "confidence": 0.95},
            {"place": "Paris", "latitude": 48.85, "longitude": 2.35, "confidence": 0.99},
            {"place": "Tokyo", "latitude": 35.67, "longitude": 139.65, "confidence": 0.98},
        ]

        with patch("main.geocode", new_callable=AsyncMock) as mock_geocode:
            mock_geocode.return_value = {"results": mock_results, "signature": "abc"}

            body = json.dumps({"places": ["Moscow", "Paris", "Tokyo"]})
            sig = _sign(body, "test_secret")

            response = client.post(
                "/geocode",
                content=body,
                headers={"Content-Type": "application/json", "X-Signature": sig}
            )

            assert response.status_code == 200
            assert len(response.json()["results"]) == 3

    def test_post_geocode_with_null_coordinates(self, client):
        """Test POST /geocode handles null coordinates for unknown places."""
        mock_results = [
            {"place": "UnknownPlace", "latitude": None, "longitude": None, "confidence": 0.0},
        ]

        with patch("main.geocode", new_callable=AsyncMock) as mock_geocode:
            mock_geocode.return_value = {"results": mock_results, "signature": "abc"}

            body = json.dumps({"places": ["UnknownPlace"]})
            sig = _sign(body, "test_secret")

            response = client.post(
                "/geocode",
                content=body,
                headers={"Content-Type": "application/json", "X-Signature": sig}
            )

            assert response.status_code == 200
            data = response.json()
            assert data["results"][0]["latitude"] is None
            assert data["results"][0]["longitude"] is None
            assert data["results"][0]["confidence"] == 0.0

    def test_post_geocode_response_includes_signature(self, client):
        """Test POST /geocode response includes signature field."""
        mock_results = [
            {"place": "Moscow", "latitude": 55.75, "longitude": 37.62, "confidence": 0.95},
        ]

        with patch("main.geocode", new_callable=AsyncMock) as mock_geocode:
            mock_geocode.return_value = {"results": mock_results, "signature": "test_signature"}

            body = json.dumps({"places": ["Moscow"]})
            sig = _sign(body, "test_secret")

            response = client.post(
                "/geocode",
                content=body,
                headers={"Content-Type": "application/json", "X-Signature": sig}
            )

            assert response.status_code == 200
            assert response.json()["signature"] == "test_signature"

    def test_post_geocode_too_many_places(self, client):
        """Test POST /geocode with >100 places returns 422."""
        places = [f"Place {i}" for i in range(101)]
        response = client.post(
            "/geocode",
            content=json.dumps({"places": places}),
            headers={"Content-Type": "application/json"}
        )

        assert response.status_code == 422

    def test_post_geocode_blank_place(self, client):
        """Test POST /geocode with blank place name returns 422."""
        response = client.post(
            "/geocode",
            content=json.dumps({"places": ["  "]}),
            headers={"Content-Type": "application/json"}
        )

        assert response.status_code == 422

    def test_post_geocode_place_too_long(self, client):
        """Test POST /geocode with excessively long place name returns 422."""
        long_place = "x" * 501
        response = client.post(
            "/geocode",
            content=json.dumps({"places": [long_place]}),
            headers={"Content-Type": "application/json"}
        )

        assert response.status_code == 422
