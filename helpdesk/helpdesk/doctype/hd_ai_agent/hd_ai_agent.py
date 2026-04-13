"""HD AI Agent controller."""
from __future__ import annotations

import json
from typing import Any

import frappe
from frappe.model.document import Document
from frappe.utils import now


class HDAIAgent(Document):
    def validate(self) -> None:
        tool_names = self._parse_tools()
        if tool_names and (self.allowed_tools_mode or "whitelist") == "whitelist":
            from helpdesk.agent_builder.tool_registry import get_all_tools
            registry = get_all_tools()
            unknown = [t for t in tool_names if t not in registry]
            if unknown:
                frappe.throw(
                    "Bilinmeyen tool adlari: " + ", ".join(sorted(unknown))
                )
        # Normalize JSON storage
        self.tools = json.dumps(tool_names, ensure_ascii=False)

    def before_insert(self) -> None:
        self.created_by_user = frappe.session.user

    def _parse_tools(self) -> list[str]:
        if not self.tools:
            return []
        try:
            data = json.loads(self.tools)
        except Exception:
            frappe.throw("'tools' alani gecerli bir JSON dizisi olmali")
        if not isinstance(data, list) or not all(isinstance(v, str) for v in data):
            frappe.throw("'tools' string dizisi olmali, ornek: [\"classify_document\"]")
        return data

    def get_tool_names(self) -> list[str]:
        """Public accessor for parsed tool names."""
        return self._parse_tools()

    def record_run(self, duration_ms: int) -> None:
        """Update usage stats without triggering validate hooks."""
        try:
            prev_count = int(self.usage_count or 0)
            prev_avg = int(self.avg_duration_ms or 0)
            new_count = prev_count + 1
            # Running average
            new_avg = int((prev_avg * prev_count + int(duration_ms)) / new_count) if new_count else 0
            self.usage_count = new_count
            self.avg_duration_ms = new_avg
            self.last_run = now()
            self.db_update()
        except Exception:
            frappe.log_error(frappe.get_traceback(), "HD AI Agent record_run")

    def as_public_dict(self) -> dict[str, Any]:
        """Return a sanitized view for API consumers."""
        return {
            "name": self.name,
            "agent_name": self.agent_name,
            "description": self.description,
            "category": self.category,
            "enabled": bool(self.enabled),
            "model": self.model,
            "temperature": float(self.temperature or 0.2),
            "max_iterations": int(self.max_iterations or 10),
            "system_prompt": self.system_prompt,
            "prompt_template": self.prompt_template,
            "tools": self._parse_tools(),
            "allowed_tools_mode": self.allowed_tools_mode,
            "memory_enabled": bool(self.memory_enabled),
            "memory_window": int(self.memory_window or 0),
            "output_format": self.output_format,
            "tags": self.tags,
            "version": int(self.version or 1),
            "usage_count": int(self.usage_count or 0),
            "last_run": str(self.last_run) if self.last_run else None,
            "avg_duration_ms": int(self.avg_duration_ms or 0),
        }
