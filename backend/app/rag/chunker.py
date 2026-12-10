from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass
from pypdf import PdfReader


@dataclass
class ChunkDraft:
    chunk_id: str
    section_path: str
    content: str
    parent_content: str
    token_estimate: int


_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")


def extract_pdf_text(raw_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(raw_bytes))
    pages = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = (page.extract_text() or "").strip()
        if txt:
            pages.append(f"## Page {idx}\n\n{txt}")
    return "\n\n".join(pages)


def _split_blocks_preserving_tables(body: str) -> list[str]:
    """Split section body into logical blocks without ever breaking a Markdown table."""
    lines = body.splitlines()
    blocks: list[str] = []
    buf: list[str] = []
    in_table = False

    def flush():
        text = "\n".join(buf).strip()
        if text:
            blocks.append(text)
        buf.clear()

    for line in lines:
        stripped = line.strip()
        is_table_line = stripped.startswith("|") and stripped.endswith("|")
        if is_table_line:
            if not in_table:
                flush()
                in_table = True
            buf.append(line)
        else:
            if in_table:
                flush()
                in_table = False
            if stripped == "":
                flush()
            else:
                buf.append(line)
    flush()
    return blocks


def chunk_markdown_document(
    doc_id: str,
    doc_title: str,
    markdown_text: str,
    max_chunk_chars: int = 420,
) -> list[ChunkDraft]:
    """Heading-aware + table-preserving Parent-Child Markdown chunker."""
    lines = markdown_text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    heading_stack: list[tuple[int, str]] = []
    current_lines: list[str] = []
    current_path = doc_title

    for line in lines:
        m = _HEADING_RE.match(line)
        if m:
            if current_lines:
                sections.append((current_path, current_lines))
                current_lines = []
            level = len(m.group(1))
            title = m.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))
            current_path = " > ".join(t for _, t in heading_stack)
        else:
            current_lines.append(line)

    if current_lines:
        sections.append((current_path, current_lines))

    drafts: list[ChunkDraft] = []
    chunk_idx = 0

    for section_path, sec_lines in sections:
        body = "\n".join(sec_lines).strip()
        if not body:
            continue
        parent_content = f"### {section_path}\n{body}"
        blocks = _split_blocks_preserving_tables(body)

        acc: list[str] = []
        acc_len = 0

        def emit_chunk(parts: list[str]):
            nonlocal chunk_idx
            text = "\n\n".join(parts).strip()
            if not text:
                return
            chunk_idx += 1
            digest = hashlib.md5(f"{doc_id}:{chunk_idx}:{section_path}".encode("utf-8")).hexdigest()[:10]
            drafts.append(
                ChunkDraft(
                    chunk_id=f"{doc_id}_c{chunk_idx}_{digest}",
                    section_path=section_path,
                    content=text,
                    parent_content=parent_content[:2400],
                    token_estimate=max(1, len(text) // 2),
                )
            )

        for block in blocks:
            is_table = block.lstrip().startswith("|")
            # Keep tables intact as standalone chunks if adding them exceeds threshold
            if acc and (acc_len + len(block) > max_chunk_chars or is_table):
                emit_chunk(acc)
                acc = []
                acc_len = 0
            acc.append(block)
            acc_len += len(block)
            if is_table:
                emit_chunk(acc)
                acc = []
                acc_len = 0

        if acc:
            emit_chunk(acc)

    return drafts
