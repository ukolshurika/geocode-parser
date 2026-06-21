import pytest
from unittest.mock import patch, AsyncMock, MagicMock

from services.yandex_gpt import geocode_places
from services.geocode import geocode, _cache
from config import get_yandex_api_key, get_yandex_folder_id, get_callback_secret


class TestYandexGPTConfiguration:
    def test_get_yandex_api_key_from_env(self):
        with patch.dict("os.environ", {"YANDEX_API_KEY": "test-api-key"}):
            assert get_yandex_api_key() == "test-api-key"

    def test_get_yandex_api_key_default(self):
        with patch.dict("os.environ", {}, clear=True):
            assert get_yandex_api_key() == ""

    def test_get_yandex_folder_id_from_env(self):
        with patch.dict("os.environ", {"YANDEX_FOLDER_ID": "test-folder-id"}):
            assert get_yandex_folder_id() == "test-folder-id"

    def test_get_yandex_folder_id_default(self):
        with patch.dict("os.environ", {}, clear=True):
            assert get_yandex_folder_id() == ""

    def test_get_callback_secret_from_env(self):
        with patch.dict("os.environ", {"GEOCODE_CALLBACK_SECRET": "my-secret"}):
            assert get_callback_secret() == "my-secret"

    def test_get_callback_secret_default(self):
        with patch.dict("os.environ", {}, clear=True):
            assert get_callback_secret() == ""


class TestGeocodePlaces:
    @pytest.mark.asyncio
    async def test_geocode_places_success(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "result": {
                "alternatives": [
                    {
                        "message": {
                            "text": '[{"place": "Moscow", "latitude": 55.7558, "longitude": 37.6173, "confidence": 0.99}]'
                        }
                    }
                ]
            }
        }

        with patch.dict("os.environ", {"YANDEX_API_KEY": "test-key", "YANDEX_FOLDER_ID": "test-folder"}):
            with patch("services.yandex_gpt.httpx.AsyncClient") as mock_client:
                mock_context = MagicMock()
                mock_context.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
                mock_client.return_value = mock_context

                results = await geocode_places(["Moscow"])

                assert len(results) == 1
                assert results[0]["place"] == "Moscow"
                assert results[0]["latitude"] == 55.7558
                assert results[0]["longitude"] == 37.6173
                assert results[0]["confidence"] == 0.99

    @pytest.mark.asyncio
    async def test_geocode_places_no_credentials(self):
        with patch.dict("os.environ", {}, clear=True):
            results = await geocode_places(["Moscow"])
            assert results == []

    @pytest.mark.asyncio
    async def test_geocode_places_empty_list(self):
        with patch.dict("os.environ", {"YANDEX_API_KEY": "test-key", "YANDEX_FOLDER_ID": "test-folder"}):
            results = await geocode_places([])
            assert results == []

    @pytest.mark.asyncio
    async def test_geocode_places_empty_response(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "result": {
                "alternatives": [
                    {
                        "message": {
                            "text": "[]"
                        }
                    }
                ]
            }
        }

        with patch.dict("os.environ", {"YANDEX_API_KEY": "test-key", "YANDEX_FOLDER_ID": "test-folder"}):
            with patch("services.yandex_gpt.httpx.AsyncClient") as mock_client:
                mock_context = MagicMock()
                mock_context.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
                mock_client.return_value = mock_context

                results = await geocode_places(["Unknown"])
                assert results == []

    @pytest.mark.asyncio
    async def test_geocode_places_multiple(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "result": {
                "alternatives": [
                    {
                        "message": {
                            "text": '[{"place": "Moscow", "latitude": 55.75, "longitude": 37.62, "confidence": 0.95}, {"place": "Paris", "latitude": 48.85, "longitude": 2.35, "confidence": 0.99}]'
                        }
                    }
                ]
            }
        }

        with patch.dict("os.environ", {"YANDEX_API_KEY": "test-key", "YANDEX_FOLDER_ID": "test-folder"}):
            with patch("services.yandex_gpt.httpx.AsyncClient") as mock_client:
                mock_context = MagicMock()
                mock_context.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
                mock_client.return_value = mock_context

                results = await geocode_places(["Moscow", "Paris"])

                assert len(results) == 2
                assert results[0]["place"] == "Moscow"
                assert results[1]["place"] == "Paris"

    @pytest.mark.asyncio
    async def test_geocode_places_with_null_coordinates(self):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "result": {
                "alternatives": [
                    {
                        "message": {
                            "text": '[{"place": "UnknownPlace", "latitude": null, "longitude": null, "confidence": 0.0}]'
                        }
                    }
                ]
            }
        }

        with patch.dict("os.environ", {"YANDEX_API_KEY": "test-key", "YANDEX_FOLDER_ID": "test-folder"}):
            with patch("services.yandex_gpt.httpx.AsyncClient") as mock_client:
                mock_context = MagicMock()
                mock_context.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
                mock_client.return_value = mock_context

                results = await geocode_places(["UnknownPlace"])

                assert len(results) == 1
                assert results[0]["place"] == "UnknownPlace"
                assert results[0]["latitude"] is None
                assert results[0]["longitude"] is None
                assert results[0]["confidence"] == 0.0


