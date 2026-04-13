"""HD AI Chat Session controller."""
from __future__ import annotations

import frappe
from frappe.model.document import Document


class HDAIChatSession(Document):
    def before_insert(self) -> None:
        if not self.user:
            self.user = frappe.session.user
        if not self.session_title:
            self.session_title = "Yeni Sohbet"


def get_permission_query_conditions(user: str | None = None) -> str:
    """Row-level security: users only see their own sessions (System Manager sees all)."""
    user = user or frappe.session.user
    if not user or user == "Administrator":
        return ""
    roles = frappe.get_roles(user)
    if "System Manager" in roles:
        return ""
    safe = frappe.db.escape(user)
    return f"(`tabHD AI Chat Session`.`user` = {safe})"


def has_permission(doc, user: str | None = None, permission_type: str | None = None) -> bool:
    user = user or frappe.session.user
    if not user:
        return False
    if user == "Administrator":
        return True
    roles = frappe.get_roles(user)
    if "System Manager" in roles:
        return True
    return getattr(doc, "user", None) == user
