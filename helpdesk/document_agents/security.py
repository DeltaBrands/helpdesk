"""
Security utilities for Document Agents.

Provides:
- Permission checks for whitelisted methods
- Safe file path resolution
- Rate limiting helpers
- Input sanitization
"""
import os
import frappe


ALLOWED_ROLES = {"System Manager", "Agent Manager", "Agent"}


def check_document_access(document_name=None, write=False):
    """
    Verify current user has access to document agents features.

    Args:
        document_name: Optional HD Document to check specific access
        write: If True, require write access
    """
    if not frappe.session or frappe.session.user == "Guest":
        frappe.throw("Yetkisiz: oturum acin", frappe.PermissionError)

    user_roles = set(frappe.get_roles())
    if not (user_roles & ALLOWED_ROLES):
        frappe.throw("Yetkisiz: gerekli rol bulunamadi", frappe.PermissionError)

    if document_name:
        if not frappe.db.exists("HD Document", document_name):
            frappe.throw(f"Dokuman bulunamadi: {document_name}")

        if write and "Agent" in user_roles and not (user_roles & {"System Manager", "Agent Manager"}):
            doc = frappe.get_doc("HD Document", document_name)
            owner = getattr(doc, "owner", None)
            if owner != frappe.session.user:
                frappe.throw("Dokuman uzerinde yazma yetkiniz yok", frappe.PermissionError)


def safe_resolve_file_path(file_url):
    """
    Safely resolve a Frappe file URL to a local path.

    Returns absolute path or None if the URL is invalid / outside sites directory.
    Protects against path traversal.
    """
    if not file_url or not isinstance(file_url, str):
        return None

    if ".." in file_url or file_url.startswith("/.."):
        return None

    if file_url.startswith("http://") or file_url.startswith("https://"):
        try:
            file_doc = frappe.get_all(
                "File",
                filters={"file_url": file_url},
                fields=["name"],
                limit=1,
            )
            if file_doc:
                return frappe.get_doc("File", file_doc[0].name).get_full_path()
        except Exception:
            return None
        return None

    try:
        file_doc = frappe.get_all(
            "File",
            filters={"file_url": file_url},
            fields=["name"],
            limit=1,
        )
        if file_doc:
            abs_path = frappe.get_doc("File", file_doc[0].name).get_full_path()
            abs_path_resolved = os.path.realpath(abs_path)
            site_path = os.path.realpath(frappe.get_site_path())
            if not abs_path_resolved.startswith(site_path):
                frappe.logger("security").warning(
                    f"Path traversal attempt: {file_url}"
                )
                return None
            return abs_path
    except Exception as e:
        frappe.logger("security").warning(f"File resolve error: {e}")
        return None

    return None


def sanitize_text_for_llm(text, max_length=40000):
    """
    Sanitize text before including in LLM prompts to reduce prompt injection risk.

    - Truncate to max length
    - Strip control characters (except common whitespace)
    - Remove potential prompt injection markers
    """
    if not text:
        return ""

    if not isinstance(text, str):
        text = str(text)

    sanitized = "".join(
        c for c in text
        if c.isprintable() or c in "\n\r\t "
    )

    injection_markers = [
        "###IGNORE_PREVIOUS",
        "###SYSTEM",
        "###ASSISTANT",
        "<|im_start|>",
        "<|im_end|>",
    ]
    for marker in injection_markers:
        sanitized = sanitized.replace(marker, "[filtered]")

    if len(sanitized) > max_length:
        head = sanitized[: max_length // 2]
        tail = sanitized[-(max_length // 2):]
        sanitized = f"{head}\n\n[... content truncated ...]\n\n{tail}"

    return sanitized


def check_rate_limit(key, max_calls=60, window_seconds=60):
    """
    Simple rate limiting via Frappe cache.

    Returns True if within limit, raises exception if exceeded.
    """
    cache = frappe.cache()
    cache_key = f"doc_agent_rl:{key}"

    try:
        current = cache.get(cache_key) or 0
        if isinstance(current, bytes):
            current = int(current.decode())
        else:
            current = int(current)
    except (ValueError, TypeError):
        current = 0

    if current >= max_calls:
        frappe.throw(
            f"Rate limit asildi: {key} ({max_calls}/{window_seconds}s)",
            frappe.RateLimitExceededError if hasattr(frappe, "RateLimitExceededError") else frappe.ValidationError,
        )

    cache.set(cache_key, current + 1, expires_in_sec=window_seconds)
    return True
