"""Legacy complaint data migration script.

Migrates 477 historical complaint records from Excel to Frappe Helpdesk.

Usage:
    bench --site [site] execute helpdesk.setup.migrate_legacy_data.run --kwargs '{"excel_path": "/path/to/file.xlsx"}'

PRD Reference:
- Legacy IDs: CC-0394 to CC-0820
- Brand normalization required (GS -> Great Scents, etc.)
- Repeat complainant detection runs on historical data
- Gap preserved between legacy (CC-0820) and new records (CC-1001+)
"""

import frappe
from frappe.utils import getdate

try:
    import openpyxl
except ImportError:
    openpyxl = None


# Brand abbreviation -> full name mapping per PRD
BRAND_NORMALIZATION: dict[str, str] = {
    "GS": "Great Scents",
    "Great Scent": "Great Scents",
    "PH": "PowerHouse",
    "Power House": "PowerHouse",
    "Powerhouse": "PowerHouse",
    "HS": "Home Select",
    "Home select": "Home Select",
    "LSS": "Lucky Super Soft",
    "Lucky super soft": "Lucky Super Soft",
    "PC": "Personal Care",
    "SS": "Shea Solutions",
    "Shea solutions": "Shea Solutions",
    "BL": "Baby Love",
    "Baby love": "Baby Love",
    "CL": "Clarisse",
    "Clarise": "Clarisse",
    "clarise": "Clarisse",
}

# Complaint type normalization
TYPE_NORMALIZATION: dict[str, str] = {
    "Quality": "Product Quality",
    "Product quality": "Product Quality",
    "Performance": "Product Performance",
    "Packaging": "Packaging Defect",
    "Safety": "Safety/Medical",
    "Medical": "Safety/Medical",
    "Shipping": "Shipping/Fulfillment",
    "Fulfillment": "Shipping/Fulfillment",
}

# Status mapping
STATUS_MAPPING: dict[str, str] = {
    "New": "Open",
    "Under Investigation": "Under Investigation",
    "Resolved": "Resolved",
    "Closed": "Closed",
}


def run(excel_path: str | None = None, dry_run: bool = False) -> str:
    """Execute the legacy data migration.

    Args:
        excel_path: Path to the legacy Excel file.
        dry_run: If True, validate data without inserting.

    Returns:
        Summary string with migration results.
    """
    if openpyxl is None:
        frappe.throw("openpyxl is required. Install with: pip install openpyxl")

    if not excel_path:
        frappe.throw("excel_path parameter is required")

    wb = openpyxl.load_workbook(excel_path, read_only=True)
    ws = wb.active

    rows = list(ws.iter_rows(min_row=1, values_only=False))
    if not rows:
        return "Empty spreadsheet"

    headers = [str(cell.value or "").strip() for cell in rows[0]]
    header_map = {h: i for i, h in enumerate(headers) if h}

    migrated = 0
    skipped = 0
    errors = []

    for row_idx, row in enumerate(rows[1:], start=2):
        row_data = {headers[i]: cell.value for i, cell in enumerate(row) if i < len(headers)}

        try:
            legacy_id = _get_legacy_id(row_data, row_idx)
            if not legacy_id:
                skipped += 1
                continue

            # Skip if already migrated
            if frappe.db.exists("HD Ticket", {"custom_legacy_id": legacy_id}):
                skipped += 1
                continue

            if dry_run:
                _validate_row(row_data, legacy_id)
                migrated += 1
                continue

            _insert_ticket(row_data, legacy_id)
            migrated += 1

            if migrated % 50 == 0:
                frappe.db.commit()
                frappe.logger("migration").info(f"Progress: {migrated} migrated...")

        except Exception as e:
            errors.append(f"Row {row_idx} ({row_data.get('Complaint ID', '?')}): {e}")
            frappe.log_error(
                f"Migration error row {row_idx}: {e}",
                "Legacy Data Migration",
            )

    if not dry_run:
        frappe.db.commit()

    wb.close()

    summary = (
        f"Migration {'(DRY RUN) ' if dry_run else ''}complete: "
        f"{migrated} migrated, {skipped} skipped, {len(errors)} errors"
    )
    if errors:
        summary += "\nErrors:\n" + "\n".join(errors[:20])
        if len(errors) > 20:
            summary += f"\n... and {len(errors) - 20} more"

    frappe.logger("migration").info(summary)
    return summary


def _get_legacy_id(row_data: dict, row_idx: int) -> str | None:
    """Extract and format the legacy complaint ID."""
    raw_id = row_data.get("Complaint ID") or row_data.get("ID") or row_data.get("id")
    if not raw_id:
        return None

    raw_id = str(raw_id).strip()

    # Already in CC-NNNN format
    if raw_id.startswith("CC-"):
        return raw_id

    # Numeric only -> convert to CC-NNNN
    try:
        num = int(raw_id)
        return f"CC-{num:04d}"
    except (ValueError, TypeError):
        return None


