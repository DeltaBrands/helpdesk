"""
Delta Brands Helpdesk — Email Account Bootstrap
================================================

Creates Frappe Email Account records from environment variables so that the
system can send notifications and auto-convert incoming complaint emails
into HD Ticket records.

Idempotent: existing accounts are skipped unless --force is passed.
Passwords are redacted in all log output.

Environment Variables
---------------------
Outgoing (SMTP) — required for notifications:
    OUTGOING_EMAIL_ID            default: helpdesk@deltabrands.com
    OUTGOING_SMTP_HOST           e.g. smtp.sendgrid.net
    OUTGOING_SMTP_PORT           default: 587
    OUTGOING_SMTP_USER           SMTP username
    OUTGOING_SMTP_PASSWORD       SMTP password (redacted in logs)
    OUTGOING_USE_TLS             default: 1

Incoming (IMAP) — complaint intake, creates HD Ticket records:
    INCOMING_COMPLAINT_EMAIL_ID  default: record_new_complaint@deltabrands.com
    INCOMING_IMAP_HOST           e.g. imap.gmail.com
    INCOMING_IMAP_PORT           default: 993
    INCOMING_IMAP_USER           IMAP username
    INCOMING_IMAP_PASSWORD       IMAP password
    INCOMING_USE_SSL             default: 1

Notification (optional, same SMTP by default):
    NOTIFICATION_EMAIL_ID        default: notifications@deltabrands.com
    NOTIFICATION_SMTP_HOST       falls back to OUTGOING_SMTP_HOST
    NOTIFICATION_SMTP_USER       falls back to OUTGOING_SMTP_USER
    NOTIFICATION_SMTP_PASSWORD   falls back to OUTGOING_SMTP_PASSWORD

Usage
-----
    docker exec \\
        -e OUTGOING_SMTP_HOST=smtp.sendgrid.net \\
        -e OUTGOING_SMTP_USER=apikey \\
        -e OUTGOING_SMTP_PASSWORD='xxx' \\
        -e INCOMING_IMAP_HOST=imap.gmail.com \\
        -e INCOMING_IMAP_USER=record_new_complaint@deltabrands.com \\
        -e INCOMING_IMAP_PASSWORD='yyy' \\
        frappe-backend \\
        bench --site helpdesk.deltabrands.internal \\
        execute /tmp/bootstrap_email_accounts.py --args '{"dry_run": true}'

Return value: summary dict ``{outgoing, incoming, notification, errors}``.
"""

from __future__ import annotations

import os
import sys
from typing import Any


def _get_env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name, default)
    return value.strip() if isinstance(value, str) else value


def _redact(value: str | None, show: int = 0) -> str:
    if not value:
        return "(unset)"
    if show == 0 or len(value) <= show * 2:
        return "***"
    return f"{value[:show]}***{value[-show:]}"


def _build_outgoing_config() -> dict[str, Any]:
    return {
        "label": "outgoing",
        "email_id": _get_env("OUTGOING_EMAIL_ID", "helpdesk@deltabrands.com"),
        "smtp_server": _get_env("OUTGOING_SMTP_HOST"),
        "smtp_port": int(_get_env("OUTGOING_SMTP_PORT", "587") or 587),
        "login_id": _get_env("OUTGOING_SMTP_USER"),
        "password": _get_env("OUTGOING_SMTP_PASSWORD"),
        "use_tls": int(_get_env("OUTGOING_USE_TLS", "1") or 1),
        "enable_outgoing": 1,
        "enable_incoming": 0,
        "default_outgoing": 1,
    }


def _build_incoming_config() -> dict[str, Any]:
    return {
        "label": "incoming",
        "email_id": _get_env(
            "INCOMING_COMPLAINT_EMAIL_ID", "record_new_complaint@deltabrands.com"
        ),
        "email_server": _get_env("INCOMING_IMAP_HOST"),
        "incoming_port": int(_get_env("INCOMING_IMAP_PORT", "993") or 993),
        "login_id": _get_env("INCOMING_IMAP_USER"),
        "password": _get_env("INCOMING_IMAP_PASSWORD"),
        "use_ssl": int(_get_env("INCOMING_USE_SSL", "1") or 1),
        "use_imap": 1,
        "enable_incoming": 1,
        "enable_outgoing": 0,
        "append_to": "HD Ticket",
        "create_contact": 0,
    }


def _build_notification_config(outgoing: dict[str, Any]) -> dict[str, Any]:
    return {
        "label": "notification",
        "email_id": _get_env(
            "NOTIFICATION_EMAIL_ID", "notifications@deltabrands.com"
        ),
        "smtp_server": _get_env(
            "NOTIFICATION_SMTP_HOST", outgoing.get("smtp_server")
        ),
        "smtp_port": int(_get_env("NOTIFICATION_SMTP_PORT", "587") or 587),
        "login_id": _get_env(
            "NOTIFICATION_SMTP_USER", outgoing.get("login_id")
        ),
        "password": _get_env(
            "NOTIFICATION_SMTP_PASSWORD", outgoing.get("password")
        ),
        "use_tls": 1,
        "enable_outgoing": 1,
        "enable_incoming": 0,
        "default_outgoing": 0,
    }


