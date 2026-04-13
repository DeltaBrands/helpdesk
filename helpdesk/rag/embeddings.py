"""Gemini text-embedding-004 client with LRU cache."""
from __future__ import annotations

import hashlib
import time
from collections import OrderedDict

import requests

EMBED_URL = (
    "https://generativelanguage.googleapis.com/v1beta/"
    "models/gemini-embedding-001:embedContent?key={key}"
)
EMBED_DIM = 768
_CACHE: "OrderedDict[str, list[float]]" = OrderedDict()
_CACHE_MAX = 500


def _cache_key(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _cache_get(key: str) -> list[float] | None:
    if key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key]
    return None


def _cache_put(key: str, value: list[float]) -> None:
    _CACHE[key] = value
    _CACHE.move_to_end(key)
    while len(_CACHE) > _CACHE_MAX:
        _CACHE.popitem(last=False)


def embed_text(text: str) -> list[float]:
    """Return 768-dim embedding for text, or [] on failure."""
    if not text or not text.strip():
        return []
    key = _cache_key(text)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    try:
        from helpdesk.llm_integration import get_api_key

        api_key = get_api_key()
        if not api_key:
            return []
        url = EMBED_URL.format(key=api_key)
        payload = {
            "model": "models/gemini-embedding-001",
            "content": {"parts": [{"text": text}]},
        }
        resp = requests.post(url, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json() or {}
        values = (data.get("embedding") or {}).get("values") or []
        if not isinstance(values, list):
            return []
        vec = [float(v) for v in values]
        _cache_put(key, vec)
        return vec
    except Exception:
        return []


def embed_batch(texts: list[str], batch_size: int = 10) -> list[list[float]]:
    """Sequentially embed a list of texts, sleeping briefly between calls."""
    out: list[list[float]] = []
    for i, t in enumerate(texts):
        out.append(embed_text(t))
        if (i + 1) % max(1, batch_size) == 0:
            time.sleep(0.1)
        else:
            time.sleep(0.05)
    return out
