"""
Advanced LLM Features for Frappe Helpdesk

3. Similar Ticket Finder - Find related past tickets
4. Root Cause Analysis Assistant - Pattern detection and CAPA suggestions
5. Auto KB Article Generator - Create articles from resolved tickets
6. Sentiment & Urgency Analysis - Analyze incoming ticket tone
7. Monthly Trend Report - Deeper analysis than weekly digest
8. Smart Ticket Router - Suggest best team/agent for a ticket
9. Repeat Complainant Detection - Auto-flag returning customers

Depends on helpdesk.llm_integration for call_gemini() and get_api_key()
"""

import json
import frappe
from frappe.utils import nowdate, add_days, add_months, now_datetime
from markupsafe import escape as html_escape
from helpdesk.llm_integration import call_gemini, _sanitize_str, strip_code_fences, parse_llm_json, get_company_name


# =============================================================================
# 3. SIMILAR TICKET FINDER
# =============================================================================

SIMILAR_PROMPT = """You are a helpdesk analyst. Given a new ticket, find the most relevant tickets from the history.

NEW TICKET:
Subject: {subject}
Description: {description}

HISTORICAL TICKETS (JSON):
{history}

Return a JSON array of the top 3-5 most similar tickets with relevance scores.
Format: [{{"id": "ticket_id", "subject": "subject", "relevance": 0.95, "reason": "why similar"}}]
Only include tickets with relevance >= 0.6. Return empty array if none match.
Return ONLY valid JSON array, no other text.
"""


@frappe.whitelist()
def find_similar_tickets(ticket_name):
    """Find tickets similar to the given one."""
    doc = frappe.get_doc("HD Ticket", ticket_name)
    description = frappe.utils.strip_html(doc.description or "")[:500]

    history = frappe.get_all(
        "HD Ticket",
        filters={"name": ["!=", ticket_name]},
        fields=["name", "subject", "ticket_type", "priority", "status", "customer"],
        order_by="creation desc",
        limit=100,
    )

    if not history:
        return []

    history_data = [
        {"id": t.name, "subject": t.subject[:80], "type": t.ticket_type or "", "customer": t.customer or ""}
        for t in history
    ]

    prompt = SIMILAR_PROMPT.format(
        subject=doc.subject[:100],
        description=description[:500],
        history=json.dumps(history_data, ensure_ascii=False)[:3000],
    )

    response = call_gemini(prompt, temperature=0.1, operation="similar_tickets", ticket=ticket_name)
    if not response:
        return []

    return parse_llm_json(response) or []


# =============================================================================
# 4. ROOT CAUSE ANALYSIS ASSISTANT
# =============================================================================

RCA_PROMPT = """You are a quality engineer at a cosmetics/soap manufacturing company ({company_name}).
Analyze this complaint and provide root cause analysis guidance.

TICKET:
Subject: {subject}
Description: {description}
Type: {ticket_type}
Customer: {customer}

SIMILAR PAST TICKETS:
{similar_tickets}

Provide analysis in Turkish as HTML:
1. OLASI KOK NEDENLER: List 3-5 possible root causes ranked by probability
2. ARASTIRMA ADIMLARI: What should be investigated (specific tests, records to check)
3. GECMIS ILISKI: Any pattern with similar past tickets
4. CAPA ONERISI: Corrective and preventive action suggestions

Keep it concise and actionable. Return only HTML content.
"""


