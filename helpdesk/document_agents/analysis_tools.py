"""
Document Analysis Tools.

Provides LLM-powered tools for:
- classify_document: Categorize document
- summarize_document: Generate summary
- extract_entities: Extract structured entities
- extract_key_points: Pull out key bullet points
- extract_comments: Extract annotations/comments
- verify_document: Compliance verification
- custom_llm_query: Ask arbitrary question about document
"""

import json
import time
import functools
import frappe
from markupsafe import escape as html_escape

from helpdesk.llm_integration import call_gemini
from helpdesk.document_agents.document_processor import (
    get_document_content,
    create_analysis_record,
    save_analysis_result,
)
from helpdesk.document_agents.security import check_document_access


def _require_access(write=False):
    """Decorator to enforce document access check for whitelist endpoints."""
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(document, *args, **kwargs):
            check_document_access(document, write=write)
            return fn(document, *args, **kwargs)
        return wrapper
    return decorator


MAX_CONTENT_CHARS = 40000
DOCUMENT_CATEGORIES = [
    "Contract", "Report", "Certificate", "Complaint", "Invoice",
    "MSDS", "SOP", "TechnicalSpec", "Regulation", "QualityReport", "Other"
]


def _truncate_content(text, max_chars=MAX_CONTENT_CHARS):
    """Truncate document content to fit in LLM context."""
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    head = text[: max_chars // 2]
    tail = text[-(max_chars // 2):]
    return f"{head}\n\n[... {len(text) - max_chars} karakter kisaltildi ...]\n\n{tail}"


def _parse_llm_json(response, default=None):
    """Extract JSON from LLM response that might have markdown code fences."""
    from helpdesk.llm_integration import parse_llm_json

    if not response:
        return default
    result = parse_llm_json(response)
    return result if result is not None else default


def _get_content_or_error(document):
    """Fetch document content or return error dict."""
    content_data = get_document_content(document)
    if content_data.get("error"):
        return None, content_data["error"]
    return content_data.get("content", ""), None


# =============================================================================
# 1. CLASSIFY
# =============================================================================

CLASSIFY_PROMPT = """Asagidaki belgeyi analiz ederek kategorisini belirle.

BELGE ICERIGI:
---
{content}
---

KATEGORILER (tam olarak bu isimlerden birini kullan):
- Contract: Sozlesme, anlasma, taraflar arasi mutabakat
- Report: Rapor, degerlendirme, analiz belgesi
- Certificate: Sertifika, belge, onay
- Complaint: Sikayet, dilekce, memnuniyetsizlik bildirimi
- Invoice: Fatura, makbuz, odeme belgesi
- MSDS: Malzeme Guvenlik Bilgi Formu (Material Safety Data Sheet, Safety Data Sheet, SDS)
- SOP: Standart Operasyon Proseduru, calisma talimati
- TechnicalSpec: Teknik sartname, urun ozellikleri
- Regulation: Regulasyon, mevzuat, yonerge
- QualityReport: Kalite raporu, test sonucu
- Other: Yukaridakilerden hicbiri

ONEMLI:
- "MATERIAL SAFETY DATA SHEET", "MSDS", "SAFETY DATA SHEET", "SDS" gibi ifadeler
  iceren belgeler KESINLIKLE "MSDS" kategorisine girer. "Other" DEGIL.
- Kategori adini oldugu gibi yaz (buyuk/kucuk harf onemli).

SADECE JSON dondur:
{{
  "category": "Contract|Report|Certificate|Complaint|Invoice|MSDS|SOP|TechnicalSpec|Regulation|QualityReport|Other",
  "confidence": 0.0-1.0,
  "reasoning": "Kisa aciklama (Turkce, max 200 karakter)",
  "detected_language": "tr|en|de|...",
  "key_topics": ["konu1", "konu2", "konu3"]
}}
"""


@frappe.whitelist()
@_require_access(write=True)
def classify_document(document, save_to_document=True):
    """Classify a document into predefined categories."""
    content, error = _get_content_or_error(document)
    if error:
        return {"error": error}

    analysis_name = create_analysis_record(document, "classification")
    start = time.time()

    try:
        prompt = CLASSIFY_PROMPT.format(content=_truncate_content(content, 20000))
        response = call_gemini(prompt, temperature=0.1, operation="doc_classify", ticket=None)

        if not response:
            save_analysis_result(analysis_name, "Error", error="LLM yanit vermedi")
            return {"error": "LLM yanit vermedi"}

        parsed = _parse_llm_json(response, default={})
        if not parsed or "category" not in parsed:
            save_analysis_result(analysis_name, "Error", error="JSON parse hatasi",
                                 result={"raw": response[:500]})
            return {"error": "JSON parse hatasi"}

        category = parsed.get("category")
        if category not in DOCUMENT_CATEGORIES:
            category = "Other"

        duration = int((time.time() - start) * 1000)
        save_analysis_result(
            analysis_name, "Completed",
            result=parsed,
            summary=parsed.get("reasoning", "")[:5000],
            confidence=parsed.get("confidence", 0.0),
            model="gemini-2.5-flash",
            duration_ms=duration,
        )

        if save_to_document:
            try:
                doc = frappe.get_doc("HD Document", document)
                if not doc.category or doc.category == "Other":
                    doc.db_set("category", category)
                    doc.db_set("status", "Analyzed")
            except Exception:
                pass

        return {
            "status": "success",
            "analysis_name": analysis_name,
            "category": category,
            "confidence": parsed.get("confidence", 0.0),
            "reasoning": parsed.get("reasoning", ""),
            "key_topics": parsed.get("key_topics", []),
            "detected_language": parsed.get("detected_language", ""),
        }

    except Exception as e:
        save_analysis_result(analysis_name, "Error", error=str(e)[:500])
        return {"error": str(e)[:200]}


# =============================================================================
# 2. SUMMARIZE
# =============================================================================

SUMMARY_PROMPT = """Asagidaki belgenin profesyonel bir ozetini olustur.

BELGE:
---
{content}
---

Ciktiyi SADECE JSON formatinda ver:
{{
  "one_line": "Tek cumlelik ozet (max 150 karakter)",
  "short_summary": "2-3 cumlelik kisa ozet",
  "detailed_summary": "Detayli 1-2 paragraflik ozet",
  "main_points": ["1. Onemli nokta", "2. Onemli nokta", "3. Onemli nokta"],
  "conclusion": "Belgenin varmaya calistigi sonuc"
}}

Yaniti Turkce olarak olustur.
"""


@frappe.whitelist()
@_require_access(write=True)
def summarize_document(document):
    """Generate a structured summary of a document."""
    content, error = _get_content_or_error(document)
    if error:
        return {"error": error}

    analysis_name = create_analysis_record(document, "summary")
    start = time.time()

    try:
        prompt = SUMMARY_PROMPT.format(content=_truncate_content(content))
        response = call_gemini(prompt, temperature=0.3, operation="doc_summary", ticket=None)

        if not response:
            save_analysis_result(analysis_name, "Error", error="LLM yanit vermedi")
            return {"error": "LLM yanit vermedi"}

        parsed = _parse_llm_json(response, default={})
        duration = int((time.time() - start) * 1000)

        if parsed:
            save_analysis_result(
                analysis_name, "Completed",
                result=parsed,
                summary=parsed.get("short_summary", "")[:5000],
                model="gemini-2.5-flash",
                duration_ms=duration,
            )
            return {
                "status": "success",
                "analysis_name": analysis_name,
                **parsed,
            }
        else:
            save_analysis_result(analysis_name, "Error", error="JSON parse hatasi",
                                 result={"raw": response[:1000]})
            return {"error": "JSON parse hatasi", "raw": response[:500]}

    except Exception as e:
        save_analysis_result(analysis_name, "Error", error=str(e)[:500])
        return {"error": str(e)[:200]}


# =============================================================================
# 3. EXTRACT ENTITIES
# =============================================================================

ENTITY_PROMPT = """Asagidaki belgeden yapisal varliklari cikar.

BELGE:
---
{content}
---

SADECE JSON dondur:
{{
  "people": ["Kisi adlari listesi"],
  "organizations": ["Kurum/sirket adlari"],
  "locations": ["Konum bilgileri"],
  "dates": ["Tarih bilgileri (iso format tercih et)"],
  "amounts": [{{"value": "sayi", "currency": "para birimi veya birim"}}],
  "product_codes": ["Urun/parti/lot kodlari"],
  "emails": ["E-posta adresleri"],
  "phones": ["Telefon numaralari"],
  "regulations": ["Mevzuat/sertifika referanslari (CE, ISO, vs)"],
  "key_terms": ["Belgeye ozel anahtar terimler"]
}}

Hicbiri bulunmazsa bos liste dondur.
"""


@frappe.whitelist()
@_require_access(write=True)
def extract_entities(document):
    """Extract structured entities from document."""
    content, error = _get_content_or_error(document)
    if error:
        return {"error": error}

    analysis_name = create_analysis_record(document, "entities")
    start = time.time()

    try:
        prompt = ENTITY_PROMPT.format(content=_truncate_content(content, 30000))
        response = call_gemini(prompt, temperature=0.1, operation="doc_entities", ticket=None)

        if not response:
            save_analysis_result(analysis_name, "Error", error="LLM yanit vermedi")
            return {"error": "LLM yanit vermedi"}

        parsed = _parse_llm_json(response, default={})
        duration = int((time.time() - start) * 1000)

        if parsed:
            counts = {k: len(v) if isinstance(v, list) else 0 for k, v in parsed.items()}
            total = sum(counts.values())
            summary = f"Toplam {total} varlik cikarildi: " + ", ".join(
                f"{k}={v}" for k, v in counts.items() if v > 0
            )

            save_analysis_result(
                analysis_name, "Completed",
                result=parsed,
                summary=summary[:5000],
                model="gemini-2.5-flash",
                duration_ms=duration,
            )
            return {
                "status": "success",
                "analysis_name": analysis_name,
                "entities": parsed,
                "counts": counts,
                "total": total,
            }
        else:
            save_analysis_result(analysis_name, "Error", error="JSON parse hatasi")
            return {"error": "JSON parse hatasi"}

    except Exception as e:
        save_analysis_result(analysis_name, "Error", error=str(e)[:500])
        return {"error": str(e)[:200]}


# =============================================================================
# 4. EXTRACT KEY POINTS
# =============================================================================

KEY_POINTS_PROMPT = """Asagidaki belgeden en onemli noktalari madde madde cikar.

BELGE:
---
{content}
---

SADECE JSON dondur:
{{
  "key_points": [
    {{"category": "kategori adi", "point": "madde metni", "importance": "high/medium/low"}},
    ...
  ],
  "risks": ["Varsa risk/uyari noktalari"],
  "action_items": ["Yapilmasi gereken eylemler (varsa)"],
  "deadlines": ["Tarih/sureye bagli maddeler (varsa)"]
}}

Maksimum 15 ana madde cikar. Yanit Turkce olsun.
"""


@frappe.whitelist()
@_require_access(write=True)
def extract_key_points(document):
    """Extract key points and action items from document."""
    content, error = _get_content_or_error(document)
    if error:
        return {"error": error}

    analysis_name = create_analysis_record(document, "key_points")
    start = time.time()

    try:
        prompt = KEY_POINTS_PROMPT.format(content=_truncate_content(content))
        response = call_gemini(prompt, temperature=0.2, operation="doc_key_points", ticket=None)

        if not response:
            save_analysis_result(analysis_name, "Error", error="LLM yanit vermedi")
            return {"error": "LLM yanit vermedi"}

        parsed = _parse_llm_json(response, default={})
        duration = int((time.time() - start) * 1000)

        if parsed:
            points_count = len(parsed.get("key_points", []))
            save_analysis_result(
                analysis_name, "Completed",
                result=parsed,
                summary=f"{points_count} ana madde, {len(parsed.get('risks', []))} risk, "
                       f"{len(parsed.get('action_items', []))} aksiyon",
                model="gemini-2.5-flash",
                duration_ms=duration,
            )
            return {"status": "success", "analysis_name": analysis_name, **parsed}
        else:
            save_analysis_result(analysis_name, "Error", error="JSON parse hatasi")
            return {"error": "JSON parse hatasi"}

    except Exception as e:
        save_analysis_result(analysis_name, "Error", error=str(e)[:500])
        return {"error": str(e)[:200]}


# =============================================================================
# 5. EXTRACT COMMENTS / ANNOTATIONS
# =============================================================================

COMMENTS_PROMPT = """Asagidaki belgede bulunan yorumlari, notlari, aciklamalari, uyarilari ve dipnotlari cikar.

BELGE:
---
{content}
---

Su turleri bul:
- Yazar tarafindan birakilan aciklamalar
- "Not:", "Uyari:", "Dikkat:" gibi uyari kutucuklari
- Kenar notlari, dipnotlar
- Parantez icindeki ek bilgiler (onemli olanlar)
- Yorum/anotasyon gorunumundeki metinler

SADECE JSON dondur:
{{
  "comments": [
    {{"type": "note/warning/annotation/footnote", "text": "yorum metni",
      "context": "yorum nerede geciyor (opsiyonel)", "importance": "high/medium/low"}},
    ...
  ],
  "warnings": ["Onemli uyarilar"],
  "notes": ["Genel notlar"],
  "annotations_count": sayi
}}

Yorum/not yoksa bos liste dondur.
"""


@frappe.whitelist()
@_require_access(write=True)
def extract_comments(document):
    """Extract comments, notes, annotations from document."""
    content, error = _get_content_or_error(document)
    if error:
        return {"error": error}

    analysis_name = create_analysis_record(document, "comments")
    start = time.time()

    try:
        prompt = COMMENTS_PROMPT.format(content=_truncate_content(content))
        response = call_gemini(prompt, temperature=0.2, operation="doc_comments", ticket=None)

        if not response:
            save_analysis_result(analysis_name, "Error", error="LLM yanit vermedi")
            return {"error": "LLM yanit vermedi"}

        parsed = _parse_llm_json(response, default={})
        duration = int((time.time() - start) * 1000)

        if parsed:
            comments_count = len(parsed.get("comments", []))
            warnings_count = len(parsed.get("warnings", []))
            save_analysis_result(
                analysis_name, "Completed",
                result=parsed,
                summary=f"{comments_count} yorum, {warnings_count} uyari cikarildi",
                model="gemini-2.5-flash",
                duration_ms=duration,
            )
            return {"status": "success", "analysis_name": analysis_name, **parsed}
        else:
            save_analysis_result(analysis_name, "Error", error="JSON parse hatasi")
            return {"error": "JSON parse hatasi"}

    except Exception as e:
        save_analysis_result(analysis_name, "Error", error=str(e)[:500])
        return {"error": str(e)[:200]}


# =============================================================================
# 6. VERIFY / COMPLIANCE CHECK
# =============================================================================

VERIFY_PROMPT = """Bir kozmetik/sivi sabun ureticisi (TemizEl Kimya) icin bir belge dogrulama kontrolu yap.

BELGE KATEGORISI: {category}
KONTROL EDILECEK GEREKSINIMLER:
{requirements}

BELGE ICERIGI:
---
{content}
---

Her gereksinim icin kontrol yap ve SADECE JSON dondur:
{{
  "overall_status": "pass/warning/fail",
  "overall_score": 0.0-1.0,
  "checks": [
    {{"requirement": "gereksinim adi", "status": "pass/warning/fail",
      "found": true/false, "evidence": "belgede bulunan metin", "note": "aciklama"}},
    ...
  ],
  "missing_items": ["Eksik gereksinimler"],
  "recommendations": ["Oneriler"],
  "risks": ["Riskli noktalar"]
}}

Yanit Turkce olsun.
"""

DEFAULT_REQUIREMENTS = {
    "MSDS": [
        "Urun adi ve ureticisi",
        "Tehlike siniflandirmasi",
        "Icerik listesi (INCI veya CAS numaralari)",
        "Ilk yardim onlemleri",
        "Yangin mudahale onlemleri",
        "Depolama kosullari",
        "Kisisel koruyucu ekipman onerileri",
    ],
    "Certificate": [
        "Sertifika sahibinin adi",
        "Sertifika numarasi",
        "Gecerlilik tarihleri (baslangic ve bitis)",
        "Veren kurulusun adi ve imzasi",
        "Kapsam/urun bilgileri",
        "Test standardi referansi",
    ],
    "Contract": [
        "Taraflarin tam adi ve unvanlari",
        "Sozlesme tarihi ve suresi",
        "Konu ve kapsam",
        "Odeme kosullari",
        "Sorumluluklar ve yukumlulukler",
        "Fesih sartlari",
        "Imzalar",
    ],
    "Invoice": [
        "Fatura numarasi",
        "Fatura tarihi",
        "Satici bilgileri (ad, vergi no, adres)",
        "Alici bilgileri",
        "Urun/hizmet detaylari",
        "Tutar ve KDV",
        "Toplam",
    ],
    "QualityReport": [
        "Rapor numarasi ve tarihi",
        "Test edilen parti/lot numarasi",
        "Test parametreleri",
        "Olcum sonuclari",
        "Spesifikasyon limitleri",
        "Kabul/red kararI",
        "Analisti ve onaylayanin adi",
    ],
}


@frappe.whitelist()
@_require_access(write=True)
def verify_document(document, custom_requirements=None):
    """
    Verify a document against category-specific compliance requirements.

    Args:
        document: HD Document name
        custom_requirements: Optional list of custom requirements (list or JSON string)
    """
    content, error = _get_content_or_error(document)
    if error:
        return {"error": error}

    doc = frappe.get_doc("HD Document", document)
    category = doc.category or "Other"

    if custom_requirements:
        if isinstance(custom_requirements, str):
            try:
                requirements = json.loads(custom_requirements)
            except Exception:
                requirements = [custom_requirements]
        else:
            requirements = custom_requirements
    else:
        requirements = DEFAULT_REQUIREMENTS.get(category, [
            "Belge basligi",
            "Tarih",
            "Belge yazari/olusturucusu",
            "Ana icerigin tutarliligi",
            "Imza veya onay",
        ])

    analysis_name = create_analysis_record(document, "verification")
    start = time.time()

    try:
        req_text = "\n".join(f"- {r}" for r in requirements)
        prompt = VERIFY_PROMPT.format(
            category=category,
            requirements=req_text,
            content=_truncate_content(content),
        )
        response = call_gemini(prompt, temperature=0.1, operation="doc_verify", ticket=None)

        if not response:
            save_analysis_result(analysis_name, "Error", error="LLM yanit vermedi")
            return {"error": "LLM yanit vermedi"}

        parsed = _parse_llm_json(response, default={})
        duration = int((time.time() - start) * 1000)

        if parsed:
            overall = parsed.get("overall_status", "unknown")
            score = parsed.get("overall_score", 0.0)
            checks = parsed.get("checks", [])
            passed = sum(1 for c in checks if c.get("status") == "pass")

            save_analysis_result(
                analysis_name, "Completed",
                result=parsed,
                summary=f"Dogrulama: {overall} | {passed}/{len(checks)} kontrol basarili | Skor: {score:.2f}",
                confidence=score,
                model="gemini-2.5-flash",
                duration_ms=duration,
            )
            return {
                "status": "success",
                "analysis_name": analysis_name,
                "overall_status": overall,
                "overall_score": score,
                "passed": passed,
                "total_checks": len(checks),
                **parsed,
            }
        else:
            save_analysis_result(analysis_name, "Error", error="JSON parse hatasi")
            return {"error": "JSON parse hatasi"}

    except Exception as e:
        save_analysis_result(analysis_name, "Error", error=str(e)[:500])
        return {"error": str(e)[:200]}


# =============================================================================
# 7. CUSTOM LLM QUERY
# =============================================================================

@frappe.whitelist()
@_require_access(write=True)
def custom_llm_query(document, question, temperature=0.3):
    """
    Ask a custom question about a document.

    Args:
        document: HD Document name
        question: User's question (in Turkish or English)
    """
    content, error = _get_content_or_error(document)
    if error:
        return {"error": error}

    analysis_name = create_analysis_record(document, "custom")
    start = time.time()

    try:
        prompt = f"""Sen bir dokuman analiz asistaninsin. Asagidaki belgeyi incele ve kullaniciinin sorusuna yanit ver.

BELGE:
---
{_truncate_content(content)}
---

KULLANICI SORUSU: {question}

Yaniti Turkce ver. Kisa ve oz ol. Belgede bulunmayan bilgileri uydurma - "Belgede bulunmuyor" de."""

        response = call_gemini(prompt, temperature=float(temperature),
                               operation="doc_custom_query", ticket=None)

        if not response:
            save_analysis_result(analysis_name, "Error", error="LLM yanit vermedi")
            return {"error": "LLM yanit vermedi"}

        duration = int((time.time() - start) * 1000)

        save_analysis_result(
            analysis_name, "Completed",
            result={"question": question, "answer": response},
            summary=f"Q: {question[:100]} | A: {response[:200]}",
            model="gemini-2.5-flash",
            duration_ms=duration,
        )

        return {
            "status": "success",
            "analysis_name": analysis_name,
            "question": question,
            "answer": response,
            "duration_ms": duration,
        }

    except Exception as e:
        save_analysis_result(analysis_name, "Error", error=str(e)[:500])
        return {"error": str(e)[:200]}
