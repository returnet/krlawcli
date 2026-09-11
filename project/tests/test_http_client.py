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


@pytest.mark.parametrize("operation,method,field,value", [
    ("get", "get", "text", "본문"),
    ("post", "post", "text", "검색"),
    ("get_bytes", "get", "content", b"pdf"),
])
def test_request_retries_then_returns_payload(operation, method, field, value):
    import requests

    client = HttpClient()
    response = MagicMock()
    setattr(response, field, value)
    kwargs = {"params": {"id": "1"}}
    if method == "post":
        kwargs.update(data={"q": "법"}, headers={"X-Test": "1"})
    with (
        patch.object(client._session, method, side_effect=[
            requests.exceptions.Timeout(), response,
        ]) as request,
        patch("project.core.http_client.time.sleep") as sleep,
    ):
        assert getattr(client, operation)("https://example.com", **kwargs) == value
    assert request.call_count == 2
    request.assert_called_with("https://example.com", timeout=30, **kwargs)
    sleep.assert_called_once_with(1)


@pytest.mark.parametrize("operation,method", [
    ("get", "get"), ("post", "post"), ("get_bytes", "get"),
])
@pytest.mark.parametrize("error_name,expected,attempts", [
    ("ConnectionError", "연결 실패", 4),
    ("Timeout", "타임아웃", 4),
    ("HTTPError", "HTTP 오류", 1),
    ("RequestException", "요청 실패", 1),
])
def test_request_failure_contract(operation, method, error_name, expected, attempts):
    import requests

    client = HttpClient()
    error = getattr(requests.exceptions, error_name)("failure")
    with (
        patch.object(client._session, method, side_effect=error) as request,
        patch("project.core.http_client.time.sleep") as sleep,
    ):
        with pytest.raises(NetworkError, match=expected):
            getattr(client, operation)("https://example.com")
    assert request.call_count == attempts
    assert [call.args[0] for call in sleep.call_args_list] == [1, 2, 4][:attempts - 1]
