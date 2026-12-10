from __future__ import annotations

import hashlib
import math
import re
from typing import Sequence

import httpx
import numpy as np

from backend.app.core.config import get_settings

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_\-\.]+|[\u4e00-\u9fff]")

_STOPWORDS = {
    "的", "了", "是", "在", "我", "你", "他", "她", "它", "们", "有", "吗", "呢", "啊", "吧",
    "请", "问", "帮", "一", "下", "个", "和", "与", "对", "把", "给", "要", "这", "那", "会",
    "就", "都", "也", "很", "到", "说", "看", "写", "做", "用", "去", "来", "上", "中", "里",
    "a", "an", "the", "is", "are", "to", "for", "of", "in", "on", "and", "or", "my", "me", "i",
}


def tokenize_bilingual(text: str) -> list[str]:
    """Lightweight bilingual tokenizer (English words/SKUs + Chinese unigrams & bigrams).

    Filters high-frequency stopwords to prevent false-positive RAG hits on out-of-domain queries.
    Zero heavy dependencies (no jieba/PyTorch), ideal for 2C2G servers.
    """
    raw = _TOKEN_RE.findall(text.lower())
    tokens: list[str] = []
    cjk_run: list[str] = []

    def flush_cjk():
        if not cjk_run:
            return
        for ch in cjk_run:
            if ch not in _STOPWORDS:
                tokens.append(ch)
        for i in range(len(cjk_run) - 1):
            bg = cjk_run[i] + cjk_run[i + 1]
            if not (cjk_run[i] in _STOPWORDS and cjk_run[i + 1] in _STOPWORDS):
                tokens.append(bg)
        cjk_run.clear()

    for item in raw:
        if len(item) == 1 and "\u4e00" <= item <= "\u9fff":
            cjk_run.append(item)
        else:
            flush_cjk()
            if item not in _STOPWORDS:
                tokens.append(item)
    flush_cjk()
    return tokens


def _local_hash_embedding(text: str, dim: int = 256) -> list[float]:
    """Deterministic zero-dependency feature-hashing vector fallback."""
    vec = np.zeros(dim, dtype=np.float32)
    tokens = tokenize_bilingual(text)
    if not tokens:
        return vec.tolist()
    for tok in tokens:
        h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=8).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        # Give slightly higher weight to multi-char terms (SKUs, bigrams, English words)
        weight = 1.5 if len(tok) >= 2 else 0.8
        vec[idx] += sign * weight
    norm = float(np.linalg.norm(vec))
    if norm > 1e-9:
        vec /= norm
    return [round(float(x), 5) for x in vec]


def embed_texts(texts: Sequence[str]) -> tuple[list[list[float]], str]:
    """Embed texts via OpenAI-compatible API if configured; else fall back to lightweight local vectors."""
    settings = get_settings()
    if settings.embedding_api_key.strip():
        try:
            url = settings.embedding_base_url.rstrip("/") + "/embeddings"
            resp = httpx.post(
                url,
                headers={"Authorization": f"Bearer {settings.embedding_api_key.strip()}"},
                json={"model": settings.embedding_model, "input": list(texts)},
                timeout=15.0,
            )
            resp.raise_for_status()
            data = resp.json()["data"]
            data.sort(key=lambda x: x["index"])
            return [item["embedding"] for item in data], f"api:{settings.embedding_model}"
        except Exception:
            # Graceful failover to local lightweight embedding
            pass

    return [_local_hash_embedding(t) for t in texts], "local:hash-256"


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom <= 1e-9 or math.isnan(denom):
        return 0.0
    return float(np.dot(va, vb) / denom)
