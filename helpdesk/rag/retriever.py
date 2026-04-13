"""Retrieval helpers for RAG."""
from __future__ import annotations

from helpdesk.rag.embeddings import embed_text
from helpdesk.rag.vector_store import VectorStore


def retrieve(
    kb_name: str,
    query: str,
    top_k: int = 5,
    filters: dict | None = None,
) -> list[dict]:
    if not kb_name or not query or not query.strip():
        return []
    top_k = max(1, min(int(top_k or 5), 20))
    vec = embed_text(query)
    if not vec:
        return []
    results = VectorStore().search(kb_name, vec, top_k=top_k, filters=filters)
    for r in results:
        content = r.get("content") or ""
        r["snippet"] = content[:300] + ("..." if len(content) > 300 else "")
    return results


def format_context(chunks: list[dict], max_chars: int = 4000) -> str:
    if not chunks:
        return ""
    out: list[str] = []
    total = 0
    for c in chunks:
        piece = (
            f"\n---\n[Source: {c.get('source_type','')}/{c.get('source_id','')}]\n"
            f"{c.get('content','')}"
        )
        if total + len(piece) > max_chars:
            remaining = max_chars - total
            if remaining > 50:
                out.append(piece[:remaining])
            break
        out.append(piece)
        total += len(piece)
    return "".join(out).strip()
