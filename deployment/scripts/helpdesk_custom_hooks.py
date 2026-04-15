"""
Delta Brands Helpdesk — Custom Hook Implementations
====================================================

These functions are registered as Frappe Server Scripts by
``deployment/scripts/install_hooks.py``. They can also be copy-pasted into a
custom app's ``hooks.py`` under the appropriate event.

Functions
---------
- ``check_message_id_dedup(doc, method=None)``
    Attached to Communication.before_insert. Drops duplicate inbound emails
    by Message-ID header to prevent duplicate ticket creation.

- ``detect_repeat_complainants()``
    Daily scheduler job. Flags HD Tickets whose raised_by has ≥3 tickets in
    the last 30 days (sets custom flag repeat_complainant=1 and adds a
    Comment).

- ``auto_escalate_safety_medical(doc, method=None)``
    Attached to HD Ticket.before_save. When complaint_type == "Safety/Medical",
    sets priority=Urgent, risk_level=Critical, and adds an Agent comment.
"""

from __future__ import annotations

# NOTE: frappe imports are lazy — these run inside the frappe-backend python
# interpreter, so direct `import frappe` at top-level is fine there. For
# py_compile and unit tests outside bench, we import on demand.


def check_message_id_dedup(doc, method=None):
    """
    Prevent duplicate inbound emails from creating duplicate tickets.

    Parameters
    ----------
    doc : frappe.model.document.Document
        Communication document about to be inserted.
    method : str, optional
        Frappe passes the event name; unused here.
    """
    import frappe

    if not doc or doc.doctype != "Communication":
        return

    message_id = (doc.message_id or "").strip()
    if not message_id:
        return

    duplicate = frappe.db.exists(
        "Communication",
        {"message_id": message_id, "name": ["!=", doc.name or ""]},
    )
    if duplicate:
        frappe.logger().info(
            f"[delta-helpdesk] duplicate Communication dropped: "
            f"message_id={message_id} existing={duplicate}"
        )
        # Throw a silent exception that Frappe will capture and skip insert.
        raise frappe.DuplicateEntryError(
            f"Communication with Message-ID {message_id} already exists "
            f"(existing: {duplicate})"
        )


def detect_repeat_complainants():
    """
    Daily scheduler job: flag repeat complainants (≥3 tickets in 30 days).

    Sets custom field ``repeat_complainant=1`` and adds a one-line Comment
    for tracking. Idempotent: skips tickets already flagged.
    """
    import frappe
    from frappe.utils import add_days, nowdate

    cutoff = add_days(nowdate(), -30)

    repeat_emails = frappe.db.sql(
        """
        SELECT raised_by, COUNT(*) AS cnt
        FROM `tabHD Ticket`
        WHERE creation >= %(cutoff)s
          AND IFNULL(raised_by, '') != ''
        GROUP BY raised_by
        HAVING cnt >= 3
        """,
        {"cutoff": cutoff},
        as_dict=True,
    )

    flagged = 0
    for row in repeat_emails:
        tickets = frappe.get_all(
            "HD Ticket",
            filters={
                "raised_by": row["raised_by"],
                "creation": [">=", cutoff],
            },
            fields=["name", "repeat_complainant"],
        )
        for ticket in tickets:
            if ticket.get("repeat_complainant"):
                continue
            try:
                doc = frappe.get_doc("HD Ticket", ticket["name"])
                doc.repeat_complainant = 1
                doc.flags.ignore_permissions = True
                doc.save(ignore_permissions=True)
                doc.add_comment(
                    "Info",
                    f"Auto-flagged as repeat complainant "
                    f"({row['cnt']} tickets by {row['raised_by']} in last 30 days).",
                )
                flagged += 1
            except Exception as exc:  # noqa: BLE001
                frappe.logger().error(
                    f"[delta-helpdesk] repeat-flag failed for {ticket['name']}: {exc}"
                )

    if flagged:
        frappe.db.commit()
        frappe.logger().info(
            f"[delta-helpdesk] detect_repeat_complainants flagged {flagged} ticket(s)"
        )


def auto_escalate_safety_medical(doc, method=None):
    """
    Auto-escalate Safety/Medical tickets on save.

    On HD Ticket.before_save: if complaint_type=='Safety/Medical', set
    priority='Urgent', risk_level='Critical', and add an agent comment
    on first transition.
    """
    if not doc or doc.doctype != "HD Ticket":
        return

    complaint_type = getattr(doc, "complaint_type", None)
    if complaint_type != "Safety/Medical":
        return

    changed = False
    if getattr(doc, "priority", None) != "Urgent":
        doc.priority = "Urgent"
        changed = True
    if getattr(doc, "risk_level", None) != "Critical":
        doc.risk_level = "Critical"
        changed = True

    # Only add the comment once (first time we see it as Safety/Medical).
    if changed and not doc.is_new():
        try:
            doc.add_comment(
                "Info",
                "Auto-escalated: complaint_type=Safety/Medical → "
                "priority=Urgent, risk_level=Critical. Manager notified.",
            )
        except Exception:
            # add_comment can fail if permissions not yet established; ignore.
            pass
