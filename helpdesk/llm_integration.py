"""
LLM Integration for Frappe Helpdesk
1. Email Auto-Parse: Incoming emails parsed by LLM to auto-fill ticket fields
2. Weekly Digest: Scheduled LLM-generated summary of ticket activity

Uses Google Gemini API. API key must be set in site_config.json:
  {"gemini_api_key": "your-key-here"}
Or as environment variable: GEMINI_API_KEY
"""

import json
import os
import time
import frappe
from frappe.utils import nowdate, add_days, now_datetime
from markupsafe import escape as html_escape
import requests

try:
    from helpdesk.llm_logger import log_operation, get_settings, check_budget
except ImportError:
    def log_operation(*args, **kwargs): pass
    def get_settings(): return None
    def check_budget(): return True


GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

VALID_PRIORITIES = frozenset({"Low", "Medium", "High", "Urgent"})


def strip_code_fences(text: str) -> str:
    """Remove markdown code fences (```json ... ```) from LLM output.

    Many LLM responses wrap JSON/HTML in code fences even when instructed
    not to. This helper strips them so callers don't repeat the same logic.
    """
    stripped = text.strip()
    if stripped.startswith("```"):
        # Remove first line (```json or ```) and trailing ```
        stripped = stripped.split("\n", 1)[1] if "\n" in stripped else stripped[3:]
        stripped = stripped.rsplit("```", 1)[0]
    return stripped.strip()


def parse_llm_json(text: str) -> dict | list | None:
    """Parse JSON from LLM output, stripping code fences first.

    Returns parsed JSON (dict or list) or None on parse failure.
    """
    if not text:
        return None
    try:
        return json.loads(strip_code_fences(text))
    except (json.JSONDecodeError, ValueError):
        return None


def get_api_key():
    """Get Gemini API key from settings, site config, or environment."""
    settings = get_settings()
    if settings and settings.get("gemini_api_key"):
        try:
            return settings.get_password("gemini_api_key")
        except Exception:
            pass
    return frappe.conf.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY")


def get_model():
    """Get configured Gemini model."""
    settings = get_settings()
    if settings and settings.gemini_model:
        return settings.gemini_model
    return GEMINI_MODEL


_MAX_RETRIES = 1  # retry once on transient errors
_RETRY_DELAY = 2  # seconds
_DEFAULT_COMPANY = "TemizEl Kimya"


def get_company_name() -> str:
    """Get company name from HD AI Settings, falling back to default."""
    settings = get_settings()
    if settings and getattr(settings, "company_name", None):
        return settings.company_name
    return _DEFAULT_COMPANY


