"""Chat-related tools exposed to the agent tool registry."""
from __future__ import annotations

import frappe


def chat_history_search(query: str, limit: int = 10) -> dict:
    """Search the current user's past chat messages (content LIKE query).

    Returns {"results": [...]} or {"error": "..."}.
    """
    try:
        query = (query or "").strip()
        if not query:
            return {"error": "Bos sorgu"}
        try:
            limit = max(1, min(int(limit or 10), 50))
        except (TypeError, ValueError):
            limit = 10

        user = frappe.session.user
        # Get user's session names first (parameterized), then filter messages
        session_names = [
            s["name"] for s in frappe.get_all(
                "HD AI Chat Session",
                filters={"user": user},
                fields=["name"],
                limit_page_length=500,
            )
        ]
        if not session_names:
            return {"results": []}

        rows = frappe.get_all(
            "HD AI Chat Message",
            filters={
                "session": ["in", session_names],
                "content": ["like", f"%{query}%"],
            },
            fields=["name", "session", "role", "content", "creation"],
            order_by="creation desc",
            limit_page_length=limit,
        )
        for r in rows:
            c = str(r.get("content") or "")
            r["snippet"] = c[:240] + ("..." if len(c) > 240 else "")
        return {"results": rows}
    except Exception as e:  # noqa: BLE001
        return {"error": f"chat_history_search hatasi: {str(e)[:200]}"}
