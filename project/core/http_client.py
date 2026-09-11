import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from project.core.cache import Cache
from project.core.exceptions import NetworkError

_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

_RETRY_DELAYS = [1, 2, 4]


class HttpClient:
    def __init__(self, cache: Cache | None = None) -> None:
        self._cache = cache
        self._session = requests.Session()
        self._session.headers.update(_DEFAULT_HEADERS)
        retry = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry)
        self._session.mount("https://", adapter)
        self._session.mount("http://", adapter)

    def get(
        self, url: str, params: dict | None = None, use_cache: bool = True
    ) -> str:
        if use_cache and self._cache:
            key = self._cache.make_key(url, params)
            cached = self._cache.get(key)
            if cached is not None:
                return cached

        response = self._request("get", url, params=params)
        text = response.text
        if use_cache and self._cache:
            self._cache.set(self._cache.make_key(url, params), text)
        return text

    def post(
        self,
        url: str,
        params: dict | None = None,
        data: dict | None = None,
        headers: dict | None = None,
    ) -> str:
        return self._request(
            "post", url, params=params, data=data, headers=headers
        ).text

    def get_bytes(self, url: str, params: dict | None = None) -> bytes:
        return self._request("get", url, params=params).content

    def _request(self, method: str, url: str, **kwargs) -> requests.Response:
        request = getattr(self._session, method)
        for attempt, delay in enumerate([0] + _RETRY_DELAYS):
            if delay:
                time.sleep(delay)
            try:
                response = request(url, timeout=30, **kwargs)
                response.raise_for_status()
                return response
            except requests.exceptions.ConnectionError as e:
                if attempt == len(_RETRY_DELAYS):
                    raise NetworkError(f"연결 실패: {url}") from e
            except requests.exceptions.Timeout as e:
                if attempt == len(_RETRY_DELAYS):
                    raise NetworkError(f"타임아웃: {url}") from e
            except requests.exceptions.HTTPError as e:
                raise NetworkError(f"HTTP 오류: {e}") from e
            except requests.exceptions.RequestException as e:
                raise NetworkError(f"요청 실패: {e}") from e
        raise NetworkError(f"최대 재시도 초과: {url}")

    def set_cookie(self, name: str, value: str, domain: str, path: str = "/") -> None:
        self._session.cookies.set(name, value, domain=domain, path=path)
