"""Chat engine: orchestrates memory, agent routing, RAG, and plain LLM calls."""
from __future__ import annotations

import json
import time
from typing import Any

import frappe
import requests

from helpdesk.chat.memory import ConversationMemory

try:
    from helpdesk.llm_integration import get_api_key as _get_gemini_key
except Exception:  # noqa: BLE001
    def _get_gemini_key() -> str | None:
        return None

try:
    from helpdesk.llm_logger import log_operation
except Exception:  # noqa: BLE001
    def log_operation(*args, **kwargs):  # type: ignore[no-redef]
        pass


GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
)
DEFAULT_MODEL = "gemini-2.5-flash"
MAX_USER_CHARS = 4000
TITLE_MAX = 60


def _call_gemini(
    messages: list[dict[str, str]],
    system_prompt: str,
    model: str,
    temperature: float,
) -> tuple[str | None, str | None]:
    """Simple Gemini generateContent call (no tools).

    Returns (text, error).
    """
    api_key = _get_gemini_key()
    if not api_key:
        return None, "Gemini API key not configured"

    contents: list[dict] = []
    for msg in messages:
        role = "user" if msg["role"] == "user" else "model"
        contents.append({"role": role, "parts": [{"text": str(msg.get("content") or "")}]})

    payload = {
        "contents": contents,
        "systemInstruction": {"parts": [{"text": system_prompt or ""}]},
        "generationConfig": {
            "temperature": float(temperature),
            "maxOutputTokens": 4096,
        },
    }
    url = GEMINI_URL.format(model=model, key=api_key)

    try:
        resp = requests.post(url, json=payload, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        candidate = (data.get("candidates") or [{}])[0]
        parts = (candidate.get("content") or {}).get("parts") or []
        text = "\n".join(p.get("text", "") for p in parts if "text" in p).strip()
        return (text or ""), None
    except requests.exceptions.HTTPError as e:
        body = e.response.text[:300] if e.response is not None else "no response"
        code = e.response.status_code if e.response is not None else "?"
        return None, f"HTTP {code}: {body}"
    except Exception as e:  # noqa: BLE001
        return None, f"Exception: {str(e)[:200]}"


def _auto_title(user_message: str) -> str:
    text = " ".join((user_message or "").strip().split())
    if not text:
        return "Yeni Sohbet"
    return text[:TITLE_MAX] + ("..." if len(text) > TITLE_MAX else "")


def _maybe_set_title(session, user_message: str) -> None:
    current = (session.session_title or "").strip()
    if not current or current == "Yeni Sohbet":
        try:
            session.session_title = _auto_title(user_message)
            session.flags.ignore_permissions = True
            session.save(ignore_permissions=True)
        except Exception:
            frappe.log_error(frappe.get_traceback(), "chat auto_title")


def _rag_context(kb_name: str, query: str) -> tuple[str, list[dict]]:
    """Retrieve top-3 chunks and return (context_text, sources)."""
    try:
        from helpdesk.rag.retriever import retrieve, format_context
    except Exception:
        return "", []
    chunks = retrieve(kb_name, query, top_k=3) or []
    ctx = format_context(chunks, max_chars=3000) if chunks else ""
    sources = [
        {
            "source_type": c.get("source_type"),
            "source_id": c.get("source_id"),
            "score": c.get("score"),
            "chunk_id": c.get("chunk_id"),
        }
        for c in chunks
    ]
    return ctx, sources


def _estimate_tokens(text: str | None) -> int:
    if not text:
        return 0
    return max(1, len(str(text)) // 4)


def _run_agent_path(session, user_message: str, memory: ConversationMemory) -> dict:
    """Route to agent runner."""
    from helpdesk.agent_builder.runner import run_agent
    history = memory.get_history()
    result = run_agent(
        session.agent,
        task=user_message,
        context={"history": history[-10:]},
    )
    if result.get("status") == "success":
        return {
            "content": result.get("final_answer") or "",
            "error": None,
            "tool_calls": result.get("tool_calls") or [],
            "duration_ms": result.get("duration_ms") or 0,
        }
    return {
        "content": "",
        "error": result.get("error") or "Agent calistirilamadi",
        "tool_calls": result.get("tool_calls") or [],
        "duration_ms": result.get("duration_ms") or 0,
    }


def _build_system_prompt(session, rag_context: str) -> str:
    base = (session.system_prompt or "").strip()
    if not base:
        base = (
            "Sen yardimci bir AI asistanisin. Kullaniciya net, dogru ve "
            "Turkce yanitlar ver. Bilmedigin bir sey varsa oldugunu soyle."
        )
    if rag_context:
        base += "\n\nKNOWLEDGE BASE CONTEXT:\n" + rag_context
    return base


def chat(session_name: str, user_message: str) -> dict:
    """Send a user message on a session, persist both sides, return response dict."""
    start = time.time()
    user_message = (user_message or "").strip()[:MAX_USER_CHARS]
    if not user_message:
        return {"error": "Bos mesaj gonderilemez"}

    try:
        session = frappe.get_doc("HD AI Chat Session", session_name)
    except frappe.DoesNotExistError:
        return {"error": f"Oturum bulunamadi: {session_name}"}

    memory = ConversationMemory(session_name, window=int(session.context_window or 10))

    # Persist user message first
    try:
        user_msg_id = memory.add_message("user", user_message)
    except Exception as e:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "chat persist user")
        return {"error": f"Mesaj kaydedilemedi: {str(e)[:200]}"}

    _maybe_set_title(session, user_message)

    sources: list[dict] = []
    content: str = ""
    error: str | None = None
    tool_calls: list[dict] = []
    model_name = session.model or DEFAULT_MODEL

    try:
        if session.agent:
            res = _run_agent_path(session, user_message, memory)
            content = res["content"]
            error = res["error"]
            tool_calls = res["tool_calls"]
        else:
            rag_ctx = ""
            if session.kb:
                rag_ctx, sources = _rag_context(session.kb, user_message)
            sys_prompt = _build_system_prompt(session, rag_ctx)
            history = memory.get_history()
            # history already includes the just-added user message
            messages = history if history else [{"role": "user", "content": user_message}]
            text, err = _call_gemini(
                messages,
                sys_prompt,
                model=model_name,
                temperature=float(session.temperature or 0.3),
            )
            content = text or ""
            error = err
    except Exception as e:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "chat engine")
        error = f"Engine hatasi: {str(e)[:200]}"

    duration_ms = int((time.time() - start) * 1000)
    tokens_in = _estimate_tokens(user_message)
    tokens_out = _estimate_tokens(content)
    tokens_total = tokens_in + tokens_out

    # Persist assistant message (even if errored, record it)
    try:
        meta: dict[str, Any] = {
            "model": model_name,
            "tokens_input": tokens_in,
            "tokens_output": tokens_out,
            "tokens_total": tokens_total,
            "duration_ms": duration_ms,
            "error": error,
        }
        if tool_calls:
            meta["tool_calls_json"] = json.dumps(tool_calls, ensure_ascii=False)[:4000]
        if sources:
            meta["meta_json"] = json.dumps({"sources": sources}, ensure_ascii=False)[:4000]
        assistant_msg_id = memory.add_message("assistant", content or ("[error] " + (error or "")), **meta)
    except Exception as e:  # noqa: BLE001
        frappe.log_error(frappe.get_traceback(), "chat persist assistant")
        assistant_msg_id = None

    try:
        log_operation(
            operation="chat",
            status="error" if error else "success",
            prompt=user_message,
            response=content,
            duration_ms=duration_ms,
            error=error,
        )
    except Exception:
        pass

    return {
        "message_id": assistant_msg_id,
        "user_message_id": user_msg_id,
        "content": content,
        "tokens": tokens_total,
        "cost": 0.0,
        "duration_ms": duration_ms,
        "sources": sources,
        "tool_calls": tool_calls,
        "error": error,
    }
