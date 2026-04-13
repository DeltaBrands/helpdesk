"""Unified tool registry for HD AI Agents.

Aggregates callable tools from existing helpdesk modules and exposes
metadata (JSON-Schema style parameters) used by Gemini function calling.

Safety:
- Tools are looked up by name against a fixed registry. Arbitrary callable
  execution is not permitted.
- `dispatch_tool` catches all exceptions and returns an error dict instead
  of raising.
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from typing import Any, Callable

import frappe


# =============================================================================
# ToolDef
# =============================================================================

@dataclass(frozen=True)
class ToolDef:
    name: str
    description: str
    category: str
    parameters: dict
    module: str
    function: str

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "parameters": self.parameters,
            "module": self.module,
            "function": self.function,
        }


# =============================================================================
# Parameter schema helpers
# =============================================================================

def _doc_param() -> dict:
    return {
        "type": "object",
        "properties": {
            "document": {"type": "string", "description": "HD Document ID"},
        },
        "required": ["document"],
    }


def _ticket_param() -> dict:
    return {
        "type": "object",
        "properties": {
            "ticket_name": {"type": "string", "description": "HD Ticket name/id"},
        },
        "required": ["ticket_name"],
    }


def _custom_query_param() -> dict:
    return {
        "type": "object",
        "properties": {
            "document": {"type": "string", "description": "HD Document ID"},
            "question": {"type": "string", "description": "Question in Turkish"},
        },
        "required": ["document", "question"],
    }


def _compare_param() -> dict:
    return {
        "type": "object",
        "properties": {
            "document_a": {"type": "string"},
            "document_b": {"type": "string"},
            "comparison_type": {
                "type": "string",
                "enum": ["text_diff", "semantic", "structured", "full"],
            },
        },
        "required": ["document_a", "document_b"],
    }


# =============================================================================
# Registry
# =============================================================================

_REGISTRY: dict[str, ToolDef] = {}


def _register(tool: ToolDef) -> None:
    _REGISTRY[tool.name] = tool


def _build_registry() -> None:
    if _REGISTRY:
        return

    # ---- Document tools ----
    _register(ToolDef(
        name="get_document_content",
        description="Parse edilmis dokuman icerigini (markdown) getirir.",
        category="Document",
        parameters=_doc_param(),
        module="helpdesk.document_agents.document_processor",
        function="get_document_content",
    ))
    for name, desc in [
        ("classify_document", "Belgeyi kategoriye siniflandirir."),
        ("summarize_document", "Belgenin yapilandirilmis ozetini olusturur."),
        ("extract_entities", "Belgedeki varliklari cikarir."),
        ("extract_key_points", "Ana noktalari, riskleri ve aksiyonlari cikarir."),
        ("extract_comments", "Belgedeki yorum/not/dipnotlari cikarir."),
        ("verify_document", "Belgeyi uyumluluk gereksinimleriyle dogrular."),
    ]:
        _register(ToolDef(
            name=name,
            description=desc,
            category="Document",
            parameters=_doc_param(),
            module="helpdesk.document_agents.analysis_tools",
            function=name,
        ))
    _register(ToolDef(
        name="custom_llm_query",
        description="Belgeye serbest bir soru sorar ve yanit alir.",
        category="Document",
        parameters=_custom_query_param(),
        module="helpdesk.document_agents.analysis_tools",
        function="custom_llm_query",
    ))
    _register(ToolDef(
        name="compare_documents",
        description="Iki belgeyi text + semantic olarak karsilastirir.",
        category="Document",
        parameters=_compare_param(),
        module="helpdesk.document_agents.comparator",
        function="compare_documents",
    ))

    # ---- RAG / Knowledge Base ----
    _register(ToolDef(
        name="kb_search",
        description="Knowledge Base icinde vector arama yapar.",
        category="RAG",
        parameters={
            "type": "object",
            "properties": {
                "kb_name": {"type": "string", "description": "HD Knowledge Base name"},
                "query": {"type": "string", "description": "Arama sorgusu"},
                "top_k": {"type": "integer", "description": "Dondurulecek en iyi K (1-20)"},
            },
            "required": ["kb_name", "query"],
        },
        module="helpdesk.rag.retriever",
        function="retrieve",
    ))
    _register(ToolDef(
        name="kb_ask",
        description="Knowledge Base'e soru sorar, RAG ile cevap uretir.",
        category="RAG",
        parameters={
            "type": "object",
            "properties": {
                "kb_name": {"type": "string"},
                "question": {"type": "string"},
            },
            "required": ["kb_name", "question"],
        },
        module="helpdesk.rag.qa",
        function="answer_question",
    ))

    # ---- Chat history ----
    _register(ToolDef(
        name="chat_history_search",
        description="Kullanicinin gecmis AI Chat mesajlarinda arama yapar.",
        category="Chat",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Arama terimi"},
                "limit": {"type": "integer", "description": "Max sonuc sayisi (1-50)"},
            },
            "required": ["query"],
        },
        module="helpdesk.chat.tools",
        function="chat_history_search",
    ))

    # ---- Ticket / LLM advanced ----
    for name, desc in [
        ("find_similar_tickets", "Benzer gecmis ticket'lari bulur."),
        ("suggest_root_cause", "Ticket icin olasi kok sebepleri onerir."),
        ("generate_kb_article", "Ticket'tan KB makale taslagi uretir."),
        ("analyze_sentiment", "Ticket mesajlarinin duygu analizini yapar."),
        ("suggest_routing", "Ticket icin yonlendirme onerisi verir."),
        ("draft_response", "Ticket icin yanit taslagi olusturur."),
    ]:
        _register(ToolDef(
            name=name,
            description=desc,
            category="Ticket",
            parameters=_ticket_param(),
            module="helpdesk.llm_advanced",
            function=name,
        ))


def get_all_tools() -> dict[str, ToolDef]:
    _build_registry()
    return dict(_REGISTRY)


def get_tool(name: str) -> ToolDef | None:
    _build_registry()
    return _REGISTRY.get(name)


def list_tools_sorted() -> list[dict]:
    tools = get_all_tools()
    return sorted(
        (t.to_dict() for t in tools.values()),
        key=lambda t: (t["category"], t["name"]),
    )


def _resolve_callable(tool: ToolDef) -> Callable[..., Any]:
    module = importlib.import_module(tool.module)
    fn = getattr(module, tool.function, None)
    if fn is None or not callable(fn):
        raise AttributeError(f"Tool function not callable: {tool.module}.{tool.function}")
    return fn


def dispatch_tool(name: str, args: dict, context: dict | None = None) -> dict:
    """Execute a registered tool by name with validated args.

    Returns {"error": "..."} on any failure; never raises.
    """
    try:
        tool = get_tool(name)
        if tool is None:
            return {"error": f"Bilinmeyen tool: {name}"}
        if not isinstance(args, dict):
            return {"error": "args dict olmali"}

        # Only pass declared parameters to the callable.
        declared = (tool.parameters or {}).get("properties", {}) or {}
        safe_args = {k: v for k, v in args.items() if k in declared}

        required = (tool.parameters or {}).get("required", []) or []
        missing = [r for r in required if r not in safe_args]
        if missing:
            return {"error": f"Eksik parametre(ler): {', '.join(missing)}"}

        fn = _resolve_callable(tool)
        result = fn(**safe_args)
        if isinstance(result, dict):
            return result
        return {"result": result}
    except frappe.PermissionError as e:
        return {"error": f"Yetki hatasi: {str(e)[:200]}"}
    except Exception as e:  # noqa: BLE001 - intentional broad catch, returned as error dict
        return {"error": f"Tool hatasi: {str(e)[:300]}"}
