"""HD AI Prompt Template controller."""
import json
import re

import frappe
from frappe.model.document import Document
from frappe.utils import now


PLACEHOLDER_RE = re.compile(r"(?<!\{)\{([a-zA-Z_][a-zA-Z0-9_]*)\}(?!\})")


class HDAIPromptTemplate(Document):
    def validate(self):
        declared = self._parse_variables()
        used = set()
        for text in (self.user_prompt_template or "", self.system_prompt or ""):
            for m in PLACEHOLDER_RE.finditer(text):
                used.add(m.group(1))
        declared_set = set(declared)
        missing = used - declared_set
        if missing:
            frappe.throw(
                "Prompt'ta kullanilan degiskenler 'variables' alaninda tanimsiz: "
                + ", ".join(sorted(missing))
            )
        # normalize storage
        self.variables = json.dumps(declared, ensure_ascii=False)

    def before_insert(self):
        self.created_by_user = frappe.session.user

    def _parse_variables(self) -> list:
        if not self.variables:
            return []
        try:
            data = json.loads(self.variables)
        except Exception:
            frappe.throw("'variables' alani gecerli bir JSON dizisi olmali")
        if not isinstance(data, list) or not all(isinstance(v, str) for v in data):
            frappe.throw("'variables' string dizisi olmali, ornek: [\"a\",\"b\"]")
        return data

    def render(self, context: dict) -> dict:
        """Safely substitute {var} placeholders for declared variables only."""
        declared = self._parse_variables()
        if not isinstance(context, dict):
            context = {}

        def _sub(text: str) -> str:
            if not text:
                return ""
            out = text
            for var in declared:
                value = context.get(var, "")
                if value is None:
                    value = ""
                out = out.replace("{" + var + "}", str(value))
            return out

        return {
            "system": _sub(self.system_prompt or ""),
            "user": _sub(self.user_prompt_template or ""),
        }

    def bump_usage(self):
        self.usage_count = (self.usage_count or 0) + 1
        self.last_used = now()
        self.db_update()
