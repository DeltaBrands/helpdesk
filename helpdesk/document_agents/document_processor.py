"""
Document Processor - Orchestrates parsing and analysis.

Main functions:
- create_document_from_file: Create HD Document from uploaded File
- parse_document: Parse document content using LlamaParse
- Get/create analysis records
"""

import os
import json
import frappe
from frappe.utils import now_datetime
from helpdesk.document_agents.llama_parse_client import (
    parse_document_sync,
    validate_file,
    SUPPORTED_EXTENSIONS,
)
from helpdesk.document_agents.security import (
    check_document_access,
    safe_resolve_file_path,
)


def _get_local_file_path(file_url):
    """Convert Frappe file URL to absolute local path (path-traversal safe)."""
    return safe_resolve_file_path(file_url)


@frappe.whitelist()
def create_document(document_name, file_url, category=None,
                    related_ticket=None, related_customer=None,
                    language="tr", parse_now=False):
    """
    Create a HD Document record from an uploaded file URL.

    Args:
        document_name: Display name
        file_url: Frappe file URL (/files/... or /private/files/...)
        category: Document category (Contract, Report, MSDS, etc.)
        related_ticket: Optional HD Ticket reference
        related_customer: Optional HD Customer reference
        language: Document language
        parse_now: If True, parse immediately (sync). If False, queue background job.

    Returns:
        dict with 'name' (HD Document ID) or 'error'
    """
    check_document_access()

    if not file_url:
        return {"error": "file_url gerekli"}

    local_path = _get_local_file_path(file_url)
    if not local_path or not os.path.exists(local_path):
        return {"error": f"Dosya bulunamadi: {file_url}"}

    file_name = os.path.basename(local_path)
    ext = os.path.splitext(file_name)[1].lower()

    if ext not in SUPPORTED_EXTENSIONS:
        return {"error": f"Desteklenmeyen format: {ext}"}

    file_size = os.path.getsize(local_path)

    try:
        doc = frappe.get_doc({
            "doctype": "HD Document",
            "document_name": document_name,
            "category": category,
            "file": file_url,
            "file_type": ext.lstrip("."),
            "file_size": file_size,
            "language": language,
            "status": "Uploaded",
            "parsing_status": "Pending",
            "related_ticket": related_ticket,
            "related_customer": related_customer,
        })
        doc.flags.ignore_permissions = True
        doc.insert(ignore_permissions=True)
        frappe.db.commit()

        if parse_now:
            result = parse_document(doc.name, sync=True)
            return {"name": doc.name, "parse_result": result}
        else:
            frappe.enqueue(
                "helpdesk.document_agents.document_processor._parse_document_job",
                doc_name=doc.name,
                queue="long",
                timeout=600,
            )
            return {"name": doc.name, "status": "queued_for_parsing"}

    except Exception as e:
        return {"error": f"Dokuman olusturulamadi: {str(e)[:200]}"}


def _parse_document_job(doc_name):
    """Background job: parse a document."""
    return parse_document(doc_name, sync=True)


