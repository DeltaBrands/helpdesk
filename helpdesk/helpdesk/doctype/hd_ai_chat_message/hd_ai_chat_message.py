"""HD AI Chat Message controller."""
from __future__ import annotations

import frappe
from frappe.model.document import Document


class HDAIChatMessage(Document):
    pass


def get_permission_query_conditions(user: str | None = None) -> str:
    """Users only see messages from their own sessions (System Manager sees all)."""
    user = user or frappe.session.user
    if not user or user == "Administrator":
        return ""
    roles = frappe.get_roles(user)
    if "System Manager" in roles:
        return ""
    safe = frappe.db.escape(user)
    return (
        "(`tabHD AI Chat Message`.`session` in "
        f"(select name from `tabHD AI Chat Session` where `user` = {safe}))"
    )


def has_permission(doc, user: str | None = None, permission_type: str | None = None) -> bool:
    user = user or frappe.session.user
    if not user:
        return False
    if user == "Administrator":
        return True
    roles = frappe.get_roles(user)
    if "System Manager" in roles:
        return True
    try:
        session_user = frappe.db.get_value("HD AI Chat Session", doc.session, "user")
    except Exception:
        return False
    return session_user == user
