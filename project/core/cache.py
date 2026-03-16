import hashlib
import json
import time
from pathlib import Path


class Cache:
    def __init__(self, cache_dir: Path | None = None, ttl_hours: int = 24) -> None:
        self.cache_dir = cache_dir or Path.home() / ".cache" / "klaw"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl_seconds = ttl_hours * 3600

    def make_key(self, url: str, params: dict | None = None) -> str:
        raw = url
        if params:
            raw += "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        return hashlib.sha256(raw.encode()).hexdigest()

    def get(self, key: str) -> str | None:
        data_path = self.cache_dir / key
        meta_path = self.cache_dir / f"{key}.meta"
        if not data_path.exists() or not meta_path.exists():
            return None
        try:
            meta = json.loads(meta_path.read_text())
            if time.time() - meta["timestamp"] > self.ttl_seconds:
                data_path.unlink(missing_ok=True)
                meta_path.unlink(missing_ok=True)
                return None
            return data_path.read_text(encoding="utf-8")
        except (json.JSONDecodeError, KeyError, OSError):
            return None

    def set(self, key: str, value: str) -> None:
        data_path = self.cache_dir / key
        meta_path = self.cache_dir / f"{key}.meta"
        data_path.write_text(value, encoding="utf-8")
        meta_path.write_text(json.dumps({"timestamp": time.time()}))

    def clear(self) -> None:
        for f in self.cache_dir.iterdir():
            f.unlink(missing_ok=True)
