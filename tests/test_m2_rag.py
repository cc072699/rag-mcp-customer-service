from __future__ import annotations

from backend.app.rag.chunker import chunk_markdown_document
from backend.app.rag.engine import get_rag_engine


def test_markdown_table_preserved_in_chunker():
    md = """# 尺码表

## 1. 对照表

| 尺码 | 身高 |
| :--- | :--- |
| M 码 | 160-168 |
| L 码 | 165-173 |

## 2. 其他说明
普通段落文本。
"""
    chunks = chunk_markdown_document("doc_test", "尺码表", md, max_chunk_chars=80)
    table_chunks = [c for c in chunks if "| M 码 | 160-168 |" in c.content]
    assert len(table_chunks) == 1
    assert "| L 码 | 165-173 |" in table_chunks[0].content


def test_hybrid_rag_search_and_refusal():
    rag = get_rag_engine()
    res = rag.search("双面羊绒大衣可以水洗机洗吗 怎么保养")
    assert res.confident is True
    assert len(res.hits) > 0
    assert any("干洗" in h.content for h in res.hits)
    assert res.hits[0].citation.startswith("[来源:")

    oos = rag.search("请问明天北京双色球中奖号码是多少")
    assert oos.confident is False


def test_knowledge_reflow_immediately_searchable():
    rag = get_rag_engine()
    unique_code = "SILK-CARE-9941"
    info = rag.reflow_faq_entry(
        question=f"客户反馈 {unique_code} 真丝礼盒包装盒压损怎么处理？",
        answer=f"针对 {unique_code} 礼盒压损情况，门店免费顺丰补发全新烫金礼盒并附赠丝巾扣。",
        source_ref="test_reflow",
    )
    assert info["chunk_count"] >= 1
    hit_res = rag.search(f"{unique_code} 礼盒压损怎么处理")
    assert hit_res.confident is True
    assert any(unique_code in h.content for h in hit_res.hits)
    rag.delete_document(info["doc_id"])
