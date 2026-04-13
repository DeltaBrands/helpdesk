"""Generic agent runner using Gemini function calling.

Reuses the Gemini request / response pattern from
`helpdesk.document_agents.react_agent`. Unlike that module, the tool set is
dynamically assembled from the agent's configured tool list.
"""
from __future__ import annotations

import json
import time
from typing import Any

import frappe
import requests

from helpdesk.agent_builder.tool_registry import (
    ToolDef,
    dispatch_tool,
    get_all_tools,
    get_tool,
)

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


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
DEFAULT_MAX_ITERATIONS = 10
MAX_RESULT_CHARS = 3000


FINISH_TOOL = {
    "name": "finish",
    "description": "Gorevi tamamladiginizda cagirin. final_answer kullaniciya iletilir.",
    "parameters": {
        "type": "object",
        "properties": {
            "final_answer": {
                "type": "string",
                "description": "Kullaniciya gosterilecek son yanit.",
            }
        },
        "required": ["final_answer"],
    },
}


def _tool_defs_for(agent_tool_names: list[str], mode: str) -> list[dict]:
    if mode == "all":
        registry = get_all_tools()
        selected: list[ToolDef] = list(registry.values())
    else:
        selected = []
        for name in agent_tool_names:
            t = get_tool(name)
            if t is not None:
                selected.append(t)

    decls = [
        {
            "name": t.name,
            "description": t.description,
            "parameters": t.parameters,
        }
        for t in selected
    ]
    decls.append(FINISH_TOOL)
    return decls


def _call_gemini(
    messages: list[dict],
    system_prompt: str,
    tools: list[dict],
    model: str,
    temperature: float,
) -> tuple[dict | None, str | None]:
    api_key = _get_gemini_key()
    if not api_key:
        return None, "Gemini API key not configured"

    url = GEMINI_URL.format(model=model, key=api_key)

    contents: list[dict] = []
    for msg in messages:
        role = msg["role"]
        if role == "user":
            contents.append({"role": "user", "parts": [{"text": msg["content"]}]})
        elif role == "assistant":
            if "function_calls" in msg:
                parts = [
                    {"functionCall": {"name": fc["name"], "args": fc["args"]}}
                    for fc in msg["function_calls"]
                ]
                contents.append({"role": "model", "parts": parts})
            else:
                contents.append({"role": "model", "parts": [{"text": msg["content"]}]})
        elif role == "function":
            contents.append({
                "role": "user",
                "parts": [{
                    "functionResponse": {
                        "name": msg["name"],
                        "response": {"content": msg["content"]},
                    }
                }],
            })

    payload = {
        "contents": contents,
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "tools": [{"functionDeclarations": tools}],
        "generationConfig": {
            "temperature": float(temperature),
            "maxOutputTokens": 4096,
        },
    }

    try:
        resp = requests.post(url, json=payload, timeout=60)
        resp.raise_for_status()
        return resp.json(), None
    except requests.exceptions.HTTPError as e:
        body = e.response.text[:300] if e.response is not None else "no response"
        code = e.response.status_code if e.response is not None else "?"
        return None, f"HTTP {code}: {body}"
    except Exception as e:  # noqa: BLE001
        return None, f"Exception: {str(e)[:200]}"


def _parse_gemini_response(response: dict) -> dict:
    try:
        candidate = response["candidates"][0]
        content = candidate.get("content", {})
        parts = content.get("parts", [])

        text_parts: list[str] = []
        function_calls: list[dict] = []
        for part in parts:
            if "text" in part:
                text_parts.append(part["text"])
            elif "functionCall" in part:
                fc = part["functionCall"]
                function_calls.append({
                    "name": fc.get("name"),
                    "args": fc.get("args", {}),
                })

        return {
            "text": "\n".join(text_parts),
            "function_calls": function_calls,
            "finish_reason": candidate.get("finishReason", ""),
        }
    except (KeyError, IndexError) as e:
        return {"error": f"Parse error: {e}"}