@frappe.whitelist()
def parse_document(doc_name, sync=True):
    """
    Parse a HD Document's attached file using LlamaParse.

    Updates:
    - parsing_status, parsing_job_id, parsing_duration_ms
    - parsed_content, page_count, metadata
    - status (to Parsed on success)
    """
    check_document_access(doc_name, write=True)
    doc = frappe.get_doc("HD Document", doc_name)

    if not doc.file:
        return {"error": "Dosya yok"}

    local_path = _get_local_file_path(doc.file)
    if not local_path or not os.path.exists(local_path):
        doc.db_set({
            "parsing_status": "Error",
            "parsing_error": f"Dosya bulunamadi: {doc.file}",
            "status": "Error",
        })
        return {"error": f"Dosya bulunamadi: {doc.file}"}

    doc.db_set({"parsing_status": "Running", "status": "Parsing"})
    frappe.db.commit()

    try:
        settings = frappe.get_cached_doc("HD AI Settings")
        mode = settings.get("llama_parsing_mode") or "balanced"
    except Exception:
        mode = "balanced"

    result = parse_document_sync(
        file_path=local_path,
        file_name=os.path.basename(local_path),
        parsing_mode=mode,
        language=doc.language or "tr",
        max_wait_seconds=300,
    )

    if result.get("status") == "success":
        md = result.get("markdown", "")
        meta = result.get("metadata", {})
        page_count = len(meta.get("pages", [])) if meta.get("pages") else 1

        doc.reload()
        doc.db_set({
            "parsing_status": "Success",
            "parsing_job_id": result.get("job_id", ""),
            "parsing_duration_ms": result.get("duration_ms", 0),
            "parsing_error": "",
            "parsed_content": md[:65000],
            "page_count": page_count,
            "metadata": json.dumps(meta, ensure_ascii=False)[:65000],
            "status": "Parsed",
        })
        frappe.db.commit()

        _log_to_ai(doc_name, "parse_document", "Success",
                   duration_ms=result.get("duration_ms", 0),
                   input_len=os.path.getsize(local_path),
                   output_len=len(md))

        return {
            "status": "success",
            "document": doc_name,
            "markdown_length": len(md),
            "page_count": page_count,
            "duration_ms": result.get("duration_ms", 0),
        }
    else:
        error_msg = result.get("error", "Unknown error")[:500]
        doc.reload()
        doc.db_set({
            "parsing_status": "Error",
            "parsing_error": error_msg,
            "parsing_duration_ms": result.get("duration_ms", 0),
            "status": "Error",
        })
        frappe.db.commit()

        _log_to_ai(doc_name, "parse_document", "Error",
                   duration_ms=result.get("duration_ms", 0),
                   error=error_msg)

        return {"status": "error", "error": error_msg, "document": doc_name}


def _log_to_ai(doc_name, operation, status, duration_ms=0,
               input_len=0, output_len=0, error=None):
    """Write an entry to HD AI Log for document operations."""
    try:
        from helpdesk.llm_logger import log_operation
        log_operation(
            operation=operation,
            status=status,
            prompt=f"Document: {doc_name}",
            response=f"Input: {input_len} bytes, Output: {output_len} chars" if status == "Success" else None,
            duration_ms=duration_ms,
            error=error,
        )
    except Exception:
        pass


@frappe.whitelist()
def get_document_content(doc_name):
    """Get parsed content of a document for analysis."""
    check_document_access(doc_name, write=False)
    doc = frappe.get_doc("HD Document", doc_name)
    if doc.parsing_status != "Success" or not doc.parsed_content:
        return {"error": "Dokuman parse edilmemis"}
    return {
        "document": doc.name,
        "content": doc.parsed_content,
        "category": doc.category,
        "language": doc.language,
        "page_count": doc.page_count,
    }


@frappe.whitelist()
def create_analysis_record(document, analysis_type):
    """Create a pending HD Document Analysis record."""
    analysis = frappe.get_doc({
        "doctype": "HD Document Analysis",
        "document": document,
        "analysis_type": analysis_type,
        "status": "Pending",
    })
    analysis.flags.ignore_permissions = True
    analysis.insert(ignore_permissions=True)
    return analysis.name


def save_analysis_result(analysis_name, status, result=None, summary=None,
                         confidence=None, model=None, duration_ms=0,
                         token_count=0, cost=0, error=None):
    """Update an HD Document Analysis with results."""
    try:
        analysis = frappe.get_doc("HD Document Analysis", analysis_name)
        updates = {"status": status}
        if result is not None:
            updates["result"] = json.dumps(result, ensure_ascii=False) if not isinstance(result, str) else result
        if summary:
            updates["summary"] = summary[:5000]
        if confidence is not None:
            updates["confidence"] = confidence
        if model:
            updates["model_used"] = model
        if duration_ms:
            updates["duration_ms"] = duration_ms
        if token_count:
            updates["token_count"] = token_count
        if cost:
            updates["cost"] = cost
        if error:
            updates["error_message"] = str(error)[:500]
        analysis.db_set(updates)
        frappe.db.commit()
    except Exception as e:
        frappe.log_error(f"Save analysis: {str(e)[:100]}", "DocAgent")
