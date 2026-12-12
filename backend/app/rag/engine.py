from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from rank_bm25 import BM25Okapi

from backend.app.core.config import get_settings
from backend.app.db.models import KnowledgeChunk, KnowledgeDoc
from backend.app.db.session import get_db_session, init_db
from backend.app.rag.chunker import chunk_markdown_document
from backend.app.rag.embeddings import cosine_similarity, embed_texts, tokenize_bilingual


@dataclass
class SearchHit:
    chunk_id: str
    doc_id: str
    doc_title: str
    section_path: str
    citation: str
    content: str
    parent_content: str
    bm25_score: float
    vector_score: float
    rrf_score: float
    confidence: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "doc_title": self.doc_title,
            "section_path": self.section_path,
            "citation": self.citation,
            "content": self.content,
            "parent_content": self.parent_content,
            "bm25_score": round(self.bm25_score, 4),
            "vector_score": round(self.vector_score, 4),
            "rrf_score": round(self.rrf_score, 4),
            "confidence": round(self.confidence, 4),
        }


@dataclass
class SearchResponse:
    query: str
    confident: bool
    max_confidence: float
    threshold: float
    embedding_provider: str
    latency_ms: int
    hits: list[SearchHit] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "confident": self.confident,
            "max_confidence": round(self.max_confidence, 4),
            "threshold": self.threshold,
            "embedding_provider": self.embedding_provider,
            "latency_ms": self.latency_ms,
            "hits": [h.to_dict() for h in self.hits],
        }


