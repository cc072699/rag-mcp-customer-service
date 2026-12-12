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

# Domain synonym clusters for Chinese apparel retail & city-delivery support
_SYNONYM_GROUPS: list[tuple[str, set[str]]] = [
    ("syn_wash_care", {"干洗", "水洗", "机洗", "手洗", "洗护", "保养", "清洗", "洗衣机", "暴晒", "缩水", "起球"}),
    ("syn_size_fit", {"尺码", "码数", "身高", "体重", "偏大", "偏小", "合身", "穿什么码", "选码", "几码"}),
    ("syn_refund_return", {"退货", "退款", "退钱", "售后", "无理由", "运费险", "吊牌", "换货", "换码", "换尺码"}),
    ("syn_flash_delivery", {"闪送", "同城", "骑手", "即时配送", "小时达", "超时", "延误", "赔付", "补偿", "配送费"}),
    ("syn_pickup_store", {"自提", "到店", "门店", "试穿", "预留", "保留", "旗舰店", "附近"}),
    ("syn_group_buy", {"团购", "批发", "定制", "刺绣", "logo", "年会", "工服", "专票", "报价", "采购", "企业"}),
    ("syn_member_promo", {"黑金", "会员", "满减", "折扣", "优惠", "积分", "生日", "礼遇", "活动"}),
    ("syn_fabric_warmth", {"羊绒", "羊毛", "美利奴", "鸭绒", "羽绒", "加绒", "保暖", "真丝", "桑蚕丝", "长绒棉", "多少度"}),
]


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


def _expand_domain_concepts(text: str) -> list[str]:
    low = text.lower()
    concepts: list[str] = []
    for tag, keywords in _SYNONYM_GROUPS:
        if any(k in low for k in keywords):
            concepts.append(tag)
    return concepts


def _local_semantic_embedding(text: str, dim: int = 512) -> list[float]:
    """512-dim zero-dependency semantic vector with Chinese apparel synonym concept expansion."""
    vec = np.zeros(dim, dtype=np.float32)
    tokens = tokenize_bilingual(text)
    concepts = _expand_domain_concepts(text)
    if not tokens and not concepts:
        return vec.tolist()

    for tok in tokens:
        h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=8).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        weight = 1.6 if len(tok) >= 2 else 0.75
        vec[idx] += sign * weight

    # Inject higher-weight domain concept anchors so synonymous queries align smoothly
    for tag in concepts:
        h = int(hashlib.blake2b(tag.encode("utf-8"), digest_size=8).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        vec[idx] += sign * 2.4

    norm = float(np.linalg.norm(vec))
    if norm > 1e-9:
        vec /= norm
    return [round(float(x), 5) for x in vec]


def get_active_embedding_info() -> dict[str, str | bool]:
    settings = get_settings()
    has_api = bool(settings.embedding_api_key.strip())
    return {
        "api_configured": has_api,
        "provider": f"api:{settings.embedding_model}" if has_api else "local:domain-synonym-512",
        "model": settings.embedding_model if has_api else "domain-synonym-512 (轻量本地语义向量)",
        "base_url": settings.embedding_base_url,
    }


def embed_texts(texts: Sequence[str]) -> tuple[list[list[float]], str]:
    """Embed texts via OpenAI-compatible API if configured; else fall back to 512-dim local semantic vectors."""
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
            pass

    return [_local_semantic_embedding(t) for t in texts], "local:domain-synonym-512"


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom <= 1e-9 or math.isnan(denom):
        return 0.0
    return float(np.dot(va, vb) / denom)
