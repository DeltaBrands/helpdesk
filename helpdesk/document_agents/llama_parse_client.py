"""
LlamaParse HTTP Client - Direct API integration without SDK.

Uses the LlamaParse REST API to parse documents (PDF, DOCX, XLSX, PPTX, images).
API Reference: https://api.cloud.llamaindex.ai
"""

import os
import time
import json
import requests
import frappe
from frappe.utils import now_datetime


LLAMA_PARSE_BASE_URL = "https://api.cloud.llamaindex.ai/api/v1/parsing"
LLAMA_PARSE_LEGACY_URL = "https://api.cloud.llamaindex.ai/api/parsing"
MAX_POLL_ATTEMPTS = 60
POLL_INTERVAL_SECONDS = 5

# Modern parse mode mapping (user-friendly -> API value)
PARSE_MODE_MAPPING = {
    "fast": "parse_page_without_llm",
    "balanced": "parse_page_with_llm",
    "vision": "parse_page_with_lvm",
    "premium": "parse_page_with_agent",
    "accurate": "parse_page_with_agent",
    "document_agent": "parse_document_with_agent",
}
SUPPORTED_EXTENSIONS = {
    ".pdf", ".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls",
    ".html", ".htm", ".txt", ".md", ".rtf",
    ".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp",
    ".csv", ".tsv",
}
MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50MB


def get_api_key():
    """Get LlamaParse API key from settings, site config, or environment."""
    try:
        settings = frappe.get_cached_doc("HD AI Settings")
        key = settings.get("llama_api_key")
        if key:
            try:
                return settings.get_password("llama_api_key")
            except Exception:
                return key
    except Exception:
        pass
    return frappe.conf.get("llama_api_key") or os.environ.get("LLAMA_API_KEY")


def validate_file(file_path, file_name=None):
    """Validate file before upload. Returns (valid, error_message)."""
    if not os.path.exists(file_path):
        return False, f"Dosya bulunamadi: {file_path}"

    size = os.path.getsize(file_path)
    if size > MAX_FILE_SIZE_BYTES:
        return False, f"Dosya cok buyuk: {size} bytes (max {MAX_FILE_SIZE_BYTES})"

    if size == 0:
        return False, "Bos dosya"

    ext = os.path.splitext(file_name or file_path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return False, f"Desteklenmeyen format: {ext}"

    return True, None


def upload_document(file_path, file_name=None, parsing_mode="balanced", language="tr"):
    """
    Upload a document to LlamaParse for processing.

    Args:
        file_path: Absolute path to the file
        file_name: Optional custom filename
        parsing_mode: "fast", "balanced", "premium", "accurate"
        language: ISO language code (tr, en, etc.)

    Returns:
        dict with 'job_id' on success, or dict with 'error' on failure
    """
    valid, error = validate_file(file_path, file_name)
    if not valid:
        return {"error": error}

    api_key = get_api_key()
    if not api_key:
        return {"error": "LLAMA_API_KEY yapilandirilmamis"}

    file_name = file_name or os.path.basename(file_path)

    url = f"{LLAMA_PARSE_BASE_URL}/upload"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "accept": "application/json",
    }

    api_parse_mode = PARSE_MODE_MAPPING.get(parsing_mode, "parse_page_with_llm")

    data = {
        "language": language,
        "result_type": "markdown",
        "parse_mode": api_parse_mode,
        "invalidate_cache": "false",
        "do_not_cache": "false",
    }

    try:
        with open(file_path, "rb") as f:
            files = {"file": (file_name, f, "application/octet-stream")}
            response = requests.post(url, headers=headers, files=files, data=data, timeout=60)

        if response.status_code >= 400:
            return {
                "error": f"LlamaParse upload hatasi: {response.status_code}",
                "details": response.text[:500],
            }

        result = response.json()
        return {
            "job_id": result.get("id"),
            "status": result.get("status", "PENDING"),
            "raw": result,
        }
    except requests.exceptions.Timeout:
        return {"error": "LlamaParse upload timeout"}
    except Exception as e:
        return {"error": f"LlamaParse upload exception: {str(e)[:200]}"}