@frappe.whitelist(methods=["POST"])
def suggest_root_cause(ticket_name):
    """Generate root cause analysis suggestions for a ticket."""
    doc = frappe.get_doc("HD Ticket", ticket_name)
    description = frappe.utils.strip_html(doc.description or "")[:1000]

    similar = find_similar_tickets(ticket_name)
    similar_text = json.dumps(similar[:5], ensure_ascii=False) if similar else "Benzer ticket bulunamadi"

    prompt = RCA_PROMPT.format(
        subject=doc.subject[:150],
        description=description,
        ticket_type=doc.ticket_type or "Belirsiz",
        customer=doc.customer or "Dahili",
        similar_tickets=similar_text,
        company_name=get_company_name(),
    )

    result = call_gemini(prompt, temperature=0.3, operation="root_cause", ticket=ticket_name)
    if not result:
        return {"error": "LLM yanit vermedi"}

    result = strip_code_fences(result)

    comment = frappe.get_doc({
        "doctype": "HD Ticket Comment",
        "reference_ticket": ticket_name,
        "content": f"<p><b>AI Kok Neden Analizi Onerisi</b></p>{result}",
        "commented_by": "Administrator",
    })
    comment.flags.ignore_permissions = True
    comment.insert(ignore_if_duplicate=True)
    frappe.db.commit()

    return {"status": "ok", "analysis": result}


# =============================================================================
# 5. AUTO KB ARTICLE GENERATOR
# =============================================================================

KB_PROMPT = """You are a technical writer for {company_name}.
Based on this resolved helpdesk ticket and its resolution, create a knowledge base article.

TICKET:
Subject: {subject}
Type: {ticket_type}
Description: {description}

RESOLUTION COMMENTS:
{comments}

Create a knowledge base article in Turkish as HTML with:
1. Clear title (return as first line, plain text, no HTML tags)
2. Problem description
3. Root cause (if identified)
4. Solution/resolution steps
5. Prevention tips

The article should help agents handle similar issues in the future.
Keep it practical and concise. Format as clean HTML (no <html><body> tags, just content).
First line must be the article title in plain text.
"""


@frappe.whitelist(methods=["POST"])
def generate_kb_article(ticket_name):
    """Generate a knowledge base article from a resolved ticket."""
    doc = frappe.get_doc("HD Ticket", ticket_name)
    description = frappe.utils.strip_html(doc.description or "")[:1000]

    comments = frappe.get_all(
        "HD Ticket Comment",
        filters={"reference_ticket": ticket_name},
        fields=["content", "creation"],
        order_by="creation asc",
        limit=20,
    )

    comments_text = "\n---\n".join(
        frappe.utils.strip_html(c.content or "")[:300] for c in comments
    )[:3000]

    prompt = KB_PROMPT.format(
        subject=doc.subject[:150],
        ticket_type=doc.ticket_type or "Genel",
        description=description,
        comments=comments_text or "Yorum bulunmuyor",
        company_name=get_company_name(),
    )

    result = call_gemini(prompt, temperature=0.3, operation="kb_generation", ticket=ticket_name)
    if not result:
        return {"error": "LLM yanit vermedi"}

    result = strip_code_fences(result)

    lines = result.strip().split("\n")
    title = lines[0].strip().replace("#", "").strip()[:200]
    content = "\n".join(lines[1:]).strip()

    if frappe.db.exists("HD Article", {"title": title}):
        return {"error": "Bu baslikta makale zaten mevcut", "title": title}

    cat_name = doc.ticket_type or "Genel Bilgi"
    cat = frappe.db.get_value("HD Article Category", {"category_name": cat_name}, "name")
    if not cat:
        cat = frappe.db.get_value("HD Article Category", {"category_name": "Genel Bilgi"}, "name")

    article = frappe.get_doc({
        "doctype": "HD Article",
        "title": title,
        "content": content,
        "category": cat,
    })
    article.flags.ignore_permissions = True
    article.flags.ignore_mandatory = True
    article.insert(ignore_if_duplicate=True)
    frappe.db.commit()

    return {"status": "ok", "article_name": article.name, "title": title}


# =============================================================================
# 6. SENTIMENT & URGENCY ANALYSIS
# =============================================================================