def _load_system_prompt(agent) -> str:
    if agent.prompt_template:
        try:
            tpl = frappe.get_doc("HD AI Prompt Template", agent.prompt_template)
            rendered = tpl.render({})
            return rendered.get("system") or (agent.system_prompt or "")
        except Exception:  # noqa: BLE001
            return agent.system_prompt or ""
    return agent.system_prompt or ""


def run_agent(
    agent_name: str,
    task: str,
    context: dict | None = None,
    max_iterations: int | None = None,
) -> dict:
    """Run an HD AI Agent in a ReAct-style tool-calling loop."""
    start = time.time()
    tool_calls_log: list[dict] = []
    iterations = 0
    final_answer: str | None = None
    error: str | None = None

    try:
        agent = frappe.get_doc("HD AI Agent", agent_name)
    except frappe.DoesNotExistError:
        return {
            "status": "error",
            "final_answer": None,
            "iterations": 0,
            "tool_calls": [],
            "duration_ms": 0,
            "error": f"Agent bulunamadi: {agent_name}",
        }

    if not agent.enabled:
        return {
            "status": "error",
            "final_answer": None,
            "iterations": 0,
            "tool_calls": [],
            "duration_ms": 0,
            "error": "Agent pasif durumda",
        }

    max_iters = int(max_iterations or agent.max_iterations or DEFAULT_MAX_ITERATIONS)
    mode = agent.allowed_tools_mode or "whitelist"
    tool_names = agent.get_tool_names() if hasattr(agent, "get_tool_names") else []
    tools = _tool_defs_for(tool_names, mode)

    system_prompt = _load_system_prompt(agent)
    if context:
        try:
            system_prompt += "\n\nCONTEXT:\n" + json.dumps(context, ensure_ascii=False)[:2000]
        except Exception:  # noqa: BLE001
            pass

    messages: list[dict] = [{"role": "user", "content": str(task)[:4000]}]

    for iteration in range(max_iters):
        iterations += 1
        response, err = _call_gemini(
            messages,
            system_prompt,
            tools,
            model=agent.model or "gemini-2.5-flash",
            temperature=float(agent.temperature or 0.2),
        )
        if err:
            error = f"Iter {iteration + 1}: {err}"
            break

        parsed = _parse_gemini_response(response or {})
        if parsed.get("error"):
            error = parsed["error"]
            break

        fcs = parsed.get("function_calls", [])
        text = parsed.get("text", "")

        if not fcs:
            final_answer = text or None
            if not final_answer:
                error = "LLM bos yanit verdi"
            break

        messages.append({
            "role": "assistant",
            "content": text,
            "function_calls": fcs,
        })

        stop_loop = False
        for fc in fcs:
            tool_name = fc.get("name") or ""
            args = fc.get("args", {}) or {}

            if tool_name == "finish":
                final_answer = args.get("final_answer", "Gorev tamamlandi")
                tool_calls_log.append({
                    "tool": "finish",
                    "args": args,
                    "result": "ok",
                })
                stop_loop = True
                break

            result = dispatch_tool(tool_name, args, context=context)
            tool_calls_log.append({
                "tool": tool_name,
                "args": args,
                "result": str(result)[:500],
            })
            messages.append({
                "role": "function",
                "name": tool_name,
                "content": json.dumps(result, ensure_ascii=False, default=str)[:MAX_RESULT_CHARS],
            })

        if stop_loop or final_answer:
            break

    duration_ms = int((time.time() - start) * 1000)

    if final_answer and not error:
        try:
            agent.record_run(duration_ms)
        except Exception:  # noqa: BLE001
            pass

    try:
        log_operation(
            operation=f"agent:{agent_name}",
            status="Success" if final_answer else "Error",
            prompt=str(task)[:2000],
            response=(final_answer or error or "")[:2000],
            duration_ms=duration_ms,
            ticket=None,
            error=error,
        )
    except Exception:  # noqa: BLE001
        pass

    return {
        "status": "success" if final_answer else "error",
        "final_answer": final_answer,
        "iterations": iterations,
        "tool_calls": tool_calls_log,
        "duration_ms": duration_ms,
        "error": error,
    }
