"""Message-ID based email deduplication for HD Ticket.

Prevents the same email from creating duplicate tickets by checking the
Message-ID header stored in the Communication doctype.

Registered as a before_insert hook on HD Ticket in hooks.py.
"""

import frappe
from frappe import _


def check_message_id_duplicate(doc, method=None):
    """Prevent duplicate ticket creation from the same email Message-ID.

    Frappe populates doc._message_id from the email headers during
    email-to-ticket processing. We check if a Communication with this
    Message-ID already references an existing HD Ticket.
    """
    # Only check email-sourced tickets
    if not doc.get("email_account"):
        return

    # Get the message_id from the incoming email
    # Frappe's InboundMail sets this on the doc during processing
    message_id = doc.get("_message_id") or doc.get("message_id")
    if not message_id:
        return

    # Check if another HD Ticket already has a Communication with this Message-ID
    existing = frappe.db.get_value(
        "Communication",
        filters={
            "message_id": message_id,
            "reference_doctype": "HD Ticket",
            "reference_name": ["is", "set"],
        },
        fieldname="reference_name",
    )

    if existing:
        frappe.throw(
            _("This email has already been processed as ticket {0} (Message-ID: {1})").format(
                existing, message_id[:50]
            ),
            frappe.DuplicateEntryError,
        )
