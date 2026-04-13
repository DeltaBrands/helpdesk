"""Whitelisted API for the AI Prompt Library."""
import json
import time

import frappe
import requests

from helpdesk.llm_integration import get_api_key

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

DOCTYPE = "HD AI Prompt Template"


def _check_read():
    if not frappe.has_permission(DOCTYPE, "read"):
        frappe.throw("Yetkisiz", frappe.PermissionError)


@frappe.whitelist()
def list_templates(category=None, search=None):
    _check_read()
    filters = {}
    if category:
        filters["category"] = category
    or_filters = None
    if search:
        like = f"%{search}%"
        or_filters = [
            ["template_name", "like", like],
            ["description", "like", like],
            ["tags", "like", like],
        ]
    rows = frappe.get_all(
        DOCTYPE,
        filters=filters,
        or_filters=or_filters,
        fields=[
            "name", "template_name", "category", "description", "model",
            "version", "enabled", "usage_count", "tags",
        ],
        order_by="modified desc",
        limit_page_length=200,
    )
    return rows


@frappe.whitelist()
def get_template(name):
    _check_read()
    doc = frappe.get_doc(DOCTYPE, name)
    return doc.as_dict()


def _coerce_context(context):
    if isinstance(context, dict):
        return context
    if isinstance(context, str):
        try:
            return json.loads(context)
        except Exception:
            return {}
    return {}


@frappe.whitelist()
def render_template(name, context=None):
    _check_read()
    doc = frappe.get_doc(DOCTYPE, name)
    return doc.render(_coerce_context(context))


def _call_gemini(model, system, user, temperature, max_tokens):
    api_key = get_api_key()
    if not api_key:
        return None, "Gemini API key not configured", 0
    url = GEMINI_URL.format(model=model or "gemini-2.5-flash", key=api_key)
    payload = {
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {
            "temperature": float(temperature or 0.2),
            "maxOutputTokens": int(max_tokens or 2048),
        },
    }
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    try:
        resp = requests.post(url, json=payload, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        text_parts = []
        try:
            for p in data["candidates"][0]["content"]["parts"]:
                if "text" in p:
                    text_parts.append(p["text"])
        except Exception:
            pass
        tokens = 0
        try:
            tokens = data.get("usageMetadata", {}).get("totalTokenCount", 0)
        except Exception:
            pass
        return "".join(text_parts), None, tokens
    except requests.exceptions.HTTPError as e:
        body = e.response.text[:300] if e.response is not None else "no response"
        return None, f"HTTP {e.response.status_code if e.response else '?'}: {body}", 0
    except Exception as e:
        return None, f"Exception: {str(e)[:200]}", 0


@frappe.whitelist()
def test_template(name, context=None):
    _check_read()
    doc = frappe.get_doc(DOCTYPE, name)
    rendered = doc.render(_coerce_context(context))
    start = time.time()
    text, err, tokens = _call_gemini(
        model=doc.model,
        system=rendered["system"],
        user=rendered["user"],
        temperature=doc.temperature,
        max_tokens=doc.max_tokens,
    )
    duration_ms = int((time.time() - start) * 1000)

    try:
        doc.bump_usage()
    except Exception:
        pass

    # Optional logging
    try:
        from helpdesk.llm_logger import log_operation
        log_operation(
            operation="prompt_library_test",
            model=doc.model,
            tokens=tokens,
            duration_ms=duration_ms,
            success=err is None,
            error_message=err or "",
            metadata={"template": doc.name},
        )
    except Exception:
        pass

    if err:
        return {
            "rendered": rendered,
            "response": None,
            "error": err,
            "tokens": tokens,
            "duration_ms": duration_ms,
        }
    return {
        "rendered": rendered,
        "response": text,
        "tokens": tokens,
        "duration_ms": duration_ms,
    }
