# 02 — Destek Temsilcisi (Agent) Rehberi

Delta Brands Helpdesk'te şikâyetleri karşılayan, triage eden, müşteri ile
iletişim kuran, çözüme ulaştıran destek temsilcileri için kapsamlı rehber.

Hedef kitle: **Delta Support Agent** rolüne sahip kullanıcılar — NY AR takımı,
DBI Türkiye back-office ekibi (Aslı, Ayşe vb.), müşteri hizmetleri.

---

## İçindekiler

1. [Agent Rolü ve Sorumluluklar](#1-agent-rolü-ve-sorumluluklar)
2. [Inbox ve Kuyruk Yönetimi](#2-inbox-ve-kuyruk-yönetimi)
3. [Triage ve Önceliklendirme](#3-triage-ve-önceliklendirme)
4. [Atama (Assignment)](#4-atama-assignment)
5. [Yorum ve Yanıt — Dil & Ton](#5-yorum-ve-yanıt--dil--ton)
6. [Canned Responses / Macros](#6-canned-responses--macros)
7. [Merge / Split Ticket](#7-merge--split-ticket)
8. [Knowledge Base (KB) Linkleme](#8-knowledge-base-kb-linkleme)
9. [Ek Dosya, CC / BCC, Email Yönetimi](#9-ek-dosya-cc--bcc-email-yönetimi)
10. [Ticket Çözme, Kapatma, Yeniden Açma](#10-ticket-çözme-kapatma-yeniden-açma)
11. [Deduction Takibi (Özel Senaryolar)](#11-deduction-takibi-özel-senaryolar)
12. [Metrikler ve KPI'larım](#12-metrikler-ve-kpilarım)
13. [Klavye Kısayolları ve Verimlilik](#13-klavye-kısayolları-ve-verimlilik)
14. [SSS — Agent Senaryoları](#14-sss--agent-senaryoları)

---

## 1. Agent Rolü ve Sorumluluklar

Bir Delta Support Agent olarak sizden beklenenler:

- Atanmış ticket'ları zamanında gözden geçirmek (SLA içinde).
- Müşteriyle profesyonel, saygılı ve tutarlı dilde iletişim kurmak.
- Şikâyet detayını analiz edip doğru **Complaint Type** ve **Risk Level**
  ile etiketlemek.
- Gerekiyorsa ek belge/fotoğraf/örnek talep etmek.
- Dahili ekiplerle koordinasyon kurmak (iç yorumlar kullanarak).
- Çözüme ulaştıktan sonra özet ile ticket'ı kapatmak.
- SLA risk altındaysa yöneticiye eskale etmek.

**Yetkileriniz (Delta Support Agent rolü)**

| Eylem | Yetki |
|---|---|
| Atanmış / sahip olduğunuz ticket'ı oku / yaz | ✅ |
| Yeni ticket oluştur (atamayı kendinize) | ✅ |
| Ticket atamasını değiştir | ✅ (team içinde) |
| İç yorum yaz | ✅ |
| Müşteriye yanıt yaz | ✅ |
| Ticket silmek | ❌ |
| Ticket iptal etmek | ❌ (manager) |
| Rapor ihraç | ❌ |
| Email Account konfigüre et | ❌ |

---

## 2. Inbox ve Kuyruk Yönetimi

### 2.1 Ana ekranlar

```
┌─────────────────────────────────────────────────────────┐
│ [Delta Helpdesk]      [🔔 5] [Team ▾] [profil ▾]        │
├─────────────────────────────────────────────────────────┤
│ ← Filtre │                                              │
│ 📥 My Queue         │ Kuyruğum (8)                      │
│ 📂 Team Queue       │ ┌────┬──────────┬─────┬────────┐  │
│ 👥 Unassigned       │ │ ID │ Konu     │ Pri │ SLA    │  │
│ ⭐ Starred          │ ├────┼──────────┼─────┼────────┤  │
│ 🔎 Saved Searches   │ │1047│ Şişe akı │ Med │ 18s    │  │
│ 📊 Reports          │ │1044│ Safety...│Urg  │ 1.2s🔴 │  │
│                      │ └────┴──────────┴─────┴────────┘  │
└─────────────────────────────────────────────────────────┘
```

### 2.2 Kuyruk tanımları

| Kuyruk | Ne içerir |
|---|---|
| **My Queue** | Size atanmış ve durumu `Closed` olmayan ticket'lar |
| **Team Queue** | Ekibinizdeki herkese atanmış tüm ticket'lar (grup görünümü) |
| **Unassigned** | Kimseye atanmamış — ilk gelene çekmek için |
| **Starred** | İşaretlediğiniz önemli ticket'lar |
| **Saved Searches** | Kendi oluşturduğunuz filtre kombinasyonları (örn. "yüksek riskli Safety") |

### 2.3 Filtreler ve kayıtlı aramalar

Soldaki filtre paneli:

- **Status** — Open, Under Investigation, Waiting Customer, Resolved...
- **Priority** — Low / Medium / High / Urgent
- **Complaint Type** — Product Quality, Safety/Medical, Packaging Defect, vb.
- **Brand** — marka bazlı
- **Retailer** — perakendeci bazlı (DG, Walgreens, Walmart, Amazon, vb.)
- **Risk Level** — Low / Medium / High / Critical
- **Tarih** — oluşturulma, son güncelleme
- **Assigned to** — benim / başkası

Bir filtre kombinasyonunu çalıştırdıktan sonra üst köşedeki **"Kaydet"**
butonu ile "Saved Search" olarak kaydedebilirsiniz; sol panelden
tek tıkla tekrar erişilir.

### 2.4 Günlük akış önerisi

1. Güne **Unassigned** kuyruğunu kontrol ederek başlayın — Safety/Medical
   olanları hemen üstlenin.
2. **My Queue**'yu öncelik sırasına göre (Urgent → Low) dolaşın.
3. Her ticket'ta 10-15 dk'dan fazla takılıyorsanız iç yorum ile durum
   belirtin ve Waiting Customer'a alın veya yöneticiye eskale edin.
4. Öğle / akşam sonu bir kez daha **SLA risk** filtresini çalıştırın —
   yanmaya yakın ticket kalmamalı.

---

## 3. Triage ve Önceliklendirme

### 3.1 İlk inceleme (ilk 5 dakika)

Her yeni ticket için soruları geçin:

1. **Bu Safety/Medical mi?** — Evet ise sistem otomatik Urgent yapmıştır,
   siz de kişisel olarak yöneticiyi bilgilendirin.
2. **Şikâyet Tipi doğru mu?** — Değilse düzeltin.
3. **Eksik bilgi var mı?** — Varsa önce müşteriye net sorularla geri dön
   (Waiting Customer).
4. **Tekrar eden şikâyetçi mi?** — `repeat_complainant` işaretliyse, bu
   müşteriye özel dikkat gerekir; yöneticinizin bilgisi olsun.
5. **Perakendeci belli mi?** — Deduction takibi için kritik.

### 3.2 Öncelik atama

| Öncelik | Koşul | İlk yanıt SLA |
|---|---|---|
| Urgent | Safety/Medical, basın/sosyal medya riski, büyük müşteri eskalasyonu | 2 saat |
| High | Tekrar eden ciddi şikâyet, kurumsal müşteri | 8 saat |
| Medium | Standart B2C / B2B şikâyet | 24 saat |
| Low | Bilgi talebi, yorum, iade isteği | 72 saat |

**Kural:** Öncelik Risk Level ile tutarlı olmalı. Critical risk → Urgent
öncelik. Sistem Safety/Medical'i otomatik ayarlar; diğer durumlarda sizin
sorumluluğunuzdadır.

### 3.3 SLA takibi

Her ticket'ın başında renkli bir SLA göstergesi vardır:

- 🟢 Yeşil: SLA'nın <%50'si kullanıldı
- 🟡 Sarı: %50-%80 (yanıt planlayın)
- 🔴 Kırmızı: >%80 (acil eylem veya yöneticiye eskalasyon)

Sistem %80'e ulaşıldığında bir notification gönderir ("SLA Breach Warning").

---

## 4. Atama (Assignment)

### 4.1 Kendine atama (self-assign)

**Unassigned** kuyruğundaki bir ticket'ı seçip sağ üstte **"Bana Ata"**
butonuna tıklayın veya `Ctrl+Shift+A` (varsayılan shortcut) kullanın.

### 4.2 Başka bir Agent'a atama

Ticket detayı → Sol panel → **"Atama"** → Kullanıcı seçin.

> **İlke:** Başkasına atarken, **neden** atadığınızı iç yorum olarak yazın.
> Örn. "Marka Clarisse uzmanı, Ayşe Hanım daha hızlı çözer."

### 4.3 Takım değişikliği

Kendi takımınızın dışına atama yapmanız gerekiyorsa (örn. ABD AR takımı),
yöneticinize bildirip onun atama yapmasını isteyin — agent olarak
takım değiştirme yetkiniz yoktur.

### 4.4 Round-robin / otomatik atama

Yönetici tarafından bir Assignment Rule tanımlanmışsa, yeni gelen
ticket'lar otomatik olarak takım üyeleri arasında round-robin dağıtılır.
`03-yonetici-rehberi.md`'de detaylı.

### 4.5 Atanmış ticket'ı bırakma (unassign)

Sağ panel → Atama → "Kaldır". Müşteriye fark ettirmeden yapın; iç yorum
ile gerekçesini yazın.

---

## 5. Yorum ve Yanıt — Dil & Ton

### 5.1 İki tür yazı

| Tür | Görür | Kullanım |
|---|---|---|
| **Müşteri yanıtı** (Reply) | Şikâyet sahibi + CC'li herkes | Dış iletişim |
| **İç yorum** (Internal Comment) | Sadece Delta Brands ekibi | Not alma, koordinasyon |

Bu ikisi görsel olarak farklı renkte gösterilir: mavi = dış yanıt,
sarı/gri arka plan = iç yorum. Karıştırmamaya **özen gösterin**.

### 5.2 Dış yanıt tonu

- **Hitap:** "Merhaba Ayşe Hanım," veya "Dear Mr. Smith," (dile göre).
- **Empati:** Şikâyetin kabul edildiğini, önemsendiğini ifade edin.
- **Aksiyon:** Ne yaptığımızı / yapacağımızı net anlatın.
- **Zaman:** Bir sonraki adımın zamanı belirtin ("24 saat içinde
  laboratuvar sonucu gelince size dönüyorum").
- **İmza:** Otomatik imza blokunuz varsa kontrol edin.

**Yapılmaması gerekenler**

- Suçlayıcı dil ("yanlış kullanmış olabilirsiniz")
- Aşırı resmi jargon
- Yasal tehdit (Safety/Medical olmadıkça hukuka eskale edin)
- Dahili süreçlerden bahsetme ("BT sistemi çökük", "Müdürüm karar vermedi")

### 5.3 İç yorum kullanımı

Dahili koordinasyon için:

- "Aslı Hanım, bu Clarisse lot #7842 şikâyeti — laboratuvar sonucu nerde?"
- "CC-1019 ile aynı müşteri; eski yazışmaları kontrol ettim."
- "Yönetici onayı bekliyorum (credit hold kararı)."

İç yorumlarda `@kullanıcı-adı` ile bir ekip üyesini etiketleyebilirsiniz;
bildirim alır.

---

## 6. Canned Responses / Macros

Sık kullanılan yanıt şablonları — zaman kazandırır, tutarlılık sağlar.

### 6.1 Kullanma

Yanıt kutusunun altındaki 📋 ikonuna tıklayın → şablon seçin → metin
önceden doldurulur → isme göre uyarlayıp gönderin.

### 6.2 Ekip şablonları (örnekler)

| Kısa ad | Ne zaman |
|---|---|
| `tr_hosgeldin` | TR — İlk karşılama, bilgi istemek |
| `en_welcome` | EN — First response, info request |
| `tr_fotograf_rica` | Fotoğraf talebi |
| `tr_iade_prosedur` | İade süreci açıklaması |
| `tr_cozuldu_ozeti` | Çözüm özeti (Resolved status'a geçerken) |
| `tr_onayaniz_var_mi` | Çözüm onayı sorma |
| `deduction_investigation` | Deduction için portal araştırmasına başlıyoruz |
| `safety_medical_ack` | Safety/Medical aldık, doktorla görüşüyoruz |

### 6.3 Kendi şablonunuzu oluşturma

Ayarlarım → Canned Responses → "+ Yeni" → Başlık, kısa ad, içerik.

Placeholders: `{{customer_name}}`, `{{ticket_id}}`, `{{brand}}`, `{{agent_name}}` otomatik doldurulur.

### 6.4 Takım genelinde şablon

Yöneticiniz "Team-wide" olarak işaretli şablonlar oluşturur; siz
kullanırsınız, düzenleyemezsiniz.

---

## 7. Merge / Split Ticket

### 7.1 Merge (birleştirme)

Aynı müşteri iki kez şikâyet açtıysa veya iki agent aynı konuda ayrı
ticket'larda çalışıyorsa:

1. "Ana" ticket'ı açın (genelde en eski olan).
2. Sağ üst menü → **Merge** → diğer ticket ID'sini girin.
3. "Merge" onayla.

Sonuç: iki ticket tek bir ticket olur, ikinci ticket "Merged" durumuna
geçer ve bir yorum eklenir ("This was merged into CC-1047").

### 7.2 Split (bölme)

Bir ticket birden fazla farklı konu içeriyorsa:

1. Ticket detayında → **"Split"** menüsü (Agent Manager yetkisi gerekir;
   size yoksa yöneticinizden rica edin).
2. Hangi yorum/ek yeni ticket'a gidecek seçin.
3. Yeni ticket oluşur; eski ticket'ta referans kalır.

---

## 8. Knowledge Base (KB) Linkleme

Delta'nın bilgi bankası (örn. "Safety/Medical nasıl yönetilir",
"Clarisse ürün iade politikası") ticket'a linklenebilir.

- Yanıt yazarken 📚 ikonu → KB içinde ara → makaleyi seç → otomatik
  link eklenir.
- Müşteri link'e tıkladığında KB makalesi açılır.

Bilgi bankası içeriği için `03-yonetici-rehberi.md` → "KB Yönetimi"
bölümüne bakın.

---

## 9. Ek Dosya, CC / BCC, Email Yönetimi

### 9.1 Ek dosya ekleme

- Reply kutusu → 📎 → dosya seç.
- Max 25 MB / dosya; yanıtınıza eklenip karşıya gider.
- Bir dahili belgeyi (örn. laboratuvar raporu) eklemek istemiyorsanız,
  sadece **iç yorum** olarak ekleyin.

### 9.2 CC / BCC

- **CC**: Yanıtın kopyası bir başkasına da gitsin.
- **BCC**: Görünmez CC — müşterinin görmediği kopya.

Çok kullanılan BCC: ilgili yönetici, ürün geliştirme ekibi, legal.

### 9.3 Email'i manuel olarak ticket'a eklemek

Müşteri size direkt email attığında (helpdesk'e değil), email'i
`record_new_complaint@deltabrands.com`'a forward edin — yeni ticket oluşur
veya mevcut ticket'ın referans ID'si subject'te varsa ona eklenir.

**Forward ederken:** "FW:" veya "Fwd:" prefix'ini bırakın; Message-ID
farklı olsa da, subject matching ile ilişkilendirilir. Emin değilseniz
ticket detayında "Email Ekle" ile manuel yapıştırın.

---

## 10. Ticket Çözme, Kapatma, Yeniden Açma

### 10.1 Çözüm (Resolved) öncesi checklist

- [ ] Müşteriye son bir özet yanıt yazıldı mı?
- [ ] Tüm gerekli alanlar dolu mu (Brand, Complaint Type, Retailer)?
- [ ] İlgili ekler eklendi mi?
- [ ] Yönetici onayı gerektiren durum yok mu?
- [ ] Safety/Medical ise, risk değerlendirme yapıldı mı?

### 10.2 Çözme

Sağ üst → **"Resolve"** → kısa bir çözüm özeti yazın → Kaydet.

- Durum `Resolved` olur.
- Müşteriye otomatik email gider (çözüm özetiyle).
- 5 iş günü yanıt gelmezse sistem otomatik `Closed`'a geçer.

### 10.3 Kapatma (Closed)

Yönetici yetkisi gerektirir. Agent olarak siz Resolved'da bırakırsınız;
sistem veya yönetici Closed yapar.

### 10.4 Yeniden Açma (Reopen)

- Müşteri "Sorun devam ediyor" derse: ticket detayında **"Reopen"**
  butonuna tıklayın.
- Öncelik otomatik olarak bir seviye yükselir.
- Aynı Agent'a (size) yeniden atanır.

### 10.5 Close reasons (opsiyonel)

Kapatırken neden belirtebilirsiniz: `Çözüldü`, `Tekrar`, `Spam`,
`Müşteri Geri Çekildi`, `Kapsam Dışı`. Bu metrikleri yönetici raporlarında
kullanır.

---

## 11. Deduction Takibi (Özel Senaryolar)

Delta Brands'ta en yüksek iş yükü olan kategori. Özel ilkeler:

### 11.1 Genel akış

```
1. Email / portal / SM'den deduction bildirimi gelir
2. Ticket oluşur → Complaint Type = "Shipping/Fulfillment"
3. Sebep tespiti:
    a. Email görüşmesiyle (DG)
    b. Portal'a girip (Walgreens, Walmart Retail Link)
    c. SM veya Broker ile teams/phone görüşme
4. Sebep kategorileri:
    - Late shipment
    - Damage
    - Shortage
    - Overage
    - Bad pallet
    - Bad packing list
    - Wrong item
    - Unauthorized substitution
    - Other (serbest metin)
5. Aksiyon:
    a. Bizim kabahatimiz → dispute etme, accrue
    b. Bizim kabahatimiz değil → dispute et (portal veya email)
    c. Belirsiz → ek evrak iste
6. Uzun süreli takip (aylar / yıllar)
    - Her 30 günde bir portal kontrolü
    - Ödeme gelince "Resolved"
    - İptal edilirse "Closed" + kayıt tutma
```

### 11.2 Perakendeci bazlı özel notlar

| Retailer | Deduction kanalı | Özel not |
|---|---|---|
| Dollar General (DG) | Email chain, manuel | 2022'den kalma dispute'lar hâlâ açılabilir; sabır |
| Walgreens | Portal (RetailLink benzeri) | Her ay toplu inceleme; portalı bookmark'layın |
| Walmart | RetailLink portal | Disput window dar; hızlı dönüş şart |
| Dollar Tree | Ayda 1 email | Batch alıp toplu yanıt |
| Amazon Vendor | Vendor Central portal | Varsa broker desteği al |

### 11.3 Ticket kapama kriterleri (deduction)

- Ödeme geldi mi? → Müşteri kaydına göre kontrol et.
- Dispute kabul/ret mi? → Portal veya email yanıtına göre.
- Hangi kategoride "yazıldı" / "kapatıldı"? → Raporda görünmesi için
  doğru close reason seç.

### 11.4 İlgili ekipler

- NY AR takımı — deduction'ın ilk karşılayıcısı
- DBI Türkiye back office (Aslı, Ayşe) — portal araştırması,
  evrak hazırlama, yazışma takibi
- Sales Manager / Broker — müşteri ile yüz yüze görüşme gereken durumlarda

İç yorumda `@` ile ilgili kişiyi etiketleyin.

---

## 12. Metrikler ve KPI'larım

Ayarlarım → **"Performansım"** ekranında kendi metrikleriniz:

| Metrik | Hedef |
|---|---|
| First Response Time (ilk yanıt süresi) | SLA içinde %95 |
| Resolution Time (çözüm süresi) | Ortalama <48 saat (öncelik ağırlıklı) |
| Reopen Rate | %10'un altında |
| CSAT (müşteri memnuniyeti) | Ortalama 4.2/5 ve üstü |
| My Queue Volume | Gün sonu 15'in altında |
| SLA Breach Count | 0 tercih |

Bu veriler yöneticinizin dashboard'unda da görünür; 2 haftada bir birlikte
review edilir.

---

## 13. Klavye Kısayolları ve Verimlilik

| Kısayol | İşlev |
|---|---|
| `g` + `q` | My Queue'ya git |
| `g` + `u` | Unassigned'a git |
| `g` + `d` | Dashboard |
| `j` / `k` | Sonraki / önceki ticket (liste içinde) |
| `r` | Ticket'ı açınca yanıt kutusuna odaklan |
| `i` | İç yorum kutusuna odaklan |
| `a` | Bana ata |
| `Ctrl+Enter` | Yanıtı gönder |
| `s` | Star (işaretle) |
| `/` | Arama |
| `?` | Tüm kısayollar |

**Verimlilik ipuçları**

- Canned responses kitlenize 10-15 tane standart cevap ekleyin, `Tab`
  tuşuyla hızla doldurun.
- Saved Searches kullanarak "My Urgent", "Waiting >3 days" gibi kutular kurun.
- Müşteriden beklerken "Waiting Customer" durumuna alın — kuyruğunuz temiz kalır.
- Toplu atamada (liste ekranından birden fazla seçim + "Actions" menüsü)
  5 ticket'ı bir hamlede yönlendirebilirsiniz.

---

## 14. SSS — Agent Senaryoları

### "Müşteri aynı konuyu 5 farklı email ile gönderdi. Ne yapmalıyım?"

Merge et. Ana ticket ol, diğerlerini merge edin. Müşteriye:
"Aynı konudaki diğer email'lerinizi tek ticket'ta birleştirdim, takip
kolaylaşacak" deyin.

### "Safety/Medical bir ticket aldım, ne yapmalıyım?"

1. Sistem otomatik olarak Urgent'a yükseltti ve yöneticinize bildirim attı.
2. Müşteriye hemen kabul yanıtı yazın: "Yaşadığınız durumu ciddiye alıyoruz..."
3. İç yorum ile yöneticinizi yüz-yüze/Slack'ten de haberdar edin.
4. Doktor/eczacı konsültasyonu gerekiyorsa, hukuk/QA ekibine (iç yorum +
   @etiket) eskale edin.
5. Müşteriye fazladan bilgi vermeden (hukuk tarafından onaylanana kadar)
   net kalın; ürün/lot bilgisi isteyin.

### "Müşteri sinirli, küfür etti, nasıl cevap veririm?"

- Soğukkanlı kalın. Agresif kelimelere cevap vermeyin.
- "Yaşadığınız sorunun sizi üzdüğünü anlıyorum. Size yardım etmek için
  buradayım; şu bilgileri paylaşır mısınız?" tarzında çerçeveleyin.
- Kişisel saldırı devam ederse: iç yorum → yönetici etiketi → yönetici
  devreye girer.

### "Bir deduction 2 yıldır açık ve hâlâ ödenmedi. Kapatmalı mıyım?"

Hayır. NY AR takımıyla mutabık olmadan deduction ticket'larını
kapatmayın — 2022'den kalma örnekler ödendi. İç yorumla ekibe durum
sorun. Max 6 aylık aktif aksiyon olmayan'lar için yöneticinizle
"closed with no recovery" kararı alın.

### "Yanlışlıkla müşteriye iç yorum atacaktım, reply'a yazdım, gönderdim. Ne yaparım?"

- Yeni bir reply ile özür dileyin.
- Yöneticinize iç yorum + etiket ile bildirin.
- Yöneticiniz gerekirse "Retract" (geri çekme) yapabilir (email geri
  alınamaz ama ticket'ta işaretlenir).

### "Ticket kimseye atanmadan 4 saat durdu, kime soracağım?"

Unassigned kuyruğu yöneticinin dikkat alanındadır. İç yorumla
"yardım gerekiyor, assign edilmedi" notu ekleyin; yöneticiniz dağıtımı
yapar. Acil SLA riski varsa yöneticinize doğrudan mesaj atın.

### "CSAT skorum düşük, nasıl iyileştiririm?"

- Yöneticinizle 1:1 review yapın.
- Son 10 ticket'ın yanıt zincirlerini okuyun — empati / net anlatım /
  zamanlamada fark görülüyor mu?
- Canned response kullanımınızı gözden geçirin; soğuk mu?
- Müşterinin ismini mutlaka kullanın.

### "Ticket listesi çok yavaş açılıyor."

- Filtrelerinizi daraltın (örn. son 30 gün, kendi queue'nuz).
- Tarayıcı cache'i temizlemeyi deneyin.
- Devam ederse yöneticiye/IT'ye bildirin — arka planda index sorunu olabilir.

### "TR ve ABD ofisi aynı ticket üzerinde çalışıyoruz; koordinasyon nasıl?"

- Sadece iç yorum kullanın (müşteri görmez).
- `@` ile etiketleyin; bildirim gerçek zamanlı.
- Çakışma olmaması için "Atama" alanını güncel tutun — kim o an baş
  sorumlu.

### "Email ile gelen ek dosyayı indiremiyorum (0 byte)."

- Email Account mail-ekleme boyut limitini aşmış olabilir (25 MB).
- Müşteriden WeTransfer / Google Drive linki isteyin.
- Problem sistemik ise IT'ye bildirin.

---

## Yardım

- **Ekip shift lideri:** Günlük sorun için ilk başvuru.
- **Yönetici:** SLA kırılma riski, rol/yetki sorunu, eskalasyon.
- **IT Slack:** `#helpdesk-support` — sistem sorunları.
- **Rehberler:**
  - [`01-son-kullanici-rehberi.md`](./01-son-kullanici-rehberi.md) — son kullanıcı bakışı
  - [`03-yonetici-rehberi.md`](./03-yonetici-rehberi.md) — yönetici & raporlama
  - [`06-sss-sorun-giderme.md`](./06-sss-sorun-giderme.md) — detaylı SSS