SENTIMENT_PROMPT = """Analyze this helpdesk ticket's tone and urgency. Return ONLY valid JSON.

Subject: {subject}
Content: {content}

Return:
{{
  "sentiment": "positive/neutral/negative/angry",
  "urgency_score": 1-10,
  "urgency_label": "low/medium/high/critical",
  "key_emotions": ["list of detected emotions"],
  "escalation_needed": true/false,
  "reasoning": "brief explanation in Turkish"
}}
"""


@frappe.whitelist(methods=["POST"])
def analyze_sentiment(ticket_name):
    """Analyze sentiment and urgency of a ticket."""
    doc = frappe.get_doc("HD Ticket", ticket_name)
    content = frappe.utils.strip_html(doc.description or "")[:1500]

    prompt = SENTIMENT_PROMPT.format(
        subject=doc.subject[:150],
        content=content,
    )

    response = call_gemini(prompt, temperature=0.1, operation="sentiment", ticket=ticket_name)
    if not response:
        return {"error": "LLM yanit vermedi"}

    result = parse_llm_json(response)
    if not result:
        return {"error": "JSON parse hatasi"}

    if result.get("escalation_needed"):
        comment = frappe.get_doc({
            "doctype": "HD Ticket Comment",
            "reference_ticket": ticket_name,
            "content": (
                f"<p><b>AI Duygu/Aciliyet Analizi</b></p>"
                f"<p>Duygu: <b>{html_escape(str(result.get('sentiment', '')))}</b> | "
                f"Aciliyet: <b>{html_escape(str(result.get('urgency_label', '')))}</b> "
                f"({result.get('urgency_score', 0)}/10)</p>"
                f"<p style='color:red'><b>ESKALASYON ONERILIYOR:</b> {html_escape(str(result.get('reasoning', '')))}</p>"
            ),
            "commented_by": "Administrator",
        })
        comment.flags.ignore_permissions = True
        comment.insert(ignore_if_duplicate=True)
        frappe.db.commit()

    return result


# =============================================================================
# 7. MONTHLY TREND REPORT
# =============================================================================

MONTHLY_PROMPT = """You are a business analyst for {company_name}.
Generate a comprehensive monthly trend analysis report in Turkish based on this data.

DATA:
{data}

Create a detailed HTML report with:
1. AYLIK OZET: Key metrics compared to previous month
2. TREND ANALIZI: Volume trends, increasing/decreasing patterns
3. MARKA BAZLI ANALIZ: Issues by brand/product
4. KATEGORI ANALIZI: Complaint types breakdown and trends
5. MUSTERI MEMNUNIYETI: Resolution rates, response times
6. TEKRARLAYAN SORUNLAR: Recurring issues and affected products
7. RISK DEGERLENDIRMESI: Safety/medical flags, recall risks
8. STRATEJIK ONERILER: 3-5 actionable recommendations for management

Use tables and clear formatting. This is for senior management.
"""