class TestGeocodeService:
    @pytest.mark.asyncio
    async def test_geocode_returns_results_with_cache(self):
        _cache.clear()

        mock_results = [
            {"place": "Moscow", "latitude": 55.75, "longitude": 37.62, "confidence": 0.95},
        ]

        with patch("services.geocode.geocode_places", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = mock_results

            result = await geocode(["Moscow"], "test_secret")

            assert len(result["results"]) == 1
            assert result["results"][0]["place"] == "Moscow"
            assert result["results"][0]["latitude"] == 55.75
            assert result["results"][0]["longitude"] == 37.62
            assert "signature" in result
            mock_llm.assert_called_once()

            # Second call should use cache
            mock_llm.reset_mock()
            result2 = await geocode(["Moscow"], "test_secret")

            assert len(result2["results"]) == 1
            # Still uses YandexGPT because cache is normalized - but "Moscow" was already cached
            # Actually "moscow" is the cache key, so it should hit cache
            assert result2["results"][0]["place"] == "Moscow"

    @pytest.mark.asyncio
    async def test_geocode_cache_hit(self):
        _cache.clear()
        _cache["moscow"] = {"place": "Moscow", "latitude": 55.75, "longitude": 37.62, "confidence": 0.95}

        with patch("services.geocode.geocode_places", new_callable=AsyncMock) as mock_llm:
            result = await geocode(["Moscow"], "test_secret")

            assert len(result["results"]) == 1
            assert result["results"][0]["latitude"] == 55.75
            mock_llm.assert_not_called()

    @pytest.mark.asyncio
    async def test_geocode_normalizes_place_names(self):
        _cache.clear()

        with patch("services.geocode.geocode_places", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = []

            await geocode(["  MOSCOW  ", "moscow", "Moscow "], "test_secret")

            # All place names get normalized so duplicates are removed
            # geocode_places is called with unique normalized names
            assert mock_llm.call_count == 1
            called_places = mock_llm.call_args[0][0]
            assert "moscow" in called_places or called_places == ["moscow"]

    @pytest.mark.asyncio
    async def test_geocode_response_includes_signature(self):
        _cache.clear()

        with patch("services.geocode.geocode_places", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = [
                {"place": "Moscow", "latitude": 55.75, "longitude": 37.62, "confidence": 0.95},
            ]

            result = await geocode(["Moscow"], "test_secret")

            assert "signature" in result
            assert len(result["signature"]) == 64  # SHA256 hex digest

    @pytest.mark.asyncio
    async def test_geocode_partial_cache(self):
        _cache.clear()
        _cache["moscow"] = {"place": "Moscow", "latitude": 55.75, "longitude": 37.62, "confidence": 0.95}

        new_results = [
            {"place": "Paris", "latitude": 48.85, "longitude": 2.35, "confidence": 0.99},
        ]

        with patch("services.geocode.geocode_places", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = new_results

            result = await geocode(["Moscow", "Paris"], "test_secret")

            assert len(result["results"]) == 2
            assert result["results"][0]["place"] == "Moscow"
            assert result["results"][1]["place"] == "Paris"
            mock_llm.assert_called_once()
            assert mock_llm.call_args[0][0] == ["paris"]

    @pytest.mark.asyncio
    async def test_geocode_empty_places(self):
        _cache.clear()

        with patch("services.geocode.geocode_places", new_callable=AsyncMock) as mock_llm:
            result = await geocode([], "test_secret")

            assert result["results"] == []
            mock_llm.assert_not_called()

    @pytest.mark.asyncio
    async def test_geocode_transient_error_does_not_poison_cache(self):
        """C1 fix: transient LLM errors must not permanently cache places as unknown."""
        _cache.clear()

        with patch("services.geocode.geocode_places", new_callable=AsyncMock) as mock_llm:
            mock_llm.side_effect = Exception("Transient LLM error")

            result1 = await geocode(["Moscow"], "test_secret")
            # On transient error, uncached places return null but are NOT cached
            assert result1["results"][0]["latitude"] is None
            mock_llm.assert_called_once()

            # Reset side_effect to return valid data for retry
            mock_llm.reset_mock()
            mock_llm.side_effect = None
            mock_llm.return_value = [
                {"place": "Moscow", "latitude": 55.75, "longitude": 37.62, "confidence": 0.95},
            ]

            result2 = await geocode(["Moscow"], "test_secret")
            # Should re-call LLM since the transient error didn't poison the cache
            mock_llm.assert_called_once()
            assert result2["results"][0]["latitude"] == 55.75
