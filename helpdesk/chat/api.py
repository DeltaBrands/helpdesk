"""Whitelisted API for chat sessions."""
from __future__ import annotations

from typing import Any

import frappe

from helpdesk.chat.engine import chat as engine_chat


def _is_admin() -> bool:
    return "System Manager" in frappe.get_roles(frappe.session.user)


def _assert_owner(session_name: str, require_write: bool = False) -> dict:
    """Load session and verify current user owns it (or is System Manager)."""
    try:
        session = frappe.get_doc("HD AI Chat Session", session_name)
    except frappe.DoesNotExistError:
        frappe.throw("Oturum bulunamadi", frappe.DoesNotExistError)
    if session.user != frappe.session.user and not _is_admin():
        frappe.throw("Bu oturuma erisim yetkiniz yok", frappe.PermissionError)
    return session


@frappe.whitelist()
def list_sessions(archived: int = 0, limit: int = 50) -> list[dict]:
    """List current user's sessions."""
    try:
        archived_flag = 1 if int(archived) else 0
    except (TypeError, ValueError):
        archived_flag = 0
    limit = max(1, min(int(limit or 50), 200))

    filters: dict[str, Any] = {"archived": archived_flag}
    if not _is_admin():
        filters["user"] = frappe.session.user

    rows = frappe.get_all(
        "HD AI Chat Session",
        filters=filters,
        fields=[
            "name", "session_title", "user", "agent", "kb", "model",
            "total_messages", "total_tokens", "last_message_at",
            "archived", "tags", "modified",
        ],
        order_by="modified desc",
        limit_page_length=limit,
    )
    return rows


@frappe.whitelist()
def create_session(
    session_title: str | None = None,
    agent: str | None = None,
    kb: str | None = None,
    model: str | None = None,
    system_prompt: str | None = None,
    temperature: float | None = None,
    context_window: int | None = None,
) -> dict:
    """Create a new chat session for the current user."""
    if not frappe.has_permission("HD AI Chat Session", "create"):
        frappe.throw("Oturum olusturma yetkiniz yok", frappe.PermissionError)

    doc = frappe.get_doc({
        "doctype": "HD AI Chat Session",
        "session_title": (session_title or "").strip()[:140] or "Yeni Sohbet",
        "user": frappe.session.user,
        "agent": agent or None,
        "kb": kb or None,
        "model": model or "gemini-2.5-flash",
        "system_prompt": (system_prompt or "").strip() or None,
        "temperature": float(temperature) if temperature is not None else 0.3,
        "context_window": int(context_window) if context_window is not None else 10,
    })
    doc.flags.ignore_permissions = True
    doc.insert(ignore_permissions=True)
    return {"name": doc.name, "session_title": doc.session_title}


@frappe.whitelist()
def get_session(session_name: str) -> dict:
    """Return full session data plus all messages."""
    session = _assert_owner(session_name)
    messages = frappe.get_all(
        "HD AI Chat Message",
        filters={"session": session.name},
        fields=[
            "name", "role", "content", "tool_calls_json", "model",
            "tokens_input", "tokens_output", "tokens_total",
            "duration_ms", "cost_usd", "error", "meta_json", "creation",
        ],
        order_by="creation asc",
        limit_page_length=1000,
    )
    return {
        "session": {
            "name": session.name,
            "session_title": session.session_title,
            "user": session.user,
            "agent": session.agent,
            "kb": session.kb,
            "model": session.model,
            "temperature": float(session.temperature or 0.3),
            "context_window": int(session.context_window or 10),
            "system_prompt": session.system_prompt,
            "total_messages": int(session.total_messages or 0),
            "total_tokens": int(session.total_tokens or 0),
            "total_cost": float(session.total_cost or 0.0),
            "last_message_at": str(session.last_message_at) if session.last_message_at else None,
            "archived": bool(session.archived),
            "tags": session.tags,
        },
        "messages": messages,
    }


@frappe.whitelist()
def send_message(session_name: str, content: str) -> dict:
    """Send a user message on a session and get the assistant response."""
    _assert_owner(session_name, require_write=True)
    if not frappe.has_permission("HD AI Chat Message", "create"):
        frappe.throw("Mesaj olusturma yetkiniz yok", frappe.PermissionError)
    content = (content or "").strip()
    if not content:
        return {"error": "Bos mesaj gonderilemez"}
    return engine_chat(session_name, content)


@frappe.whitelist()
def delete_session(session_name: str) -> dict:
    """Soft-delete (archive) a session."""
    session = _assert_owner(session_name, require_write=True)
    session.archived = 1
    session.flags.ignore_permissions = True
    session.save(ignore_permissions=True)
    return {"status": "ok", "name": session.name}


@frappe.whitelist()
def rename_session(session_name: str, new_title: str) -> dict:
    """Rename a session."""
    session = _assert_owner(session_name, require_write=True)
    new_title = (new_title or "").strip()[:140]
    if not new_title:
        frappe.throw("Baslik bos olamaz")
    session.session_title = new_title
    session.flags.ignore_permissions = True
    session.save(ignore_permissions=True)
    return {"status": "ok", "name": session.name, "session_title": session.session_title}
