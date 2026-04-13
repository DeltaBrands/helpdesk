"""Migrate HD Ticket naming from autoincrement (BIGINT) to CC-.#### naming series.

This patch:
1. Converts the `name` column from BIGINT(20) to VARCHAR(140)
2. Renames existing integer-named tickets to CC-prefixed format (e.g., 42 -> CC-0042)
3. Drops the old autoincrement sequence
4. Initializes the CC- naming series counter
"""

import frappe
from frappe.utils import get_table_name


def execute():
    convert_name_column()
    rename_existing_tickets()
    drop_old_sequence()
    initialize_series()
    frappe.reload_doc("Helpdesk", "DocType", "HD Ticket")


def convert_name_column():
    """Convert name column from BIGINT(20) to VARCHAR(140) for string-based naming."""
    table = f"`{get_table_name('HD Ticket')}`"

    # Check current column type
    col_info = frappe.db.sql(
        f"SHOW COLUMNS FROM {table} WHERE Field='name'", as_dict=True
    )
    if col_info and "bigint" in str(col_info[0].get("Type", "")).lower():
        # First rename existing integer names to string format
        frappe.db.sql_ddl(
            f"ALTER TABLE {table} MODIFY COLUMN `name` VARCHAR(140) NOT NULL"
        )


def rename_existing_tickets():
    """Rename integer-named tickets to CC-NNNN format."""
    tickets = frappe.db.sql(
        "SELECT `name` FROM `tabHD Ticket` WHERE `name` REGEXP '^[0-9]+$'",
        as_dict=True,
    )
    for ticket in tickets:
        old_name = str(ticket.name)
        new_name = f"CC-{int(old_name):04d}"
        try:
            frappe.rename_doc("HD Ticket", old_name, new_name, force=True)
        except Exception:
            frappe.log_error(
                f"Failed to rename ticket {old_name} to {new_name}",
                "CC Series Migration",
            )


def drop_old_sequence():
    """Drop the old autoincrement sequence if it exists."""
    sequence_name = frappe.scrub("HD Ticket_id_seq")
    try:
        frappe.db.sql_ddl(f"DROP SEQUENCE IF EXISTS `{sequence_name}`")
    except Exception:
        pass


def initialize_series():
    """Initialize the CC- naming series counter.

    Legacy records: CC-0394 to CC-0820
    New records start at: CC-1001
    """
    # Find the highest existing CC- number
    max_num = frappe.db.sql(
        """
        SELECT MAX(CAST(SUBSTRING(`name`, 4) AS UNSIGNED)) as max_num
        FROM `tabHD Ticket`
        WHERE `name` LIKE 'CC-%%'
        """
    )
    highest = (max_num[0][0] or 0) if max_num else 0

    # Start at 1000 (next will be 1001) unless existing records go higher
    start_value = max(1000, highest)

    if not frappe.db.exists("Series", "CC-"):
        frappe.db.sql(
            "INSERT INTO `tabSeries` (`name`, `current`) VALUES (%s, %s)",
            ("CC-", start_value),
        )
    else:
        frappe.db.sql(
            "UPDATE `tabSeries` SET `current` = %s WHERE `name` = %s",
            (start_value, "CC-"),
        )
