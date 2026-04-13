"""Post-migration validation script.

Validates that legacy data was migrated correctly.

Usage:
    bench --site [site] execute helpdesk.setup.validate_migration.run
"""

import frappe


def run() -> str:
    """Run all migration validation checks and return a report."""
    results = []

    results.append(_check_total_count())
    results.append(_check_legacy_ids())
    results.append(_check_brand_distribution())
    results.append(_check_type_distribution())
    results.append(_check_status_distribution())
    results.append(_check_naming_series())
    results.append(_check_no_blank_brands())

    report = "\n".join(results)
    frappe.logger("migration").info(f"Validation Report:\n{report}")
    return report


def _check_total_count() -> str:
    """Check total migrated records."""
    total = frappe.db.count("HD Ticket", {"custom_legacy_id": ["is", "set"]})
    status = "OK" if total > 0 else "WARN"
    return f"[{status}] Total legacy records: {total}"


def _check_legacy_ids() -> str:
    """Check legacy ID format and range."""
    ids = frappe.get_all(
        "HD Ticket",
        filters={"custom_legacy_id": ["is", "set"]},
        pluck="custom_legacy_id",
    )

    if not ids:
        return "[WARN] No legacy IDs found"

    # Check format
    invalid = [i for i in ids if not i.startswith("CC-")]
    if invalid:
        return f"[FAIL] Invalid legacy ID format: {invalid[:5]}"

    # Check range
    nums = []
    for i in ids:
        try:
            nums.append(int(i.replace("CC-", "")))
        except ValueError:
            pass

    if nums:
        return f"[OK] Legacy ID range: CC-{min(nums):04d} to CC-{max(nums):04d} ({len(nums)} records)"
    return "[WARN] Could not parse legacy ID numbers"


def _check_brand_distribution() -> str:
    """Check brand distribution across migrated records."""
    brands = frappe.db.sql(
        """
        SELECT custom_brand, COUNT(*) as cnt
        FROM `tabHD Ticket`
        WHERE custom_legacy_id IS NOT NULL AND custom_legacy_id != ''
        GROUP BY custom_brand
        ORDER BY cnt DESC
        """,
        as_dict=True,
    )

    if not brands:
        return "[WARN] No brand data found"

    lines = ["[OK] Brand distribution:"]
    for b in brands:
        lines.append(f"  {b.custom_brand or '(blank)'}: {b.cnt}")
    return "\n".join(lines)


def _check_type_distribution() -> str:
    """Check complaint type distribution."""
    types = frappe.db.sql(
        """
        SELECT ticket_type, COUNT(*) as cnt
        FROM `tabHD Ticket`
        WHERE custom_legacy_id IS NOT NULL AND custom_legacy_id != ''
        GROUP BY ticket_type
        ORDER BY cnt DESC
        """,
        as_dict=True,
    )

    if not types:
        return "[WARN] No type data found"

    lines = ["[OK] Type distribution:"]
    for t in types:
        lines.append(f"  {t.ticket_type or '(blank)'}: {t.cnt}")
    return "\n".join(lines)


def _check_status_distribution() -> str:
    """Check status distribution."""
    statuses = frappe.db.sql(
        """
        SELECT status, COUNT(*) as cnt
        FROM `tabHD Ticket`
        WHERE custom_legacy_id IS NOT NULL AND custom_legacy_id != ''
        GROUP BY status
        ORDER BY cnt DESC
        """,
        as_dict=True,
    )

    if not statuses:
        return "[WARN] No status data found"

    lines = ["[OK] Status distribution:"]
    for s in statuses:
        lines.append(f"  {s.status or '(blank)'}: {s.cnt}")
    return "\n".join(lines)


def _check_naming_series() -> str:
    """Check that naming series is properly initialized."""
    series = frappe.db.sql(
        "SELECT `current` FROM `tabSeries` WHERE `name` = %s",
        ("CC-",),
    )

    if not series:
        return "[FAIL] CC- naming series not found in tabSeries"

    current = series[0][0]
    if current >= 1000:
        return f"[OK] Naming series CC- current: {current} (next ticket: CC-{current + 1:04d})"
    return f"[WARN] Naming series counter low: {current} (expected >= 1000)"


def _check_no_blank_brands() -> str:
    """Check for blank brands in migrated data."""
    blank = frappe.db.count(
        "HD Ticket",
        {
            "custom_legacy_id": ["is", "set"],
            "custom_brand": ["in", ["", None]],
        },
    )

    if blank == 0:
        return "[OK] No blank brands in legacy data"
    return f"[WARN] {blank} legacy records have blank brand"
