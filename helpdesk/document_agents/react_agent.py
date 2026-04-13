"""
ReAct Function Agent - LlamaIndex FunctionAgent benzeri dinamik tool-calling agent.

Gemini'nin native function calling ozelligini kullanir.
Predefined workflow yerine LLM'in hangi tool'un cagrilacagina kendi karar vermesini saglar.

Kullanim:
    from helpdesk.document_agents.react_agent import run_document_agent

    result = run_document_agent(
        document="HDOC-00001",
        task="Bu MSDS belgesini analiz et, eksik alanlari bul ve bir rapor hazirla"
    )
"""

import os
import json
import time
import frappe
import requests
from markupsafe import escape as html_escape

from helpdesk.llm_integration import get_api_key as get_gemini_key
from helpdesk.document_agents.security import (
    check_document_access,
    sanitize_text_for_llm,
)

try:
    from helpdesk.llm_logger import log_operation
except ImportError:
    def log_operation(*args, **kwargs):
        pass


GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
MAX_ITERATIONS = 10
MAX_CONTENT_CHARS = 30000


# =============================================================================
# Tool Definitions for Gemini Function Calling
# =============================================================================

TOOL_DEFINITIONS = [
    {
        "name": "get_document_content",
        "description": "Parse edilmis dokuman icerigini (markdown formatinda) getirir. "
                       "Icerige bakmaniz gerektiginde bunu cagirin.",
        "parameters": {
            "type": "object",
            "properties": {
                "document": {
                    "type": "string",
                    "description": "HD Document ID (ornek: HDOC-00001)"
                }
            },
            "required": ["document"]
        }
    },
    {
        "name": "classify_document",
        "description": "Belgeyi predefined kategorilerden birine siniflar "
                       "(Contract, Report, Certificate, MSDS, Invoice, vb.)",
        "parameters": {
            "type": "object",
            "properties": {
                "document": {
                    "type": "string",
                    "description": "HD Document ID"
                }
            },
            "required": ["document"]
        }
    },
    {
        "name": "summarize_document",
        "description": "Belgenin yapilandirilmis ozetini olusturur",
        "parameters": {
            "type": "object",
            "properties": {
                "document": {
                    "type": "string",
                    "description": "HD Document ID"
                }
            },
            "required": ["document"]
        }
    },
    {
        "name": "extract_entities",
        "description": "Belgeden yapisal varliklari cikarir (kisi, kurum, tarih, "
                       "tutar, urun kodu, telefon, e-posta, mevzuat vb.)",
        "parameters": {
            "type": "object",
            "properties": {
                "document": {
                    "type": "string",
                    "description": "HD Document ID"
                }
            },
            "required": ["document"]
        }
    },
    {
        "name": "extract_key_points",
        "description": "Belgedeki ana noktalari, riskleri ve aksiyon ogelerini cikarir",
        "parameters": {
            "type": "object",
            "properties": {
                "document": {
                    "type": "string",
                    "description": "HD Document ID"
                }
            },
            "required": ["document"]
        }
    },
    {
        "name": "extract_comments",
        "description": "Belgedeki yorumlar, notlar, uyarilar ve dipnotlari cikarir",
        "parameters": {
            "type": "object",
            "properties": {
                "document": {
                    "type": "string",
                    "description": "HD Document ID"
                }
            },
            "required": ["document"]
        }
    },
    {
        "name": "verify_document",
        "description": "Belgeyi kategorisine uygun uyumluluk gereksinimleriyle dogrular "
                       "(MSDS, Certificate, Contract, Invoice, QualityReport)",
        "parameters": {
            "type": "object",
            "properties": {
                "document": {
                    "type": "string",
                    "description": "HD Document ID"
                }
            },
            "required": ["document"]
        }
    },
    {
        "name": "custom_llm_query",
        "description": "Belgeye serbest bir soru sorar ve yanit alir. "
                       "Belirli bir bilgi aramak icin kullanin.",
        "parameters": {
            "type": "object",
            "properties": {
                "document": {
                    "type": "string",
                    "description": "HD Document ID"
                },
                "question": {
                    "type": "string",
                    "description": "Belgeye sorulacak Turkce soru"
                }
            },
            "required": ["document", "question"]
        }
    },
    {
        "name": "compare_documents",
        "description": "Iki belgeyi text + semantic olarak karsilastirir",
        "parameters": {
            "type": "object",
            "properties": {
                "document_a": {
                    "type": "string",
                    "description": "Birinci HD Document ID"
                },
                "document_b": {
                    "type": "string",
                    "description": "Ikinci HD Document ID"
                },
                "comparison_type": {
                    "type": "string",
                    "description": "Karsilastirma tipi",
                    "enum": ["text_diff", "semantic", "structured", "full"]
                }
            },
            "required": ["document_a", "document_b"]
        }
    },
    {
        "name": "finish",
        "description": "Gorevi tamamladiginizda cagirin. Son yaniti user'a iletir.",
        "parameters": {
            "type": "object",
            "properties": {
                "final_answer": {
                    "type": "string",
                    "description": "Kullaniciya gosterilecek son yanit (Turkce, HTML formatinda)"
                }
            },
            "required": ["final_answer"]
        }
    }
]


