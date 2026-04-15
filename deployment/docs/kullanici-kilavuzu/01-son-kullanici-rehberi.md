# 01 — Son Kullanıcı Rehberi

Delta Brands Helpdesk'e ilk kez giren son kullanıcılar ve müşteriler için
adım adım kullanım rehberi. Hedef kitle: Delta Brands çalışanları
(şikâyet kayıt eden, takip eden) ve müşteri portalını kullanan B2C/B2B
şikâyet sahipleri.

---

## İçindekiler

1. [Giriş](#1-giriş)
2. [Sisteme Erişim](#2-sisteme-erişim)
3. [İlk Giriş (Login)](#3-ilk-giriş-login)
4. [Dashboard Tanıtımı](#4-dashboard-tanıtımı)
5. [Şikâyet / Ticket Oluşturma](#5-şikâyet--ticket-oluşturma)
6. [Kendi Ticket'larımı Takip Etme](#6-kendi-ticketlarımı-takip-etme)
7. [Ticket Detayı: Yorum, Ek Dosya, Durum](#7-ticket-detayı)
8. [Müşteri Portalı (Customer Portal)](#8-müşteri-portalı)
9. [Bildirimler](#9-bildirimler)
10. [Mobil Erişim ve Klavye Kısayolları](#10-mobil-erişim-ve-klavye-kısayolları)
11. [Sık Sorulan Sorular](#11-sık-sorulan-sorular-sss)

---

## 1. Giriş

Delta Brands Helpdesk, tüketici ve B2B müşteri şikâyetlerini tek bir yerden
kayıt altına alan, takip eden ve raporlayan bir sistemdir. Microsoft Forms
ve SharePoint List'e dayalı eski süreç yerini buna bırakmıştır.

**Ne yapabilirsiniz?**

- Yeni şikâyet kaydı açabilirsiniz (form veya email ile).
- Kendi açtığınız şikâyetleri takip edebilirsiniz.
- Şikâyet sahibi olarak yanıt yazabilir, fotoğraf ekleyebilirsiniz.
- Çözüm geldikten sonra memnuniyet anketine yanıt verebilirsiniz.

**Ne yapamazsınız?** (Agent veya Yönetici rolü gerekir)

- Başka kullanıcıların şikâyetlerini görüntülemek
- Şikâyet silmek
- Sistem ayarlarını değiştirmek

Agent ve Yönetici işlemleri için:
- `02-destek-temsilcisi-rehberi.md`
- `03-yonetici-rehberi.md`
- `04-sistem-yoneticisi-rehberi.md`

---

## 2. Sisteme Erişim

| Kullanım | Adres | Koşul |
|---|---|---|
| Ofis içi bilgisayar | `https://helpdesk.deltabrands.internal` | TR ofis LAN'ında |
| Ofis içi bilgisayar (tam suite) | `https://delta.internal:8443` | TR ofis LAN'ında |
| ABD ofisi bilgisayarı | `https://helpdesk.deltabrands.internal` | ABD ofisinde Tailscale Subnet Router kurulu |
| Evden / dışarıdan | `https://helpdesk.deltabrands.internal` | Tailscale VPN client'ı yüklü ve giriş yapılmış |

> **Not:** ABD ofisinde çalışıyorsanız, cihazınıza hiçbir VPN client'ı
> kurmanız gerekmez. Ofis ağındaki `us-gw` cihazı (Raspberry Pi) trafiği
> otomatik olarak TR'ye yönlendirir. Detay: `04-sistem-yoneticisi-rehberi.md`
> bölüm "LAN + Tailscale Erişimi".

**Tarayıcı gereksinimleri**

- Chrome 110+, Firefox 115+, Safari 16+, Edge 110+ desteklenir.
- TLS 1.2+ zorunludur.
- Self-signed CA uyarısı görürseniz (ilk ziyarette), IT yardımı alın —
  mkcert local CA sertifikası yüklenmelidir (LAN-SETUP.md §4.3).

---

## 3. İlk Giriş (Login)

### 3.1 Giriş ekranı

```
┌──────────────────────────────────────────────┐
│       Delta Helpdesk — Giriş                 │
│                                              │
│   Email:   [_______________________]        │
│   Şifre:   [_______________________]        │
│                                              │
│   [ Giriş Yap ]    Şifremi unuttum →        │
└──────────────────────────────────────────────┘
```

**Adımlar**

1. Tarayıcıdan `https://helpdesk.deltabrands.internal` adresini açın.
2. Size tahsis edilen kurumsal email adresinizi girin (`ad.soyad@deltabrands.com`).
3. IT'den aldığınız geçici şifreyi girin.
4. İlk girişte sistem yeni şifre belirlemenizi isteyecektir.

### 3.2 Şifre politikası

- Minimum 12 karakter
- En az 1 büyük harf, 1 küçük harf, 1 rakam, 1 özel karakter
- Son 5 şifreniz tekrar kullanılamaz
- 90 günde bir yenilenir

### 3.3 Şifremi unuttum

1. Giriş ekranında "Şifremi unuttum" linkine tıklayın.
2. Email adresinizi girin.
3. Birkaç dakika içinde sıfırlama linki email ile gelir.
4. Link 1 saat geçerlidir; süresi dolarsa tekrar talep edin.

### 3.4 İki Faktörlü Kimlik Doğrulama (2FA)

Yönetici ve Agent Manager rolleri için 2FA zorunludur; son kullanıcılar
için isteğe bağlıdır.

- **Etkinleştirme:** Sağ üst profil → _Ayarlarım_ → _Güvenlik_ → _2FA_.
- **Uygulama:** Google Authenticator, Microsoft Authenticator veya Authy.
- Kurtarma kodlarını güvenli bir yere not edin (telefonunuzu kaybederseniz).

---

## 4. Dashboard Tanıtımı

Giriş yaptığınızda görülen ana ekran rolünüze göre değişir:

### 4.1 Son Kullanıcı / Müşteri görünümü

```
┌──────────────────────────────────────────────────────┐
│ [Delta Helpdesk]                   [🔔 2] [profil ▾] │
├──────────────────────────────────────────────────────┤
│                                                      │
│  ┌─────────────────┐  ┌──────────────────────────┐ │
│  │ + Yeni Şikâyet  │  │ Son Bildirimlerim (2)    │ │
│  │                 │  │ • CC-1047 yanıtlandı     │ │
│  │  Hızlı form     │  │ • CC-1042 çözüldü        │ │
│  └─────────────────┘  └──────────────────────────┘ │
│                                                      │
│  Aktif Şikâyetlerim (3)                             │
│  ┌──────┬──────────────────┬──────────┬──────────┐ │
│  │ ID   │ Konu             │ Durum    │ Güncellendi │
│  ├──────┼──────────────────┼──────────┼──────────┤ │
│  │ 1047 │ Şişe akıyor      │ Beklemede│ 2 saat    │ │
│  │ 1042 │ Koku beklenenden │ Çözüldü  │ Dün      │ │
│  │ 1033 │ Yanlış ürün      │ Soruşturma│ 3 gün    │ │
│  └──────┴──────────────────┴──────────┴──────────┘ │
└──────────────────────────────────────────────────────┘
```

**Ana öğeler**

- **Sol üst:** Logo; tıklayınca dashboard'a döner.
- **Sağ üst:** Bildirim zili (okunmamış sayısı), profil menüsü.
- **"+ Yeni Şikâyet"**: Form açar.
- **Son Bildirimlerim:** En son 5 ilgili bildirim.
- **Aktif Şikâyetlerim:** Kapanmamış ticket'larınız.

### 4.2 Profil menüsü

Sağ üst köşedeki avatarınıza tıklayınca açılır:

- **Ayarlarım** — dil (TR/EN), saat dilimi, 2FA, şifre değiştirme.
- **Tema** — Açık / Koyu / Sistem.
- **Bildirim Tercihleri** — hangi olaylar için email almak istersiniz.
- **Çıkış Yap** — oturumu kapatır.

---

## 5. Şikâyet / Ticket Oluşturma

Üç yol vardır:

### 5.1 Web formu ile (önerilen)

Dashboard'da **"+ Yeni Şikâyet"** butonuna tıklayın. Açılan form:

```
┌──────────────────────────────────────────────┐
│  Yeni Şikâyet Kaydı                          │
├──────────────────────────────────────────────┤
│  Konu *         : [__________________]       │
│  Açıklama *     : [                  ]       │
│                  [                  ]       │
│                                              │
│  -- Şikâyet Bilgileri --                     │
│  Kaynak         : ( ) Consumer  (•) B2B      │
│  Marka          : [ Great Scents  ▾ ]        │
│  Şikâyet Tipi * : [ Product Quality ▾ ]      │
│  İletişim Şekli : [ Email        ▾ ]         │
│  Perakendeci    : [ Dollar General ]         │
│                                              │
│  -- Araştırma --                             │
│  ☐ Fotoğraf aldım    ☐ Örnek iade alındı     │
│  ☐ Takip gerekli                             │
│                                              │
│  Ek Dosyalar   : [ + Dosya Ekle ]            │
│                                              │
│           [ İptal ]  [ Kaydet ve Gönder ]    │
└──────────────────────────────────────────────┘
```

**Zorunlu alanlar**

- **Konu:** Kısa, tek satır; örn. "Şişe kapağından sızıntı"
- **Açıklama:** Detaylı anlatım — ne, ne zaman, nerede, nasıl.
- **Şikâyet Tipi:** Ürün Kalitesi / Paketleme Hatası / Safety-Medical / vb.

**Önemli alan notları**

| Alan | Ne girmeli |
|---|---|
| Kaynak | Tüketici B2C mi, B2B müşterisi/distribütör mü |
| Marka | Şikâyet edilen ürünün markası (GS, PH, HS, LSS, PC, Shea, Clarisse, BL, Other) |
| Şikâyet Tipi | **Safety/Medical** seçilirse otomatik eskale olur — sadece gerçek güvenlik/sağlık durumları için |
| Perakendeci | Ürün nereden satın alındı (Dollar General, Walgreens, Amazon, vb.) |
| Risk Level | Sistem otomatik belirler; elle değiştirmeyin |

**Ek dosya**

- Kabul edilen formatlar: JPG, PNG, HEIC, PDF, MP4, DOCX, XLSX.
- Maksimum 25 MB/dosya, 100 MB/ticket.
- Fotoğraflar otomatik olarak küçük önizleme ile görüntülenir.

Kaydet dedikten sonra yeni ticket bir `CC-####` numarası alır ve
Agent'a atanır.

### 5.2 Email ile

Şikâyet göndermek için:

- **Adres:** `record_new_complaint@deltabrands.com`
- **Konu:** Anlamlı bir başlık (ticket konusu olur).
- **Gövde:** Detaylı anlatım.
- **Ek:** İstenilirse fotoğraf/PDF; 25 MB/dosya limiti.

Sistem email'i alır almaz bir ticket oluşturur ve sizi hem ticket
sistemi içinden hem email ile bilgilendirir. Eğer email'iniz tanınan
bir kullanıcıdan geldiyse, ticket otomatik olarak hesabınıza eklenir.

> **Not:** Aynı email birden fazla kez gelirse (örn. reply-all'lardan),
> sistem Message-ID başlığını kontrol ederek tekrarları filtreler —
> aynı şikâyet iki kez kaydedilmez.

### 5.3 Müşteri portalı üzerinden (kayıtsız)

Müşteriler (özellikle B2C tüketiciler) için kayıt gerektirmeyen bir
self-service form da vardır:

- **URL:** `https://helpdesk.deltabrands.internal/support` (sadece
  portal — iç sistemin farklı bir kısmı)
- Email doğrulama ile anonim kayıt açılır.
- Detay: [Bölüm 8](#8-müşteri-portalı)

---

## 6. Kendi Ticket'larımı Takip Etme

### 6.1 Liste ekranı

Sol menü → **"Ticket'larım"** veya dashboard'daki tablo.

- **Filtreler:** Durum, Tarih aralığı, Marka, Tip.
- **Sıralama:** Son güncellenen / oluşturulma tarihi / öncelik.
- **Hızlı arama:** ID, konu veya kelime ile arama.

### 6.2 Durum anlamı

| Durum | Anlam |
|---|---|
| Open | Yeni açılmış, henüz Agent atanmadı |
| Under Investigation | Agent soruşturuyor |
| Waiting Customer | Sizden ek bilgi bekleniyor — yanıt verin |
| Pending Review | Yönetici onayı bekleniyor |
| Resolved | Çözüldü; kapatılmadan önce kısa süre bekler |
| Closed | Kapatıldı; CSAT anketi gelebilir |
| Reopened | Siz veya Agent yeniden açtı |

### 6.3 Arama

Üst menüdeki arama kutusu:

- `CC-1042` → ID ile doğrudan
- `şişe akıntı` → konu/açıklama içinde tam metin
- `brand:Great Scents` → belirli marka
- `status:Open created:>2026-04-01` → gelişmiş filtre

---

## 7. Ticket Detayı

Bir ticket'a tıklayınca açılan sayfa:

```
┌──────────────────────────────────────────────────────┐
│ CC-1047 — Şişe akıntısı                              │
│ Durum: Waiting Customer  Öncelik: Medium  SLA: 18s   │
├──────────────────────────────────────────────────────┤
│  Konu, açıklama, alanlar (sol 2/3)                   │
│  Ekler (küçük resimler)                              │
├──────────────────────────────────────────────────────┤
│  Aktivite (zaman çizgisi):                           │
│   • Agent Ayşe — Fotoğraf rica ediyor [dün 14:20]   │
│   • Siz — Fotoğraf yükledim [dün 15:05]             │
│   • Agent Ayşe — Inceleniyor [bugün 09:12]          │
├──────────────────────────────────────────────────────┤
│  [ Yanıt Yaz ] [ + Dosya Ekle ] [ Kapatıldı Onayla ] │
└──────────────────────────────────────────────────────┘
```

### 7.1 Yanıt Yazma

- **Müşteri yanıtı:** Karşı tarafın göreceği şekilde yanıtlar.
- **İç yorum:** Sadece Delta Brands agent ve yöneticilerinin göreceği
  not. Son kullanıcı bu yorumları görmez, yazamaz.

Metin kutusunun altındaki 📎 ikonu ile ek dosya da yanıtla birlikte
gönderilebilir.

### 7.2 Ek Dosya Yükleme

- Bir dosyayı sürükle-bırak ya da "+ Dosya Ekle" ile seçin.
- Yükleme sırasında ilerleme çubuğu görünür.
- Yüklenen dosyalar sağ panelde "Ekler" altında listelenir.
- Silme yetkisi: yalnızca dosyayı yükleyen kişi (siz).

### 7.3 Durum Takibi

- **Open → Under Investigation:** Agent size atandığında.
- **Under Investigation → Waiting Customer:** Sizden ek bilgi istendiğinde.
- **Waiting Customer → Under Investigation:** Siz yanıt verdiğinizde.
- **Under Investigation → Resolved:** Agent çözüm önerdiğinde.
- **Resolved → Closed:** 5 iş günü yanıt gelmezse otomatik.
- **Resolved / Closed → Reopened:** Sorun tekrarlarsa, "Yeniden Aç"
  butonu ile.

### 7.4 CSAT (Memnuniyet) Anketi

Çözüm sonrası 1-2 gün içinde email ile kısa bir anket gelir:

- 1-5 arası puan
- Opsiyonel yorum

Yanıtlarınız yönetim raporlarında agregatör biçimde kullanılır;
kişisel olarak kimseyle paylaşılmaz.

---

## 8. Müşteri Portalı

Kurumsal kullanıcı olmayan müşteriler (tüketiciler) için:

- URL: `https://helpdesk.deltabrands.internal/support`
- "Yeni Şikâyet" butonu ile anonim bir form açabilirsiniz.
- Form gönderildiğinde size **Referans Kodu** (CC-####) ve takip
  linki email ile gönderilir.
- Bu link ile ticket'ı izleyebilir, yanıt yazabilir, dosya ekleyebilirsiniz.
- İsteğe bağlı: hesap oluşturup kalıcı kullanıcı olursanız tüm
  şikâyetlerinizi tek yerden görürsünüz.

**Veri gizliliği**

- Şikâyet detayları sadece Delta Brands yetkilileri tarafından görülür.
- Anonim olarak yanıt verebilir, isminizi paylaşmayı reddedebilirsiniz;
  ancak bu durumda size yanıt dönülmesi zorlaşabilir.

---

## 9. Bildirimler

### 9.1 Kanallar

- **Tarayıcı:** Sağ üst zil ikonu (canlı).
- **Email:** Profil → Bildirim Tercihleri'nden seçilen olaylar için.
- **Mobil push:** (Faz 2'de eklenecek — şu an yok.)

### 9.2 Varsayılan olaylar

| Olay | Email gelir mi (varsayılan)? |
|---|---|
| Ticket'ınıza yorum eklendi | Evet |
| Ticket durumu değişti | Evet |
| Ticket kapatıldı | Evet |
| CSAT anketi | Evet |
| Yeni ticket oluşturdunuz | Hayır (konfirmasyon yeterli) |

### 9.3 Tercihleri değiştirme

Profil → Bildirim Tercihleri → listeyi özelleştirin → Kaydet.

---

## 10. Mobil Erişim ve Klavye Kısayolları

### 10.1 Mobil

Responsive tasarım — `https://helpdesk.deltabrands.internal` telefon
tarayıcısından açıldığında mobil görünüme geçer. Native app yoktur.

- Safari / Chrome mobile destekli.
- Dosya yükleme (kamera ile çekme) çalışır.
- Push bildirim: tarayıcının web push özelliği ile olur (izin verilmesi gerekir).

### 10.2 Klavye Kısayolları

| Kısayol | İşlev |
|---|---|
| `g` + `d` | Dashboard |
| `g` + `t` | Ticket'larım |
| `n` | Yeni ticket |
| `/` | Arama kutusuna odaklan |
| `?` | Kısayol yardımı |
| `Esc` | Modal'ı kapat |

---

## 11. Sık Sorulan Sorular (SSS)

### "Helpdesk sayfası açılmıyor, ne yapmalıyım?"

1. Tarayıcının adresini kontrol edin (https olmalı).
2. Ofiste iseniz `ping helpdesk.deltabrands.internal` çalışıyor mu?
3. Ofis dışındaysanız Tailscale açık mı kontrol edin (sistem tepsisi).
4. Hâlâ açılmıyorsa IT'ye ticket açın — veya acilse IT'nin Slack kanalından yazın.

### "Login sayfası sonsuz dönüyor."

- Tarayıcı çerezlerini temizleyin.
- Farklı bir tarayıcı deneyin.
- Sistem Manager'a başvurun — SSO veya session ayarlarında problem olabilir.

### "Email ile ticket açtım ama oluşmadı."

- Spam/Junk klasörünüzü kontrol edin — ret bildirimi gelmiş olabilir.
- Dosya boyutu 25 MB'ı aşıyor mu?
- Auto-reply içeren email'ler (Out of office) filtrelenebilir; normal
  bir email gönderin.
- Problem sürerse IT'ye başvurun.

### "Başka bir kullanıcının şikâyetini görebiliyor muyum?"

- Hayır. Son Kullanıcı / Delta Customer rolünde yalnızca kendi
  açtığınız ticket'ları görebilirsiniz.

### "Şikâyetimi silebilir miyim?"

- Hayır. Yanlışlıkla açtıysanız, bir Agent'a iç yorum olarak
  "lütfen kapatın, yanlış açtım" yazın — Agent ticket'ı iptal eder.

### "Fotoğraf yüklerken 'Dosya çok büyük' hatası alıyorum."

- Maks. tek dosya 25 MB. Fotoğrafı küçültmek için:
  - Mac: Preview → Export → JPEG, kalite %70.
  - Windows: Paint → Save As → JPEG.
  - iPhone: Ayarlar → Kamera → Formatlar → "Uyumlu".

### "Çözüldü diyor ama sorun devam ediyor, ne yapmalıyım?"

- Ticket detayında **"Yeniden Aç"** butonuna tıklayın.
- Yorum olarak güncel durumu yazın.
- Aynı Agent'a atanır ve öncelik yükselir.

### "Mobil push bildirimi gelmiyor."

- Tarayıcı ayarlarında site için bildirim izni verildi mi?
- iOS Safari sınırlı push destekler; email bildirimini açık tutun.

### "Türkçe-İngilizce değiştirebilir miyim?"

- Profil → Ayarlarım → Dil → `tr` veya `en` seçin → Kaydet → sayfa
  otomatik yenilenir.

### "İki ofis var (TR, ABD); hangi URL'yi kullanmalıyım?"

- Her iki ofisteki kullanıcılar için **aynı adres**:
  `https://helpdesk.deltabrands.internal`.
- ABD ofisinde Tailscale Subnet Router sayesinde cihaza ek bir şey
  kurmanıza gerek yok — IT kurulumunu yapar.

---

## Yardım

Bu rehberde cevabını bulamadığınız sorular için:

- **IT Slack kanalı:** `#helpdesk-support`
- **Email:** `it-support@deltabrands.com`
- **Acil (Safety/Medical):** Yöneticinizle doğrudan iletişime geçin,
  sistem otomatik eskale eder ancak insan teması için.

İlgili rehberler:
- [`02-destek-temsilcisi-rehberi.md`](./02-destek-temsilcisi-rehberi.md) — Agent'sanız
- [`04-sistem-yoneticisi-rehberi.md`](./04-sistem-yoneticisi-rehberi.md) — IT/DevOps iseniz
- [`06-sss-sorun-giderme.md`](./06-sss-sorun-giderme.md) — Detaylı troubleshooting