def generate_monthly_report():
    """Scheduled monthly: Generate comprehensive trend analysis."""
    end_date = nowdate()
    start_date = add_months(end_date, -1)
    prev_start = add_months(start_date, -1)

    current = frappe.get_all(
        "HD Ticket",
        filters={"creation": ["between", [start_date, end_date]]},
        fields=["name", "subject", "ticket_type", "priority", "status", "customer", "creation", "custom_brand"],
        limit=500,
    )

    previous = frappe.get_all(
        "HD Ticket",
        filters={"creation": ["between", [prev_start, start_date]]},
        fields=["name", "ticket_type", "priority", "status", "custom_brand"],
        limit=500,
    )

    if not current:
        frappe.logger("llm").info("Aylik rapor: Bu ay ticket yok.")
        return

    type_breakdown = {}
    priority_breakdown = {}
    customer_breakdown = {}
    brand_breakdown = {}
    for t in current:
        tt = t.ticket_type or "Belirsiz"
        type_breakdown[tt] = type_breakdown.get(tt, 0) + 1
        pp = t.priority or "Medium"
        priority_breakdown[pp] = priority_breakdown.get(pp, 0) + 1
        cc = t.customer or "Dahili"
        customer_breakdown[cc] = customer_breakdown.get(cc, 0) + 1
        bb = t.custom_brand or "Belirsiz"
        brand_breakdown[bb] = brand_breakdown.get(bb, 0) + 1

    # Previous month brand breakdown for comparison
    prev_brand_breakdown = {}
    for t in previous:
        bb = t.custom_brand or "Belirsiz"
        prev_brand_breakdown[bb] = prev_brand_breakdown.get(bb, 0) + 1

    data = {
        "period": f"{start_date} - {end_date}",
        "current_month": {
            "total": len(current),
            "resolved": sum(1 for t in current if t.status == "Resolved"),
            "open": sum(1 for t in current if t.status != "Resolved"),
            "by_type": type_breakdown,
            "by_brand": brand_breakdown,
            "by_priority": priority_breakdown,
            "by_customer": dict(sorted(customer_breakdown.items(), key=lambda x: -x[1])[:10]),
        },
        "previous_month": {
            "total": len(previous),
            "resolved": sum(1 for t in previous if t.status == "Resolved"),
            "by_brand": prev_brand_breakdown,
        },
        "tickets_sample": [
            {"id": t.name, "subject": t.subject[:80], "type": t.ticket_type or "", "brand": t.custom_brand or "", "priority": t.priority or ""}
            for t in current[:50]
        ],
    }

    prompt = MONTHLY_PROMPT.format(
        data=json.dumps(data, ensure_ascii=False, indent=2),
        company_name=get_company_name(),
    )
    report_html = call_gemini(prompt, temperature=0.3, operation="monthly_report")

    if not report_html:
        frappe.log_error("Aylik rapor LLM hatasi", "LLM Monthly")
        return

    report_html = strip_code_fences(report_html)

    full_html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 900px; margin: 0 auto;">
        <h1 style="color: #1e40af;">{html_escape(get_company_name())} - Aylik Helpdesk Trend Raporu</h1>
        <p style="color: #64748b;">Donem: {html_escape(start_date)} - {html_escape(end_date)}</p>
        <hr>{report_html}<hr>
        <p style="color: #94a3b8; font-size: 12px;">
            Bu rapor AI (Gemini) tarafindan otomatik olusturulmustur.
        </p>
    </div>
    """

    from helpdesk.llm_integration import get_digest_recipients
    recipients = get_digest_recipients()
    if recipients:
        frappe.sendmail(
            recipients=recipients,
            subject=f"Aylik Helpdesk Trend Raporu ({start_date} - {end_date})",
            message=full_html,
        )

    frappe.logger("llm").info(f"Aylik rapor: {len(current)} ticket analiz edildi")
    return full_html


# =============================================================================
# 8. SMART TICKET ROUTER
# =============================================================================

ROUTER_PROMPT = """You are a helpdesk routing assistant for {company_name}.
Based on this ticket, suggest the best team and priority.

TICKET:
Subject: {subject}
Description: {description}
Current Type: {ticket_type}

AVAILABLE TEAMS:
{teams}