def _log_config(cfg: dict[str, Any]) -> None:
    print(f"  [{cfg['label']:<13}]")
    for key, value in cfg.items():
        if key == "label":
            continue
        if key == "password":
            shown = _redact(value)
        else:
            shown = value if value not in (None, "") else "(unset)"
        print(f"    {key:<20} = {shown}")


def _required_missing(cfg: dict[str, Any], required: list[str]) -> list[str]:
    return [k for k in required if not cfg.get(k)]


def _upsert_account(
    frappe,
    cfg: dict[str, Any],
    required: list[str],
    dry_run: bool,
    force: bool,
    test_connection: bool,
    summary: dict[str, Any],
) -> None:
    label = cfg.pop("label")
    missing = _required_missing(cfg, required)
    if missing:
        print(f"  [SKIP]   {label}: missing env vars {missing}")
        summary[label] = {"status": "skipped-missing-env", "missing": missing}
        return

    email_id = cfg["email_id"]
    exists = frappe.db.exists("Email Account", email_id)

    if exists and not force:
        print(f"  [SKIP]   {label}: {email_id!r} already exists")
        summary[label] = {"status": "skipped-exists", "email_id": email_id}
        return

    action = "UPDATE" if exists else "CREATE"
    print(f"  [{action}]  {label}: {email_id!r}")

    if dry_run:
        summary[label] = {"status": "would-create", "email_id": email_id}
        return

    try:
        if exists:
            doc = frappe.get_doc("Email Account", email_id)
        else:
            doc = frappe.new_doc("Email Account")
            doc.email_id = email_id
            doc.email_account_name = email_id

        for key, value in cfg.items():
            if key == "email_id":
                continue
            if hasattr(doc, key) and value is not None:
                setattr(doc, key, value)

        doc.flags.ignore_permissions = True
        doc.flags.no_smtp_test = not test_connection
        if exists:
            doc.save(ignore_permissions=True)
        else:
            doc.insert(ignore_permissions=True)

        status = "updated" if exists else "created"
        summary[label] = {"status": status, "email_id": email_id}
        print(f"    -> {status}")

    except Exception as exc:  # noqa: BLE001
        print(f"  [ERROR]  {label}: {exc}")
        summary["errors"].append({"label": label, "error": str(exc)})
        summary[label] = {"status": "error", "error": str(exc)}


def run(
    dry_run: bool = False,
    test_connection: bool = False,
    skip_incoming: bool = False,
    skip_notification: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    import frappe  # lazy

    summary: dict[str, Any] = {
        "dry_run": dry_run,
        "test_connection": test_connection,
        "outgoing": None,
        "incoming": None,
        "notification": None,
        "errors": [],
    }

    print("=" * 64)
    print("  Delta Helpdesk — Email Account Bootstrap")
    print(f"  dry_run={dry_run}  force={force}  test_connection={test_connection}")
    print("=" * 64)

    # Outgoing
    print("\n--- Outgoing (SMTP) ---")
    outgoing = _build_outgoing_config()
    _log_config(dict(outgoing))
    outgoing_required = ["smtp_server", "login_id", "password"]
    _upsert_account(
        frappe, outgoing, outgoing_required, dry_run, force, test_connection, summary
    )

    # Incoming
    if not skip_incoming:
        print("\n--- Incoming (IMAP → HD Ticket) ---")
        incoming = _build_incoming_config()
        _log_config(dict(incoming))
        incoming_required = ["email_server", "login_id", "password"]
        _upsert_account(
            frappe, incoming, incoming_required, dry_run, force, test_connection, summary
        )
    else:
        print("\n--- Incoming: SKIPPED (skip_incoming=True) ---")
        summary["incoming"] = {"status": "skipped-by-flag"}

    # Notification (optional, default skipped)
    if not skip_notification:
        print("\n--- Notification (optional SMTP) ---")
        # Rebuild outgoing to get password back (pop in _upsert_account removed it)
        notif = _build_notification_config(_build_outgoing_config())
        _log_config(dict(notif))
        notif_required = ["smtp_server", "login_id", "password"]
        _upsert_account(
            frappe, notif, notif_required, dry_run, force, test_connection, summary
        )
    else:
        print("\n--- Notification: SKIPPED (skip_notification=True) ---")
        summary["notification"] = {"status": "skipped-by-flag"}

    if not dry_run:
        frappe.db.commit()

    print("\n--- Summary ---")
    for key in ("outgoing", "incoming", "notification"):
        print(f"  {key}: {summary.get(key)}")
    if summary["errors"]:
        print(f"  errors: {len(summary['errors'])}")
        for err in summary["errors"]:
            print(f"    - {err}")
    print("=" * 64)

    return summary


def execute(**kwargs: Any) -> dict[str, Any]:
    dry_run = bool(kwargs.get("dry_run", "--dry-run" in sys.argv))
    force = bool(kwargs.get("force", "--force" in sys.argv))
    test_connection = bool(kwargs.get("test_connection", "--test-connection" in sys.argv))
    skip_incoming = bool(kwargs.get("skip_incoming", "--skip-incoming" in sys.argv))
    skip_notification = kwargs.get("skip_notification", "--include-notification" not in sys.argv)
    return run(
        dry_run=dry_run,
        test_connection=test_connection,
        skip_incoming=skip_incoming,
        skip_notification=bool(skip_notification),
        force=force,
    )


if __name__ == "__main__":
    result = execute()
    sys.exit(0 if not result.get("errors") else 1)
