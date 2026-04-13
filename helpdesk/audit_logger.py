"""
Centralized audit logging for security events.

Logs to HD Audit Log DocType for persistent, queryable audit trail.
"""

import frappe
from frappe.utils import now_datetime, get_fullname


def log_security_event(
    event_type: str,
    details: dict,
    severity: str = "INFO",
) -> None:
    """Record a security event in the HD Audit Log.

    Args:
        event_type: Category of event (LOGIN_SUCCESS, PERMISSION_DENIED, etc.)
        details: Structured data about the event.
        severity: INFO, WARNING, or CRITICAL.
    """
    try:
        user = frappe.session.user if frappe.session else "System"
        frappe.get_doc({
            "doctype": "HD Audit Log",
            "event_type": event_type,
            "severity": severity,
            "user": user,
            "user_fullname": get_fullname(user) if user != "System" else "System",
            "ip_address": _get_request_ip(),
            "user_agent": _get_user_agent(),
            "details": frappe.as_json(details),
            "timestamp": now_datetime(),
        }).insert(ignore_permissions=True)
        frappe.db.commit()
    except Exception as e:
        # Audit logging must never break the application
        frappe.log_error(
            title="Audit Log Write Error",
            message=f"Event: {event_type}, Error: {e}",
        )


def log_data_access(doctype: str, docname: str, action: str) -> None:
    """Log a data access event."""
    log_security_event("DATA_ACCESS", {
        "doctype": doctype,
        "docname": docname,
        "action": action,
    })


def log_permission_denied(doctype: str, docname: str, user: str) -> None:
    """Log a denied permission attempt."""
    log_security_event("PERMISSION_DENIED", {
        "doctype": doctype,
        "docname": docname,
        "attempted_by": user,
    }, severity="WARNING")


# ---------------------------------------------------------------------------
# Frappe hook handlers (registered in hooks.py)
# ---------------------------------------------------------------------------

def on_login(login_manager) -> None:
    """Called after successful login."""
    log_security_event("LOGIN_SUCCESS", {
        "login_type": getattr(login_manager, "login_type", "password"),
    })


def on_logout(user: str) -> None:
    """Called on logout."""
    log_security_event("LOGOUT", {"user": user})


def on_login_failure(credentials: dict) -> None:
    """Called on failed login attempt."""
    log_security_event("LOGIN_FAILURE", {
        "attempted_user": credentials.get("user", "unknown"),
    }, severity="WARNING")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_request_ip() -> str:
    if hasattr(frappe.local, "request_ip"):
        return frappe.local.request_ip or ""
    if frappe.request:
        return frappe.request.remote_addr or ""
    return ""


def _get_user_agent() -> str:
    if frappe.request and frappe.request.headers:
        return (frappe.request.headers.get("User-Agent") or "")[:500]
    return ""
