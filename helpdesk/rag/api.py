"""Whitelisted RAG API surface for HD Knowledge Base."""
from __future__ import annotations

import frappe

from helpdesk.rag import ingest as ingest_mod
from helpdesk.rag import qa as qa_mod
from helpdesk.rag import retriever as retriever_mod
from helpdesk.rag.vector_store import VectorStore


def _clamp_top_k(value) -> int:
    try:
        return max(1, min(int(value or 5), 20))
    except Exception:
        return 5


def _require(perm: str) -> None:
    if not frappe.has_permission("HD Knowledge Base", perm):
        frappe.throw("HD Knowledge Base icin yetkiniz yok", frappe.PermissionError)


@frappe.whitelist()
def list_kbs() -> list[dict]:
    _require("read")
    return frappe.get_all(
        "HD Knowledge Base",
        fields=[
            "name",
            "kb_name",
            "description",
            "enabled",
            "chunk_count",
            "last_indexed",
            "embedding_model",
        ],
        order_by="modified desc",
        limit_page_length=200,
    )


@frappe.whitelist()
def create_kb(kb_name: str, description: str | None = None) -> dict:
    _require("create")
    if not kb_name or not str(kb_name).strip():
        frappe.throw("kb_name zorunlu")
    if frappe.db.exists("HD Knowledge Base", kb_name):
        return {"status": "exists", "name": kb_name}
    doc = frappe.get_doc(
        {
            "doctype": "HD Knowledge Base",
            "kb_name": kb_name,
            "description": description or "",
            "enabled": 1,
        }
    )
    doc.insert(ignore_permissions=False)
    frappe.db.commit()
    return {"status": "ok", "name": doc.name}


@frappe.whitelist()
def ingest_document_api(kb_name: str, document_name: str) -> dict:
    _require("write")
    return ingest_mod.ingest_document(kb_name, document_name)


@frappe.whitelist()
def ingest_ticket_api(kb_name: str, ticket_name: str) -> dict:
    _require("write")
    return ingest_mod.ingest_ticket(kb_name, ticket_name)


@frappe.whitelist()
def ingest_text_api(
    kb_name: str,
    text: str,
    source_type: str = "manual",
    source_id: str = "",
) -> dict:
    _require("write")
    return ingest_mod.ingest_text(kb_name, text, source_type, source_id)


@frappe.whitelist()
def search_kb(kb_name: str, query: str, top_k: int = 5) -> list[dict]:
    _require("read")
    return retriever_mod.retrieve(kb_name, query, top_k=_clamp_top_k(top_k))


@frappe.whitelist()
def ask_kb(kb_name: str, question: str, top_k: int = 5) -> dict:
    _require("read")
    return qa_mod.answer_question(kb_name, question, top_k=_clamp_top_k(top_k))


@frappe.whitelist()
def delete_kb_api(kb_name: str) -> dict:
    _require("delete")
    removed = VectorStore().delete_kb(kb_name)
    return {"status": "ok", "removed": removed}
