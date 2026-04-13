"""Ingestion helpers: document / ticket / raw text → chunks → embeddings → store."""
from __future__ import annotations

import time

import frappe

from helpdesk.rag.chunker import chunk_text
from helpdesk.rag.embeddings import embed_batch
from helpdesk.rag.vector_store import VectorStore


def _kb_config(kb_name: str) -> tuple[int, int]:
    try:
        kb = frappe.get_doc("HD Knowledge Base", kb_name)
        return int(kb.chunk_size or 800), int(kb.chunk_overlap or 100)
    except Exception:
        return 800, 100


def ingest_text(
    kb_name: str,
    text: str,
    source_type: str,
    source_id: str,
    metadata: dict | None = None,
) -> dict:
    start = time.time()
    if not text or not text.strip():
        return {"status": "error", "chunks_added": 0, "duration_ms": 0, "error": "Bos metin"}
    if not frappe.db.exists("HD Knowledge Base", kb_name):
        return {"status": "error", "chunks_added": 0, "duration_ms": 0, "error": "KB bulunamadi"}

    size, overlap = _kb_config(kb_name)
    raw_chunks = chunk_text(text, chunk_size=size, overlap=overlap)
    if not raw_chunks:
        return {"status": "error", "chunks_added": 0, "duration_ms": 0, "error": "Parcalama sonucu bos"}

    enriched = [
        {
            **c,
            "source_type": source_type,
            "source_id": source_id,
            "metadata": metadata or {},
        }
        for c in raw_chunks
    ]
    embeddings = embed_batch([c["content"] for c in enriched])
    if not any(embeddings):
        return {
            "status": "error",
            "chunks_added": 0,
            "duration_ms": int((time.time() - start) * 1000),
            "error": "Embedding olusturulamadi (API key?)",
        }

    added = VectorStore().add_chunks(kb_name, enriched, embeddings)
    return {
        "status": "ok",
        "chunks_added": added,
        "duration_ms": int((time.time() - start) * 1000),
        "error": None,
    }


def ingest_document(kb_name: str, document_name: str) -> dict:
    try:
        from helpdesk.document_agents.document_processor import get_document_content

        result = get_document_content(document_name) or {}
    except Exception as e:
        return {"status": "error", "chunks_added": 0, "duration_ms": 0, "error": str(e)[:200]}

    content = (result.get("content") or "") if isinstance(result, dict) else ""
    if not content:
        return {"status": "error", "chunks_added": 0, "duration_ms": 0, "error": "Dokuman icerigi bos"}

    meta = {
        "category": result.get("category"),
        "language": result.get("language"),
        "page_count": result.get("page_count"),
    } if isinstance(result, dict) else {}
    return ingest_text(kb_name, content, "document", document_name, meta)


def ingest_ticket(kb_name: str, ticket_name: str) -> dict:
    try:
        tk = frappe.get_doc("HD Ticket", ticket_name)
    except Exception as e:
        return {"status": "error", "chunks_added": 0, "duration_ms": 0, "error": str(e)[:200]}

    parts: list[str] = []
    if tk.get("subject"):
        parts.append(f"# {tk.get('subject')}")
    if tk.get("description"):
        parts.append(str(tk.get("description")))
    try:
        comments = frappe.get_all(
            "HD Ticket Comment",
            filters={"reference_ticket": ticket_name},
            fields=["content"],
            order_by="creation asc",
            limit_page_length=50,
        )
        for c in comments:
            if c.get("content"):
                parts.append(str(c["content"]))
    except Exception:
        pass

    text = "\n\n".join(parts).strip()
    if not text:
        return {"status": "error", "chunks_added": 0, "duration_ms": 0, "error": "Ticket icerigi bos"}

    meta = {"status": tk.get("status"), "priority": tk.get("priority")}
    return ingest_text(kb_name, text, "ticket", ticket_name, meta)
