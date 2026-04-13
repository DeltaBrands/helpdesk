"""Question answering over a KB using retrieved context + Gemini."""
from __future__ import annotations

import time

from helpdesk.rag.retriever import format_context, retrieve


def answer_question(kb_name: str, question: str, top_k: int = 5) -> dict:
    start = time.time()
    if not kb_name or not question or not question.strip():
        return {
            "answer": "",
            "sources": [],
            "citations": [],
            "duration_ms": 0,
            "error": "kb_name ve question zorunlu",
        }

    top_k = max(1, min(int(top_k or 5), 20))
    chunks = retrieve(kb_name, question, top_k=top_k)
    if not chunks:
        return {
            "answer": "Bilmiyorum. Bilgi tabaninda ilgili icerik bulunamadi.",
            "sources": [],
            "citations": [],
            "duration_ms": int((time.time() - start) * 1000),
            "error": None,
        }

    context = format_context(chunks, max_chars=4000)
    prompt = (
        "Asagidaki bilgileri kullanarak soruyu yanitla. "
        "Bilgide yoksa 'Bilmiyorum' de.\n\n"
        f"CONTEXT:\n{context}\n\nSORU: {question}"
    )

    answer = ""
    try:
        from helpdesk.llm_integration import call_gemini

        answer = call_gemini(prompt, temperature=0.2, operation="rag_qa") or ""
    except Exception as e:
        return {
            "answer": "",
            "sources": chunks,
            "citations": [],
            "duration_ms": int((time.time() - start) * 1000),
            "error": f"LLM hatasi: {str(e)[:200]}",
        }

    citations = [
        {
            "source_type": c.get("source_type", ""),
            "source_id": c.get("source_id", ""),
            "score": round(float(c.get("score", 0.0)), 4),
        }
        for c in chunks
    ]
    return {
        "answer": answer,
        "sources": chunks,
        "citations": citations,
        "duration_ms": int((time.time() - start) * 1000),
        "error": None,
    }