Return ONLY valid JSON:
{{
  "suggested_team": "team name from the list",
  "suggested_priority": "Low/Medium/High/Urgent",
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation in Turkish"
}}
"""


@frappe.whitelist()
def suggest_routing(ticket_name):
    """Suggest best team and priority for a ticket."""
    doc = frappe.get_doc("HD Ticket", ticket_name)
    description = frappe.utils.strip_html(doc.description or "")[:800]

    teams = frappe.get_all("HD Team", fields=["name"], limit=20)
    teams_text = "\n".join(f"- {t.name}" for t in teams)

    prompt = ROUTER_PROMPT.format(
        subject=doc.subject[:150],
        description=description,
        ticket_type=doc.ticket_type or "Belirsiz",
        teams=teams_text,
        company_name=get_company_name(),
    )

    response = call_gemini(prompt, temperature=0.1, operation="routing", ticket=ticket_name)
    if not response:
        return {"error": "LLM yanit vermedi"}

    return parse_llm_json(response) or {"error": "JSON parse hatasi"}


# =============================================================================
# 9. REPEAT COMPLAINANT DETECTION
# =============================================================================

def detect_repeat_complainant(doc, method=None):
    """Hook: Detect if the complainant has previous tickets.
    Called on HD Ticket after_insert.
    Checks both email AND phone number matches per PRD requirements.
    """
    email = doc.raised_by
    if not email:
        return

    # 1. Find prior tickets by email match
    prior_by_email = frappe.get_all(
        "HD Ticket",
        filters={"raised_by": email, "name": ["!=", doc.name]},
        fields=["name", "subject", "creation", "status"],
        order_by="creation desc",
        limit=10,
    )

    # 2. Find prior tickets by phone match via Contact
    prior_by_phone = _find_prior_by_phone(email, doc.name)

    # Merge and deduplicate (email matches take priority)
    seen_ids = {t.name for t in prior_by_email}
    all_prior = list(prior_by_email)
    for t in prior_by_phone:
        if t.name not in seen_ids:
            all_prior.append(t)
            seen_ids.add(t.name)

    if not all_prior:
        return

    # Set repeat complainant flag and prior complaint IDs
    prior_ids = ", ".join(f"#{t.name}" for t in all_prior[:10])
    doc.db_set(
        {
            "custom_repeat_complainant": 1,
            "custom_prior_complaints": prior_ids,
        },
        update_modified=False,
    )

    # Build comment HTML
    match_type = "email"
    if prior_by_phone:
        match_type = "email ve telefon"
    comment_html = (
        f"<p><b>Tekrar Eden Sikayetci Tespiti</b></p>"
        f"<p><b>{html_escape(email)}</b> adresindan daha once <b>{len(all_prior)}</b> ticket alinmis "
        f"({html_escape(match_type)} eslesmesi):</p>"
        f"<ul>"
    )
    for t in all_prior[:5]:
        comment_html += f"<li>#{html_escape(str(t.name))} - {html_escape(t.subject[:60])} ({t.status})</li>"
    if len(all_prior) > 5:
        comment_html += f"<li>... ve {len(all_prior) - 5} daha</li>"
    comment_html += "</ul>"

    frappe.enqueue(
        "helpdesk.llm_advanced._add_repeat_comment",
        ticket_name=doc.name,
        comment_html=comment_html,
        queue="short",
        timeout=30,
        deduplicate=True,
    )


def _find_prior_by_phone(email: str, exclude_ticket: str) -> list:
    """Find prior tickets from contacts sharing the same phone number.

    Looks up the Contact record for the given email, finds its phone number,
    then finds other contacts with the same phone, and returns their tickets.
    """
    contact_name = frappe.db.get_value("Contact", {"email_id": email}, "name")
    if not contact_name:
        return []

    phone = frappe.db.get_value("Contact", contact_name, "phone")
    if not phone:
        return []

    # Normalize phone: strip spaces, dashes, parens for matching
    import re
    phone_digits = re.sub(r"[^\d+]", "", phone)
    if len(phone_digits) < 7:
        return []

    # Find other contacts with phone matching (exact or normalized)
    # Use SQL REPLACE for normalized comparison
    other_contacts = frappe.db.sql(
        """
        SELECT email_id FROM `tabContact`
        WHERE name != %s
        AND email_id IS NOT NULL
        AND email_id != ''
        AND REPLACE(REPLACE(REPLACE(REPLACE(phone, ' ', ''), '-', ''), '(', ''), ')', '') = %s
        """,
        (contact_name, phone_digits),
        as_dict=True,
    )
    other_emails = [c.email_id for c in other_contacts if c.email_id]

    if not other_emails:
        return []

    return frappe.get_all(
        "HD Ticket",
        filters={
            "raised_by": ["in", other_emails],
            "name": ["!=", exclude_ticket],
        },
        fields=["name", "subject", "creation", "status"],
        order_by="creation desc",
        limit=5,
    )


def _add_repeat_comment(ticket_name, comment_html):
    """Background: Add repeat complainant comment to ticket."""
    comment = frappe.get_doc({
        "doctype": "HD Ticket Comment",
        "reference_ticket": ticket_name,
        "content": comment_html,
        "commented_by": "Administrator",
    })
    comment.flags.ignore_permissions = True
    comment.insert(ignore_if_duplicate=True)

    # Notify frontend about repeat complainant detection
    frappe.publish_realtime(
        "ticket_repeat_complainant",
        {"ticket": ticket_name},
        after_commit=True,
    )


# =============================================================================
# 10. DRAFT RESPONSE GENERATOR
# =============================================================================

RESPONSE_PROMPT = """You are a customer service agent for {company_name}.
Draft a professional response email for this customer ticket.

