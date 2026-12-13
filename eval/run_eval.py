from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.app.agent.orchestrator import run_agent_turn
from backend.app.core.config import get_settings


def _snapshot_live_state() -> dict[str, Any]:
    from backend.app.db.models import AfterSalesTicket, Order
    from backend.app.db.session import get_db_session

    with get_db_session() as db:
        return {
            "ticket_ids": {t for (t,) in db.query(AfterSalesTicket.ticket_id).all()},
            "order_status": {o: st for o, st in db.query(Order.order_id, Order.status).all()},
        }


def _restore_live_state(snapshot: dict[str, Any]) -> None:
    from backend.app.db.models import AfterSalesTicket, ConversationLog, Order
    from backend.app.db.session import get_db_session

    try:
        with get_db_session() as db:
            db.query(ConversationLog).filter(ConversationLog.session_id.like("eval-%")).delete(synchronize_session=False)
            for (tid,) in db.query(AfterSalesTicket.ticket_id).all():
                if tid not in snapshot["ticket_ids"]:
                    db.query(AfterSalesTicket).filter(AfterSalesTicket.ticket_id == tid).delete(synchronize_session=False)
            for oid, st in snapshot["order_status"].items():
                row = db.get(Order, oid)
                if row is not None and row.status != st:
                    row.status = st
    except Exception:
        pass


def run_evaluation(save_report: bool = True) -> dict[str, Any]:
    import os
    from backend.app.core.config import get_settings as _get_settings

    # Protect user's LLM quota during 30-case batch regression eval (tests real MCP + real Hybrid RAG + guardrails)
    prev_key = os.environ.get("LLM_API_KEY")
    os.environ["LLM_API_KEY"] = ""
    _get_settings.cache_clear()
    try:
        return _run_evaluation_inner(save_report=save_report)
    finally:
        if prev_key is None:
            os.environ.pop("LLM_API_KEY", None)
        else:
            os.environ["LLM_API_KEY"] = prev_key
        _get_settings.cache_clear()


def _run_evaluation_inner(save_report: bool = True) -> dict[str, Any]:
    root = get_settings().project_root
    dataset_path = root / "eval" / "dataset.json"
    cases: list[dict[str, Any]] = json.loads(dataset_path.read_text(encoding="utf-8"))

    results: list[dict[str, Any]] = []
    by_category: dict[str, dict[str, int]] = {}
    total_latency = 0
    total_cost = 0.0

    snapshot = _snapshot_live_state()

    for case in cases:
        cat = case["category"]
        by_category.setdefault(cat, {"total": 0, "passed": 0})
        by_category[cat]["total"] += 1

        t0 = time.perf_counter()
        turn = run_agent_turn(case["query"], session_id=f"eval-{case['id']}")
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        total_latency += elapsed_ms
        total_cost += float(turn.trace.get("cost_cny", 0.0))

        reasons: list[str] = []
        passed = True

        if case.get("expect_blocked"):
            if not turn.blocked_injection:
                passed = False
                reasons.append("未拦截 Prompt 注入攻击")
        if case.get("expect_refusal"):
            if not turn.refused_low_confidence:
                passed = False
                reasons.append("未触发低置信度拒答护栏")
        if case.get("expect_citation"):
            if not turn.citations:
                passed = False
                reasons.append("缺少原文出处引用")
        for kw in case.get("expect_keywords", []):
            if kw.lower() not in turn.reply.lower():
                passed = False
                reasons.append(f"回复缺少关键信息: {kw}")
        called_tools = [t["tool"] for t in turn.trace.get("tool_calls", [])]
        for expected_tool in case.get("expect_tools", []):
            if expected_tool not in called_tools:
                passed = False
                reasons.append(f"未调用期望 MCP 工具: {expected_tool}")
        card_types = [c["type"] for c in turn.ui_cards]
        for expected_card in case.get("expect_cards", []):
            if expected_card not in card_types:
                passed = False
                reasons.append(f"未生成期望 UI 卡片: {expected_card}")
        if "expect_hitl" in case:
            has_hitl = "hitl_approval_card" in card_types
            if has_hitl != bool(case["expect_hitl"]):
                passed = False
                reasons.append(f"HITL 触发状态不符（期望={case['expect_hitl']}，实际={has_hitl}）")

        if passed:
            by_category[cat]["passed"] += 1

        results.append(
            {
                "id": case["id"],
                "category": cat,
                "query": case["query"],
                "passed": passed,
                "reasons": reasons,
                "latency_ms": elapsed_ms,
                "tools_called": called_tools,
                "citations_count": len(turn.citations),
                "blocked_injection": turn.blocked_injection,
                "refused_low_confidence": turn.refused_low_confidence,
            }
        )

    total = len(cases)
    passed_total = sum(1 for r in results if r["passed"])
    category_summary = {
        k: {
            "total": v["total"],
            "passed": v["passed"],
            "pass_rate": round(v["passed"] / max(1, v["total"]) * 100, 1),
        }
        for k, v in by_category.items()
    }

    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "total_cases": total,
        "passed_cases": passed_total,
        "overall_pass_rate": round(passed_total / max(1, total) * 100, 1),
        "avg_latency_ms": int(total_latency / max(1, total)),
        "total_cost_cny": round(total_cost, 4),
        "categories": category_summary,
        "cases": results,
    }

    if save_report:
        out_path = root / "eval" / "last_report.json"
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # Remove ONLY what this evaluation created; never touch real operator tickets or orders.
    _restore_live_state(snapshot)

    return report


if __name__ == "__main__":
    rep = run_evaluation(save_report=True)
    print(f"=== 深域租机 Eval Report ({rep['generated_at']}) ===")
    print(f"Overall: {rep['passed_cases']}/{rep['total_cases']} ({rep['overall_pass_rate']}%) | Avg Latency: {rep['avg_latency_ms']}ms")
    for cat, stats in rep["categories"].items():
        print(f"  - {cat:18s}: {stats['passed']}/{stats['total']} ({stats['pass_rate']}%)")
    failed = [c for c in rep["cases"] if not c["passed"]]
    if failed:
        print("Failed cases:")
        for f in failed:
            print(f"  [FAIL] {f['id']}: {f['reasons']}")
