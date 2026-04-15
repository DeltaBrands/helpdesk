# 05 — Full Suite Uygulamaları Kullanım Rehberi

Delta Brands "full suite" stack'inde Helpdesk'e ek olarak kurulu olan
ERPNext, CRM, HRMS, Insights ve Builder uygulamalarının kısa tanıtım ve
quick-start rehberi.

> **Not:** Stack'te LMS şu an **kurulu değildir**. Bu dokümanın
> eski sürümlerinde LMS'den bahsedildiyse, onu göz ardı edin. Aktif
> app listesi için `docker exec frappe-full-backend bench --site
> delta.internal list-apps` çıktısına bakın.

- **URL:** `https://delta.internal:8443`
- **Site:** `delta.internal`
- **App'ler:** frappe, erpnext, telephony, helpdesk, crm, hrms, insights, builder

---

## İçindekiler

1. [Genel Bakış](#1-genel-bakış)
2. [Erişim ve Ortak Arayüz](#2-erişim-ve-ortak-arayüz)
3. [ERPNext](#3-erpnext)
4. [CRM](#4-crm)
5. [HRMS](#5-hrms)
6. [Insights (BI)](#6-insights-bi)
7. [Builder](#7-builder)
8. [Cross-App İş Akışı Örnekleri](#8-cross-app-i̇ş-akışı-örnekleri)
9. [URL / Endpoint Haritası](#9-url--endpoint-haritası)
10. [Birleşik Raporlama](#10-birleşik-raporlama)

---

## 1. Genel Bakış

Full suite stack, TR ofisteki tüm operasyonel süreçleri tek bir Frappe
ortamında toplar:

```
┌────────────────────────────────────────────────────────┐
│  https://delta.internal:8443                           │
│                                                        │
│  ┌────────────┐  ┌──────┐  ┌──────┐  ┌───────┐        │
│  │ Helpdesk   │  │ CRM  │  │ HRMS │  │ ERPNext│       │
│  └────────────┘  └──────┘  └──────┘  └───────┘        │
│         │          │          │          │            │
│         └──────────┼──────────┼──────────┘            │
│                    │          │                        │
│             ┌──────┴──────┐   │                        │
│             │   Insights  │   │                        │
│             │ (BI / Chart)│   │                        │
│             └─────────────┘   │                        │
│                               │                        │
│                      ┌────────┴────────┐               │
│                      │    Builder      │               │
│                      │ (özel sayfa/form)│              │
│                      └─────────────────┘               │
└────────────────────────────────────────────────────────┘
```

Orijinal stack (`helpdesk.deltabrands.internal`) sadece Helpdesk + ERPNext
temel modülleri ile production ticket trafiğini alır. Full stack ise
ek özellikler + Insights dashboard için kullanılır.

---

## 2. Erişim ve Ortak Arayüz

### 2.1 Giriş

1. `https://delta.internal:8443` → Login
2. Aynı kurumsal email'iniz ile giriş (full stack ayrı bir site, ayrı
   user DB; IT ikisini senkronize etmemişse yeni hesap açmanız gerekebilir).
3. Sol menüden app değiştirme: **Apps** linkinden tüm app'ler listelenir.

### 2.2 Ortak desk (workspace)

Frappe Desk arayüzü tüm app'lerde aynı görünür:

- **Sol menü:** App'e göre değişen workspace (örn. CRM Workspace).
- **Üst:** Arama, bildirim, profil.
- **Ana alan:** List view, Form view, Dashboard.

### 2.3 Klavye kısayolları (Desk genelinde)

- `/` — Arama
- `Ctrl+K` — Hızlı menü (command palette)
- `g` + `h` — Home
- `?` — Tüm kısayol listesi

---

## 3. ERPNext

### 3.1 Ne için kullanılır

Delta Brands için ERPNext modülleri:

- **Accounts (AR/AP):** Fatura, tahsilat, deduction takibi, müşteri ve
  tedarikçi bakiyesi.
- **Stock:** Ambar, inventory movement, stock ledger.
- **Selling:** Sales Order, Delivery Note, müşteri sözleşmeleri.
- **Buying:** Purchase Order, RFQ.
- **Manufacturing:** BOM, production plan (ürün markalarının üretim
  planlaması).

### 3.2 Kim kullanır

| Rol | Tipik kullanım |
|---|---|
| NY AR takımı | AR aging, deduction kayıtları, tahsilat girişi |
| DBI TR finans | Fatura yükleme, deduction araştırması |
| Sales manager | Sales Order takibi, müşteri performansı |
| Satın alma | PO oluşturma |

### 3.3 İlk 5 dakika — "Hello World"

**Amaç:** Bir müşteri ve test faturası oluştur.

1. Sol menü → **Customer → + New**
   - Customer Name: `Test Customer`
   - Customer Group: `Commercial`
   - Territory: `United States`
   - Save
2. **Sales Invoice → + New**
   - Customer: `Test Customer`
   - Due Date: bugünden 30 gün sonra
   - Item'da → "+ Add Row" → Item Code, Qty, Rate
   - **Save** → **Submit**
3. **Customer** sayfasına geri → Sekmeler → **"Ledger"** → bakiye görüldü.

### 3.4 Helpdesk ile entegrasyon

- Bir HD Ticket'tan müşteri linkini ERPNext Customer kaydına çekmek:
  ticket formundaki "Customer" alanına yaz.
- Insights'ta "Open AR + Open Tickets" cross-report hazır (bkz. §10).
- Deduction ticket'larında `reference_invoice` custom alanı ile
  fatura linklenebilir — raporlama için önemli.

### 3.5 Gelişmiş senaryolar

- **Aging rapor:** Accounts → Reports → Accounts Receivable → Customer +
  Date filtrele → 30/60/90/120+ gün.
- **Credit Limit:** Customer → Credit Limit alanını ayarla; sales order
  yapıldığında sistem otomatik uyarır.
- **Multi-currency:** USD/TRY farklı kurlar; Currency Exchange tablosunda
  tanımla.

### 3.6 SSS

- **Soru:** "Deduction nasıl kaydedilir?" → Payment Entry > "Deductions
  and Loss" bölümü.
- **Soru:** "Fatura iptal edildi, Stock geri geldi mi?" → Submit'li fatura
  cancel edilemez; credit note kullan.

---

## 4. CRM

### 4.1 Ne için kullanılır

Satış funnel'i yönetimi:

- **Lead** — henüz müşteri olmayan potansiyel.
- **Opportunity / Deal** — değerlendirilen satış fırsatı.
- **Contact / Account** — müşteri ve kişi kayıtları (ERPNext Customer ile
  bağlı).
- **Communication** — email, call, meeting kayıtları.
- **Tasks** — satış temsilcisi için to-do.

### 4.2 Kim kullanır

- Satış temsilcileri
- Satış yöneticisi
- Pazarlama (campaign attribution)

### 4.3 İlk 5 dakika

1. **CRM → Lead → + New**
   - Name, Email, Phone, Company
   - Lead Source: e.g. "Trade Show"
   - Save
2. **Lead doc → "Convert to Deal"** butonu → Deal aşamaları (Qualification,
   Proposal, Negotiation, Won/Lost).
3. Deal'da → **Activity → + Call / + Email / + Meeting** ile takip.
4. Deal "Won" olursa → ERPNext Customer + Sales Order otomatik oluşur
   (mapping konfigürasyonuyla).

### 4.4 Helpdesk ile entegrasyon

- CRM contact formundan "Open Tickets" tab ile müşteriye ait HD Ticket'lar
  görüntülenir.
- Satış ekibi müşteri şikâyet durumunu CRM'den görüp uygun anda iletişime
  geçer.

### 4.5 Gelişmiş senaryolar

- **Lead scoring:** alan bazlı otomatik puan (Custom Script).
- **Kanban pipeline:** Deal → Board view → sürükle-bırak.
- **Email auto-capture:** CRM Email Account yapılandır; gelen email'ler
  ilgili lead/deal'a attach.

### 4.6 SSS

- "Lead'i Deal'a convert ettim ama Sales Order oluşmadı?" → Mapping
  ayarı yapılmamış; Setup → CRM Settings → Auto-Convert on Won.

---

## 5. HRMS

### 5.1 Ne için kullanılır

- **Employee** kayıtları
- **Leave** (izin) yönetimi
- **Attendance** (devamsızlık)
- **Payroll** (bordro)
- **Performance** (yıllık değerlendirme)
- **Recruitment** (aday takibi)

### 5.2 Kim kullanır

- İK departmanı
- Her çalışan (kendi izin talebi, maaş bordrosu görüntüleme)
- Yöneticiler (onay flow)

### 5.3 İlk 5 dakika

1. **Employee → + New**
   - Full Name, Employee ID (otomatik), Date of Joining, Department.
   - Save.
2. **Leave Application → + New** (kendi adınıza)
   - Leave Type: Annual Leave
   - From / To dates
   - Reason
   - Submit → yöneticiye onay için gider.
3. **Payroll Entry** (ayda bir) → Period seç → Submit → tüm çalışanlar
   için Salary Slip otomatik oluşur.

### 5.4 Helpdesk ile entegrasyon

- İzne çıkan Agent otomatik olarak assignment pool'undan çıkar (Leave
  Application submit edildiğinde).
- Helpdesk Setup → User → Employee linki → İK verisi helpdesk rol
  yönetimini besler.

### 5.5 Gelişmiş senaryolar

- **Leave policy:** Yıllık / hasta / idari izin kotaları.
- **Expense Claim:** Çalışan masraf girişi + yönetici onayı + muhasebe
  integration.
- **Appraisal:** yıllık performans değerlendirme formu.

### 5.6 SSS

- "İzin talebi onaylandı ama takvimde görünmüyor" → Leave Allocation + Leave
  Application süreci eksik; HR doc'larını gözden geçir.

---

## 6. Insights (BI)

### 6.1 Ne için kullanılır

Cross-app veri analizi, chart üretimi, dashboard, scheduled report.

- Veri kaynağı: Kendi site DB'si (MariaDB) direkt.
- Ayrı bir read-only DB user tanımlanır (insights_reader).
- SQL, HogQL benzeri UI, drag-drop chart builder.

### 6.2 Kim kullanır

- Yönetim (dashboard özeti)
- Support Manager (ticket metrikleri)
- Sales Manager (pipeline + CSAT)
- Finans (AR + deduction)

### 6.3 İlk 5 dakika

1. **Insights → Dashboards → + New**
2. **+ Chart** → Data Source: `Helpdesk` → Query (SQL):
   ```sql
   SELECT DATE(creation) AS day, COUNT(*) AS tickets
   FROM `tabHD Ticket`
   WHERE creation >= CURDATE() - INTERVAL 30 DAY
   GROUP BY DATE(creation)
   ORDER BY day
   ```
3. Chart type: Line → Save.
4. Drag chart to dashboard.
5. Share dashboard URL'i Support Manager'la.

### 6.4 Helpdesk ile entegrasyon

Delta için hazır/önerilen query'ler:

- **Open Ticket Aging** (Helpdesk)
- **CSAT Trend** (Helpdesk)
- **Open AR + Open Tickets overlay** (ERPNext + Helpdesk)
- **Brand-level Revenue vs Complaint Rate** (ERPNext + Helpdesk)
- **Deduction by Retailer** (ERPNext + Helpdesk)

### 6.5 Gelişmiş senaryolar

- **Scheduled reports:** Haftada 1, yönetim listesine email.
- **Alerts:** Belirli bir metrik threshold aşarsa Slack/email.
- **Cross-DB join:** Insights query builder farklı kaynakları
  birleştirir.

### 6.6 SSS

- "Query yavaş çalışıyor" → Index kontrolü yap: `EXPLAIN SELECT ...`.
  Yaygın pattern: `creation`, `status`, `raised_by` üzerinde index.
- "Dashboard paylaştım ama kullanıcı göremiyor" → DocShare izni veya rol
  gerek.

---

## 7. Builder

### 7.1 Ne için kullanılır

Sürükle-bırak ile:
- Özel web sayfaları (landing page, portal extensions)
- Web form (müşteri self-service)
- Custom print formats

### 7.2 Kim kullanır

- IT / web admin
- Marketing (landing page'ler)
- Operations (internal dashboard)

### 7.3 İlk 5 dakika

1. **Builder → Page → + New** → sayfa ismi.
2. Canvas'a widget sürükle: Header, Container, Text, Image, Form.
3. Preview → çalışıyor mu?
4. Publish → `https://delta.internal:8443/<page-name>` yayında.

### 7.4 Helpdesk ile entegrasyon

- Müşteri şikâyet portalını Builder ile ek özel alan + brand logo +
  CTA butonu ile zenginleştir.
- Form widget'ı HD Ticket DocType'a POST eder; custom field'ları
  doldurur.

### 7.5 Gelişmiş senaryolar

- **Conditional visibility:** alan A seçilince B görünür.
- **Multi-step form:** wizard benzeri akış.
- **Webhook on submit:** form gönderildiğinde dış sistem tetiklenir.

### 7.6 SSS

- "Yayınladım ama sayfa açılmıyor (404)" → Page slug / route ayarını
  kontrol. Publish butonu "Live" mi?

---

## 8. Cross-App İş Akışı Örnekleri

### 8.1 Şikâyet → İade (Helpdesk → ERPNext)

1. HD Ticket: Complaint Type = Product Quality, iade kararı verildi.
2. Agent: "Create Credit Note" butonu (custom action) → ERPNext Credit
   Note otomatik doldurulur (müşteri, ürün, lot, tutar).
3. Finans Credit Note'u submit eder.
4. ERPNext → Sales Invoice ile offset.
5. HD Ticket kapanır, referans linklenir.

### 8.2 Lead → Müşteri → İlk Ticket (CRM → ERPNext → Helpdesk)

1. CRM Lead → Deal "Won" → ERPNext Customer oluştu.
2. Müşteri ilk email'i gönderdi → `record_new_complaint@deltabrands.com`.
3. Helpdesk IMAP gelen email'i yakaladı → HD Ticket otomatik oluştu.
4. Ticket'ta `raised_by` değerine göre Customer kaydı bulunur, linklenir.
5. Agent zaten müşterinin geçmişini görür (CRM aktivitesi + prior ticket).

### 8.3 İK izin → Helpdesk atama rerouting (HRMS → Helpdesk)

1. Agent Leave Application submit etti.
2. Yönetici onayladı → `is_on_leave` flag aktif.
3. Helpdesk Assignment Rule: `is_on_leave=1` olan user'ı skip eder.
4. Yeni ticket başka agent'a gider; agent döndüğünde flag kapanır,
   normale döner.

---

## 9. URL / Endpoint Haritası

| Uygulama | Ana URL | Liste Endpoint |
|---|---|---|
| Helpdesk (full) | `https://delta.internal:8443/helpdesk` | `/app/helpdesk` |
| ERPNext | `https://delta.internal:8443/app/accounting` | `/app/customer` |
| CRM | `https://delta.internal:8443/crm` | `/app/lead`, `/app/deal` |
| HRMS | `https://delta.internal:8443/app/hr` | `/app/employee` |
| Insights | `https://delta.internal:8443/insights` | `/insights/dashboards` |
| Builder | `https://delta.internal:8443/builder` | `/builder/pages` |
| API root | `/api/` | REST API herkes için aynı |

---

## 10. Birleşik Raporlama

### 10.1 Örnek: "Risk Altındaki Müşteri" Raporu

Birleştirilmiş mantık (Insights query):

- Açık AR > 30 gün (ERPNext)
- AND Açık şikâyet (Helpdesk, `status != Closed`)
- AND CSAT son 90 gün ort. < 3.5

Çıktı: yönetim her pazartesi sabah 08:00'de email olarak alır.

### 10.2 Örnek query iskeleti

```sql
SELECT
  c.name AS customer,
  SUM(si.outstanding_amount) AS ar_open,
  COUNT(t.name) AS tickets_open,
  AVG(f.rating) AS csat_avg
FROM `tabCustomer` c
LEFT JOIN `tabSales Invoice` si ON si.customer = c.name AND si.outstanding_amount > 0
LEFT JOIN `tabHD Ticket` t ON t.contact_name = c.name AND t.status != 'Closed'
LEFT JOIN `tabCSAT Feedback` f ON f.ticket = t.name AND f.rating IS NOT NULL
WHERE DATEDIFF(CURDATE(), si.due_date) > 30
GROUP BY c.name
HAVING ar_open > 0 AND tickets_open > 0
ORDER BY ar_open DESC;
```

Detay: Support Manager + ERPNext admin ortak DB read-only account
koordinasyonu.

---

## İlgili Rehberler

- [01 — Son Kullanıcı Rehberi](./01-son-kullanici-rehberi.md)
- [02 — Agent Rehberi](./02-destek-temsilcisi-rehberi.md)
- [03 — Yönetici Rehberi](./03-yonetici-rehberi.md)
- [04 — Sistem Yöneticisi Rehberi](./04-sistem-yoneticisi-rehberi.md)
- [06 — SSS + Sorun Giderme](./06-sss-sorun-giderme.md)
- [07 — Go-Live Checklist](./07-go-live-checklist.md)
- [`../Iki-Stack-Erisim.md`](../Iki-Stack-Erisim.md) — iki stack kullanım
  detayı