TICKET:
Subject: {subject}
Customer: {customer}
Description: {description}

SIMILAR RESOLVED TICKETS:
{similar}

KNOWLEDGE BASE ARTICLES:
{kb_articles}

Write a professional, empathetic response in Turkish.
Include:
1. Acknowledge the issue
2. Reference any relevant information from KB or past resolutions
3. Next steps or solution
4. Professional closing

Return only the email body text (no subject line, no HTML tags).
"""


@frappe.whitelist()
def draft_response(ticket_name):
    """Generate a draft response for a ticket."""
    doc = frappe.get_doc("HD Ticket", ticket_name)
    description = frappe.utils.strip_html(doc.description or "")[:1000]

    similar = find_similar_tickets(ticket_name)
    similar_text = ""
    for s in (similar or [])[:3]:
        sid = s.get("id", "")
        if sid and frappe.db.exists("HD Ticket", sid):
            sdoc = frappe.get_doc("HD Ticket", sid)
            comments = frappe.get_all(
                "HD Ticket Comment",
                filters={"reference_ticket": sid},
                fields=["content"],
                order_by="creation desc",
                limit=2,
            )
            resolution = frappe.utils.strip_html(comments[0].content if comments else "")[:200]
            similar_text += f"Ticket #{sid}: {sdoc.subject[:80]} -> Cozum: {resolution}\n"

    kb_articles = frappe.get_all(
        "HD Article",
        fields=["title", "content"],
        limit=5,
    )
    kb_text = "\n".join(
        f"- {a.title}: {frappe.utils.strip_html(a.content or '')[:150]}"
        for a in kb_articles
    )[:1500]

    prompt = RESPONSE_PROMPT.format(
        subject=doc.subject[:150],
        customer=doc.customer or "Musteri",
        description=description,
        similar=similar_text or "Benzer ticket bulunamadi",
        kb_articles=kb_text or "KB makalesi bulunamadi",
        company_name=get_company_name(),
    )

    response = call_gemini(prompt, temperature=0.4, operation="draft_response", ticket=ticket_name)
    if not response:
        return {"error": "LLM yanit vermedi"}

    return {"status": "ok", "draft": response}


# =============================================================================
# MANUAL TEST TRIGGERS
# =============================================================================

@frappe.whitelist(methods=["POST"])
def run_all_ai_features(ticket_name):
    """Run all AI features on a single ticket for demonstration."""
    results = {}

    results["sentiment"] = analyze_sentiment(ticket_name)
    results["similar"] = find_similar_tickets(ticket_name)
    results["routing"] = suggest_routing(ticket_name)
    results["draft_response"] = draft_response(ticket_name)

    return results


@frappe.whitelist(methods=["POST"])
def generate_monthly_report_now():
    """Manually trigger monthly report."""
    return generate_monthly_report() or "Rapor olusturulamadi"
