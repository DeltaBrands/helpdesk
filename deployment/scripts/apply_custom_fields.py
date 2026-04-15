"""
Delta Brands Helpdesk — Custom Fields Migration
================================================

Applies complaint-intake custom fields to the HD Ticket DocType based on the
fixture at deployment/fixtures/complaint_custom_fields.json.

Idempotent: existing fields are skipped unless --force is passed.

Usage
-----
Inside the frappe-backend container::

    bench --site helpdesk.deltabrands.internal execute \\
        path.to.apply_custom_fields.run \\
        --kwargs '{"dry_run": true}'

Or, via docker cp of this file plus the fixture:

    docker cp deployment/scripts/apply_custom_fields.py frappe-backend:/tmp/
    docker cp deployment/fixtures/complaint_custom_fields.json frappe-backend:/tmp/
    docker exec frappe-backend bench --site helpdesk.deltabrands.internal \\
        execute /tmp/apply_custom_fields.py --args '{"dry_run": true}'

Return value: summary dict ``{created, updated, skipped, errors}``.
Exit code: 0 on success, 1 on unrecoverable error.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

# Default fixture search paths (in order)
_DEFAULT_FIXTURE_PATHS = [
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..",
        "fixtures",
        "complaint_custom_fields.json",
    ),
    "/tmp/complaint_custom_fields.json",
    "/workspace/development/helpdesk/deployment/fixtures/complaint_custom_fields.json",
]

_TARGET_DOCTYPE_DEFAULT = "HD Ticket"


def _load_fixture(path: str | None = None) -> dict[str, Any]:
    """Load fixture JSON from the first path that exists."""
    candidates = [path] if path else _DEFAULT_FIXTURE_PATHS
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            with open(candidate, encoding="utf-8") as fh:
                return json.load(fh)
    raise FileNotFoundError(
        f"Fixture not found in any of: {candidates}. "
        "Pass path=... or docker cp the JSON to /tmp/."
    )


def _apply_field(
    frappe,
    dt: str,
    field_spec: dict[str, Any],
    dry_run: bool,
    force: bool,
    summary: dict[str, Any],
) -> None:
    """Create or update a single Custom Field."""
    fieldname: str = field_spec["fieldname"]
    full_name = f"{dt}-{fieldname}"

    exists = frappe.db.exists("Custom Field", full_name)

    if exists and not force:
        print(f"  [SKIP]   {dt}.{fieldname} (already exists)")
        summary["skipped"] += 1
        return

    action = "UPDATE" if exists else "CREATE"
    print(f"  [{action:<6}] {dt}.{fieldname} ({field_spec.get('fieldtype')})")

    if dry_run:
        if exists:
            summary["updated"] += 1
        else:
            summary["created"] += 1
        return

    try:
        if exists:
            doc = frappe.get_doc("Custom Field", full_name)
        else:
            doc = frappe.new_doc("Custom Field")
            doc.dt = dt
            doc.fieldname = fieldname

        for key, value in field_spec.items():
            if key == "fieldname":
                continue
            if hasattr(doc, key):
                setattr(doc, key, value)

        doc.flags.ignore_permissions = True
        if exists:
            doc.save(ignore_permissions=True)
            summary["updated"] += 1
        else:
            doc.insert(ignore_permissions=True)
            summary["created"] += 1
    except Exception as exc:  # noqa: BLE001
        print(f"  [ERROR]  {dt}.{fieldname}: {exc}")
        summary["errors"].append({"field": fieldname, "error": str(exc)})


def run(
    dry_run: bool = False,
    force: bool = False,
    fixture_path: str | None = None,
) -> dict[str, Any]:
    """
    Apply Custom Fields fixture. Importable and ``bench execute``-compatible.

    Parameters
    ----------
    dry_run : bool
        Log actions without writing to DB.
    force : bool
        Update existing Custom Fields rather than skipping.
    fixture_path : str or None
        Explicit fixture path; otherwise search default paths.
    """
    import frappe  # lazy import: allow syntax/dry-run outside bench

    fixture = _load_fixture(fixture_path)
    dt = fixture.get("_target_doctype", _TARGET_DOCTYPE_DEFAULT)
    fields = fixture.get("fields", [])

    summary: dict[str, Any] = {
        "dry_run": dry_run,
        "force": force,
        "doctype": dt,
        "total": len(fields),
        "created": 0,
        "updated": 0,
        "skipped": 0,
        "errors": [],
    }

    print("=" * 64)
    print(f"  Delta Helpdesk — Custom Fields Migration")
    print(f"  target={dt}  fields={len(fields)}  dry_run={dry_run}  force={force}")
    print("=" * 64)

    for field_spec in fields:
        _apply_field(frappe, dt, field_spec, dry_run, force, summary)

    if not dry_run:
        frappe.db.commit()
        frappe.clear_cache(doctype=dt)

    print("-" * 64)
    print(
        f"  Summary: created={summary['created']} "
        f"updated={summary['updated']} skipped={summary['skipped']} "
        f"errors={len(summary['errors'])}"
    )
    if summary["errors"]:
        for err in summary["errors"]:
            print(f"    - {err['field']}: {err['error']}")
    print("=" * 64)

    return summary


def execute(**kwargs: Any) -> dict[str, Any]:
    """bench execute entry-point."""
    dry_run = bool(kwargs.get("dry_run", "--dry-run" in sys.argv))
    force = bool(kwargs.get("force", "--force" in sys.argv))
    fixture_path = kwargs.get("fixture_path")
    return run(dry_run=dry_run, force=force, fixture_path=fixture_path)


if __name__ == "__main__":
    result = execute()
    sys.exit(0 if not result.get("errors") else 1)