# =============================================================================
# Tool Dispatch (wraps existing implementations)
# =============================================================================

def _dispatch_tool(tool_name, args):
    """Execute a tool call and return its result."""
    try:
        if tool_name == "get_document_content":
            from helpdesk.document_agents.document_processor import get_document_content
            result = get_document_content(args["document"])
            content = result.get("content", "")
            if len(content) > MAX_CONTENT_CHARS:
                content = content[:MAX_CONTENT_CHARS] + "\n\n[... kisaltildi ...]"
            return {
                "document": result.get("document"),
                "category": result.get("category"),
                "language": result.get("language"),
                "page_count": result.get("page_count"),
                "content_preview": content[:3000],
                "total_length": len(result.get("content", "")),
            }

        elif tool_name == "classify_document":
            from helpdesk.document_agents.analysis_tools import classify_document
            return classify_document(args["document"])

        elif tool_name == "summarize_document":
            from helpdesk.document_agents.analysis_tools import summarize_document
            return summarize_document(args["document"])

        elif tool_name == "extract_entities":
            from helpdesk.document_agents.analysis_tools import extract_entities
            return extract_entities(args["document"])

        elif tool_name == "extract_key_points":
            from helpdesk.document_agents.analysis_tools import extract_key_points
            return extract_key_points(args["document"])

        elif tool_name == "extract_comments":
            from helpdesk.document_agents.analysis_tools import extract_comments
            return extract_comments(args["document"])

        elif tool_name == "verify_document":
            from helpdesk.document_agents.analysis_tools import verify_document
            return verify_document(args["document"])

        elif tool_name == "custom_llm_query":
            from helpdesk.document_agents.analysis_tools import custom_llm_query
            return custom_llm_query(args["document"], args["question"])

        elif tool_name == "compare_documents":
            from helpdesk.document_agents.comparator import compare_documents
            return compare_documents(
                args["document_a"],
                args["document_b"],
                comparison_type=args.get("comparison_type", "full"),
            )

        else:
            return {"error": f"Bilinmeyen tool: {tool_name}"}

    except frappe.PermissionError as e:
        return {"error": f"Yetki hatasi: {str(e)[:100]}"}
    except Exception as e:
        return {"error": f"Tool hatasi: {str(e)[:200]}"}


# =============================================================================
# Gemini Function Calling API
# =============================================================================

