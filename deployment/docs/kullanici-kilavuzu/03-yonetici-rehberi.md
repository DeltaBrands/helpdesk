# 03 — Takım Lideri / Yönetici Rehberi

Delta Brands Helpdesk'te bir destek ekibini yöneten, SLA ve metrikleri
izleyen, eskalasyon kararları veren ve yönetim raporları çıkaran kişiler
için rehber. Hedef rol: **Delta Support Manager**.

---

## İçindekiler

1. [Yönetici Rolü ve Sorumluluklar](#1-yönetici-rolü-ve-sorumluluklar)
2. [Team View — Ekip Yönetimi](#2-team-view--ekip-yönetimi)
3. [Atama Politikaları](#3-atama-politikaları)
4. [SLA Konfigürasyonu](#4-sla-konfigürasyonu)
5. [Eskalasyon Kuralları](#5-eskalasyon-kuralları)
6. [Dashboard'lar: Helpdesk + Insights](#6-dashboardlar-helpdesk--insights)
7. [Agent Performans İzleme (KPI)](#7-agent-performans-i̇zleme-kpi)
8. [Haftalık AR / Deduction Review Raporu](#8-haftalık-ar--deduction-review-raporu)
9. [CSAT Anketleri ve Analizi](#9-csat-anketleri-ve-analizi)
10. [Workflow Onayları](#10-workflow-onayları)
11. [Delta'ya Özel Raporlar](#11-deltaya-özel-raporlar)
12. [Audit Log Gözden Geçirme](#12-audit-log-gözden-geçirme)
13. [İki Haftalık Review Meeting Checklist'i](#13-i̇ki-haftalık-review-meeting-checklisti)
14. [SSS](#14-sss)

---

## 1. Yönetici Rolü ve Sorumluluklar

Bir Delta Support Manager olarak:

- Ekibinizin SLA'ya uymasını sağlamak.
- Ticket akışını dengelemek (yük dağılımı, tatil vb.).
- Eskalasyonları zamanında karşılamak (Safety/Medical, yüksek riskli
  müşteriler).
- Haftalık raporu yönetim kuruluna sunmak.
- Agent'ları mentorlamak, performansı geri bildirmek.
- Müşteri memnuniyeti (CSAT) trendini yukarı çekmek.
- Yüksek-riskli ticket'ları onaylamak (Pending Review → Resolved geçişi).

**Yetkileriniz**

| Eylem | Yetki |
|---|---|
| Tüm ekip ticket'larını oku/yaz | ✅ |
| Ticket cancel | ✅ |
| Rapor ihracı | ✅ |
| Atama değişikliği | ✅ (ekip içi + dışı) |
| Yeni Agent ekleme | ❌ (System Manager) |
| Email Account yapılandırma | ❌ (System Manager) |
| Silme | ❌ (System Manager) |

---

## 2. Team View — Ekip Yönetimi

### 2.1 Team Dashboard

Üst menü → **Team** → **Dashboard**.

```
┌────────────────────────────────────────────────────────┐
│  Delta NY + DBI TR Team                                │
├────────────────────────────────────────────────────────┤
│  Ekip: 6 agent   Online: 4   Offline: 2               │
│  Aktif ticket: 73   Urgent: 4   SLA risk: 2🔴         │
│                                                        │
│  Agent            │ Queue │ Today │ Avg Resp │ CSAT   │
│  ─────────────────┼───────┼───────┼──────────┼─────── │
│  Ayşe Y.          │   12  │   5   │  1.8 s   │ 4.5/5 │
│  Aslı D.          │   11  │   4   │  2.1 s   │ 4.3/5 │
│  John S. (NY)     │   10  │   3   │  3.2 s   │ 4.1/5 │
│  Jane K. (NY)     │    8  │   2   │  2.7 s   │ 4.4/5 │
│  Mehmet T.        │   18  │   6   │  4.1 s🟡 │ 3.9/5 │
│  Sarah L. (NY)    │   14  │   4   │  2.5 s   │ 4.6/5 │
└────────────────────────────────────────────────────────┘
```

**Ne görürsünüz**

- Her agent'ın aktif ticket sayısı.
- Bugün kapatılan ticket sayısı.
- Ortalama ilk yanıt süresi.
- CSAT ortalaması.
- Online/Offline/Away durumu.

### 2.2 Çakışan yük (load balancing)

Mehmet T. 18 ticket → SLA risk yüksek. Bu durumda:

- "Assign" menüsü → Mehmet'in 2-3 ticket'ını boşta olan Agent'lara taşı.
- İlke: **Urgent / SLA risk olanları önce taşı.**

### 2.3 Tatil / izinli agent

Bir agent'ın rolüne "Leave" flag'i konulduğunda (HR → İzin), sistem ona
yeni ticket atamayı durdurur. Mevcut ticket'larını manuel olarak
dağıtmanız gerekir.

---

## 3. Atama Politikaları

### 3.1 Round-robin

**Ayarlar → Assignment Rules**:

- "Create Rule" → tür: Round-robin.
- Koşul: örn. `complaint_type IN ('Shipping/Fulfillment','Product Quality')`.
- Dağıtılacak grup: `Delta Support Agent` rolündeki aktif kullanıcılar.
- Sistem her yeni ticket'ı sıradaki agent'a verir.

### 3.2 Skill-based routing

Bazı kurallar örnek:

- `brand = 'Clarisse'` → `user = 'ayse@deltabrands.com'` (Clarisse uzmanı).
- `complaint_type = 'Safety/Medical'` → `user = 'qa-lead@deltabrands.com'`.
- `source = 'B2B Customer'` → `group = Sales-AR-NY`.

### 3.3 Load-based

Bir agent belirli bir queue'ya ulaşınca (örn. 15 aktif) yeni ticket
verilmez. Diğer uygun agent seçilir.

### 3.4 İş saatleri dışı

- TR saati 18:00-09:00 arası ticket'lar NY agent'larına yönlendirilir
  (UTC-5, iş saatleri oraya kayar).
- Hafta sonu: nöbet rotası (on-call) kullanılabilir.

### 3.5 Atama override etme

Otomatik atama yanlışsa, yönetici olarak manuel override yapabilirsiniz.
Sistem override'ı loglar (Audit Log'da görünür).

---

## 4. SLA Konfigürasyonu

### 4.1 Varsayılan SLA'lar (fixture'dan)

Kaynak: `deployment/fixtures/complaint_type_master.json`.

| Risk Level | Response | Resolution |
|---|---|---|
| Critical | 2 saat | 8 saat |
| High | 4 saat | 24 saat |
| Medium | 8 saat | 48 saat |
| Low | 24 saat | 72 saat |

Öncelik de benzer mantıkla eşleşir (Urgent/High/Medium/Low). Sistem yüksek
olan SLA'yı (kısa süreli) alır.

### 4.2 İş saatleri tanımı

**Ayarlar → Service Level Agreement → Working Hours**:

- TR: Pazartesi-Cuma 09:00-18:00 (TRT).
- NY: Pazartesi-Cuma 09:00-17:00 (EST).
- Hafta sonu ve resmi tatiller SLA sayacı durur (konfigüre edilebilir).

### 4.3 Resmi tatilleri ekleme

**Ayarlar → Holiday List → Add Holiday** ile tarihleri ekleyin. İlk yılı
hazırlayın; sistem yılı geçince otomatik rollover yapar.

### 4.4 SLA ihlal bildirimi

- %80: Atanmış agent'a email.
- %100: Agent + Manager'a email; SLA Breach counter'ı artar.

Notification fixture: `deployment/fixtures/notifications.json` → "SLA
Breach Warning" kaydı.

---

## 5. Eskalasyon Kuralları

### 5.1 Sistem otomatik eskalasyon

- **Safety/Medical:** Ticket oluşur → otomatik `priority=Urgent`, `risk_level=Critical`,
  agent comment eklenir, manager'a email + dashboard bildirim gider.
- **Repeat Complainant:** 30 gün içinde ≥3 ticket → `repeat_complainant=1`,
  comment eklenir, manager bildirilir.
- **SLA %80:** Agent'a ilk uyarı.
- **SLA %100:** Manager'a devir.

### 5.2 Manuel eskalasyon

Agent "Escalate to Manager" aksiyonu ile ticket'ı `Pending Review`
durumuna alır. Sizin inbox'ınıza düşer.

### 5.3 Yönetici aksiyonu

- Durumu gözden geçirin.
- "Approve Resolution" → Resolved; veya "Return to Agent" → tekrar Under
  Investigation.
- Müşteriye cevap gerekirse iç yorum veya doğrudan yanıt yazın.

### 5.4 Hukuk / QA eskalasyonu

- Safety/Medical'de ek endişe varsa iç yorumla `@legal-team`, `@qa-lead`
  etiketleyin.
- Dışarıya (müşteriye) hiçbir karar iletilmesin, QA/Legal onay verene
  kadar.

---

## 6. Dashboard'lar: Helpdesk + Insights

### 6.1 Helpdesk Dashboard

Üst menü → **Dashboard**.

Sağlanan widget'lar:

- **Ticket volume** (son 30 gün, günlük chart)
- **Aging** — Açık ticket'ların yaş grupları (0-1 gün, 1-3, 3-7, 7+)
- **By Complaint Type** (pasta)
- **By Retailer** (bar)
- **By Brand** (bar)
- **SLA Compliance** (% yeşil/sarı/kırmızı)
- **CSAT ortalaması** (son 30 gün line chart)
- **Top Agents by CSAT** (tablo)

### 6.2 Insights (BI) Dashboard

Full stack'teki Insights app (https://delta.internal:8443 → Insights).
Cross-app veri: Helpdesk + ERPNext AR + CRM.

- **AR Aging + Open Complaints overlay** — hangi müşteride hem geç
  ödeme hem şikâyet var?
- **Complaint-to-Deduction conversion** — şikâyet ne kadarı deduction'a
  dönüşüyor?
- **Brand-level revenue vs complaint rate** — marka bazlı risk analizi.

### 6.3 Özel dashboard oluşturma

**Dashboard → + New** → widget'ları sürükle-bırak. Her agent veya takım
için özel dashboard yapılabilir.

---

## 7. Agent Performans İzleme (KPI)

### 7.1 Agent KPI ekranı

**Team → Agent Performance** → agent seçin.

| KPI | Formül | Hedef |
|---|---|---|
| First Response Time (FRT) | Ticket oluşmasından ilk reply'a kadar süre (iş saati) | <%95 SLA içinde |
| Resolution Time (RT) | Creation → Resolved (iş saati) | Pri ağırlıklı ortalama |
| Reopen Rate | Resolved sonrası Reopened olan / Total Resolved | <%10 |
| CSAT | 1-5 ortalama (son 90 gün) | ≥4.2 |
| Utilization | Aktif çalışılan saat / toplam iş saati | %70-85 |
| Tickets / Day | Ortalama günlük kapatma | Takıma göre |

### 7.2 1:1 review şablonu

Her 2 haftada bir agent ile 30-45 dk:

1. Son dönem KPI özeti (siz hazırlayın, print veya ekran paylaşımı).
2. Zorluk/endişe dinleme (açık soru: "Seni en çok ne zorluyor?").
3. Onlar için 1-2 hedef belirleme (örn. canned response kullanımı artsın).
4. Next review tarihi.
5. Gerekirse eğitim (KB makale, deduction workflow refresher).

---

## 8. Haftalık AR / Deduction Review Raporu

Kullanıcı notunda (`notes.md`) bahsedilen 2-haftalık AR review toplantısı
için otomatik rapor.

### 8.1 Rapor bölümleri

```
=== Delta Helpdesk Haftalık Rapor — {{ hafta }} ===

1. Genel Özet
   - Toplam açılan ticket: X
   - Toplam kapatılan: Y
   - Net değişim: +Z

2. Açık Şikâyet Kategorileri (özet)
   - Product Quality: A adet
   - Packaging Defect: B adet
   - Safety/Medical: C adet (EKSİ 1 → tek şikâyet = LOT #)
   - Shipping/Fulfillment (deduction): D adet

3. Deduction Takibi (detay)
   - Toplam açık deduction: $W (X adet)
   - >30 gün bekleyen: $V (Y adet) — Top 5 müşteri tablosu
   - Bu hafta dispute edildi: Z adet, $K
   - Bu hafta recovery: L adet, $M

4. SLA Performansı
   - Yeşil: X%, Sarı: Y%, Kırmızı: Z%
   - Breach count: N

5. Müşteri Memnuniyeti
   - CSAT ortalaması: 4.X/5
   - Negative feedback (≤2 puan): N adet (liste)

6. Yüksek Risk / Özel Dikkat
   - Safety/Medical henüz çözülmemiş: liste
   - Repeat complainants: liste
   - Credit hold önerilen müşteriler: liste
```

### 8.2 Otomatik üretim

**Reports → Delta Weekly Review** → Çalıştır → PDF/Excel olarak indir
veya email olarak yönetim listesine gönder (opsiyonel abonelik).

### 8.3 İlgili veri

- Tickets → HD Ticket (Helpdesk)
- Deductions → ERPNext (full stack) AR modülü (linked tickets via
  "Retailer" + "Reference Invoice" alanı)
- AR detay → NY AR takımının Excel takibi (import)

Insights ile yazılan "Delta Weekly Review" query'si rapor altyapısını
sağlar.

---

## 9. CSAT Anketleri ve Analizi

### 9.1 CSAT gönderimi

- Ticket `Resolved` olduktan 24 saat sonra otomatik email.
- 5-puan + opsiyonel açık uçlu yorum.

### 9.2 Analizi

**Insights → CSAT Dashboard**:

- Günlük trend (line chart).
- Agent bazlı dağılım.
- 1-2 puan veren müşteri ticket'larına drill-down (yorum oku).

### 9.3 Eyleme geçme

- Düşük puan → agent ile 1:1 review; yanıt tonu / empati / zamanlama
  faktörleri değerlendir.
- Sürekli düşük puan veren müşteri segmenti → ürün sorunu olabilir;
  QA'ya bildir.

### 9.4 CSAT anket içeriği özelleştirme

**Ayarlar → CSAT → Şablon Düzenle** → 2-3 soru ekleyin (sorun çözüldü mü,
Agent yardımcı mıydı, tekrar kullanır mısınız).

---

## 10. Workflow Onayları

`deployment/fixtures/ticket_workflow.json`'da tanımlı HD Ticket
workflow'unda, bazı geçişler manager onayı gerektirir:

- `Pending Review → Resolved` — Safety/Medical ticket'ın çözülmesi için.
- `Closed → Reopened` — kapalı ticket'ın yeniden açılması için.

### 10.1 Onay bekleyen ticket'lar

**Inbox → Pending My Approval** kuyruğu.

### 10.2 Onay süreci

1. Ticket'ı aç → Agent'ın önerdiği çözümü gözden geçir.
2. Tüm eklerin doğru olduğunu, dilin uygun olduğunu doğrula.
3. Safety/Medical ise QA/Legal etiketlenmiş mi kontrol et.
4. **"Approve Resolution"** → ticket Resolved olur.
5. Endişe varsa **"Return to Agent"** + iç yorum ile neden.

---

## 11. Delta'ya Özel Raporlar

### 11.1 Brand-bazlı şikâyet paneli

Pasta/bar chart; hangi markanın en çok şikâyet topladığı. Lot numarası
alanı eklenirse kaliteli analiz.

### 11.2 Retailer-bazlı deduction raporu

Perakendeci bazında açık dispute, $ tutar, yaş. Top 10 problematik perakendeci.

### 11.3 Risk Trend

Critical + High risk level ticket sayısının zaman içinde değişimi.

### 11.4 Repeat complainants

Son 90 gün / 180 gün / 365 gün — 3+ şikâyet açmış email adresleri. Her
biri için link tıklanabilir.

### 11.5 Rapor ihracı

- CSV, Excel, PDF
- Otomatik schedule (haftalık / aylık)
- Email distribution listesi

---

## 12. Audit Log Gözden Geçirme

**Ayarlar → Audit Log** (hem System Manager hem Support Manager erişebilir):

- Kim hangi ticket'ı değiştirdi?
- Atama değişiklikleri (kim, ne zaman).
- Durum değişiklikleri.
- İç yorumlar / reply'lar.
- CSV olarak export edilebilir.

### 12.1 Uyumluluk için kontrol listesi

Haftada 1 kez:

- [ ] Hassas müşteri bilgisine (PII) erişim yetkisiz mi?
- [ ] Delete veya bulk update var mı? (Normal değil.)
- [ ] Başarısız login attempt burst'ı (güvenlik)?

---

## 13. İki Haftalık Review Meeting Checklist'i

```
Delta Support — Bi-weekly Review
=====================================

Hazırlık (sizin tarafınızdan, toplantıdan 24 saat önce):
  [ ] Rapor: /Reports → Delta Weekly Review → CSV export
  [ ] CSAT trend ekran görüntüsü
  [ ] Top 5 repeat complainants listesi
  [ ] SLA breach detayları
  [ ] Agent bazlı performans özet (My Direct Reports)

Toplantı gündem (60 dk):
  00-05  Karşılama, önceki toplantının action item'ları
  05-15  KPI özet (volume, SLA, CSAT)
  15-30  Critical / Safety ticket review
  30-40  Deduction durum (AR takımı ile)
  40-50  Agent performans (1-2 öne çıkarma)
  50-60  Aksiyonlar, hedefler, sonraki toplantı

Post-meeting:
  [ ] Action item'ları ticket veya task olarak aç
  [ ] Toplantı özetini ilgili kişilere email ile gönder
  [ ] CSAT trendi negatifse root-cause analizi başlat
```

---

## 14. SSS

### "Bir agent SLA'yı sürekli kırıyor, ne yapmalıyım?"

1. Audit log ile ticket-specific neden(ler) tespit et.
2. 1:1 yap — iş yükü mü, bilgi eksikliği mi?
3. İş yükü ise → atama politikasını dengele.
4. Bilgi ise → eğitim / mentorluk.
5. Motivasyon/engagement ise → HR ile görüş.

### "Ticket volume normalden iki katına çıktı, ne olabilir?"

- Yeni bir ürün lansmanı mı?
- Perakendeci kampanyası sonrası deduction dalgası mı?
- Email sisteminden aynı ticket'ın duplicate'i mi (Message-ID dedup hook
  çalışıyor mu kontrol et)?
- Safety/Medical bir olay mı? (bir lot sorun çıkardıysa cluster olur)

### "Safety/Medical ticket'a müdahale etmeden önce kimi haberdar etmeliyim?"

1. QA lead (iç yorum + etiket).
2. Hukuk (gerekirse).
3. Marka müdürü.
4. Yönetim (CEO/CFO) — sadece crisis-level durumlarda.

### "Agent'ın yanlış yanıtını nasıl geri çekerim?"

Gönderilen email geri alınamaz. Alternatifler:

- Hızlıca takip email'i gönder ("önceki yanıtımızda karışıklık oldu...").
- Ticket'a "Retract" (geri çekildi) flag'i ekleyin (audit için).
- Gerekirse kişisel telefonla müşteriyi bilgilendirin.
- Agent ile 1:1 ve canned response revize.

### "Deduction'ları bir Insights query'sine nasıl çekerim?"

Insights'ta (full stack) yeni query:
```
SELECT t.name, t.subject, t.retailer, t.creation, ticket_deductions.amount
FROM `tabHD Ticket` t
LEFT JOIN ...
WHERE t.complaint_type = 'Shipping/Fulfillment'
  AND t.status IN ('Open', 'Under Investigation', 'Waiting Customer')
```
→ Dashboard widget olarak ekleyin.

### "Credit hold önerisi ne zaman yapmalıyım?"

- Müşterinin >60 gün gecikmiş ödemesi + kredi sigortası limitine yaklaşmış.
- Mevcut açık deduction ve ciddi şikâyet olduğu müşteri.
- Yönetime (Beha Bey / CFO) yüz yüze sun, sistem üzerinden flag at
  ("Sales Hold Recommended" custom alanı — varsa).

### "Raporlarım yavaş çalışıyor."

- Date range'i dar tutun (30-90 gün).
- Cross-app join yapmıyorsunuz değil mi? (Insights → Helpdesk vs
  ERPNext join maliyetli).
- Schedule ile gece otomatik ısınmış cache oluştur.

### "Agent'ımın hesabını nasıl suspend ederim?"

Agent'ların hesap açma/kapatma System Manager yetkisidir. IT'ye ticket
açın ya da Slack'ten bildirin. Geçici olarak atamalarını diğer Agent'lara
taşıyabilirsiniz.

### "Yeni bir Complaint Type eklemek istiyorum."

- Doğrudan ekleyemezsiniz; System Manager `fixtures/complaint-enums.md` ve
  `fixtures/complaint_type_master.json`'ı günceller, migration'ı
  tekrar çalıştırır.
- Fikir olgunlaşmışsa `04-sistem-yoneticisi-rehberi.md` yöntemiyle IT'den rica edin.

### "ABD ofisi agent'larım ile TR ofisi aynı ticket'larda çalışıyor; nasıl senkron kalıyoruz?"

- Atama alanı tek kişide olsun; diğer ekip iç yorumla katılsın.
- Her vardiya bitiminde "handoff" iç yorumu yazma disiplini
  (canned response olarak oluşturun — "Handoff to NY team").
- Real-time gerekiyorsa Slack'te ticket ID ile koordinasyon.

---

## Yardım ve Yol Haritası

- System Manager (IT) için rehber: [`04-sistem-yoneticisi-rehberi.md`](./04-sistem-yoneticisi-rehberi.md)
- Agent rehberi (ekibinize paylaşın): [`02-destek-temsilcisi-rehberi.md`](./02-destek-temsilcisi-rehberi.md)
- Full Suite kullanımı: [`05-full-suite-rehberi.md`](./05-full-suite-rehberi.md)
- SSS + Troubleshooting: [`06-sss-sorun-giderme.md`](./06-sss-sorun-giderme.md)
- Go-live hazırlık: [`07-go-live-checklist.md`](./07-go-live-checklist.md)
