"""AI Dashboard page controller."""
import frappe


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/ai-dashboard"
        raise frappe.Redirect

    if "System Manager" not in frappe.get_roles() and "Agent Manager" not in frappe.get_roles():
        frappe.throw("Bu sayfaya erisim yetkiniz yok", frappe.PermissionError)

    from helpdesk.llm_logger import get_dashboard_stats
    context.stats = get_dashboard_stats()
    context.no_cache = 1
    context.title = "AI Dashboard"
    return context
