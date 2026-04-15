"""
Delta Brands Helpdesk — Master Data Seed
=========================================

Creates the Delta Brand Custom DocType (if missing) and seeds it with the
9 Delta brands. Also seeds HD Ticket Type records for complaint categories.

Idempotent: existing records are skipped unless --force is passed.

Usage
-----
    docker cp deployment/fixtures/brand_master_data.json frappe-backend:/tmp/
    docker cp deployment/fixtures/complaint_type_master.json frappe-backend:/tmp/
    docker cp deployment/scripts/seed_master_data.py frappe-backend:/tmp/
    docker exec frappe-backend bench --site helpdesk.deltabrands.internal \\
        execute /tmp/seed_master_data.py --args '{"dry_run": true}'

Returns summary dict with counts of actions taken.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

_DEFAULT_BRAND_FIXTURE_PATHS = [
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures", "brand_master_data.json"),
    "/tmp/brand_master_data.json",
]
_DEFAULT_TYPE_FIXTURE_PATHS = [
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures", "complaint_type_master.json"),
    "/tmp/complaint_type_master.json",
]


def _load_json(candidates: list[str]) -> dict[str, Any]:
    for path in candidates:
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
    raise FileNotFoundError(f"Fixture not found: {candidates}")


def _ensure_brand_doctype(frappe, dt_def: dict[str, Any], dry_run: bool) -> str:
    """Create the Delta Brand Custom DocType if it does not exist."""
    name = dt_def["name"]
    if frappe.db.exists("DocType", name):
        print(f"  [SKIP]   DocType '{name}' already exists.")
        return "skipped"

    print(f"  [CREATE] DocType '{name}' (custom={dt_def.get('custom', 1)})")
    if dry_run:
        return "would_create"

    doc = frappe.new_doc("DocType")
    doc.name = name
    doc.module = dt_def.get("module", "Helpdesk")
    doc.custom = dt_def.get("custom", 1)
    doc.naming_rule = dt_def.get("naming_rule", "By fieldname")
    doc.autoname = dt_def.get("autoname", "field:brand_name")

    for field_spec in dt_def.get("fields", []):
        doc.append("fields", field_spec)

    for perm in dt_def.get("permissions", []):
        doc.append("permissions", perm)

    doc.flags.ignore_permissions = True
    doc.insert(ignore_permissions=True)
    return "created"


def _seed_brands(frappe, brands: list[dict[str, Any]], dry_run: bool, force: bool, summary: dict[str, Any]) -> None:
    dt = "Delta Brand"
    if not frappe.db.exists("DocType", dt):
        print(f"  [SKIP]   DocType '{dt}' missing; cannot seed brands.")
        summary["brands_skipped"] += len(brands)
        return

    for brand_data in brands:
        brand_name = brand_data["brand_name"]
        exists = frappe.db.exists(dt, brand_name)

        if exists and not force:
            print(f"  [SKIP]   Brand '{brand_name}'")
            summary["brands_skipped"] += 1
            continue

        action = "UPDATE" if exists else "CREATE"
        print(f"  [{action}]  Brand '{brand_name}' (short_code={brand_data.get('short_code') or '-'})")

        if dry_run:
            summary["brands_created"] += 1
            continue

        try:
            if exists:
                doc = frappe.get_doc(dt, brand_name)
            else:
                doc = frappe.new_doc(dt)
                doc.brand_name = brand_name
            for key, value in brand_data.items():
                if key == "brand_name":
                    continue
                if hasattr(doc, key):
                    setattr(doc, key, value)
            doc.flags.ignore_permissions = True
            if exists:
                doc.save(ignore_permissions=True)
            else:
                doc.insert(ignore_permissions=True)
            summary["brands_created"] += 1
        except Exception as exc:  # noqa: BLE001
            print(f"  [ERROR]  Brand '{brand_name}': {exc}")
            summary["errors"].append({"brand": brand_name, "error": str(exc)})


def _seed_complaint_types(frappe, types: list[dict[str, Any]], dry_run: bool, force: bool, summary: dict[str, Any]) -> None:
    """Upsert HD Ticket Type records and tag with default_risk_level via custom fields (if present)."""
    dt = "HD Ticket Type"
    if not frappe.db.exists("DocType", dt):
        print(f"  [SKIP]   DocType '{dt}' missing; helpdesk app may not be installed.")
        summary["types_skipped"] += len(types)
        return

    for type_data in types:
        name = type_data["name"]
        exists = frappe.db.exists(dt, name)

        if exists and not force:
            print(f"  [SKIP]   HD Ticket Type '{name}'")
            summary["types_skipped"] += 1
            continue

        action = "UPDATE" if exists else "CREATE"
        print(f"  [{action}]  HD Ticket Type '{name}' (risk={type_data.get('default_risk_level')}, escalate={type_data.get('requires_escalation')})")

        if dry_run:
            summary["types_created"] += 1
            continue

        try:
            if exists:
                doc = frappe.get_doc(dt, name)
            else:
                doc = frappe.new_doc(dt)
                doc.name = name
            if hasattr(doc, "description"):
                doc.description = type_data.get("description", "")
            doc.flags.ignore_permissions = True
            if exists:
                doc.save(ignore_permissions=True)
            else:
                doc.insert(ignore_permissions=True)
            summary["types_created"] += 1
        except Exception as exc:  # noqa: BLE001
            print(f"  [ERROR]  Type '{name}': {exc}")
            summary["errors"].append({"type": name, "error": str(exc)})


def run(
    dry_run: bool = False,
    force: bool = False,
    brand_fixture: str | None = None,
    type_fixture: str | None = None,
) -> dict[str, Any]:
    import frappe  # lazy

    brand_data = _load_json([brand_fixture] if brand_fixture else _DEFAULT_BRAND_FIXTURE_PATHS)
    type_data = _load_json([type_fixture] if type_fixture else _DEFAULT_TYPE_FIXTURE_PATHS)

    summary: dict[str, Any] = {
        "dry_run": dry_run,
        "force": force,
        "doctype_action": None,
        "brands_created": 0,
        "brands_skipped": 0,
        "types_created": 0,
        "types_skipped": 0,
        "errors": [],
    }

    print("=" * 64)
    print("  Delta Helpdesk — Master Data Seed")
    print(f"  dry_run={dry_run}  force={force}")
    print("=" * 64)

    print("\n--- Delta Brand DocType ---")
    summary["doctype_action"] = _ensure_brand_doctype(frappe, brand_data["doctype_definition"], dry_run)

    print("\n--- Brands ---")
    _seed_brands(frappe, brand_data.get("brands", []), dry_run, force, summary)

    print("\n--- Complaint Types (HD Ticket Type) ---")
    _seed_complaint_types(frappe, type_data.get("complaint_types", []), dry_run, force, summary)

    if not dry_run:
        frappe.db.commit()

    print("\n--- Summary ---")
    for key, value in summary.items():
        if key == "errors":
            print(f"  errors: {len(value)}")
            for err in value:
                print(f"    - {err}")
        else:
            print(f"  {key}: {value}")
    print("=" * 64)

    return summary


def execute(**kwargs: Any) -> dict[str, Any]:
    dry_run = bool(kwargs.get("dry_run", "--dry-run" in sys.argv))
    force = bool(kwargs.get("force", "--force" in sys.argv))
    return run(
        dry_run=dry_run,
        force=force,
        brand_fixture=kwargs.get("brand_fixture"),
        type_fixture=kwargs.get("type_fixture"),
    )


if __name__ == "__main__":
    result = execute()
    sys.exit(0 if not result.get("errors") else 1)
