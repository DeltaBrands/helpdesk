"""
Document Comparator - Compare two documents using text diff and semantic analysis.

Supports:
- text_diff: Line-by-line unified diff
- semantic: LLM-powered meaning comparison
- structured: Compare structural elements
- full: All of the above combined
"""

import json
import time
import difflib
import frappe

from helpdesk.llm_integration import call_gemini
from helpdesk.document_agents.document_processor import get_document_content
from helpdesk.document_agents.security import check_document_access


def _sequence_similarity(a, b):
    """Calculate similarity ratio (0-1) between two strings."""
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def _unified_diff(a_text, b_text, a_name="A", b_name="B", context=3):
    """Generate unified diff between two texts."""
    a_lines = a_text.splitlines(keepends=False)
    b_lines = b_text.splitlines(keepends=False)
    diff = list(difflib.unified_diff(
        a_lines, b_lines,
        fromfile=a_name, tofile=b_name,
        lineterm="", n=context,
    ))
    return "\n".join(diff)


def _count_diff_stats(a_text, b_text):
    """Count additions, deletions, changes between texts."""
    a_lines = a_text.splitlines()
    b_lines = b_text.splitlines()
    matcher = difflib.SequenceMatcher(None, a_lines, b_lines)

    additions = 0
    deletions = 0
    changes = 0

    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "insert":
            additions += j2 - j1
        elif op == "delete":
            deletions += i2 - i1
        elif op == "replace":
            changes += max(i2 - i1, j2 - j1)

    return {
        "additions": additions,
        "deletions": deletions,
        "changes": changes,
        "total_changes": additions + deletions + changes,
    }


SEMANTIC_COMPARE_PROMPT = """Iki belgeyi anlamsal olarak karsilastir ve farklari ozetle.

BELGE A: {doc_a_name}
---
{content_a}
---

BELGE B: {doc_b_name}
---
{content_b}
---

SADECE JSON dondur:
{{
  "similarity_score": 0.0-1.0,
  "are_same_document": true/false,
  "document_relationship": "identical / minor_edits / major_revision / unrelated / different_topic",
  "key_differences": [
    {{"section": "bolum adi", "a_has": "A'da olan", "b_has": "B'de olan", "significance": "high/medium/low"}},
    ...
  ],
  "additions_summary": "B'ye eklenen seylerin ozeti",
  "deletions_summary": "B'den cikarilan seylerin ozeti",
  "modifications_summary": "Degistirilen kisimlarin ozeti",
  "overall_summary": "Genel degerlendirme (1-2 cumle)"
}}

Yanit Turkce olsun.
"""


def _semantic_compare(content_a, content_b, name_a="A", name_b="B", max_chars=15000):
    """Use LLM to compare two documents semantically."""
    prompt = SEMANTIC_COMPARE_PROMPT.format(
        doc_a_name=name_a,
        doc_b_name=name_b,
        content_a=content_a[:max_chars],
        content_b=content_b[:max_chars],
    )
    response = call_gemini(prompt, temperature=0.2, operation="doc_compare")
    if not response:
        return None

    from helpdesk.llm_integration import parse_llm_json

    result = parse_llm_json(response)
    if result is not None:
        return result
    return {"raw_response": response[:1500]}