def _call_gemini_with_tools(messages, system_prompt, tools):
    """Call Gemini API with function calling enabled."""
    api_key = get_gemini_key()
    if not api_key:
        return None, "Gemini API key not configured"

    url = GEMINI_URL.format(model=GEMINI_MODEL, key=api_key)

    contents = []
    for msg in messages:
        role = msg["role"]
        if role == "user":
            contents.append({"role": "user", "parts": [{"text": msg["content"]}]})
        elif role == "assistant":
            if "function_calls" in msg:
                parts = []
                for fc in msg["function_calls"]:
                    parts.append({"functionCall": {"name": fc["name"], "args": fc["args"]}})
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
                }]
            })

    payload = {
        "contents": contents,
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "tools": [{"functionDeclarations": tools}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 4096,
        },
    }

    try:
        resp = requests.post(url, json=payload, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        return data, None
    except requests.exceptions.HTTPError as e:
        body = e.response.text[:300] if e.response else "no response"
        return None, f"HTTP {e.response.status_code if e.response else '?'}: {body}"
    except Exception as e:
        return None, f"Exception: {str(e)[:200]}"


def _parse_gemini_response(response):
    """Extract text, function calls from Gemini response."""
    try:
        candidate = response["candidates"][0]
        content = candidate.get("content", {})
        parts = content.get("parts", [])

        text_parts = []
        function_calls = []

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


# =============================================================================
# Main Agent Loop
# =============================================================================

SYSTEM_PROMPT_TEMPLATE = """Sen TemizEl Kimya'nin dokuman analiz asistanisin.

Kullanicinin verdigi gorevi yerine getirmek icin arac (tool) cagri yapabilirsin.
Adim adim dusun ve en uygun araclari sec.

MEVCUT DOKUMAN: {document}
ERISIM: Bu dokuman icin tam analiz yetkin var.

KURALLAR:
1. Once dokuman icerigini anlamak icin "get_document_content" kullanabilirsin.
2. Belirli bir analiz tipi icin ozel araclari (classify, summarize, entities, vb.) kullan.
3. Gorevin tamamlaninca MUTLAKA "finish" tool'unu cagir ve final_answer parametresine
   kullaniciya gosterilecek Turkce, HTML formatli bir yanit ver.
4. Tool sonuclari JSON olarak gelir - onlari okuyup kullanicinin sorusuna yanit
   olacak sekilde formatlandir.
5. Maksimum 8 adim ile gorevi tamamla.
6. Eger bir tool hata verirse, farkli bir yaklasim dene veya hata mesajiyla bitir.

ORNEK GOREV:
"Bu MSDS belgesini dogrula ve eksik alanlarini listele"
-> verify_document(document=...) cagir
-> finish(final_answer="<h3>MSDS Dogrulama</h3>...")
"""


@frappe.whitelist()
def run_document_agent(document, task, max_iterations=None):
    """
    Run a ReAct-style function calling agent on a document.

    The LLM dynamically chooses which tools to call based on the task.

    Args:
        document: HD Document name
        task: Natural language description of what to do
        max_iterations: Max tool calling iterations (default 8)

    Returns:
        dict with final_answer, tool_calls, iterations, duration_ms
    """
    check_document_access(document, write=True)

    max_iters = int(max_iterations or MAX_ITERATIONS)
    task = sanitize_text_for_llm(task, max_length=2000)

    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(document=document)

    messages = [
        {"role": "user", "content": task}
    ]

    tool_calls_log = []
    iterations = 0
    final_answer = None
    error = None
    start = time.time()

    for iteration in range(max_iters):
        iterations += 1

        response, err = _call_gemini_with_tools(messages, system_prompt, TOOL_DEFINITIONS)
        if err:
            error = f"Iterasyon {iteration + 1}: {err}"
            break

        parsed = _parse_gemini_response(response)
        if parsed.get("error"):
            error = parsed["error"]
            break

        fcs = parsed.get("function_calls", [])
        text = parsed.get("text", "")

        if not fcs:
            if text:
                final_answer = text
            else:
                error = "LLM bos yanit verdi (tool cagri da yok)"
            break

        messages.append({
            "role": "assistant",
            "content": text,
            "function_calls": fcs,
        })

        for fc in fcs:
            tool_name = fc.get("name")
            args = fc.get("args", {})

            if "document" in args and args["document"] != document:
                args["document"] = document

            if tool_name == "finish":
                final_answer = args.get("final_answer", "Gorev tamamlandi")
                tool_calls_log.append({
                    "tool": "finish",
                    "args": args,
                    "result": "Gorev sonlandirildi",
                })
                break

            tool_result = _dispatch_tool(tool_name, args)

            result_summary = str(tool_result)[:500]
            tool_calls_log.append({
                "tool": tool_name,
                "args": args,
                "result": result_summary,
            })

            messages.append({
                "role": "function",
                "name": tool_name,
                "content": json.dumps(tool_result, ensure_ascii=False, default=str)[:3000],
            })

        if final_answer:
            break

    duration_ms = int((time.time() - start) * 1000)

    log_operation(
        operation="react_agent",
        status="Success" if final_answer else "Error",
        prompt=task,
        response=final_answer or error,
        duration_ms=duration_ms,
        ticket=None,
        error=error,
    )

    return {
        "status": "success" if final_answer else "error",
        "final_answer": final_answer,
        "error": error,
        "iterations": iterations,
        "tool_calls": tool_calls_log,
        "duration_ms": duration_ms,
    }


@frappe.whitelist()
def get_agent_tools():
    """Return the list of available tools for the agent."""
    return [
        {
            "name": t["name"],
            "description": t["description"],
            "params": list(t["parameters"].get("properties", {}).keys()),
        }
        for t in TOOL_DEFINITIONS
    ]
