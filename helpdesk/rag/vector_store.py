"""Pure-Python vector store backed by HD KB Chunk DocType.

This is the swap point for production: replace VectorStore with a Qdrant-backed
implementation while keeping the method signatures identical.
"""
from __future__ import annotations

import hashlib
import json

import frappe
from frappe.utils import now

try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None  # type: ignore


def _sha1(text: str) -> str:
    return hashlib.sha1((text or "").encode("utf-8")).hexdigest()


def _safe_json_loads(raw: str) -> list[float]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [float(x) for x in data]
    except Exception:
        return []
    return []


class VectorStore:
    """Vector store persisting chunks + embeddings in HD KB Chunk doctype."""

    def add_chunks(
        self,
        kb_name: str,
        chunks: list[dict],
        embeddings: list[list[float]],
    ) -> int:
        if not kb_name or not chunks:
            return 0
        if len(chunks) != len(embeddings):
            frappe.throw("chunks ve embeddings ayni uzunlukta olmali")

        added = 0
        for chunk, emb in zip(chunks, embeddings):
            content = (chunk.get("content") or "").strip()
            if not content or not emb:
                continue
            chash = _sha1(content)
            # dedup by (kb, content_hash)
            existing = frappe.db.exists(
                "HD KB Chunk", {"kb": kb_name, "content_hash": chash}
            )
            if existing:
                continue
            doc = frappe.get_doc(
                {
                    "doctype": "HD KB Chunk",
                    "kb": kb_name,
                    "source_type": chunk.get("source_type", "manual"),
                    "source_id": chunk.get("source_id", ""),
                    "chunk_index": int(chunk.get("index", 0) or 0),
                    "content": content,
                    "content_hash": chash,
                    "embedding": json.dumps(emb),
                    "token_count": max(1, len(content) // 4),
                    "metadata_json": json.dumps(chunk.get("metadata") or {}),
                }
            )
            doc.insert(ignore_permissions=True)
            added += 1

        if added:
            total = frappe.db.count("HD KB Chunk", {"kb": kb_name})
            frappe.db.set_value(
                "HD Knowledge Base",
                kb_name,
                {"chunk_count": total, "last_indexed": now()},
            )
            frappe.db.commit()
        return added

    def search(
        self,
        kb_name: str,
        query_embedding: list[float],
        top_k: int = 5,
        filters: dict | None = None,
    ) -> list[dict]:
        if np is None:
            return []
        if not kb_name or not query_embedding:
            return []
        top_k = max(1, min(int(top_k or 5), 20))

        row_filters: dict = {"kb": kb_name}
        if filters:
            if filters.get("source_type"):
                row_filters["source_type"] = filters["source_type"]
            if filters.get("source_id"):
                row_filters["source_id"] = filters["source_id"]

        rows = frappe.get_all(
            "HD KB Chunk",
            filters=row_filters,
            fields=[
                "name",
                "content",
                "embedding",
                "source_type",
                "source_id",
                "metadata_json",
            ],
            limit_page_length=0,
        )
        if not rows:
            return []

        vectors: list[list[float]] = []
        valid_rows: list[dict] = []
        for r in rows:
            vec = _safe_json_loads(r.get("embedding") or "")
            if vec and len(vec) == len(query_embedding):
                vectors.append(vec)
                valid_rows.append(r)
        if not vectors:
            return []

        matrix = np.asarray(vectors, dtype=np.float32)
        q = np.asarray(query_embedding, dtype=np.float32)
        q_norm = float(np.linalg.norm(q))
        m_norms = np.linalg.norm(matrix, axis=1)
        if q_norm == 0.0:
            return []
        # safe cosine: avoid division by zero
        denom = np.where(m_norms == 0.0, 1.0, m_norms) * q_norm
        scores = (matrix @ q) / denom
        scores = np.where(m_norms == 0.0, 0.0, scores)

        k = min(top_k, len(valid_rows))
        idx = np.argsort(-scores)[:k]
        results: list[dict] = []
        for i in idx:
            r = valid_rows[int(i)]
            meta: dict = {}
            try:
                meta = json.loads(r.get("metadata_json") or "{}") or {}
            except Exception:
                meta = {}
            results.append(
                {
                    "chunk_id": r.get("name"),
                    "score": float(scores[int(i)]),
                    "content": r.get("content") or "",
                    "source_type": r.get("source_type") or "",
                    "source_id": r.get("source_id") or "",
                    "metadata": meta,
                }
            )
        return results

    def delete_kb(self, kb_name: str) -> int:
        if not kb_name:
            return 0
        rows = frappe.get_all("HD KB Chunk", filters={"kb": kb_name}, pluck="name")
        for n in rows:
            frappe.delete_doc("HD KB Chunk", n, ignore_permissions=True, force=True)
        if frappe.db.exists("HD Knowledge Base", kb_name):
            frappe.db.set_value(
                "HD Knowledge Base", kb_name, {"chunk_count": 0, "last_indexed": None}
            )
        frappe.db.commit()
        return len(rows)