@frappe.whitelist()
def compare_documents(document_a, document_b, comparison_type="full", title=None):
    """
    Compare two documents.

    Args:
        document_a: First HD Document name
        document_b: Second HD Document name
        comparison_type: "text_diff" | "semantic" | "structured" | "full"
        title: Optional title for the comparison record

    Returns:
        dict with results and HD Document Comparison record name
    """
    check_document_access(document_a, write=False)
    check_document_access(document_b, write=False)

    if comparison_type not in ("text_diff", "semantic", "structured", "full"):
        return {"error": "Gecersiz comparison_type"}

    if document_a == document_b:
        return {"error": "Ayni dokuman karsilastirilamaz"}

    content_a_data = get_document_content(document_a)
    if content_a_data.get("error"):
        return {"error": f"Dokuman A: {content_a_data['error']}"}
    content_a = content_a_data.get("content", "")

    content_b_data = get_document_content(document_b)
    if content_b_data.get("error"):
        return {"error": f"Dokuman B: {content_b_data['error']}"}
    content_b = content_b_data.get("content", "")

    try:
        doc_a = frappe.get_doc("HD Document", document_a)
        doc_b = frappe.get_doc("HD Document", document_b)
        name_a = doc_a.document_name or document_a
        name_b = doc_b.document_name or document_b
    except Exception:
        name_a = document_a
        name_b = document_b

    if not title:
        title = f"{name_a} vs {name_b}"

    comparison = frappe.get_doc({
        "doctype": "HD Document Comparison",
        "title": title[:200],
        "document_a": document_a,
        "document_b": document_b,
        "comparison_type": comparison_type,
        "status": "Running",
    })
    comparison.flags.ignore_permissions = True
    comparison.insert(ignore_permissions=True)
    comparison_name = comparison.name
    frappe.db.commit()

    start = time.time()
    diff_result = {}
    summary_parts = []

    try:
        similarity = _sequence_similarity(content_a, content_b)
        stats = _count_diff_stats(content_a, content_b)

        diff_result["similarity"] = similarity
        diff_result["stats"] = stats

        if comparison_type in ("text_diff", "full"):
            diff_text = _unified_diff(content_a, content_b, name_a, name_b)
            diff_result["text_diff"] = diff_text[:30000]
            summary_parts.append(
                f"Karakter bazli benzerlik: {similarity:.2%}, "
                f"{stats['additions']} ekleme, {stats['deletions']} silme, {stats['changes']} degisiklik"
            )

        if comparison_type in ("semantic", "full"):
            semantic = _semantic_compare(content_a, content_b, name_a, name_b)
            if semantic:
                diff_result["semantic"] = semantic
                sem_summary = semantic.get("overall_summary", "")
                if sem_summary:
                    summary_parts.append(sem_summary)
                relationship = semantic.get("document_relationship", "")
                if relationship:
                    summary_parts.append(f"Iliski: {relationship}")
                llm_score = semantic.get("similarity_score")
                if llm_score is not None:
                    similarity = (similarity + float(llm_score)) / 2

        if comparison_type in ("structured", "full"):
            struct = _structured_compare(content_a, content_b)
            diff_result["structured"] = struct
            if struct.get("differences_count"):
                summary_parts.append(
                    f"Yapisal farkliliklar: {struct['differences_count']} bolum"
                )

        duration = int((time.time() - start) * 1000)

        comparison.reload()
        comparison.db_set({
            "status": "Completed",
            "similarity_score": round(similarity, 4),
            "summary": "\n".join(summary_parts)[:5000],
            "diff_result": json.dumps(diff_result, ensure_ascii=False)[:60000],
            "changes_count": stats["total_changes"],
            "additions": stats["additions"],
            "deletions": stats["deletions"],
            "duration_ms": duration,
        })
        frappe.db.commit()

        return {
            "status": "success",
            "comparison_name": comparison_name,
            "similarity_score": round(similarity, 4),
            "stats": stats,
            "summary": "\n".join(summary_parts),
            "semantic": diff_result.get("semantic"),
            "duration_ms": duration,
        }

    except Exception as e:
        comparison.reload()
        comparison.db_set({
            "status": "Error",
            "summary": f"Hata: {str(e)[:500]}",
        })
        frappe.db.commit()
        return {"error": str(e)[:300], "comparison_name": comparison_name}


def _structured_compare(text_a, text_b):
    """Compare structural elements: headings, lists, tables."""
    import re

    def extract_structure(text):
        headings = re.findall(r"^#+\s+(.+)$", text, re.MULTILINE)
        list_items = re.findall(r"^\s*[-*]\s+(.+)$", text, re.MULTILINE)
        numbered = re.findall(r"^\s*\d+\.\s+(.+)$", text, re.MULTILINE)
        tables = text.count("|---") + text.count("| ---")
        return {
            "headings": headings,
            "list_items_count": len(list_items),
            "numbered_items_count": len(numbered),
            "tables_count": tables,
        }

    a_struct = extract_structure(text_a)
    b_struct = extract_structure(text_b)

    heading_diff = {
        "only_in_a": [h for h in a_struct["headings"] if h not in b_struct["headings"]],
        "only_in_b": [h for h in b_struct["headings"] if h not in a_struct["headings"]],
        "common": [h for h in a_struct["headings"] if h in b_struct["headings"]],
    }

    differences = 0
    if heading_diff["only_in_a"]:
        differences += 1
    if heading_diff["only_in_b"]:
        differences += 1
    if a_struct["list_items_count"] != b_struct["list_items_count"]:
        differences += 1
    if a_struct["tables_count"] != b_struct["tables_count"]:
        differences += 1

    return {
        "a_structure": a_struct,
        "b_structure": b_struct,
        "heading_diff": heading_diff,
        "differences_count": differences,
    }
