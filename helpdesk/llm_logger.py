"""
LLM Operation Logger - Track all AI operations, tokens, costs, and errors.
Records every Gemini API call to HD AI Log doctype with full context.
"""

import time
import frappe
from frappe.utils import now_datetime


def estimate_tokens(text):
    """Rough token estimation: ~4 chars = 1 token (Gemini average)."""
    if not text:
        return 0
    return max(1, len(str(text)) // 4)


def get_settings():
    """Get HD AI Settings document, return None if not configured."""
    try:
        return frappe.get_cached_doc("HD AI Settings")
    except Exception:
        return None


def is_feature_enabled(feature_name):
    """Check if a specific AI feature is enabled in settings."""
    settings = get_settings()
    if not settings:
        return True
    return bool(settings.get(f"enable_{feature_name}", 1))


def log_operation(operation: str, status: str, prompt: str | None = None,
                  response: str | None = None, ticket: str | None = None,
                  duration_ms: int = 0, error: str | None = None,
                  user: str | None = None,
                  input_tokens: int | None = None,
                  output_tokens: int | None = None):
    """Log an AI operation to HD AI Log with token/cost tracking.

    Args:
        input_tokens: Actual token count from API response (usageMetadata).
            Falls back to character-based estimation if None.
        output_tokens: Actual token count from API response (usageMetadata).
            Falls back to character-based estimation if None.
    """
    try:
        if input_tokens is None:
            input_tokens = estimate_tokens(prompt) if prompt else 0
        if output_tokens is None:
            output_tokens = estimate_tokens(response) if response else 0
        total_tokens = input_tokens + output_tokens

        settings = get_settings()
        cost_in = (settings.cost_per_1k_input or 0) if settings else 0
        cost_out = (settings.cost_per_1k_output or 0) if settings else 0
        model = (settings.gemini_model or "gemini-2.5-flash") if settings else "gemini-2.5-flash"

        input_cost = (input_tokens / 1000.0) * float(cost_in)
        output_cost = (output_tokens / 1000.0) * float(cost_out)
        total_cost = input_cost + output_cost

        log = frappe.get_doc({
            "doctype": "HD AI Log",
            "operation": operation,
            "status": status,
            "ticket": ticket,
            "model": model,
            "duration_ms": duration_ms,
            "user": user or frappe.session.user if frappe.session else "Administrator",
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "input_cost": input_cost,
            "output_cost": output_cost,
            "total_cost": total_cost,
            "prompt_summary": (str(prompt)[:200] + "...") if prompt and len(str(prompt)) > 200 else str(prompt or ""),
            "response_summary": (str(response)[:200] + "...") if response and len(str(response)) > 200 else str(response or ""),
            "error_message": str(error)[:200] if error else None,
        })
        log.flags.ignore_permissions = True
        log.insert(ignore_permissions=True, ignore_if_duplicate=True)

        update_aggregate_stats(input_tokens, output_tokens, total_cost, status)

        frappe.db.commit()
        return log.name
    except Exception as e:
        frappe.log_error(f"AI log error: {str(e)[:100]}", "LLM Logger")
        return None


def update_aggregate_stats(input_tokens: int, output_tokens: int,
                           cost: float, status: str) -> None:
    """Update aggregate statistics in HD AI Settings using atomic SQL UPDATE.

    Uses a single UPDATE statement to avoid race conditions when multiple
    background jobs call this concurrently.
    """
    try:
        from datetime import datetime

        error_increment = 1 if status == "Error" else 0

        first_of_month = datetime.now().replace(day=1, hour=0, minute=0, second=0)

        # Check if we crossed a month boundary; reset monthly cost if so
        is_new_month = frappe.db.sql("""
            SELECT 1 FROM `tabHD AI Settings`
            WHERE last_api_call IS NOT NULL AND last_api_call < %(month_start)s
            LIMIT 1
        """, {"month_start": first_of_month})

        if is_new_month:
            # New month: reset monthly cost to just this call's cost
            month_cost_expr = "%(cost)s"
        else:
            # Same month: add delta
            month_cost_expr = "COALESCE(total_cost_this_month, 0) + %(cost)s"

        frappe.db.sql(f"""
            UPDATE `tabHD AI Settings`
            SET
                total_api_calls = COALESCE(total_api_calls, 0) + 1,
                total_input_tokens = COALESCE(total_input_tokens, 0) + %(input_tokens)s,
                total_output_tokens = COALESCE(total_output_tokens, 0) + %(output_tokens)s,
                total_cost_usd = COALESCE(total_cost_usd, 0) + %(cost)s,
                error_count = COALESCE(error_count, 0) + %(error_inc)s,
                last_api_call = %(now)s,
                total_cost_this_month = {month_cost_expr}
            LIMIT 1
        """, {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost": cost,
            "error_inc": error_increment,
            "now": now_datetime(),
        })

        # Clear cached doc so next read reflects updated values
        frappe.clear_cache(doctype="HD AI Settings")
    except Exception as e:
        frappe.log_error(f"Stats update: {str(e)[:100]}", "LLM Stats")


def check_budget():
    """Check if monthly budget is exceeded. Returns True if OK to proceed."""
    settings = get_settings()
    if not settings or not settings.monthly_budget_usd:
        return True
    return float(settings.total_cost_this_month or 0) < float(settings.monthly_budget_usd)


@frappe.whitelist()
def get_dashboard_stats():
    """Get statistics for the AI dashboard."""
    from datetime import datetime, timedelta

    settings = get_settings()

    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=7)
    month_start = today_start.replace(day=1)

    today_count = frappe.db.count("HD AI Log", {"creation": [">=", today_start]})
    week_count = frappe.db.count("HD AI Log", {"creation": [">=", week_start]})
    month_count = frappe.db.count("HD AI Log", {"creation": [">=", month_start]})

    by_operation = frappe.db.sql("""
        SELECT operation, COUNT(*) as count, COALESCE(SUM(total_tokens), 0) as tokens,
               COALESCE(SUM(total_cost), 0) as cost
        FROM `tabHD AI Log`
        WHERE creation >= %s
        GROUP BY operation
        ORDER BY count DESC
    """, (month_start,), as_dict=True)

    success_count = frappe.db.count("HD AI Log",
        {"creation": [">=", month_start], "status": "Success"})
    error_count = frappe.db.count("HD AI Log",
        {"creation": [">=", month_start], "status": "Error"})
    total_count = success_count + error_count
    success_rate = (success_count / total_count * 100) if total_count else 0

    recent_errors = frappe.get_all(
        "HD AI Log",
        filters={"status": "Error"},
        fields=["name", "operation", "ticket", "error_message", "creation"],
        order_by="creation desc",
        limit=10,
    )

    avg_duration = frappe.db.sql("""
        SELECT COALESCE(AVG(duration_ms), 0) FROM `tabHD AI Log`
        WHERE creation >= %s AND status = 'Success'
    """, (month_start,))[0][0]

    return {
        "settings": {
            "total_calls": settings.total_api_calls if settings else 0,
            "total_tokens": (settings.total_input_tokens or 0) + (settings.total_output_tokens or 0) if settings else 0,
            "total_cost": float(settings.total_cost_usd or 0) if settings else 0,
            "this_month_cost": float(settings.total_cost_this_month or 0) if settings else 0,
            "budget": float(settings.monthly_budget_usd or 0) if settings else 0,
            "errors": settings.error_count if settings else 0,
        },
        "counts": {
            "today": today_count,
            "this_week": week_count,
            "this_month": month_count,
        },
        "by_operation": by_operation,
        "success_rate": round(success_rate, 1),
        "avg_duration_ms": round(float(avg_duration), 0),
        "recent_errors": recent_errors,
    }


@frappe.whitelist(methods=["POST"])
def reset_stats():
    """Reset all aggregate stats (admin only)."""
    if "System Manager" not in frappe.get_roles():
        frappe.throw("Yetkisiz")
    settings = frappe.get_doc("HD AI Settings")
    settings.total_api_calls = 0
    settings.total_input_tokens = 0
    settings.total_output_tokens = 0
    settings.total_cost_usd = 0
    settings.total_cost_this_month = 0
    settings.error_count = 0
    settings.save(ignore_permissions=True)
    return {"status": "ok"}
