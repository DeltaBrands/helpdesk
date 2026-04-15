# 06 — SSS + Sorun Giderme

Tüm kullanıcı tipleri (son kullanıcı, agent, yönetici, admin) için
konsolide sorun çözüm listesi. İlk olarak belirtinizi bulun → olası
sebebini + hızlı çözümünü okuyun → çözülmezse ilgili rehbere
yönlendirileceksiniz.

---

## İçindekiler

1. [Giriş / Login](#1-giriş--login)
2. [Dashboard / Sayfa Yüklenmesi](#2-dashboard--sayfa-yüklenmesi)
3. [Ticket Oluşturma](#3-ticket-oluşturma)
4. [Email Gelmiyor / Gitmiyor](#4-email-gelmiyor--gitmiyor)
5. [Dosya Yükleme](#5-dosya-yükleme)
6. [Atama ve Yetki](#6-atama-ve-yetki)
7. [SLA / Bildirimler](#7-sla--bildirimler)
8. [Raporlar ve Dashboard](#8-raporlar-ve-dashboard)
9. [LAN / Ağ Erişimi](#9-lan--ağ-erişimi)
10. [ABD Ofis VPN (Tailscale)](#10-abd-ofis-vpn-tailscale)
11. [Admin / Sistem Yönetimi](#11-admin--sistem-yönetimi)
12. [Performans / Yavaşlık](#12-performans--yavaşlık)
13. [Backup / Restore](#13-backup--restore)

---

## 1. Giriş / Login

| Belirti | Olası sebep | Çözüm | Kim yapar |
|---|---|---|---|
| Login sayfası açılmıyor (404 / connection refused) | DNS veya sunucu erişim sorunu | LAN için §9'a, VPN için §10'a bak | Kullanıcı + IT |
| "Invalid credentials" | Şifre yanlış veya hesap disabled | Şifre sıfırlama linki → IT yardımı | Kullanıcı / Admin |
| Login sonsuz döngüye giriyor | Çerez / session sorunu | Tarayıcı çerezleri temizle; incognito dene | Kullanıcı |
| 2FA kodu kabul etmiyor | Saat senkronu kaymış (authenticator) | Authenticator uygulamasının saatini senkronize et | Kullanıcı |
| "User disabled" hatası | Hesap deaktive edilmiş | Admin'e başvur | Admin |
| SSO / OAuth başarısız | Identity provider down | IT provider'ı kontrol et | Admin |
| Şifre sıfırlama maili gelmiyor | SMTP konfigürasyonu yanlış; spam | Spam kontrol et; olmazsa admin'e | Kullanıcı + Admin |
| "CSRF token invalid" | Oturum eskimiş | Tarayıcı F5; tekrar login | Kullanıcı |

---

## 2. Dashboard / Sayfa Yüklenmesi

| Belirti | Sebep | Çözüm |
|---|---|---|
| 502 Bad Gateway | frappe-backend down | `docker logs frappe-backend` + `docker restart frappe-backend` (Admin) |
| Sayfa 30+ saniye yükleniyor | Queue backup veya DB slow query | `health-check-full.sh`; yavaş sorgu logu |
| Dashboard widget'ları boşalıyor | Cache clear gerekli | `bench --site <site> clear-cache` |
| "Redirect loop detected" | Caddy / reverse-proxy yanlış | Caddyfile kontrol; Caddy restart |
| "ERR_CERT_AUTHORITY_INVALID" | mkcert CA cihaza yüklenmedi | mkcert CA root sertifikayı install et |
| "ERR_CONNECTION_REFUSED" | Docker daemon veya container kapalı | `docker ps`; up değilse `docker compose up -d` |
| CSS/JS yüklenmiyor (stil yok) | Asset build eksik | `bench build`; `bench clear-cache` |
| Tema koyu moda geçmiyor | User preference kayıtsız | Ayarlarım → Tema → manuel seç |

---

## 3. Ticket Oluşturma

| Belirti | Sebep | Çözüm |
|---|---|---|
| "+ Yeni Şikâyet" butonu yok | Rol yetkisiz | Admin'e rol talebi |
| Zorunlu alan kaybolmuş | Custom field silinmiş / disabled | `apply_custom_fields.py` rerun |
| Brand dropdown boş | Delta Brand DocType veya master data yok | `seed_master_data.py` çalıştır |
| Complaint Type seçenekleri eksik | HD Ticket Type kayıtları eksik | `seed_master_data.py` çalıştır |
| Kaydet butonu tepki vermiyor | JS hatası | Tarayıcı konsolunu aç; hatayı admin'e ilet |
| "Save failed: Document ... already exists" | legacy_id unique; tekrar kullanılmış | Boş bırak veya farklı bir değer |
| Safety/Medical otomatik eskale olmuyor | Server Script disabled | Admin: Setup → Server Script → enable |
| Yanlış marka ile kaydettim | "Edit" ile düzelt | Agent / kullanıcı |

---

## 4. Email Gelmiyor / Gitmiyor

| Belirti | Sebep | Çözüm |
|---|---|---|
| Müşteriye bildirim gitmiyor | Outgoing Email Account disabled | Setup → Email Account → "default outgoing" enable |
| `record_new_complaint@deltabrands.com` ticket oluşturmuyor | IMAP Incoming disabled veya bağlantı kopuk | Setup → Email Account → "Test" butonu; `append_to=HD Ticket` |
| SMTP auth error | Şifre yanlış veya 2FA lazım (Gmail app password) | Şifreyi gerçek app password ile güncelle |
| Email 2 kere geliyor (dup) | Message-ID dedup hook devre dışı | `install_hooks.py` rerun; Server Script enabled mi? |
| Send-after-N-seconds kırıldı | Email Queue takılı | `bench --site <site> flush-queue` |
| Auto-reply (out-of-office) ticket açtı | filtre yok | Email Account → "X-Auto-Generated filtering" aktif et |
| Gönderilmiş email'de imza yok | Signature field doldurulmadı | User → Signature alanını düzelt |
| Müşteri yanıtı yeni ticket açıyor (eski yerine) | Subject prefix "Re: CC-" eksik | İnbox mail'de CC-#### ID görünmeli; template güncelle |
| Large attachment bounce | 25 MB üstü | WeTransfer alternatifi öner |

---

## 5. Dosya Yükleme

| Belirti | Sebep | Çözüm |
|---|---|---|
| "File too large" | 25 MB limit aşıldı | Sıkıştır veya ayrı yanıtla gönder |
| Upload timeout | Slow connection veya server disk full | Retry; admin disk kontrol |
| HEIC dosya açılmıyor | Format desteklenmiyor | JPG / PNG'ye dönüştür |
| Yüklenen dosya sonradan kayboldu | Sites volume dolmuş olabilir | Admin disk kontrol, arttır |
| Ek silinmiyor | Sadece yükleyen silebilir | Yüklüyen kişiye veya admin'e rica et |

---

## 6. Atama ve Yetki

| Belirti | Sebep | Çözüm |
|---|---|---|
| "You do not have permission" | Rol yok veya DocPerm yanlış | `apply_rbac.py --force`; User Permission override |
| Başka agent'ın ticket'ını göremiyorum | Agent rolüyle beklenen davranış | Manager veya team view kullan |
| Round-robin çalışmıyor | Assignment Rule disabled | Setup → Assignment Rule → enable |
| Ticket atanmıyor, Unassigned kalıyor | Tüm agent'lar Leave / yük dolu | Manager manuel atama yapar |
| Agent izinde, hâlâ atanıyor | `is_on_leave` flag set edilmedi | HR Leave Application submit edildi mi? |
| Customer başka müşterinin ticket'ını görüyor | DocPerm `if_owner=0` (yanlış) | `apply_rbac.py --force` |

---

## 7. SLA / Bildirimler

| Belirti | Sebep | Çözüm |
|---|---|---|
| SLA sayacı duruyor / yanlış | Holiday List veya working hours eksik | Setup → Service Level Agreement → Working Hours doldur |
| SLA Breach bildirimi gelmiyor | Notification disabled | Setup → Notification → "Delta — SLA Breach Warning" enable |
| Safety/Medical auto-escalation çalışmadı | Server Script enabled değil | `install_hooks.py` rerun |
| Repeat complainant tespit edilmedi | Scheduler çalışmıyor | `bench --site <s> enable-scheduler`; container restart |
| Notification çok fazla email gönderiyor | Loop / trigger yanlış | Condition alanını gözden geçir; "Value Change" event doğru mu |

---

## 8. Raporlar ve Dashboard

| Belirti | Sebep | Çözüm |
|---|---|---|
| Rapor boş geliyor | Date range filtreli veya veri yok | Filtre'yi genişlet; test ticket oluştur |
| Insights dashboard yavaş | Cross-DB query çok geniş | Date range daralt; index ekle |
| Export CSV bozuk karakter | UTF-8 BOM yok | Excel'de "Get Data from Text" kullan; UTF-8 seç |
| Widget'lar güncellenmiyor | Dashboard cache | Dashboard → Refresh butonu |
| Scheduled report email gelmiyor | Outgoing SMTP veya recipient listesi sorunu | Setup → Email Account test; recipient email doğru mu |
| Permission denied (rapor) | Rol report=0 | `apply_rbac.py` ile yetki ver |

---

## 9. LAN / Ağ Erişimi

| Belirti | Sebep | Çözüm |
|---|---|---|
| `helpdesk.deltabrands.internal` resolve olmuyor | Router DNS veya /etc/hosts yok | `dns/update-hosts.sh` çalıştır; router DNS ayarla |
| "Connection refused" LAN'dan | Firewall TCP 443 kapalı | `sudo ufw allow 443/tcp`; `sudo ufw allow 443/udp` |
| SSL uyarısı (mkcert) | CA root cihaza yüklenmemiş | `mkcert -install` local CA sertifikasını dağıt |
| HTTP/3 (QUIC) çalışmıyor | UDP 443 kapalı veya Caddy eski | UDP 443 açık mı; Caddy v2.7+ |
| Intranet zone güvensiz | Browser SSL warning | Site exception ekle veya local CA import et |
| VPN'siz uzaktan hiç erişilmiyor | Tailscale gerekli | §10 → Tailscale kur |

**Verify script:**
```bash
./deployment/scripts/verify_network_access.sh --lan-only
```

---

## 10. ABD Ofis VPN (Tailscale)

| Belirti | Sebep | Çözüm |
|---|---|---|
| ABD ofis cihazı hiç erişemiyor | us-gw Pi down veya Tailscale logout | `ssh us-gw`; `sudo tailscale status` |
| `tailscale ping us-gw` fail | Subnet router offline | us-gw'yi restart: `sudo systemctl restart tailscaled` |
| DNS çözülüyor ama HTTPS bağlanmıyor | Subnet advertise eksik | us-gw: `sudo tailscale up --advertise-routes=192.168.1.0/24 --accept-routes` |
| tr-server Tailscale görmüyor us-gw | `--accept-routes` yok | TR: `sudo tailscale up --accept-routes` |
| Admin console'da subnet router onaylanmamış | Admin onay beklemede | https://login.tailscale.com/admin/machines → us-gw → Subnet Routes → Edit → Approve |
| Latency yüksek | Direct connection yerine DERP relay | Admin console → us-gw → "Connection Type"; UDP 41641 firewall'da açık mı |
| Yeni ABD kullanıcısı lisans alıyor | Subnet router üzerinden erişen user sayılmaz | Tailscale console kontrol et; erişen kullanıcı subnet üzerinden değil direkt olmuş olabilir |

**Verify script:**
```bash
./deployment/scripts/verify_network_access.sh --vpn-only
```

Detay: [`../tailscale-us-office-setup.md`](../tailscale-us-office-setup.md).

---

## 11. Admin / Sistem Yönetimi

| Belirti | Sebep | Çözüm |
|---|---|---|
| `bench migrate` kırıldı | Custom field veya app uyumsuzluğu | Error log'u oku; `bench --site <s> migrate --skip-failing` dikkatli |
| Custom field fixture sonradan kayboldu | migrate sonrası silindi | `apply_custom_fields.py --force` |
| Redis "NOAUTH" | Auth eklendi, eski bağlantı eski şifre kullanıyor | `.env` REDIS_PASSWORD güncel; container recreate |
| MariaDB "Can't connect, too many connections" | max_connections default düşük | docker-compose.yml → `--max-connections=500` |
| `docker compose up` disk dolu | İmage / volume birikimi | `docker system prune -a --volumes` (DİKKAT: anonymous volume da siler; production'da özel olarak hedefle) |
| Scheduler disabled | Reboot sonrası | `bench --site <s> enable-scheduler`; container restart |
| Backup cron çalışmıyor | Crontab eksik | `crontab -l` kontrol; bkz. §8 admin rehberi |

---

## 12. Performans / Yavaşlık

| Belirti | Sebep | Çözüm |
|---|---|---|
| Ticket listesi çok yavaş | Index eksik veya 100k+ satır | `CREATE INDEX` `creation`, `status`, `raised_by`; filtreleri daralt |
| Rapor 30+ saniye | Insights query tunable | `EXPLAIN`; join'leri sadeleştir |
| Her ticket açma 3-5 saniye | Comment/attachment chain çok büyük | Görüntülenen field'ları azalt; lazy-load |
| Queue backup | Worker az | `docker compose up -d --scale frappe-queue-short=3` |
| CPU %100 sürekli | Query runaway veya infinite loop hook | `docker stats`; `SHOW PROCESSLIST`; scheduler job kontrol |
| Memory OOM | Docker limit çok düşük | `deploy.resources.limits.memory` artır; swap yok mu kontrol |
| İlk sayfa açılışında 10 saniye | Cache cold | `bench clear-cache && bench build`; sonra dışı bir page warm-up'a çek |

---

## 13. Backup / Restore

| Belirti | Sebep | Çözüm |
|---|---|---|
| Backup boş veya 0 byte | Container down sırasında çalıştı | `backup.sh` öncesi stack up mu? |
| Restore sonrası login çalışmıyor | Site config mismatch | `sites/<site>/site_config.json` kontrol; `bench migrate` |
| `SQL Error: Duplicate entry` restore'da | Kısmen yazılmış DB | Fresh DB oluşturup `bench --site <s> restore <file.sql.gz>` |
| Şifreli backup açılmıyor | GPG key yok | `gpg --import delta-backup-privkey.asc` |
| Files restore eksik | `/sites/.../files/` volume mount yanlış | `docker-compose.yml` volumes kontrol |
| Point-in-time recovery gerekli | Last backup saat önce | `mariadb-binlog` ile incremental replay (bkz. admin rehberi §8.5) |

---

## Genel İletişim

- **Son kullanıcı desteği:** IT Slack `#helpdesk-support` kanalı
- **Acil (SEV-1/2):** on-call admin telefonu (IT panel duvarında)
- **Email:** `it-support@deltabrands.com`
- **Dokümantasyon:** Bu klasör — [`README.md`](./README.md)

---

## İlgili

- [01 — Son Kullanıcı Rehberi](./01-son-kullanici-rehberi.md)
- [02 — Agent Rehberi](./02-destek-temsilcisi-rehberi.md)
- [03 — Yönetici Rehberi](./03-yonetici-rehberi.md)
- [04 — Sistem Yöneticisi Rehberi](./04-sistem-yoneticisi-rehberi.md)
- [05 — Full Suite Rehberi](./05-full-suite-rehberi.md)
- [07 — Go-Live Checklist](./07-go-live-checklist.md)
- [`../INCIDENT-RESPONSE.md`](../INCIDENT-RESPONSE.md)
