"""Conversation memory for HD AI Chat Sessions."""
from __future__ import annotations

import json
from typing import Any

import frappe
from frappe.utils import now_datetime


MAX_CONTENT_CHARS = 8000


class ConversationMemory:
    """Windowed memory over HD AI Chat Message records for a session."""

    def __init__(self, session_name: str, window: int = 10) -> None:
        self.session_name = session_name
        self.window = max(1, min(int(window or 10), 50))

    def get_history(self) -> list[dict[str, str]]:
        """Return last `window` user+assistant message pairs, oldest first.

        Each item: {"role": "user"|"assistant", "content": str}
        """
        # Fetch up to window*2 recent user/assistant messages (skip system/tool/errors)
        limit = self.window * 2
        rows = frappe.get_all(
            "HD AI Chat Message",
            filters={
                "session": self.session_name,
                "role": ["in", ["user", "assistant"]],
            },
            fields=["role", "content", "error"],
            order_by="creation desc",
            limit_page_length=limit,
        )
        # Oldest first, exclude errored assistant messages
        history: list[dict[str, str]] = []
        for r in reversed(rows):
            if r.get("error"):
                continue
            history.append({
                "role": r["role"],
                "content": str(r.get("content") or "")[:MAX_CONTENT_CHARS],
            })
        return history

    def add_message(self, role: str, content: str, **meta: Any) -> str:
        """Create an HD AI Chat Message and update session counters."""
        if role not in ("user", "assistant", "system", "tool"):
            raise ValueError(f"Invalid role: {role}")

        doc = frappe.get_doc({
            "doctype": "HD AI Chat Message",
            "session": self.session_name,
            "role": role,
            "content": str(content or "")[:MAX_CONTENT_CHARS],
            "tool_calls_json": meta.get("tool_calls_json"),
            "model": meta.get("model"),
            "tokens_input": int(meta.get("tokens_input") or 0),
            "tokens_output": int(meta.get("tokens_output") or 0),
            "tokens_total": int(meta.get("tokens_total") or 0),
            "duration_ms": int(meta.get("duration_ms") or 0),
            "cost_usd": float(meta.get("cost_usd") or 0.0),
            "error": (str(meta.get("error"))[:500] if meta.get("error") else None),
            "meta_json": meta.get("meta_json"),
        })
        doc.flags.ignore_permissions = True
        doc.insert(ignore_permissions=True)
        self._bump_session_counters(
            tokens=int(meta.get("tokens_total") or 0),
            cost=float(meta.get("cost_usd") or 0.0),
        )
        return doc.name

    def _bump_session_counters(self, tokens: int, cost: float) -> None:
        try:
            session = frappe.get_doc("HD AI Chat Session", self.session_name)
            session.total_messages = int(session.total_messages or 0) + 1
            session.total_tokens = int(session.total_tokens or 0) + int(tokens or 0)
            session.total_cost = float(session.total_cost or 0.0) + float(cost or 0.0)
            session.last_message_at = now_datetime()
            session.flags.ignore_permissions = True
            session.save(ignore_permissions=True)
        except Exception:
            frappe.log_error(frappe.get_traceback(), "ConversationMemory counters")

    def summarize_old(self) -> str | None:
        """Placeholder for future summarization of older messages."""
        return None
