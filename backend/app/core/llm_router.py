from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from typing import Any

import httpx

from backend.app.core.config import get_settings
from backend.app.db.models import UsageMetric
from backend.app.db.session import get_db_session, init_db


# Approximate CNY cost per 1M tokens (DeepSeek / Qwen-7B class pricing)
_PRICE_PER_1M_CNY = {
    "fast": (0.8, 2.0),     # (input, output)
    "strong": (2.0, 8.0),
    "local_mock": (0.0, 0.0),
}


@dataclass
class LLMCallResult:
    content: str
    model_used: str
    tier: str
    prompt_tokens: int
    completion_tokens: int
    cost_cny: float
    latency_ms: int
    fallback_triggered: bool = False
    cache_hit: bool = False


class SimpleTTLCache:
    def __init__(self, ttl_seconds: int = 600, max_items: int = 256) -> None:
        self._ttl = ttl_seconds
        self._max = max_items
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if not entry:
            return None
        expires_at, value = entry
        if time.time() > expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        if len(self._store) >= self._max:
            oldest = next(iter(self._store))
            self._store.pop(oldest, None)
        self._store[key] = (time.time() + self._ttl, value)


class ModelRouterGateway:
    """Tiered LLM Router with automatic primary->fallback failover, TTL cache & daily token budget guard."""

    def __init__(self) -> None:
        self.cache = SimpleTTLCache(ttl_seconds=600)
        self._daily_tokens_used = 0
        self._budget_day = time.strftime("%Y-%m-%d")

    def _check_budget(self) -> bool:
        today = time.strftime("%Y-%m-%d")
        if today != self._budget_day:
            self._budget_day = today
            self._daily_tokens_used = 0
        return self._daily_tokens_used < get_settings().daily_token_budget

    @staticmethod
    def estimate_cost_cny(tier: str, prompt_tokens: int, completion_tokens: int) -> float:
        in_price, out_price = _PRICE_PER_1M_CNY.get(tier, (2.0, 8.0))
        return round((prompt_tokens * in_price + completion_tokens * out_price) / 1_000_000.0, 6)

    def _call_openai_compat(
        self,
        api_key: str,
        base_url: str,
        model: str,
        messages: list[dict[str, Any]],
        temperature: float = 0.25,
    ) -> dict[str, Any]:
        url = base_url.rstrip("/") + "/chat/completions"
        resp = httpx.post(
            url,
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": 1024,
            },
            timeout=float(get_settings().llm_timeout_seconds),
        )
        resp.raise_for_status()
        data = resp.json()
        msg = data.get("choices", [{}])[0].get("message", {})
        if not (msg.get("content") or "").strip():
            raise ValueError(f"Model {model} returned empty content")
        return data

    def generate(
        self,
        messages: list[dict[str, Any]],
        tier: str = "fast",
        cache_key_seed: str | None = None,
    ) -> LLMCallResult | None:
        """Call live LLM with failover & budget guard. Returns None when running in zero-key local deterministic mode."""
        settings = get_settings()
        if not settings.has_live_llm or not self._check_budget():
            return None

        cache_key = None
        if cache_key_seed:
            cache_key = hashlib.md5(f"{tier}:{cache_key_seed}".encode("utf-8")).hexdigest()
            cached = self.cache.get(cache_key)
            if cached is not None:
                return LLMCallResult(
                    content=cached["content"],
                    model_used=cached["model_used"],
                    tier=tier,
                    prompt_tokens=0,
                    completion_tokens=0,
                    cost_cny=0.0,
                    latency_ms=2,
                    cache_hit=True,
                )

        model = settings.llm_strong_model if tier == "strong" else settings.llm_fast_model
        t0 = time.perf_counter()
        fallback_triggered = False

        # Build resilient failover chain: primary -> alternate model -> backup key
        candidates: list[tuple[str, str, str]] = [
            (settings.llm_api_key.strip(), settings.llm_base_url, model),
        ]
        alt_model = settings.llm_fast_model if model == settings.llm_strong_model else settings.llm_strong_model
        if alt_model and alt_model != model:
            candidates.append((settings.llm_api_key.strip(), settings.llm_base_url, alt_model))
        if settings.llm_fallback_api_key.strip():
            fb_url = settings.llm_fallback_base_url.strip() or settings.llm_base_url
            fb_model = settings.llm_fallback_model.strip() or alt_model or model
            candidates.append((settings.llm_fallback_api_key.strip(), fb_url, fb_model))

        raw = None
        used_model = model
        for idx, (c_key, c_url, c_model) in enumerate(candidates):
            try:
                raw = self._call_openai_compat(
                    api_key=c_key,
                    base_url=c_url,
                    model=c_model,
                    messages=messages,
                )
                used_model = c_model
                fallback_triggered = idx > 0
                break
            except Exception:
                continue

        if raw is None:
            return None

        latency_ms = int((time.perf_counter() - t0) * 1000)
        choice = raw["choices"][0]["message"]["content"] or ""
        usage = raw.get("usage", {})
        p_tok = int(usage.get("prompt_tokens", max(50, sum(len(str(m.get("content", ""))) for m in messages) // 2)))
        c_tok = int(usage.get("completion_tokens", max(20, len(choice) // 2)))
        self._daily_tokens_used += p_tok + c_tok
        cost = self.estimate_cost_cny(tier, p_tok, c_tok)

        if cache_key:
            self.cache.set(cache_key, {"content": choice, "model_used": used_model})

        return LLMCallResult(
            content=choice,
            model_used=used_model,
            tier=tier,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            cost_cny=cost,
            latency_ms=latency_ms,
            fallback_triggered=fallback_triggered,
        )

    @staticmethod
    def record_usage(
        session_id: str,
        model_used: str,
        tier: str,
        skill_used: str,
        prompt_tokens: int,
        completion_tokens: int,
        cost_cny: float,
        latency_ms: int,
        cache_hit: bool = False,
    ) -> None:
        init_db()
        with get_db_session() as db:
            db.add(
                UsageMetric(
                    session_id=session_id,
                    model_used=model_used,
                    tier=tier,
                    skill_used=skill_used,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost_cny=cost_cny,
                    latency_ms=latency_ms,
                    cache_hit=cache_hit,
                )
            )


_router_singleton: ModelRouterGateway | None = None


def get_model_router() -> ModelRouterGateway:
    global _router_singleton
    if _router_singleton is None:
        _router_singleton = ModelRouterGateway()
    return _router_singleton
