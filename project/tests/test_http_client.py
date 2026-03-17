from unittest.mock import MagicMock, patch

import pytest

from project.core.cache import Cache
from project.core.exceptions import NetworkError
from project.core.http_client import HttpClient


def test_get_returns_text():
    client = HttpClient()
    mock_response = MagicMock()
    mock_response.text = "<html>test</html>"
    mock_response.raise_for_status = MagicMock()

    with patch.object(client._session, "get", return_value=mock_response):
        result = client.get("https://example.com", use_cache=False)

    assert result == "<html>test</html>"


def test_get_uses_cache(tmp_path):
    cache = Cache(cache_dir=tmp_path)
    client = HttpClient(cache=cache)

    key = cache.make_key("https://example.com")
    cache.set(key, "<html>cached</html>")

    result = client.get("https://example.com", use_cache=True)
    assert result == "<html>cached</html>"


def test_get_stores_in_cache(tmp_path):
    cache = Cache(cache_dir=tmp_path)
    client = HttpClient(cache=cache)

    mock_response = MagicMock()
    mock_response.text = "<html>fresh</html>"
    mock_response.raise_for_status = MagicMock()

    with patch.object(client._session, "get", return_value=mock_response):
        client.get("https://example.com", use_cache=True)

    key = cache.make_key("https://example.com")
    assert cache.get(key) == "<html>fresh</html>"


def test_get_raises_network_error_on_connection_failure():
    import requests
    client = HttpClient()

    with patch.object(
        client._session,
        "get",
        side_effect=requests.exceptions.ConnectionError("connection refused"),
    ):
        with pytest.raises(NetworkError):
            client.get("https://example.com", use_cache=False)


def test_get_raises_network_error_on_http_error():
    import requests
    client = HttpClient()

    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("404")

    with patch.object(client._session, "get", return_value=mock_response):
        with pytest.raises(NetworkError):
            client.get("https://example.com", use_cache=False)
