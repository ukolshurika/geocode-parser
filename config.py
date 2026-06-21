import os


def get_yandex_api_key() -> str:
    """Returns the YandexGPT API key from environment variable."""
    return os.environ.get("YANDEX_API_KEY", "")


def get_yandex_folder_id() -> str:
    """Returns the YandexGPT folder ID from environment variable."""
    return os.environ.get("YANDEX_FOLDER_ID", "")


def get_callback_secret() -> str:
    """Returns the HMAC secret for signing responses."""
    return os.environ.get("GEOCODE_CALLBACK_SECRET", "")