def get_job_status(job_id):
    """Check the status of a parsing job."""
    api_key = get_api_key()
    if not api_key:
        return {"error": "LLAMA_API_KEY yapilandirilmamis"}

    url = f"{LLAMA_PARSE_BASE_URL}/job/{job_id}"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "accept": "application/json",
    }

    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code >= 400:
            return {"error": f"Status check failed: {response.status_code}"}
        data = response.json()
        return {
            "status": data.get("status", "UNKNOWN"),
            "raw": data,
        }
    except Exception as e:
        return {"error": f"Status check exception: {str(e)[:200]}"}


def get_job_result(job_id, result_type="markdown"):
    """
    Get the parsed result of a completed job.

    result_type: "markdown", "json", "text"
    """
    api_key = get_api_key()
    if not api_key:
        return {"error": "LLAMA_API_KEY yapilandirilmamis"}

    url = f"{LLAMA_PARSE_BASE_URL}/job/{job_id}/result/{result_type}"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "accept": "application/json",
    }

    try:
        response = requests.get(url, headers=headers, timeout=30)
        if response.status_code >= 400:
            return {"error": f"Result fetch failed: {response.status_code}", "details": response.text[:300]}
        return response.json()
    except Exception as e:
        return {"error": f"Result fetch exception: {str(e)[:200]}"}


def parse_document_sync(file_path, file_name=None, parsing_mode="balanced",
                        language="tr", max_wait_seconds=300):
    """
    Synchronously parse a document: upload, poll for completion, return result.

    Returns:
        {
            "status": "success" | "error",
            "markdown": str (parsed content),
            "metadata": dict,
            "duration_ms": int,
            "error": str (if error)
        }
    """
    start = time.time()

    upload_result = upload_document(file_path, file_name, parsing_mode, language)
    if upload_result.get("error"):
        return {
            "status": "error",
            "error": upload_result["error"],
            "duration_ms": int((time.time() - start) * 1000),
        }

    job_id = upload_result.get("job_id")
    if not job_id:
        return {"status": "error", "error": "Job ID alinamadi"}

    max_attempts = max_wait_seconds // POLL_INTERVAL_SECONDS
    for attempt in range(int(max_attempts)):
        time.sleep(POLL_INTERVAL_SECONDS)

        status_result = get_job_status(job_id)
        if status_result.get("error"):
            return {
                "status": "error",
                "error": status_result["error"],
                "job_id": job_id,
                "duration_ms": int((time.time() - start) * 1000),
            }

        job_status = status_result.get("status", "").upper()
        if job_status == "SUCCESS":
            result = get_job_result(job_id, "markdown")
            if result.get("error"):
                return {
                    "status": "error",
                    "error": result["error"],
                    "job_id": job_id,
                    "duration_ms": int((time.time() - start) * 1000),
                }

            json_result = get_job_result(job_id, "json")

            return {
                "status": "success",
                "job_id": job_id,
                "markdown": result.get("markdown", ""),
                "metadata": {
                    "pages": json_result.get("pages", []) if isinstance(json_result, dict) else [],
                    "job_metadata": json_result.get("job_metadata", {}) if isinstance(json_result, dict) else {},
                },
                "duration_ms": int((time.time() - start) * 1000),
            }
        elif job_status == "ERROR":
            return {
                "status": "error",
                "error": f"Parsing failed: {status_result.get('raw', {}).get('error_message', 'Unknown')}",
                "job_id": job_id,
                "duration_ms": int((time.time() - start) * 1000),
            }
        # Still PENDING or processing, continue polling

    return {
        "status": "error",
        "error": f"Parsing timeout after {max_wait_seconds}s",
        "job_id": job_id,
        "duration_ms": int((time.time() - start) * 1000),
    }


@frappe.whitelist()
def test_connection():
    """Test LlamaParse API connectivity."""
    api_key = get_api_key()
    if not api_key:
        return {"status": "error", "message": "API key yapilandirilmamis"}

    try:
        url = "https://api.cloud.llamaindex.ai/api/parsing/job/00000000-0000-0000-0000-000000000000"
        headers = {"Authorization": f"Bearer {api_key}"}
        response = requests.get(url, headers=headers, timeout=10)

        if response.status_code in (401, 403):
            return {"status": "error", "message": "Gecersiz API key"}
        if response.status_code in (200, 404):
            return {"status": "ok", "message": "LlamaParse API erisilebilir"}
        return {"status": "error", "message": f"Beklenmeyen yanit: {response.status_code}"}
    except Exception as e:
        return {"status": "error", "message": f"Baglanti hatasi: {str(e)[:100]}"}
