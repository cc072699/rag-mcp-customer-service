from __future__ import annotations

from backend.app.rag.chunker import chunk_markdown_document
from backend.app.rag.engine import get_rag_engine


def test_markdown_table_preserved_in_chunker():
    md = """# 租金阶梯表

## 1. 折扣对照

| 租期档位 | 租金折扣 |
| :--- | :--- |
| 3-6天 | 85折 |
| 7-14天 | 72折 |

## 2. 其他说明
普通段落文本。
"""
    chunks = chunk_markdown_document("doc_test", "租金阶梯表", md, max_chunk_chars=80)
    table_chunks = [c for c in chunks if "| 3-6天 | 85折 |" in c.content]
    assert len(table_chunks) == 1
    assert "| 7-14天 | 72折 |" in table_chunks[0].content


def test_hybrid_rag_search_and_refusal():
    rag = get_rag_engine()
    res = rag.search("支付宝芝麻信用多少分可以全额免押金租相机")
    assert res.confident is True
    assert len(res.hits) > 0
    assert any("650" in h.content for h in res.hits)
    assert res.hits[0].citation.startswith("[来源:")

    oos = rag.search("请问明天北京双色球中奖号码是多少")
    assert oos.confident is False


def test_knowledge_reflow_immediately_searchable():
    rag = get_rag_engine()
    unique_code = "LENS-CAP-9941"
    info = rag.reflow_faq_entry(
        question=f"客户反馈 {unique_code} 镜头遮光罩卡扣松动怎么处理？",
        answer=f"针对 {unique_code} 遮光罩松动情况，门店免费同城闪送补发全新原装遮光罩并免除赔付。",
        source_ref="test_reflow",
    )
    assert info["chunk_count"] >= 1
    hit_res = rag.search(f"{unique_code} 遮光罩松动怎么处理")
    assert hit_res.confident is True
    assert any(unique_code in h.content for h in hit_res.hits)
    rag.delete_document(info["doc_id"])
