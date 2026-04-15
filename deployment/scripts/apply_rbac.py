"""
Delta Brands Helpdesk — RBAC Migration
=======================================

Applies Role and DocType Permission records from
deployment/fixtures/roles_and_permissions.json.

Idempotent: existing roles/permissions are skipped unless --force.

Permission Matrix (abridged)
----------------------------
DocType            | SysMgr | SupportMgr | SupportAgent | Customer
-------------------|--------|------------|--------------|----------
HD Ticket          | full   | R/W/C/rpt  | R/W/C        | R/W own
HD Ticket Comment  | full   | R/W/C      | R/W/C        | R own
Email Account      | full   | -          | -            | -
Custom Field       | full   | -          | -            | -
Delta Brand        | full   | R/W/C      | R            | -
Notification       | full   | R/W/C      | R            | -

Usage
-----
    docker cp deployment/fixtures/roles_and_permissions.json frappe-backend:/tmp/
    docker cp deployment/scripts/apply_rbac.py frappe-backend:/tmp/
    docker exec frappe-backend bench --site helpdesk.deltabrands.internal \\
        execute /tmp/apply_rbac.py --args '{"dry_run": true}'
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

_DEFAULT_FIXTURE_PATHS = [
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures", "roles_and_permissions.json"),
    "/tmp/roles_and_permissions.json",
]

# fixture key -> Frappe DocPerm column name
_PERM_FIELD_MAP = {
    "read": "read",
    "write": "write",
    "create": "create",
    "delete": "delete",
    "submit": "submit",
    "cancel": "cancel",
    "amend": "amend",
    "report": "report",
    "export": "export",
    "import_": "import",
    "print_": "print",
    "email": "email",
    "share": "share",
    "set_user_permissions": "set_user_permissions",
    "if_owner": "if_owner",
}


def _load_fixture(path: str | None = None) -> dict[str, Any]:
    candidates = [path] if path else _DEFAULT_FIXTURE_PATHS
    for p in candidates:
        if p and os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
    raise FileNotFoundError(f"Fixture not found: {candidates}")


def _apply_roles(frappe, roles: list[dict[str, Any]], dry_run: bool, force: bool, summary: dict[str, Any]) -> None:
    for role_def in roles:
        role_name = role_def["role_name"]
        exists = frappe.db.exists("Role", role_name)

        if exists and not force:
            print(f"  [SKIP]   Role '{role_name}'")
            summary["roles_skipped"] += 1
            continue

        action = "UPDATE" if exists else "CREATE"
        print(f"  [{action}]  Role '{role_name}'")

        if dry_run:
            summary["roles_created"] += 1
            continue

        if exists:
            doc = frappe.get_doc("Role", role_name)
        else:
            doc = frappe.new_doc("Role")
            doc.role_name = role_name

        doc.desk_access = role_def.get("desk_access", 0)
        doc.two_factor_auth = role_def.get("two_factor_auth", 0)

        doc.flags.ignore_permissions = True
        if exists:
            doc.save(ignore_permissions=True)
        else:
            doc.insert(ignore_permissions=True)
        summary["roles_created"] += 1


def _perm_exists(frappe, parent: str, role: str, permlevel: int) -> bool:
    return bool(frappe.db.exists(
        "DocPerm",
        {"parent": parent, "role": role, "permlevel": permlevel},
    ))


def _apply_permissions(frappe, permissions: list[dict[str, Any]], dry_run: bool, force: bool, summary: dict[str, Any]) -> None:
    for perm in permissions:
        parent = perm["parent"]
        role = perm["role"]
        permlevel = perm.get("permlevel", 0)

        if not frappe.db.exists("DocType", parent):
            print(f"  [SKIP]   {parent!r} (DocType missing — install app/fixture first)")
            summary["perms_skipped"] += 1
            continue

        exists = _perm_exists(frappe, parent, role, permlevel)

        if exists and not force:
            print(f"  [SKIP]   DocPerm {parent!r}/{role!r} L{permlevel}")
            summary["perms_skipped"] += 1
            continue

        action = "UPDATE" if exists else "CREATE"
        print(f"  [{action}]  DocPerm {parent!r}/{role!r} L{permlevel}")

        if dry_run:
            summary["perms_applied"] += 1
            continue

        try:
            if exists:
                doc = frappe.get_doc(
                    "DocPerm",
                    {"parent": parent, "role": role, "permlevel": permlevel},
                )
            else:
                doc = frappe.new_doc("DocPerm")
                doc.parent = parent
                doc.parenttype = "DocType"
                doc.parentfield = "permissions"
                doc.role = role
                doc.permlevel = permlevel

            for fkey, dbcol in _PERM_FIELD_MAP.items():
                setattr(doc, dbcol, perm.get(fkey, 0))

            doc.flags.ignore_permissions = True
            if exists:
                doc.save(ignore_permissions=True)
            else:
                doc.insert(ignore_permissions=True)
            summary["perms_applied"] += 1
        except Exception as exc:  # noqa: BLE001
            print(f"  [ERROR]  {parent!r}/{role!r}: {exc}")
            summary["errors"].append({"parent": parent, "role": role, "error": str(exc)})


def run(dry_run: bool = False, force: bool = False, fixture_path: str | None = None) -> dict[str, Any]:
    import frappe  # lazy

    fixture = _load_fixture(fixture_path)
    summary: dict[str, Any] = {
        "dry_run": dry_run,
        "force": force,
        "roles_created": 0,
        "roles_skipped": 0,
        "perms_applied": 0,
        "perms_skipped": 0,
        "errors": [],
    }

    print("=" * 64)
    print("  Delta Helpdesk — RBAC Migration")
    print(f"  dry_run={dry_run}  force={force}")
    print("=" * 64)

    print("\n--- Roles ---")
    _apply_roles(frappe, fixture.get("roles", []), dry_run, force, summary)

    print("\n--- DocType Permissions ---")
    _apply_permissions(frappe, fixture.get("permissions", []), dry_run, force, summary)

    if not dry_run:
        frappe.db.commit()
        frappe.clear_cache()

    print("\n--- Summary ---")
    for k, v in summary.items():
        if k == "errors":
            print(f"  errors: {len(v)}")
        else:
            print(f"  {k}: {v}")
    print("=" * 64)

    return summary


def execute(**kwargs: Any) -> dict[str, Any]:
    dry_run = bool(kwargs.get("dry_run", "--dry-run" in sys.argv))
    force = bool(kwargs.get("force", "--force" in sys.argv))
    return run(dry_run=dry_run, force=force, fixture_path=kwargs.get("fixture_path"))


if __name__ == "__main__":
    result = execute()
    sys.exit(0 if not result.get("errors") else 1)