def call_gemini(prompt: str, temperature: float = 0.2,
                operation: str = "other", ticket: str | None = None) -> str | None:
    """Call Gemini API and return text response. Logs all operations.

    Retries once on transient errors (timeout, 429 rate limit, 5xx server errors).
    Non-retryable errors (4xx except 429) fail immediately.
    """
    if not check_budget():
        log_operation(operation, "Error", prompt=prompt, error="Aylik butce asildi", ticket=ticket)
        return None

    api_key = get_api_key()
    if not api_key:
        log_operation(operation, "Error", prompt=prompt, error="API key yapilandirilmamis", ticket=ticket)
        return None

    model = get_model()
    url = GEMINI_URL.format(model=model, key=api_key)
    settings = get_settings()
    max_tokens = (settings.max_tokens if settings else 4096) or 4096

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }

    last_error = None
    for attempt in range(_MAX_RETRIES + 1):
        start = time.time()
        try:
            timeout = 30 if attempt == 0 else 60  # longer timeout on retry
            resp = requests.post(url, json=payload, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            duration_ms = int((time.time() - start) * 1000)

            # Extract real token counts from Gemini usageMetadata
            usage = data.get("usageMetadata", {})
            input_tokens = usage.get("promptTokenCount")
            output_tokens = usage.get("candidatesTokenCount")

            log_operation(operation, "Success", prompt=prompt, response=text,
                          duration_ms=duration_ms, ticket=ticket,
                          input_tokens=input_tokens, output_tokens=output_tokens)
            return text

        except requests.exceptions.Timeout as e:
            last_error = f"Timeout (attempt {attempt + 1}): {e}"
        except requests.exceptions.HTTPError as e:
            status_code = e.response.status_code if e.response is not None else 0
            if status_code == 429:
                last_error = f"Rate limited (429, attempt {attempt + 1})"
            elif status_code >= 500:
                last_error = f"Server error ({status_code}, attempt {attempt + 1})"
            else:
                # Client error (4xx except 429) — don't retry
                duration_ms = int((time.time() - start) * 1000)
                log_operation(operation, "Error", prompt=prompt,
                              error=f"HTTP {status_code}: {str(e)[:150]}",
                              duration_ms=duration_ms, ticket=ticket)
                return None
        except Exception as e:
            # Unexpected error — don't retry
            duration_ms = int((time.time() - start) * 1000)
            log_operation(operation, "Error", prompt=prompt,
                          error=str(e)[:200],
                          duration_ms=duration_ms, ticket=ticket)
            return None

        # Wait before retry (only for retryable errors)
        if attempt < _MAX_RETRIES:
            time.sleep(_RETRY_DELAY * (attempt + 1))

    # All retries exhausted
    duration_ms = int((time.time() - start) * 1000)
    log_operation(operation, "Error", prompt=prompt,
                  error=last_error[:200] if last_error else "Max retries exceeded",
                  duration_ms=duration_ms, ticket=ticket)
    return None


# =============================================================================
# 1. EMAIL AUTO-PARSE
# =============================================================================

TICKET_TYPES = [
    "Product Quality", "Product Performance", "Packaging Defect",
    "Labeling Error", "Safety / Medical", "Foreign Object",
    "Odor / Color", "Shipping Damage", "Missing Items", "Other",
    "Urun Sikayeti", "Siparis Sorunu", "Teslimat Gecikmesi",
    "Fatura Hatasi", "Teknik Bilgi Talebi", "Yeni Urun Talebi",
    "Kalite Raporu Talebi", "Sertifika Talebi", "IT Erisim Talebi",
    "Sistem Hatasi", "Iade Talebi", "Numune Talebi",
]

PARSE_PROMPT = """You are a complaint intake assistant for a cosmetics/soap manufacturing company ({company_name}).
Parse the following customer email and extract structured data. Return ONLY valid JSON, no other text.

Email content:
---
{email_body}
---

Extract these fields (use null if not found):
{{
  "complainant_name": "Full name of the person complaining",
  "complainant_email": "Email address",
  "complainant_phone": "Phone number",
  "company_name": "Company/organization name if B2B",
  "product_name": "Product mentioned",
  "item_code": "Product code/SKU if mentioned",
  "batch_number": "Batch/lot/party number",
  "production_code": "Production code (PRX format) if mentioned",
  "unit_upc": "Unit UPC barcode if mentioned",
  "brand": "One of: Great Scents, PowerHouse, Home Select, Lucky Super Soft, Personal Care, Shea Solutions, Clarisse, Baby Love, Other. Infer from product name if not explicitly stated.",
  "complaint_type": "One of: {ticket_types}",
  "source": "One of: Consumer, B2B Customer. Default to Consumer unless company name is present.",
  "priority": "One of: Low, Medium, High, Urgent",
  "summary": "One-line summary of the complaint (max 100 chars)",
  "details": "Full complaint details extracted from the email",
  "quantity_affected": "Number of affected items if mentioned",
  "retailer": "Retailer/store name if mentioned"
}}

Rules:
- For priority: Safety/Medical = Urgent, Quality/Defect = High, Info request = Low, others = Medium
- If the email is in Turkish, still extract correctly but keep field values in the original language
- Return ONLY the JSON object, no markdown formatting
"""


def _sanitize_str(val, max_len=200):
    """Sanitize a string value from LLM output."""
    if not val or not isinstance(val, str):
        return ""
    return str(val)[:max_len].strip()


import re

_PHONE_RE = re.compile(r"\d")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _is_valid_phone(val: str) -> bool:
    """Check if LLM-extracted phone has at least 7 digits."""
    return len(_PHONE_RE.findall(val)) >= 7


def _is_valid_email(val: str) -> bool:
    """Basic email format validation for LLM-extracted values."""
    return bool(_EMAIL_RE.match(val))


def parse_email_with_llm(email_body, sender=None, ticket=None):
    """Parse an email body using LLM and return structured data."""
    prompt = PARSE_PROMPT.format(
        email_body=email_body[:3000],
        ticket_types=", ".join(TICKET_TYPES),
        company_name=get_company_name(),
    )

    response = call_gemini(prompt, temperature=0.1, operation="email_parse", ticket=ticket)
    if not response:
        return None

    parsed = parse_llm_json(response)
    if parsed is None:
        frappe.log_error(f"JSON parse error: {response[:200]}", "LLM Parse")
    return parsed


def auto_fill_ticket_from_email(doc, method=None):
    """Hook: After HD Ticket is created, enqueue LLM parsing as background job.
    Only processes email-sourced tickets with sufficient description.
    """
    settings = get_settings()
    if settings and not settings.enable_email_parse:
        return
    if not doc.description:
        return
    if doc.get("via_customer_portal"):
        return

    email_body = frappe.utils.strip_html(doc.description)
    if len(email_body) < 30:
        return

    frappe.enqueue(
        "helpdesk.llm_integration._process_ticket_with_llm",
        ticket_name=doc.name,
        queue="long",
        timeout=60,
        now=frappe.flags.in_test,
        deduplicate=True,
    )


def _process_ticket_with_llm(ticket_name):
    """Background job: Parse ticket description with LLM and update fields."""
    doc = frappe.get_doc("HD Ticket", ticket_name)
    email_body = frappe.utils.strip_html(doc.description)

    parsed = parse_email_with_llm(email_body, sender=doc.raised_by)
    if not parsed:
        return

    # Update ticket fields with validated LLM output
    updates = {}

    complaint_type = _sanitize_str(parsed.get("complaint_type"), 100)
    if complaint_type and frappe.db.exists("HD Ticket Type", complaint_type):
        updates["ticket_type"] = complaint_type

    priority = parsed.get("priority")
    if priority in VALID_PRIORITIES:
        updates["priority"] = priority

    # Brand matching (PRD Section A)
    brand = _sanitize_str(parsed.get("brand"), 100)
    if brand and frappe.db.exists("HD Brand", brand):
        updates["custom_brand"] = brand

    # Source (Consumer vs B2B)
    source = parsed.get("source")
    if source in ("Consumer", "B2B Customer"):
        updates["custom_source"] = source

    # Complainant info
    complainant_name = _sanitize_str(parsed.get("complainant_name"), 140)
    if complainant_name:
        updates["custom_complainant_name"] = complainant_name

    complainant_phone = _sanitize_str(parsed.get("complainant_phone"), 20)
    if complainant_phone and _is_valid_phone(complainant_phone):
        updates["custom_complainant_phone"] = complainant_phone

    complainant_email = _sanitize_str(parsed.get("complainant_email"), 140)
    if complainant_email and _is_valid_email(complainant_email):
        updates["custom_complainant_email"] = complainant_email

    # Product tracking
    retailer = _sanitize_str(parsed.get("retailer"), 200)
    if retailer:
        updates["custom_retailer"] = retailer

    unit_upc = _sanitize_str(parsed.get("unit_upc"), 50)
    if unit_upc:
        updates["custom_unit_upc"] = unit_upc

    production_code = _sanitize_str(parsed.get("production_code"), 50)
    if production_code:
        updates["custom_production_code"] = production_code

    # Auto-detect form of contact for email-sourced tickets
    if not doc.get("custom_form_of_contact"):
        updates["custom_form_of_contact"] = "Email"

    if updates:
        doc.db_set(updates, update_modified=False)

    # Trigger safety alert if LLM classified as Safety/Medical
    # (before_save hook won't fire for db_set, so we handle it here)
    if updates.get("ticket_type") == "Safety/Medical":
        frappe.enqueue(
            "helpdesk.complaint_notifications.send_safety_alert",
            ticket_name=ticket_name,
            queue="short",
            timeout=30,
            at_front=True,
            deduplicate=True,
        )

    # Build comment with HTML-escaped LLM values
    field_map = [
        ("complainant_name", "Sikayetci"),
        ("company_name", "Firma"),
        ("product_name", "Urun"),
        ("batch_number", "Parti"),
        ("quantity_affected", "Etkilenen"),
        ("retailer", "Perakendeci"),
        ("complaint_type", "Tip"),
    ]

    summary_parts = []
    for field_key, label in field_map:
        val = parsed.get(field_key)
        if val:
            summary_parts.append(f"{label}: {html_escape(_sanitize_str(val))}")

    if summary_parts:
        comment_html = (
            "<p><b>LLM Otomatik Analiz (Gemini)</b></p>"
            "<ul>" +
            "".join(f"<li>{s}</li>" for s in summary_parts) +
            "</ul>"
        )
        summary = parsed.get("summary")
        if summary:
            comment_html += f"<p><b>Ozet:</b> {html_escape(_sanitize_str(summary, 150))}</p>"

        comment = frappe.get_doc({
            "doctype": "HD Ticket Comment",
            "reference_ticket": ticket_name,
            "content": comment_html,
            "commented_by": "Administrator",
        })
        comment.flags.ignore_permissions = True
        comment.insert(ignore_if_duplicate=True)

    frappe.logger("llm").info(f"Ticket #{ticket_name} LLM parse OK")

    # Notify frontend that AI parsing is complete (no PII in payload)
    from helpdesk.utils import get_doc_room
    frappe.publish_realtime(
        "ticket_ai_parsed",
        {"ticket": ticket_name, "fields_updated": list(updates.keys())},
        room=get_doc_room("HD Ticket", ticket_name),
        after_commit=True,
    )


# =============================================================================
# 2. WEEKLY DIGEST REPORT
# =============================================================================

DIGEST_PROMPT = """You are an analyst for {company_name}.
Analyze the following helpdesk ticket data from the past 7 days and generate a management summary report in Turkish.

Ticket Data (JSON):
{ticket_data}

Generate a report with these sections:
1. HAFTALIK OZET: Total new tickets, resolved, still open
2. MARKA BAZLI DAGILIM: Complaints per brand (use the brand_breakdown data)
3. KATEGORI DAGILIMI: Breakdown by ticket type
4. ONCELIK DAGILIMI: How many Low/Medium/High/Urgent
5. MUSTERI BAZLI: Which customers had the most tickets
6. DIKKAT GEREKTIREN KONULAR: Any patterns, recurring issues, Safety/Medical items, brands with increasing complaints
7. ONERILER: 2-3 actionable recommendations based on the data

Format the report in clean HTML with tables where appropriate.
Keep it concise but insightful. Write everything in Turkish.
"""


def generate_weekly_digest():
    """Scheduled job: Generate weekly LLM digest of helpdesk activity."""
    end_date = nowdate()
    start_date = add_days(end_date, -7)

    tickets = frappe.get_all(
        "HD Ticket",
        filters={"creation": [">=", start_date]},
        fields=[
            "name", "subject", "ticket_type", "priority", "status",
            "customer", "creation", "resolution_date", "custom_brand",
        ],
        order_by="creation desc",
        limit=200,
    )

    if not tickets:
        frappe.logger("llm").info("Haftalik digest: Bu hafta yeni ticket yok.")
        return

    open_this_week = sum(1 for t in tickets if t.status != "Resolved")
    resolved_this_week = sum(1 for t in tickets if t.status == "Resolved")

    # Brand breakdown for the digest
    brand_breakdown: dict[str, int] = {}
    for t in tickets:
        b = t.custom_brand or "Belirsiz"
        brand_breakdown[b] = brand_breakdown.get(b, 0) + 1

    ticket_data = {
        "period": f"{start_date} - {end_date}",
        "total_new": len(tickets),
        "open_this_week": open_this_week,
        "resolved_this_week": resolved_this_week,
        "brand_breakdown": brand_breakdown,
        "tickets": [
            {
                "id": t.name,
                "subject": t.subject[:100],
                "type": t.ticket_type or "Belirsiz",
                "brand": t.custom_brand or "Belirsiz",
                "priority": t.priority or "Medium",
                "status": t.status,
                "customer": t.customer or "Dahili",
                "date": str(t.creation),
            }
            for t in tickets
        ],
    }

    company_name = get_company_name()
    prompt = DIGEST_PROMPT.format(
        ticket_data=json.dumps(ticket_data, ensure_ascii=False, indent=2),
        company_name=company_name,
    )
    report_html = call_gemini(prompt, temperature=0.3)

    if not report_html:
        frappe.log_error("Haftalik digest olusturulamadi", "LLM Digest")
        return

    report_html = strip_code_fences(report_html)

    full_html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto;">
        <h2 style="color: #1e40af;">{html_escape(company_name)} - Haftalik Helpdesk Raporu</h2>
        <p style="color: #64748b;">Donem: {html_escape(start_date)} - {html_escape(end_date)} | Olusturma: {html_escape(str(now_datetime()))}</p>
        <hr style="border: 1px solid #e2e8f0;">
        {report_html}
        <hr style="border: 1px solid #e2e8f0;">
        <p style="color: #94a3b8; font-size: 12px;">
            Bu rapor LLM (Gemini) tarafindan otomatik olusturulmustur.
            Veriler Frappe Helpdesk sisteminden alinmistir.
        </p>
    </div>
    """

    recipients = get_digest_recipients()
    if not recipients:
        frappe.log_error("Digest alicisi bulunamadi", "LLM Digest")
        return full_html

    frappe.sendmail(
        recipients=recipients,
        subject=f"Haftalik Helpdesk Raporu ({start_date} - {end_date})",
        message=full_html,
    )

    frappe.logger("llm").info(f"Haftalik digest gonderildi: {len(tickets)} ticket")
    return full_html


def get_digest_recipients():
    """Get digest email recipients from System Manager users."""
    admins = frappe.get_all(
        "Has Role",
        filters={"role": "System Manager", "parenttype": "User"},
        fields=["parent"],
        limit=10,
    )
    return [a.parent for a in admins if a.parent != "Administrator"]


# =============================================================================
# 3. MANUAL TRIGGERS (for testing)
# =============================================================================

@frappe.whitelist()
def test_email_parse(ticket_name):
    """Test LLM email parse on an existing ticket."""
    doc = frappe.get_doc("HD Ticket", ticket_name)
    email_body = frappe.utils.strip_html(doc.description)
    return parse_email_with_llm(email_body, sender=doc.raised_by)


@frappe.whitelist(methods=["POST"])
def generate_digest_now():
    """Manually trigger weekly digest generation."""
    return generate_weekly_digest() or "Rapor olusturulamadi"


@frappe.whitelist(methods=["POST"])
def test_gemini_connection():
    """Test if Gemini API is working."""
    response = call_gemini("Say 'Gemini is working' in Turkish. Only respond with that phrase.")
    return {"status": "ok" if response else "error", "response": response}