def _normalize_brand(raw_brand: str | None) -> str:
    """Normalize brand name using the mapping table."""
    if not raw_brand:
        return "Other"

    brand = str(raw_brand).strip()

    # Check normalization map
    if brand in BRAND_NORMALIZATION:
        return BRAND_NORMALIZATION[brand]

    # Check if it's already a valid brand name
    if frappe.db.exists("HD Brand", brand):
        return brand

    return "Other"


def _normalize_type(raw_type: str | None) -> str:
    """Normalize complaint type."""
    if not raw_type:
        return "Other"

    ctype = str(raw_type).strip()

    if ctype in TYPE_NORMALIZATION:
        return TYPE_NORMALIZATION[ctype]

    if frappe.db.exists("HD Ticket Type", ctype):
        return ctype

    return "Other"


def _validate_row(row_data: dict, legacy_id: str):
    """Validate a row without inserting (for dry_run)."""
    brand = _normalize_brand(row_data.get("Brand"))
    if brand == "Other" and row_data.get("Brand"):
        frappe.logger("migration").warning(
            f"{legacy_id}: Unknown brand '{row_data.get('Brand')}' -> Other"
        )


def _insert_ticket(row_data: dict, legacy_id: str):
    """Create an HD Ticket from a legacy row."""
    doc = frappe.new_doc("HD Ticket")

    # Use legacy ID as the document name
    doc.custom_legacy_id = legacy_id

    # Section A fields
    doc.subject = str(
        row_data.get("Subject")
        or row_data.get("Description", "")[:100]
        or f"Legacy Complaint {legacy_id}"
    )[:140]

    doc.description = str(row_data.get("Details") or row_data.get("Description") or "")
    doc.raised_by = str(row_data.get("Email") or row_data.get("Complainant Email") or "legacy@migration.local")

    doc.custom_brand = _normalize_brand(row_data.get("Brand"))
    doc.ticket_type = _normalize_type(
        row_data.get("Complaint Type") or row_data.get("Type")
    )

    # Source
    source = str(row_data.get("Source") or "").strip()
    if source in ("Consumer", "B2B Customer", "B2B"):
        doc.custom_source = "B2B Customer" if source == "B2B" else source

    # Complainant info
    doc.custom_complainant_name = str(row_data.get("Complainant Name") or "")[:140]
    doc.custom_complainant_phone = str(row_data.get("Complainant Phone") or row_data.get("Phone") or "")[:20]
    doc.custom_complainant_address = str(row_data.get("Complainant Address") or row_data.get("Address") or "")
    doc.custom_complainant_email = str(row_data.get("Complainant Email") or row_data.get("Email") or "")[:140]

    # Tracking
    doc.custom_retailer = str(row_data.get("Retailer") or "")[:200]

    photos = row_data.get("Photos Received")
    if photos and str(photos).lower() in ("yes", "1", "true"):
        doc.custom_photos_received = 1

    sample = row_data.get("Sample Returned")
    if sample and str(sample).lower() in ("yes", "1", "true"):
        doc.custom_sample_returned = 1

    follow_up = row_data.get("Follow Up Required")
    if follow_up and str(follow_up).lower() in ("yes", "1", "true"):
        doc.custom_follow_up_required = 1
    doc.custom_follow_up_action = str(row_data.get("Follow Up Action") or "")

    # Status mapping
    raw_status = str(row_data.get("Complaint Status") or row_data.get("Status") or "Resolved").strip()
    doc.status = STATUS_MAPPING.get(raw_status, "Resolved")

    # Resolution date
    res_date = row_data.get("Resolution Date")
    if res_date:
        try:
            doc.resolution_date = getdate(res_date)
        except Exception:
            pass

    # Section B fields (if present in legacy data)
    doc.custom_root_cause = str(row_data.get("Root Cause") or "")
    doc.custom_corrective_action = str(row_data.get("Corrective Action Plan") or row_data.get("Corrective Action") or "")
    doc.custom_vendor_response = str(row_data.get("Response from Vendor") or "")

    risk_level = str(row_data.get("Risk Level") or "").strip()
    if risk_level in ("Low", "Medium", "High", "Critical"):
        doc.custom_risk_level = risk_level

    # Form of contact
    form_of_contact = str(row_data.get("Form of Contact") or "").strip()
    if form_of_contact in ("Phone", "Email", "Mail", "Web Portal"):
        doc.custom_form_of_contact = form_of_contact

    # Insert with permissions bypassed
    doc.flags.ignore_permissions = True
    doc.flags.ignore_mandatory = True
    doc.insert()