class HybridRAGEngine:
    """Self-contained Hybrid RAG Engine (BM25 + Vector + RRF + Parent-Child + Knowledge Reflow)."""

    def __init__(self) -> None:
        self._chunks: list[dict[str, Any]] = []
        self._bm25: BM25Okapi | None = None
        self._embedding_provider: str = "local:hash-256"
        self._loaded = False

    def ensure_initialized(self) -> None:
        if self._loaded:
            return
        init_db()
        with get_db_session() as db:
            doc_count = db.query(KnowledgeDoc).count()
        if doc_count == 0:
            self.ingest_local_wiki_dir()
        else:
            self.reload_index()
        self._loaded = True

    def ingest_local_wiki_dir(self) -> int:
        wiki_dir = get_settings().wiki_dir
        if not wiki_dir.exists():
            self.reload_index()
            return 0
        count = 0
        for path in sorted(wiki_dir.glob("*.md")):
            raw = path.read_text(encoding="utf-8")
            title = self._extract_title(raw, fallback=path.stem)
            self.ingest_document(
                title=title,
                content=raw,
                source_type="local_md",
                source_ref=path.name,
                doc_id=f"wiki_{path.stem}",
                reload_after=False,
            )
            count += 1
        self.reload_index()
        return count

    @staticmethod
    def _extract_title(content: str, fallback: str) -> str:
        for line in content.splitlines():
            m = re.match(r"^#\s+(.+)$", line.strip())
            if m:
                return m.group(1).strip()
        return fallback

    def ingest_document(
        self,
        title: str,
        content: str,
        source_type: str = "uploaded",
        source_ref: str = "",
        doc_id: str | None = None,
        reload_after: bool = True,
    ) -> dict[str, Any]:
        init_db()
        eff_doc_id = doc_id or f"doc_{uuid.uuid4().hex[:10]}"
        drafts = chunk_markdown_document(eff_doc_id, title, content)
        texts = [f"{d.section_path}\n{d.content}" for d in drafts]
        vectors, provider = embed_texts(texts) if texts else ([], "local:hash-256")
        self._embedding_provider = provider

        now = datetime.now(timezone.utc)
        with get_db_session() as db:
            existing = db.get(KnowledgeDoc, eff_doc_id)
            if existing:
                existing.title = title
                existing.source_type = source_type
                existing.source_ref = source_ref
                existing.content = content
                existing.chunk_count = len(drafts)
                existing.updated_at = now
                db.query(KnowledgeChunk).filter(KnowledgeChunk.doc_id == eff_doc_id).delete()
            else:
                db.add(
                    KnowledgeDoc(
                        doc_id=eff_doc_id,
                        title=title,
                        source_type=source_type,
                        source_ref=source_ref,
                        content=content,
                        chunk_count=len(drafts),
                        updated_at=now,
                    )
                )

            for draft, vec in zip(drafts, vectors):
                db.add(
                    KnowledgeChunk(
                        chunk_id=draft.chunk_id,
                        doc_id=eff_doc_id,
                        doc_title=title,
                        section_path=draft.section_path,
                        content=draft.content,
                        parent_content=draft.parent_content,
                        embedding_json=json.dumps(vec),
                        token_estimate=draft.token_estimate,
                    )
                )

        if reload_after:
            self.reload_index()
        return {"doc_id": eff_doc_id, "title": title, "chunk_count": len(drafts), "provider": provider}

    def reflow_faq_entry(self, question: str, answer: str, source_ref: str = "human_reflow") -> dict[str, Any]:
        """One-click Knowledge Reflow: turn a human-resolved Q&A into a live indexed FAQ entry."""
        clean_q = question.strip()
        clean_a = answer.strip()
        doc_title = f"人工沉淀FAQ：{clean_q[:28]}"
        md = (
            f"# {doc_title}\n\n"
            f"## 客户高频问题\n{clean_q}\n\n"
            f"## 审核通过的标准回复与处置方案\n{clean_a}\n"
        )
        return self.ingest_document(
            title=doc_title,
            content=md,
            source_type="reflow_faq",
            source_ref=source_ref,
        )

    def delete_document(self, doc_id: str) -> bool:
        init_db()
        with get_db_session() as db:
            doc = db.get(KnowledgeDoc, doc_id)
            if not doc:
                return False
            db.query(KnowledgeChunk).filter(KnowledgeChunk.doc_id == doc_id).delete()
            db.delete(doc)
        self.reload_index()
        return True

    def reindex_all(self, max_chunk_chars: int = 420) -> dict[str, Any]:
        """Re-chunk and re-embed all stored KnowledgeDocs using the active embedding provider."""
        init_db()
        with get_db_session() as db:
            docs = [
                {
                    "doc_id": d.doc_id,
                    "title": d.title,
                    "content": d.content,
                    "source_type": d.source_type,
                    "source_ref": d.source_ref,
                }
                for d in db.query(KnowledgeDoc).all()
            ]
        total_chunks = 0
        provider = self._embedding_provider
        for d in docs:
            drafts = chunk_markdown_document(
                d["doc_id"], d["title"], d["content"], max_chunk_chars=max_chunk_chars
            )
            vectors, provider = embed_texts([f"{x.section_path}\n{x.content}" for x in drafts])
            self._embedding_provider = provider
            with get_db_session() as db:
                db.query(KnowledgeChunk).filter(KnowledgeChunk.doc_id == d["doc_id"]).delete()
                doc_row = db.get(KnowledgeDoc, d["doc_id"])
                if doc_row:
                    doc_row.chunk_count = len(drafts)
                    doc_row.updated_at = datetime.now(timezone.utc)
                for draft, vec in zip(drafts, vectors):
                    db.add(
                        KnowledgeChunk(
                            chunk_id=draft.chunk_id,
                            doc_id=d["doc_id"],
                            doc_title=d["title"],
                            section_path=draft.section_path,
                            content=draft.content,
                            parent_content=draft.parent_content,
                            embedding_json=json.dumps(vec),
                            token_estimate=draft.token_estimate,
                        )
                    )
            total_chunks += len(drafts)
        self.reload_index()
        return {"docs_reindexed": len(docs), "total_chunks": total_chunks, "provider": provider}

    def reload_index(self) -> None:
        init_db()
        with get_db_session() as db:
            rows = db.query(KnowledgeChunk).all()
        self._chunks = []
        corpus_tokens: list[list[str]] = []
        for r in rows:
            toks = tokenize_bilingual(f"{r.doc_title} {r.section_path} {r.content}")
            corpus_tokens.append(toks or ["empty"])
            self._chunks.append(
                {
                    "chunk_id": r.chunk_id,
                    "doc_id": r.doc_id,
                    "doc_title": r.doc_title,
                    "section_path": r.section_path,
                    "content": r.content,
                    "parent_content": r.parent_content,
                    "embedding": json.loads(r.embedding_json or "[]"),
                    "tokens": toks,
                }
            )
        self._bm25 = BM25Okapi(corpus_tokens) if corpus_tokens else None
        self._loaded = True

    def search(self, query: str, top_k: int = 4) -> SearchResponse:
        self.ensure_initialized()
        t0 = time.perf_counter()
        from backend.app.core.policy import get_runtime_policy

        threshold = float(get_runtime_policy()["rag_confidence_threshold"])
        if not self._chunks or self._bm25 is None:
            return SearchResponse(
                query=query,
                confident=False,
                max_confidence=0.0,
                threshold=threshold,
                embedding_provider=self._embedding_provider,
                latency_ms=0,
                hits=[],
            )

        q_tokens = tokenize_bilingual(query)
        bm25_raw = self._bm25.get_scores(q_tokens) if q_tokens else [0.0] * len(self._chunks)
        max_bm25 = float(max(bm25_raw)) if len(bm25_raw) > 0 else 0.0

        q_vecs, provider = embed_texts([query])
        q_vec = q_vecs[0] if q_vecs else []
        vec_scores = [cosine_similarity(q_vec, c["embedding"]) for c in self._chunks]

        # Build rank maps for Reciprocal Rank Fusion (RRF, k=60)
        bm25_ranked = sorted(range(len(self._chunks)), key=lambda i: bm25_raw[i], reverse=True)
        vec_ranked = sorted(range(len(self._chunks)), key=lambda i: vec_scores[i], reverse=True)
        bm25_rank = {idx: rank + 1 for rank, idx in enumerate(bm25_ranked)}
        vec_rank = {idx: rank + 1 for rank, idx in enumerate(vec_ranked)}

        k_rrf = 60.0
        scored: list[SearchHit] = []
        for i, c in enumerate(self._chunks):
            b_raw = float(bm25_raw[i])
            b_norm = min(1.0, b_raw / max(6.0, max_bm25)) if b_raw > 1e-6 else 0.0
            v_score = max(0.0, float(vec_scores[i]))
            rrf = (1.0 / (k_rrf + bm25_rank[i])) + (1.0 / (k_rrf + vec_rank[i]))

            # Calibrated confidence combines meaningful token overlap + semantic cosine + BM25 strength
            lexical_overlap = 0.0
            bigram_hits = 0
            if q_tokens:
                chunk_set = set(c["tokens"])
                q_set = set(q_tokens)
                # Weight multi-char terms (SKUs, bigrams, English words) much higher than single chars
                matched_w = sum(2.5 if len(t) >= 2 else 0.35 for t in q_set if t in chunk_set)
                total_w = sum(2.5 if len(t) >= 2 else 0.35 for t in q_set)
                bigram_hits = sum(1 for t in q_set if len(t) >= 2 and t in chunk_set)
                lexical_overlap = matched_w / max(1.0, total_w)

            raw_conf = 0.50 * v_score + 0.38 * lexical_overlap + 0.12 * b_norm
            # If zero multi-char terms matched AND semantic cosine is weak, dampen noise confidence
            if bigram_hits == 0 and v_score < 0.35:
                raw_conf *= 0.42
            confidence = min(1.0, raw_conf)

            short_sec = c["section_path"].split(" > ")[-1]
            citation = f"[来源: {c['doc_title']}#{short_sec}]"
            scored.append(
                SearchHit(
                    chunk_id=c["chunk_id"],
                    doc_id=c["doc_id"],
                    doc_title=c["doc_title"],
                    section_path=c["section_path"],
                    citation=citation,
                    content=c["content"],
                    parent_content=c["parent_content"],
                    bm25_score=b_raw,
                    vector_score=v_score,
                    rrf_score=rrf,
                    confidence=confidence,
                )
            )

        scored.sort(key=lambda h: (h.confidence * 0.6 + h.rrf_score * 12.0), reverse=True)
        top_hits = scored[:top_k]
        max_conf = top_hits[0].confidence if top_hits else 0.0
        latency_ms = int((time.perf_counter() - t0) * 1000)

        return SearchResponse(
            query=query,
            confident=max_conf >= threshold,
            max_confidence=max_conf,
            threshold=threshold,
            embedding_provider=provider,
            latency_ms=latency_ms,
            hits=top_hits,
        )


_rag_singleton: HybridRAGEngine | None = None


def get_rag_engine() -> HybridRAGEngine:
    global _rag_singleton
    if _rag_singleton is None:
        _rag_singleton = HybridRAGEngine()
        _rag_singleton.ensure_initialized()
    return _rag_singleton
