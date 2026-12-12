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

# Domain synonym clusters for Chinese 3C / camera / electronic device rental support
_SYNONYM_GROUPS: list[tuple[str, set[str]]] = [
    ("syn_camera_gear", {"相机", "微单", "镜头", "卡口", "索尼", "富士", "大疆", "pocket", "a7m4", "x100", "无人机", "稳定器", "演唱会", "三星", "s24"}),
    ("syn_pricing_deposit", {"租金", "押金", "免押", "芝麻", "阶梯", "折扣", "计费", "在途", "逾期", "续租", "包邮", "起租"}),
    ("syn_damage_insurance", {"安心保", "定损", "划痕", "摔坏", "进水", "碎屏", "炸机", "赔付", "赔偿", "免赔", "遗失", "丢失"}),
    ("syn_troubleshoot", {"报错", "故障", "黑屏", "对焦", "存储卡", "格式化", "禁飞区", "指南针", "调平", "发热", "密码", "查找我的"}),
    ("syn_flash_delivery", {"闪送", "同城", "骑手", "小时达", "超时", "延误", "赔付", "补偿", "配送费", "防水袋", "顺丰"}),
    ("syn_pickup_store", {"自提", "到店", "门店", "试机", "取还", "预留", "验机", "体验店", "附近"}),
    ("syn_enterprise_rental", {"团租", "企业", "展会", "剧组", "批量", "专票", "对公", "月结", "备用机", "驻场", "报价"}),
    ("syn_refund_hitl", {"退租", "退款", "取消", "改址", "改地址", "人工", "审批", "主管", "投诉"}),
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
