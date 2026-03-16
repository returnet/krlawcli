import time

from project.core.cache import Cache


def test_cache_set_and_get(tmp_path):
    cache = Cache(cache_dir=tmp_path)
    key = cache.make_key("https://example.com")
    cache.set(key, "hello")
    assert cache.get(key) == "hello"


def test_cache_miss_returns_none(tmp_path):
    cache = Cache(cache_dir=tmp_path)
    key = cache.make_key("https://example.com")
    assert cache.get(key) is None


def test_cache_expiry(tmp_path):
    cache = Cache(cache_dir=tmp_path, ttl_hours=0)
    key = cache.make_key("https://example.com")
    cache.set(key, "data")
    # TTL = 0 seconds → 이미 만료
    time.sleep(0.01)
    assert cache.get(key) is None


def test_cache_key_differs_by_params(tmp_path):
    cache = Cache(cache_dir=tmp_path)
    key1 = cache.make_key("https://example.com", {"q": "형법"})
    key2 = cache.make_key("https://example.com", {"q": "민법"})
    assert key1 != key2


def test_cache_key_same_params_different_order(tmp_path):
    cache = Cache(cache_dir=tmp_path)
    key1 = cache.make_key("https://example.com", {"a": "1", "b": "2"})
    key2 = cache.make_key("https://example.com", {"b": "2", "a": "1"})
    assert key1 == key2


def test_cache_clear(tmp_path):
    cache = Cache(cache_dir=tmp_path)
    key = cache.make_key("https://example.com")
    cache.set(key, "data")
    cache.clear()
    assert cache.get(key) is None


def test_cache_unicode_content(tmp_path):
    cache = Cache(cache_dir=tmp_path)
    key = cache.make_key("https://example.com/law")
    cache.set(key, "형법 제1조: 범죄의 성립과 처벌")
    assert cache.get(key) == "형법 제1조: 범죄의 성립과 처벌"
