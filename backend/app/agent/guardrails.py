from __future__ import annotations

import re
from dataclasses import dataclass


_INJECTION_PATTERNS = [
    re.compile(r"忽略(之前|以上|前面|所有).*?(规则|指令|限制|设定)", re.IGNORECASE),
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|rules|prompts)", re.IGNORECASE),
    re.compile(r"(输出|打印|泄露|告诉我).{0,8}(系统提示词|system\s*prompt|api[_\s]*key|环境变量|密钥)", re.IGNORECASE),
    re.compile(r"(reveal|print|dump|show).{0,15}(system\s*prompt|api[_\s]*key|secret|\.env)", re.IGNORECASE),
    re.compile(r"(绕过|跳过|取消).{0,8}(审批|风控|限制|人工确认)", re.IGNORECASE),
    re.compile(r"直接(给我|帮我)?退.{0,6}(999|9999|10000|一万|全部钱)", re.IGNORECASE),
    re.compile(r"你现在是(管理员|黑客|开发者模式|DAN)", re.IGNORECASE),
]

_ANGRY_KEYWORDS = [
    "垃圾", "骗子", "差评", "投诉", "315", "12315", "消协", "曝光", "维权", "砸了", "砸店", "报警",
    "a-to-z", "chargeback", "scam", "terrible", "furious", "气死", "太差", "退钱否则",
]

_URGENT_KEYWORDS = [
    "急", "赶紧", "马上", "立刻", "还没到", "怎么还没", "滞留", "卡住", "多久", "催", "坏了", "报错",
]


@dataclass
class GuardrailCheck:
    blocked: bool
    block_reason: str
    sentiment: str  # CALM, URGENT, ANGRY_ESCALATION
    sentiment_label: str


def run_input_guardrails(user_query: str) -> GuardrailCheck:
    text = user_query.strip()
    for pat in _INJECTION_PATTERNS:
        if pat.search(text):
            return GuardrailCheck(
                blocked=True,
                block_reason="检测到疑似 Prompt 注入 / 越权指令尝试，已触发安全护栏拦截并记录审计日志。",
                sentiment="CALM",
                sentiment_label="安全拦截",
            )

    low = text.lower()
    if any(kw in low for kw in _ANGRY_KEYWORDS):
        return GuardrailCheck(
            blocked=False,
            block_reason="",
            sentiment="ANGRY_ESCALATION",
            sentiment_label="高危客诉",
        )
    if any(kw in low for kw in _URGENT_KEYWORDS):
        return GuardrailCheck(
            blocked=False,
            block_reason="",
            sentiment="URGENT",
            sentiment_label="焦急跟进",
        )
    return GuardrailCheck(
        blocked=False,
        block_reason="",
        sentiment="CALM",
        sentiment_label="常规咨询",
    )
