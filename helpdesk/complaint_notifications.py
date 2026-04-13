"""Complaint-specific notification handlers.

Implements PRD notification requirements:
- Safety/Medical escalation (immediate alert)
- Recall/Quarantine alert (immediate alert)
"""

import frappe
from frappe import _


def check_safety_escalation(doc, method=None):
    """before_save hook: Trigger safety/recall alerts when relevant fields change."""
    # Safety/Medical complaint type escalation
    is_safety = doc.ticket_type == "Safety/Medical"
    if is_safety and (doc.is_new() or doc.has_value_changed("ticket_type")):
        frappe.enqueue(
            "helpdesk.complaint_notifications.send_safety_alert",
            ticket_name=doc.name,
            queue="short",
            timeout=30,
            at_front=True,
            deduplicate=True,
        )

    # Recall/Quarantine alert
    recall_changed = doc.has_value_changed("custom_recall_required") and doc.custom_recall_required
    quarantine_changed = doc.has_value_changed("custom_quarantine_required") and doc.custom_quarantine_required
    if recall_changed or quarantine_changed:
        alert_type = []
        if doc.custom_recall_required:
            alert_type.append("Recall")
        if doc.custom_quarantine_required:
            alert_type.append("Quarantine")
        frappe.enqueue(
            "helpdesk.complaint_notifications.send_recall_quarantine_alert",
            ticket_name=doc.name,
            alert_type=", ".join(alert_type),
            queue="short",
            timeout=30,
            at_front=True,
            deduplicate=True,
        )


def send_safety_alert(ticket_name: str):
    """Send immediate safety/medical escalation email to all Agent Managers."""
    doc = frappe.get_doc("HD Ticket", ticket_name)
    recipients = _get_alert_recipients()

    if not recipients:
        frappe.log_error(
            f"No recipients for safety alert on ticket {ticket_name}",
            "Safety Escalation",
        )
        return

    subject = _("[URGENT Safety/Medical] Complaint {0}: {1}").format(
        ticket_name, doc.subject[:80]
    )
    message = f"""
    <h3 style="color: red;">Safety/Medical Complaint Alert</h3>
    <table>
        <tr><td><b>Ticket:</b></td><td>{frappe.utils.escape_html(ticket_name)}</td></tr>
        <tr><td><b>Subject:</b></td><td>{frappe.utils.escape_html(doc.subject)}</td></tr>
        <tr><td><b>Raised By:</b></td><td>{frappe.utils.escape_html(doc.raised_by or '')}</td></tr>
        <tr><td><b>Brand:</b></td><td>{frappe.utils.escape_html(doc.get('custom_brand') or 'N/A')}</td></tr>
        <tr><td><b>Created:</b></td><td>{doc.creation}</td></tr>
    </table>
    <p>This complaint requires immediate attention as per safety escalation protocol.</p>
    <p><a href="{frappe.utils.get_url()}/helpdesk/tickets/{ticket_name}">View Ticket</a></p>
    """

    frappe.sendmail(
        recipients=recipients,
        subject=subject,
        message=message,
    )

    # Auto-escalate priority to Urgent
    if doc.priority != "Urgent":
        doc.db_set("priority", "Urgent", update_modified=False)


def send_recall_quarantine_alert(ticket_name: str, alert_type: str):
    """Send immediate recall/quarantine alert email."""
    doc = frappe.get_doc("HD Ticket", ticket_name)
    recipients = _get_alert_recipients()

    if not recipients:
        frappe.log_error(
            f"No recipients for {alert_type} alert on ticket {ticket_name}",
            "Recall/Quarantine Alert",
        )
        return

    subject = _("[ALERT {0}] Complaint {1}: {2}").format(
        alert_type, ticket_name, doc.subject[:80]
    )
    message = f"""
    <h3 style="color: red;">{frappe.utils.escape_html(alert_type)} Required</h3>
    <table>
        <tr><td><b>Ticket:</b></td><td>{frappe.utils.escape_html(ticket_name)}</td></tr>
        <tr><td><b>Subject:</b></td><td>{frappe.utils.escape_html(doc.subject)}</td></tr>
        <tr><td><b>Brand:</b></td><td>{frappe.utils.escape_html(doc.get('custom_brand') or 'N/A')}</td></tr>
        <tr><td><b>Recall Required:</b></td><td>{'Yes' if doc.get('custom_recall_required') else 'No'}</td></tr>
        <tr><td><b>Quarantine Required:</b></td><td>{'Yes' if doc.get('custom_quarantine_required') else 'No'}</td></tr>
        <tr><td><b>Risk Level:</b></td><td>{frappe.utils.escape_html(doc.get('custom_risk_level') or 'N/A')}</td></tr>
    </table>
    <p>Immediate action is required.</p>
    <p><a href="{frappe.utils.get_url()}/helpdesk/tickets/{ticket_name}">View Ticket</a></p>
    """

    frappe.sendmail(
        recipients=recipients,
        subject=subject,
        message=message,
    )


def _get_alert_recipients() -> list[str]:
    """Get email addresses of all active Agent Manager role holders."""
    role_users = frappe.get_all(
        "Has Role",
        filters={"role": "Agent Manager", "parenttype": "User"},
        pluck="parent",
    )
    if not role_users:
        return []

    return frappe.get_all(
        "User",
        filters={
            "name": ["in", role_users],
            "enabled": 1,
            "email": ["is", "set"],
        },
        pluck="email",
    )
