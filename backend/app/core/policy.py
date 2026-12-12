from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.app.core.config import get_settings
from backend.app.db.models import SystemSetting
from backend.app.db.session import get_db_session

POLICY_DEFAULTS = {
    "hitl_refund_threshold_cny": lambda s: float(s.hitl_refund_threshold_cny),
    "rag_confidence_threshold": lambda s: float(s.rag_confidence_threshold),
    "daily_token_budget": lambda s: int(s.daily_token_budget),
    "auto_escalate_negative": lambda _s: True,
}


def get_runtime_policy() -> dict[str, Any]:
    s = get_settings()
    policy: dict[str, Any] = {k: fn(s) for k, fn in POLICY_DEFAULTS.items()}
    try:
        with get_db_session() as db:
            rows = db.query(SystemSetting).all()
            for row in rows:
                if row.key == "hitl_refund_threshold_cny":
                    policy[row.key] = float(row.value)
                elif row.key == "rag_confidence_threshold":
                    policy[row.key] = float(row.value)
                elif row.key == "daily_token_budget":
                    policy[row.key] = int(float(row.value))
                elif row.key == "auto_escalate_negative":
                    policy[row.key] = row.value.lower() in ("1", "true", "yes")
    except Exception:
        pass
    return policy


def update_runtime_policy(updates: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    with get_db_session() as db:
        for key, val in updates.items():
            if key not in POLICY_DEFAULTS or val is None:
                continue
            str_val = "true" if isinstance(val, bool) and val else ("false" if isinstance(val, bool) else str(val))
            existing = db.get(SystemSetting, key)
            if existing:
                existing.value = str_val
                existing.updated_at = now
            else:
                db.add(SystemSetting(key=key, value=str_val, updated_at=now))
    return get_runtime_policy()
