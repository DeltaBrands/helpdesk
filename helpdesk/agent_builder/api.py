"""Whitelisted API for the HD AI Agent builder."""
from __future__ import annotations

import json
from typing import Any

import frappe

from helpdesk.agent_builder.runner import run_agent
from helpdesk.agent_builder.tool_registry import get_tool, list_tools_sorted


def _require(perm: str) -> None:
    if not frappe.has_permission("HD AI Agent", perm):
        frappe.throw(f"'HD AI Agent' uzerinde '{perm}' yetkiniz yok", frappe.PermissionError)


@frappe.whitelist()
def list_tools() -> list[dict]:
    _require("read")
    return list_tools_sorted()


@frappe.whitelist()
def list_agents(category: str | None = None, enabled_only: int | str = 1) -> list[dict]:
    _require("read")
    filters: dict[str, Any] = {}
    if category:
        filters["category"] = category
    try:
        enabled_flag = int(enabled_only)
    except (TypeError, ValueError):
        enabled_flag = 1
    if enabled_flag:
        filters["enabled"] = 1
    return frappe.get_all(
        "HD AI Agent",
        filters=filters,
        fields=[
            "name", "agent_name", "category", "enabled", "model",
            "description", "tags", "usage_count", "last_run",
            "avg_duration_ms",
        ],
        order_by="modified desc",
        limit=500,
    )


@frappe.whitelist()
def get_agent(name: str) -> dict:
    _require("read")
    if not name:
        frappe.throw("name gerekli")
    doc = frappe.get_doc("HD AI Agent", name)
    data = doc.as_public_dict()
    resolved: list[dict] = []
    for tname in data.get("tools", []):
        t = get_tool(tname)
        if t is not None:
            resolved.append(t.to_dict())
    data["tool_definitions"] = resolved
    return data


@frappe.whitelist()
def save_agent_tools(name: str, tools: str) -> dict:
    """Persist a tool list for an agent (replaces existing)."""
    _require("write")
    if not name:
        frappe.throw("name gerekli")
    try:
        parsed = json.loads(tools) if isinstance(tools, str) else tools
    except Exception:
        frappe.throw("tools gecerli JSON olmali")
    if not isinstance(parsed, list) or not all(isinstance(v, str) for v in parsed):
        frappe.throw("tools string dizisi olmali")
    doc = frappe.get_doc("HD AI Agent", name)
    doc.tools = json.dumps(parsed, ensure_ascii=False)
    doc.save()
    return {"ok": True, "tools": parsed}


@frappe.whitelist()
def run_agent_api(name: str, task: str, context: str | dict | None = None) -> dict:
    _require("read")
    if not name or not task:
        frappe.throw("name ve task gerekli")
    ctx: dict | None = None
    if isinstance(context, dict):
        ctx = context
    elif isinstance(context, str) and context.strip():
        try:
            ctx = json.loads(context)
            if not isinstance(ctx, dict):
                ctx = None
        except Exception:
            frappe.throw("context gecerli JSON olmali")
    return run_agent(agent_name=name, task=str(task), context=ctx)


@frappe.whitelist()
def clone_agent(name: str, new_name: str) -> dict:
    _require("create")
    if not name or not new_name:
        frappe.throw("name ve new_name gerekli")
    src = frappe.get_doc("HD AI Agent", name)
    if frappe.db.exists("HD AI Agent", new_name):
        frappe.throw(f"Zaten var: {new_name}")
    new_doc = frappe.copy_doc(src)
    new_doc.agent_name = new_name
    new_doc.usage_count = 0
    new_doc.avg_duration_ms = 0
    new_doc.last_run = None
    new_doc.insert()
    return {"ok": True, "name": new_doc.name}
