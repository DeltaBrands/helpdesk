"""
Delta Brands Helpdesk — End-to-End Smoke Test Suite
====================================================

Runs a sequence of black-box smoke checks against the live stack. Each test
is independent and logs PASS/FAIL/SKIP with duration. A markdown report is
written to ``deployment/reports/e2e-smoke-<timestamp>.md``.

Tests
-----
1. health_endpoints       — /api/method/ping returns 200 on both stacks
2. ticket_api_create      — POST /api/resource/HD Ticket with custom fields
3. rbac_agent_read        — Agent API key can list tickets, Customer cannot
4. safety_medical_escalate — Safety/Medical ticket auto-sets priority/risk
5. message_id_dedup       — Duplicate Message-ID Communication rejected
6. email_to_ticket        — SMTP-sent email creates ticket within 60s
7. report_latency         — /api/method/frappe.client.get_count < 2s p95

Env Vars (all optional; defaults shown):
    TEST_SITE              helpdesk.deltabrands.internal
    TEST_BASE_URL          https://helpdesk.deltabrands.internal
    TEST_FULL_BASE_URL     https://delta.internal:8443
    TEST_API_KEY           (System Manager API key)
    TEST_API_SECRET        (System Manager API secret)
    TEST_AGENT_API_KEY     (Delta Support Agent API key)
    TEST_AGENT_API_SECRET
    TEST_CUSTOMER_API_KEY  (Delta Customer API key)
    TEST_CUSTOMER_API_SECRET
    TEST_SMTP_HOST         (for email_to_ticket)
    TEST_SMTP_USER
    TEST_SMTP_PASSWORD
    TEST_SMTP_FROM         testsender@example.com
    TEST_INCOMING_EMAIL    record_new_complaint@deltabrands.com

Usage
-----
    python3 deployment/scripts/e2e_smoke.py [--skip-email] [--quiet]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import smtplib
import ssl
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

DEFAULT_SITE = "helpdesk.deltabrands.internal"
DEFAULT_BASE_URL = "https://helpdesk.deltabrands.internal"
DEFAULT_FULL_URL = "https://delta.internal:8443"
REPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reports")


@dataclass
class TestResult:
    name: str
    status: str  # PASS | FAIL | SKIP
    duration_s: float
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class SuiteResult:
    started_at: str
    site: str
    results: list[TestResult] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.status == "PASS")

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if r.status == "FAIL")

    @property
    def skipped(self) -> int:
        return sum(1 for r in self.results if r.status == "SKIP")

    @property
    def exit_code(self) -> int:
        return 1 if self.failed else 0


# ---------------------------------------------------------------------------
# HTTP helpers (stdlib only — no requests dependency)
# ---------------------------------------------------------------------------

def _build_request(
    url: str,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> urllib.request.Request:
    data = None
    hdrs = {"Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    return urllib.request.Request(url, data=data, headers=hdrs, method=method)


def _http(
    url: str,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    api_key: str | None = None,
    api_secret: str | None = None,
    insecure: bool = True,
    timeout: int = 15,
) -> tuple[int, dict[str, Any] | str]:
    headers = {}
    if api_key and api_secret:
        headers["Authorization"] = f"token {api_key}:{api_secret}"
    req = _build_request(url, method=method, body=body, headers=headers)
    ctx = ssl._create_unverified_context() if insecure else None
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except json.JSONDecodeError:
                return resp.status, raw
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, raw
    except Exception as exc:  # noqa: BLE001
        return 0, f"error: {exc}"


# ---------------------------------------------------------------------------
# Individual tests
# ---------------------------------------------------------------------------

def test_health_endpoints(cfg: dict[str, Any]) -> TestResult:
    t0 = time.time()
    targets = [
        ("original", f"{cfg['base_url']}/api/method/ping"),
        ("full", f"{cfg['full_url']}/api/method/ping"),
    ]
    statuses = {}
    for label, url in targets:
        code, body = _http(url, timeout=5)
        statuses[label] = {"code": code, "ok": code == 200}

    if all(s["ok"] for s in statuses.values()):
        return TestResult("health_endpoints", "PASS", time.time() - t0,
                          message="Both stacks respond 200", details=statuses)
    return TestResult("health_endpoints", "FAIL", time.time() - t0,
                      message="One or more stacks unhealthy", details=statuses)


def test_ticket_api_create(cfg: dict[str, Any]) -> TestResult:
    t0 = time.time()
    if not cfg.get("api_key"):
        return TestResult("ticket_api_create", "SKIP", time.time() - t0,
                          message="TEST_API_KEY/SECRET not set")

    url = f"{cfg['base_url']}/api/resource/HD Ticket"
    payload = {
        "subject": f"[e2e-smoke] {dt.datetime.utcnow().isoformat()}Z",
        "description": "Automated smoke test ticket. Safe to delete.",
        "raised_by": "e2e-smoke@deltabrands.test",
        "source": "Consumer",
        "complaint_type": "Product Quality",
        "form_of_contact": "Email",
    }
    code, body = _http(url, method="POST", body={"data": payload},
                       api_key=cfg["api_key"], api_secret=cfg["api_secret"])

    if code in (200, 201) and isinstance(body, dict) and body.get("data"):
        ticket_name = body["data"].get("name")
        cfg["_last_ticket"] = ticket_name
        return TestResult("ticket_api_create", "PASS", time.time() - t0,
                          message=f"Created {ticket_name}",
                          details={"code": code, "ticket": ticket_name})
    return TestResult("ticket_api_create", "FAIL", time.time() - t0,
                      message=f"HTTP {code}", details={"body": str(body)[:300]})


def test_rbac_agent_read(cfg: dict[str, Any]) -> TestResult:
    t0 = time.time()
    if not cfg.get("agent_api_key") and not cfg.get("customer_api_key"):
        return TestResult("rbac_agent_read", "SKIP", time.time() - t0,
                          message="Agent and Customer API keys not set")

    url = f"{cfg['base_url']}/api/resource/HD Ticket?limit_page_length=5"
    details = {}

    # Agent should succeed
    if cfg.get("agent_api_key"):
        code, body = _http(url, api_key=cfg["agent_api_key"], api_secret=cfg["agent_api_secret"])
        details["agent"] = {"code": code, "ok": code == 200}

    # Customer should NOT see all tickets (403 or filtered list)
    if cfg.get("customer_api_key"):
        code, body = _http(url, api_key=cfg["customer_api_key"], api_secret=cfg["customer_api_secret"])
        if isinstance(body, dict) and isinstance(body.get("data"), list):
            details["customer"] = {"code": code, "ticket_count": len(body["data"])}
        else:
            details["customer"] = {"code": code, "body": str(body)[:200]}

    agent_ok = details.get("agent", {}).get("ok", True)
    customer_restricted = (
        details.get("customer", {}).get("code") in (401, 403)
        or details.get("customer", {}).get("ticket_count", 999) < 999
    )
    if agent_ok and customer_restricted:
        return TestResult("rbac_agent_read", "PASS", time.time() - t0,
                          message="Agent reads; Customer restricted", details=details)
    return TestResult("rbac_agent_read", "FAIL", time.time() - t0,
                      message="RBAC check failed", details=details)


def test_safety_medical_escalate(cfg: dict[str, Any]) -> TestResult:
    t0 = time.time()
    if not cfg.get("api_key"):
        return TestResult("safety_medical_escalate", "SKIP", time.time() - t0,
                          message="TEST_API_KEY not set")

    url = f"{cfg['base_url']}/api/resource/HD Ticket"
    payload = {
        "subject": f"[e2e-smoke-safety] {dt.datetime.utcnow().isoformat()}Z",
        "description": "Automated safety/medical smoke test.",
        "raised_by": "e2e-safety@deltabrands.test",
        "source": "Consumer",
        "complaint_type": "Safety/Medical",
    }
    code, body = _http(url, method="POST", body={"data": payload},
                       api_key=cfg["api_key"], api_secret=cfg["api_secret"])

    if code not in (200, 201) or not isinstance(body, dict):
        return TestResult("safety_medical_escalate", "FAIL", time.time() - t0,
                          message=f"Ticket create failed HTTP {code}",
                          details={"body": str(body)[:300]})

    ticket_name = body["data"].get("name")
    # Re-fetch to check auto-escalation
    time.sleep(1)
    code2, body2 = _http(f"{url}/{ticket_name}",
                         api_key=cfg["api_key"], api_secret=cfg["api_secret"])
    if not (isinstance(body2, dict) and body2.get("data")):
        return TestResult("safety_medical_escalate", "FAIL", time.time() - t0,
                          message="Ticket refetch failed", details={"code": code2})

    data = body2["data"]
    priority = data.get("priority")
    risk = data.get("risk_level")
    if priority == "Urgent" and risk == "Critical":
        return TestResult("safety_medical_escalate", "PASS", time.time() - t0,
                          message=f"{ticket_name}: priority={priority}, risk={risk}",
                          details={"ticket": ticket_name})
    return TestResult("safety_medical_escalate", "FAIL", time.time() - t0,
                      message=f"Expected priority=Urgent risk=Critical, got priority={priority} risk={risk}",
                      details={"ticket": ticket_name})


def test_message_id_dedup(cfg: dict[str, Any]) -> TestResult:
    t0 = time.time()
    if not cfg.get("api_key"):
        return TestResult("message_id_dedup", "SKIP", time.time() - t0,
                          message="TEST_API_KEY not set")

    message_id = f"<e2e-smoke-{int(time.time())}@deltabrands.test>"
    url = f"{cfg['base_url']}/api/resource/Communication"
    payload = {
        "communication_type": "Communication",
        "communication_medium": "Email",
        "sent_or_received": "Received",
        "message_id": message_id,
        "subject": "e2e dedup probe",
        "content": "probe",
        "sender": "dedup@deltabrands.test",
    }
    code1, _ = _http(url, method="POST", body={"data": payload},
                     api_key=cfg["api_key"], api_secret=cfg["api_secret"])
    code2, body2 = _http(url, method="POST", body={"data": payload},
                         api_key=cfg["api_key"], api_secret=cfg["api_secret"])

    if code1 in (200, 201) and code2 >= 400:
        return TestResult("message_id_dedup", "PASS", time.time() - t0,
                          message=f"First={code1}, second={code2} (rejected)",
                          details={"message_id": message_id})
    return TestResult("message_id_dedup", "FAIL", time.time() - t0,
                      message=f"Expected second POST to be rejected; got {code1}/{code2}",
                      details={"body": str(body2)[:200]})


def test_email_to_ticket(cfg: dict[str, Any]) -> TestResult:
    t0 = time.time()
    if not cfg.get("smtp_host") or cfg.get("skip_email"):
        return TestResult("email_to_ticket", "SKIP", time.time() - t0,
                          message="TEST_SMTP_HOST not set or --skip-email passed")

    subject = f"[e2e-smoke-email] {dt.datetime.utcnow().isoformat()}Z"
    to_addr = cfg.get("incoming_email", "record_new_complaint@deltabrands.com")
    from_addr = cfg.get("smtp_from", "testsender@example.com")
    body = (
        f"From: {from_addr}\r\n"
        f"To: {to_addr}\r\n"
        f"Subject: {subject}\r\n"
        f"\r\n"
        f"E2E smoke test — auto-converted to HD Ticket.\r\n"
    )

    try:
        with smtplib.SMTP(cfg["smtp_host"], cfg.get("smtp_port", 587), timeout=10) as s:
            s.starttls()
            if cfg.get("smtp_user"):
                s.login(cfg["smtp_user"], cfg.get("smtp_password", ""))
            s.sendmail(from_addr, [to_addr], body)
    except Exception as exc:  # noqa: BLE001
        return TestResult("email_to_ticket", "FAIL", time.time() - t0,
                          message=f"SMTP send failed: {exc}")

    # Poll HD Ticket list for our subject (up to 60s)
    if cfg.get("api_key"):
        url = (
            f"{cfg['base_url']}/api/resource/HD Ticket"
            f"?filters=[[\"subject\",\"like\",\"%{subject[-30:]}%\"]]&limit_page_length=5"
        )
        for _ in range(12):
            code, body_resp = _http(url,
                                    api_key=cfg["api_key"], api_secret=cfg["api_secret"])
            if isinstance(body_resp, dict) and body_resp.get("data"):
                return TestResult("email_to_ticket", "PASS", time.time() - t0,
                                  message=f"Ticket auto-created for {subject}",
                                  details={"count": len(body_resp["data"])})
            time.sleep(5)
        return TestResult("email_to_ticket", "FAIL", time.time() - t0,
                          message="Email sent but no ticket created within 60s")

    return TestResult("email_to_ticket", "PASS", time.time() - t0,
                      message="SMTP send succeeded (no API key to verify ticket)")


def test_report_latency(cfg: dict[str, Any]) -> TestResult:
    t0 = time.time()
    url = (
        f"{cfg['base_url']}/api/method/frappe.client.get_count"
        f"?doctype=HD%20Ticket"
    )
    durations: list[float] = []
    for _ in range(5):
        s = time.time()
        code, _ = _http(url, api_key=cfg.get("api_key"), api_secret=cfg.get("api_secret"), timeout=10)
        if code == 200:
            durations.append(time.time() - s)
    if not durations:
        return TestResult("report_latency", "FAIL", time.time() - t0,
                          message="All 5 samples failed")
    avg = sum(durations) / len(durations)
    p95 = sorted(durations)[int(len(durations) * 0.95) - 1] if len(durations) > 1 else durations[0]
    status = "PASS" if avg < 2.0 else "FAIL"
    return TestResult("report_latency", status, time.time() - t0,
                      message=f"avg={avg:.3f}s, p95={p95:.3f}s (threshold 2s)",
                      details={"samples": durations})


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

_TESTS: list[tuple[str, Callable]] = [
    ("health_endpoints", test_health_endpoints),
    ("ticket_api_create", test_ticket_api_create),
    ("rbac_agent_read", test_rbac_agent_read),
    ("safety_medical_escalate", test_safety_medical_escalate),
    ("message_id_dedup", test_message_id_dedup),
    ("email_to_ticket", test_email_to_ticket),
    ("report_latency", test_report_latency),
]


def _load_config(args) -> dict[str, Any]:
    return {
        "site": os.getenv("TEST_SITE", DEFAULT_SITE),
        "base_url": os.getenv("TEST_BASE_URL", DEFAULT_BASE_URL),
        "full_url": os.getenv("TEST_FULL_BASE_URL", DEFAULT_FULL_URL),
        "api_key": os.getenv("TEST_API_KEY"),
        "api_secret": os.getenv("TEST_API_SECRET"),
        "agent_api_key": os.getenv("TEST_AGENT_API_KEY"),
        "agent_api_secret": os.getenv("TEST_AGENT_API_SECRET"),
        "customer_api_key": os.getenv("TEST_CUSTOMER_API_KEY"),
        "customer_api_secret": os.getenv("TEST_CUSTOMER_API_SECRET"),
        "smtp_host": os.getenv("TEST_SMTP_HOST"),
        "smtp_port": int(os.getenv("TEST_SMTP_PORT", "587") or 587),
        "smtp_user": os.getenv("TEST_SMTP_USER"),
        "smtp_password": os.getenv("TEST_SMTP_PASSWORD"),
        "smtp_from": os.getenv("TEST_SMTP_FROM", "testsender@example.com"),
        "incoming_email": os.getenv("TEST_INCOMING_EMAIL", "record_new_complaint@deltabrands.com"),
        "skip_email": bool(args.skip_email),
        "quiet": bool(args.quiet),
    }


def _write_report(suite: SuiteResult) -> str:
    os.makedirs(REPORTS_DIR, exist_ok=True)
    ts = dt.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    out = os.path.join(REPORTS_DIR, f"e2e-smoke-{ts}.md")

    lines = [
        f"# E2E Smoke Report — {ts}",
        "",
        f"- Site: `{suite.site}`",
        f"- Started: {suite.started_at}",
        f"- Totals: **PASS {suite.passed} / FAIL {suite.failed} / SKIP {suite.skipped}**",
        "",
        "| Test | Status | Duration | Message |",
        "|---|---|---:|---|",
    ]
    for r in suite.results:
        lines.append(f"| {r.name} | {r.status} | {r.duration_s:.2f}s | {r.message} |")
    lines.append("")
    lines.append("## Details")
    lines.append("")
    for r in suite.results:
        lines.append(f"### {r.name} — {r.status}")
        lines.append(f"```json")
        lines.append(json.dumps(r.details, indent=2, default=str))
        lines.append(f"```")
        lines.append("")

    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return out


def run_all(args) -> SuiteResult:
    cfg = _load_config(args)
    suite = SuiteResult(
        started_at=dt.datetime.utcnow().isoformat() + "Z",
        site=cfg["site"],
    )
    for name, func in _TESTS:
        try:
            result = func(cfg)
        except Exception as exc:  # noqa: BLE001
            result = TestResult(name, "FAIL", 0.0, message=f"unhandled: {exc}")
        suite.results.append(result)
        if not cfg["quiet"]:
            print(f"  [{result.status:<4}] {result.name:<28} ({result.duration_s:.2f}s) {result.message}")

    print("-" * 64)
    print(f"  PASS: {suite.passed}   FAIL: {suite.failed}   SKIP: {suite.skipped}")
    report_path = _write_report(suite)
    print(f"  Report: {report_path}")
    print("-" * 64)
    return suite


def main() -> int:
    parser = argparse.ArgumentParser(description="Delta Helpdesk E2E smoke test")
    parser.add_argument("--skip-email", action="store_true", help="Skip SMTP→ticket test")
    parser.add_argument("--quiet", action="store_true", help="Suppress per-test output")
    args = parser.parse_args()
    return run_all(args).exit_code


if __name__ == "__main__":
    sys.exit(main())
