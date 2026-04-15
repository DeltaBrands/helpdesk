# 04 — Sistem Yöneticisi (Admin) Rehberi

Delta Brands Helpdesk'i kuran, bakımını yapan, kullanıcı ve rol yöneten,
email/backup/monitoring/VPN operasyonlarını yürüten sistem yöneticileri
için kapsamlı rehber.

Hedef rol: **Delta System Manager** ve Frappe **System Manager**.

---

## İçindekiler

1. [Sistem Topolojisi](#1-sistem-topolojisi)
2. [Kullanıcı Yönetimi](#2-kullanıcı-yönetimi)
3. [Rol ve İzin Yönetimi (RBAC)](#3-rol-ve-i̇zin-yönetimi-rbac)
4. [Email Account Kurulumu](#4-email-account-kurulumu)
5. [Custom Field Yönetimi](#5-custom-field-yönetimi)
6. [Master Data Yönetimi](#6-master-data-yönetimi)
7. [Workflow ve Notification Kuralları](#7-workflow-ve-notification-kuralları)
8. [Backup ve Restore](#8-backup-ve-restore)
9. [Monitoring ve Health-Check](#9-monitoring-ve-health-check)
10. [Incident Response](#10-incident-response)
11. [AI API Anahtar Rotasyonu](#11-ai-api-anahtar-rotasyonu)
12. [LAN Erişimi (Yerel Ağ)](#12-lan-erişimi-yerel-ağ)
13. [Tailscale Subnet Router — ABD Ofis VPN Erişimi](#13-tailscale-subnet-router--abd-ofis-vpn-erişimi)
14. [İki-Stack Yönetimi](#14-i̇ki-stack-yönetimi)
15. [Güncelleme Prosedürü](#15-güncelleme-prosedürü)
16. [Security Hardening Checklist](#16-security-hardening-checklist)
17. [Komut Referans Kartı](#17-komut-referans-kartı)
18. [Troubleshooting (20 yaygın hata)](#18-troubleshooting-20-yaygın-hata)

---

## 1. Sistem Topolojisi

İki paralel Docker stack çalışır:

```
┌─────────────────────────────────────────────────────────┐
│  TR Ofis Sunucu (/home/bkabak/workspace/SupExample/     │
│                   helpdesk/deployment/)                 │
│                                                         │
│  ┌────────────────────┐  ┌─────────────────────────┐   │
│  │ Original Stack     │  │ Full Suite Stack        │   │
│  │ (frappe-*)         │  │ (frappe-full-*)         │   │
│  │                    │  │                         │   │
│  │ Port: 443          │  │ Port: 8443              │   │
│  │ Site:              │  │ Site: delta.internal    │   │
│  │  helpdesk.delta... │  │                         │   │
│  │                    │  │ Apps: erpnext, helpdesk,│   │
│  │ Apps: erpnext,     │  │       crm, hrms,        │   │
│  │       helpdesk,    │  │       insights, builder │   │
│  │       telephony    │  │                         │   │
│  └────────────────────┘  └─────────────────────────┘   │
│           │                         │                   │
│           └───────> Caddy <─────────┘                   │
│                       │                                 │
│                LAN / Tailscale                          │
└─────────────────────────────────────────────────────────┘
```

Konteyner grupları:

- **backend** — Gunicorn + Frappe app
- **frontend** — Nginx (static + proxy)
- **queue-short, queue-long** — RQ worker
- **scheduler** — cron + scheduled tasks
- **websocket** — Socket.IO
- **redis-cache, redis-queue, redis-socketio**
- **mariadb** — MariaDB 10.11

Detay: [`../DEPLOYMENT_GUIDE.md`](../DEPLOYMENT_GUIDE.md) ve
[`../Iki-Stack-Erisim.md`](../Iki-Stack-Erisim.md).

---

## 2. Kullanıcı Yönetimi

### 2.1 Yeni kullanıcı ekleme

UI yolu: **Setup → User → + New**:

- Email (login ID): `ad.soyad@deltabrands.com`
- First/Last Name
- Send Welcome Email: ✔
- Role Profile (önceden tanımlı rol kümesi) — örn. "Delta Support Agent"
- User Type: **System User** (iç) / **Website User** (portal)

CLI (bench) ile:
```bash
docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  add-user agent@deltabrands.com \
  --first-name Agent --last-name One \
  --send-welcome-email
```

### 2.2 Kullanıcı deaktive etme

**User doctype → Enabled = 0**. Yeni ticket atanmaz ama eski kayıtlar
korunur. Silmeyin — audit log'u bozar.

### 2.3 Şifre sıfırlama (admin tarafından)

```bash
docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  set-user-password <email> '<new-password>'
```

### 2.4 2FA zorunluluğu

Belirli roller için zorunlu kılmak:

**Setup → System Settings → Two Factor Authentication**:
- Enable: ✔
- Role restriction: "Delta System Manager", "Delta Support Manager"
- Method: OTP App (Google/Microsoft Authenticator) önerilir.

### 2.5 Toplu kullanıcı ekleme

Role Profile'dan yararlanıp Excel import:

1. **Setup → Data Import → New** → DocType: User.
2. Excel template indir, doldur (name, email, role_profile_name).
3. Upload → Validate → Submit.
4. `send_welcome_email=1` ile onboarding mailini otomatik gönder.

---

## 3. Rol ve İzin Yönetimi (RBAC)

### 3.1 Delta'ya özel roller (fixture'dan)

Kaynak: `deployment/fixtures/roles_and_permissions.json`.

| Role | Desk access | 2FA |
|---|---|---|
| Delta System Manager | ✔ | Zorunlu |
| Delta Support Manager | ✔ | Zorunlu |
| Delta Support Agent | ✔ | Opsiyonel |
| Delta Customer | ✖ (portal only) | Opsiyonel |

### 3.2 RBAC fixture uygulama

```bash
docker cp deployment/fixtures/roles_and_permissions.json frappe-backend:/tmp/
docker cp deployment/scripts/apply_rbac.py frappe-backend:/tmp/

# Dry-run (DB'ye yazmaz, plan gösterir):
docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  execute /tmp/apply_rbac.py --args '{"dry_run": true}'

# Gerçek uygulama:
docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  execute /tmp/apply_rbac.py --args '{"dry_run": false}'

# Mevcut permissions'ı güncellemek için force:
docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  execute /tmp/apply_rbac.py --args '{"force": true}'
```

Script idempotent: ikinci çalıştırma SKIP çıktısı verir, tekrar yazmaz.

### 3.3 DocType Permission Matrisi

| DocType | SysMgr | SupportMgr | SupportAgent | Customer |
|---|---|---|---|---|
| HD Ticket | full | R/W/C + rpt + exp | R/W/C | R/W own |
| HD Ticket Comment | full | R/W/C | R/W/C | R own |
| Email Account | full | — | — | — |
| Custom Field | full | — | — | — |
| Delta Brand | full | R/W/C + rpt | R | — |
| Notification | full | R/W/C | R | — |

### 3.4 Özel User Permission (row-level)

Bazı agent'ları belirli brand/retailer'a kısıtlamak isterseniz:

**Setup → User Permission → + New** → kullanıcı, DocType=Delta Brand,
For Value=Clarisse gibi. Bu kullanıcı sadece Clarisse ticket'larını
görür.

---

## 4. Email Account Kurulumu

İki yol: UI veya bootstrap script.

### 4.1 Bootstrap script (önerilen)

```bash
# .env'den env var'ları geçirerek çalıştır:
docker cp deployment/scripts/bootstrap_email_accounts.py frappe-backend:/tmp/

docker exec \
  -e OUTGOING_SMTP_HOST=smtp.sendgrid.net \
  -e OUTGOING_SMTP_PORT=587 \
  -e OUTGOING_SMTP_USER=apikey \
  -e OUTGOING_SMTP_PASSWORD='${SENDGRID_API_KEY}' \
  -e OUTGOING_EMAIL_ID=helpdesk@deltabrands.com \
  -e INCOMING_IMAP_HOST=imap.gmail.com \
  -e INCOMING_IMAP_USER=record_new_complaint@deltabrands.com \
  -e INCOMING_IMAP_PASSWORD='${GMAIL_APP_PASSWORD}' \
  frappe-backend \
  bench --site helpdesk.deltabrands.internal \
  execute /tmp/bootstrap_email_accounts.py --args '{"dry_run": false}'
```

**Önemli:** Şifre env var olarak verin; `.env` dosyası içine `OUTGOING_SMTP_PASSWORD=...`
koyup `docker exec --env-file .env ...` kullanın. Script logda şifreyi `***` olarak redakte eder.

### 4.2 UI yolu (manuel)

Tam adımlar için [`../Mail-UI-Kurulum.md`](../Mail-UI-Kurulum.md).

### 4.3 Doğrulama

Setup → Email Account → kayıt listesi:
- Outgoing account'ta "Enable Outgoing" ✔, "Default Outgoing" ✔.
- Incoming account'ta "Enable Incoming" ✔, "Append To = HD Ticket".

Test email:
```bash
docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  execute frappe.email.doctype.email_queue.email_queue.send_mail \
  --args '{"recipients": ["test@deltabrands.com"], "subject": "test", "message": "ok"}'
```

---

## 5. Custom Field Yönetimi

### 5.1 Mevcut custom field fixture

Kaynak: `deployment/fixtures/complaint_custom_fields.json` (10 alan +
section/column break'ler).

### 5.2 Uygulama

```bash
docker cp deployment/fixtures/complaint_custom_fields.json frappe-backend:/tmp/
docker cp deployment/scripts/apply_custom_fields.py frappe-backend:/tmp/

docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  execute /tmp/apply_custom_fields.py --args '{"dry_run": true}'

# Onay sonrası:
docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  execute /tmp/apply_custom_fields.py --args '{"dry_run": false}'
```

### 5.3 Yeni alan ekleme

1. `fixtures/complaint_custom_fields.json`'a yeni field ekle.
2. `fixtures/complaint-enums.md`'i güncelle (tek doğruluk kaynağı).
3. Dry-run çalıştır, plan kontrol et.
4. Gerçek uygulama.
5. Mevcut ticket'ların bu alanı boş olacak — gerekirse bir migration
   script yazıp default değer ata.

### 5.4 UI'dan ekleme (hızlı)

Setup → Customize Form → HD Ticket → + Add Field. Ancak kalıcı olması
için fixture'a da eklenmeli (yoksa migration'da kaybolur).

---

## 6. Master Data Yönetimi

### 6.1 Brand / Complaint Type seed

```bash
docker cp deployment/fixtures/brand_master_data.json frappe-backend:/tmp/
docker cp deployment/fixtures/complaint_type_master.json frappe-backend:/tmp/
docker cp deployment/scripts/seed_master_data.py frappe-backend:/tmp/

docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  execute /tmp/seed_master_data.py --args '{"dry_run": false}'
```

Çıktı: 9 brand + 6 complaint type + "Delta Brand" Custom DocType.

### 6.2 Yeni brand ekleme

1. `fixtures/brand_master_data.json` → `brands` array'ine yeni kayıt.
2. `fixtures/complaint-enums.md` §3'ü güncelle.
3. Seed'i tekrar çalıştır (idempotent).

---

## 7. Workflow ve Notification Kuralları

### 7.1 Hooks + Workflow + Notifications

```bash
docker cp deployment/scripts/helpdesk_custom_hooks.py frappe-backend:/tmp/
docker cp deployment/scripts/install_hooks.py frappe-backend:/tmp/
docker cp deployment/fixtures/ticket_workflow.json frappe-backend:/tmp/
docker cp deployment/fixtures/notifications.json frappe-backend:/tmp/

docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  execute /tmp/install_hooks.py --args '{"dry_run": false}'
```

### 7.2 Ne kuruluyor

- **3 Server Script:** Message-ID dedup, repeat complainant (daily),
  Safety/Medical auto-escalate.
- **1 Workflow:** HD Ticket — 7 state, 13 transition, role-gated.
- **3 Notification:** Safety alert, repeat complainant, SLA %80 breach.

### 7.3 Geri alma (uninstall)

```bash
docker exec frappe-backend bench --site helpdesk.deltabrands.internal \
  execute /tmp/install_hooks.py --args '{"uninstall": true, "dry_run": false}'
```

Delta-prefix'li Server Script'ler, Workflow, ve Notification'lar silinir.
Core Frappe kayıtları dokunulmaz.

### 7.4 Manuel workflow değişikliği

Setup → Workflow → Delta HD Ticket Workflow → düzenle. Ama kalıcı için
`fixtures/ticket_workflow.json`'ı da güncelle.

---

## 8. Backup ve Restore

### 8.1 Günlük backup (cron)

`deployment/scripts/backup.sh` günde 1 kez çalıştırılır:
```cron
0 2 * * * /home/bkabak/workspace/SupExample/helpdesk/deployment/scripts/backup.sh >> /var/log/helpdesk-backup.log 2>&1
```

Çıktı: `/var/backups/helpdesk/YYYY-MM-DD/` altında DB dump + files + config.

### 8.2 Şifreli backup (prod önerisi)

`backup-encrypted.sh` GPG ile şifreler. Önce public key'i sunucuya yükle:
```bash
gpg --import delta-backup-pubkey.asc
gpg --edit-key delta-backup → trust → 5 (ultimate)
```
Sonra cron'da `backup-encrypted.sh`'u kullan.

### 8.3 Offsite backup

- rclone + B2 / S3 kullanarak `/var/backups/helpdesk/` dizinini günlük
  offsite'a kopyala.
- En son 30 günlük + haftalık + aylık retention.

### 8.4 Restore

```bash
# Disasterde tamamen fresh restore:
./deployment/scripts/restore.sh /var/backups/helpdesk/2026-04-10/
```

Script: DB ve files'ı geri yükler, container'ları yeniden başlatır. Detay
`restore.sh` içindeki yorumlarda.

### 8.5 Point-in-time restore

Son MariaDB binlog kullanılabilir:
```bash
docker exec frappe-mariadb \
  mariadb-binlog --start-datetime="2026-04-10 14:00:00" \
                 --stop-datetime="2026-04-10 14:30:00" \
                 /var/log/mysql/mysql-bin.000042 | \
  docker exec -i frappe-mariadb mariadb -uroot -p
```

### 8.6 Backup doğrulama

Haftada 1 kez restore test ortamına yap, uygulamayı aç:
```bash
./deployment/scripts/restore.sh /var/backups/helpdesk/latest/ \
  --target-site=restore-test.deltabrands.internal
curl -k https://restore-test.deltabrands.internal/api/method/ping
```

---

## 9. Monitoring ve Health-Check

### 9.1 Temel health check

```bash
./deployment/scripts/health-check.sh            # eski, sadece orijinal stack
./deployment/scripts/health-check-full.sh       # YENİ, her iki stack
./deployment/scripts/health-check-full.sh --stack full --json
```

Çıktılar: container / HTTP / DB / Redis / per-app DocType probe / disk /
queue depth / scheduler / recent errors.

### 9.2 Cron izleme

```cron
*/15 * * * * /home/bkabak/.../health-check-full.sh --json > /var/log/helpdesk-health.json 2>&1 || \
  curl -X POST https://alertmanager.internal/webhook -d @/var/log/helpdesk-health.json
```

### 9.3 Log toplama

- Her konteynerin logları `docker logs <container>` ile.
- Centralized: Loki / Promtail veya Datadog agent'ı ile toplayın.

### 9.4 Metrik

- Ticket volume (günlük) → Insights dashboard.
- Queue depth (RQ) → health-check-full.sh'dan veya Frappe doctor.
- MariaDB slow query log → `frappe-mariadb:/var/log/mysql/slow.log`.

---

## 10. Incident Response

Detay: [`../INCIDENT-RESPONSE.md`](../INCIDENT-RESPONSE.md).

### 10.1 Aciliyet seviyeleri

| Severity | Tanım | SLA |
|---|---|---|
| SEV-1 | Tüm sistem down | 15 dk response, 2 saat resolution |
| SEV-2 | Tek stack / ciddi degrade | 1 saat response, 4 saat |
| SEV-3 | Tek feature bozuk, workaround var | 4 saat |
| SEV-4 | Küçük bug, rahatsızlık | 1 iş günü |

### 10.2 İlk 15 dakikanın komut setu

```bash
# Genel durum
docker ps -a | grep -E 'frappe|mariadb'
./deployment/scripts/health-check-full.sh

# Son logs
docker logs --tail 100 frappe-backend
docker logs --tail 100 frappe-mariadb

# Disk
df -h

# Son deploy
cd deployment && git log --oneline -5
```

### 10.3 Rollback

```bash
cd /home/bkabak/workspace/SupExample/helpdesk
git checkout <son-iyi-commit>
docker compose -f deployment/prod/docker-compose.yml up -d --force-recreate
```

### 10.4 Post-mortem

Her SEV-1/SEV-2 sonrası 48 saat içinde post-mortem dokümanı:
- Ne oldu? (timeline)
- Kök neden?
- Nasıl çözüldü?
- Aynı durumun tekrarlanmaması için ne yapılacak?
- `deployment/docs/postmortems/YYYY-MM-DD.md` altına kaydet.

---

## 11. AI API Anahtar Rotasyonu

`.env`'deki anahtarlar:

- `GEMINI_API_KEY`
- `LLAMA_API_KEY`
- `DEEPREAD_API_KEY`
- `LANDING_AI_API_KEY`

### 11.1 Rotasyon adımları

1. Provider console'dan yeni anahtar üret.
2. `.env`'i güncelle:
   ```bash
   sed -i 's/^GEMINI_API_KEY=.*/GEMINI_API_KEY=yeni-anahtar/' deployment/prod/.env
   ```
3. Container'ları yeni env ile restart:
   ```bash
   docker compose -f deployment/prod/docker-compose.yml up -d --force-recreate \
     frappe-backend frappe-queue-short frappe-queue-long frappe-scheduler
   ```
4. Eski anahtarı provider'da revoke et.
5. Audit log'a kaydı geç (kim, ne zaman, hangi key).

### 11.2 Minimum rotasyon sıklığı

- 90 günde bir planlı.
- Anında: Ekip üyesi ayrılınca, anahtar leak şüphesinde, CI/CD log'a
  düşerse.

---

## 12. LAN Erişimi (Yerel Ağ)

Detay: [`../LAN-SETUP.md`](../LAN-SETUP.md) (596 satır, tam prosedür).

### 12.1 Özet

- Caddy + mkcert local CA ile yerel HTTPS sertifika.
- Router DNS ya da `/etc/hosts` ile `helpdesk.deltabrands.internal`
  → sunucu IP eşleştirmesi.
- Firewall: 80/443 (TCP), 443 (UDP — QUIC için) açık.

### 12.2 DNS yapılandırma

İki seçenek:

**A) Router DNS (önerilen — kullanıcı cihazlarında değişiklik gerekmez):**
Detay: [`../../dns/ROUTER-DNS.md`](../../dns/ROUTER-DNS.md).

**B) `/etc/hosts` ile (tek makine için):**
```
192.168.1.50   helpdesk.deltabrands.internal
192.168.1.50   delta.internal
```
veya TR ofiste toplu dağıtım için `dns/update-hosts.sh`.

### 12.3 LAN doğrulama

```bash
./deployment/scripts/verify_network_access.sh --lan-only
```

Çıktı: DNS resolves, HTTPS ping 200, TLS cert ok.

---

## 13. Tailscale Subnet Router — ABD Ofis VPN Erişimi

### 13.1 Kullanım senaryosu

ABD ofisindeki kullanıcılar, kendi cihazlarına **hiçbir VPN client'ı
kurmadan**, TR'deki Helpdesk'e erişmeli. Çözüm: **Tailscale Subnet
Router** (us-gw adlı Raspberry Pi ABD ofis ağında çalışır, TR LAN'ını
advertise eder).

Tam prosedür: [`../tailscale-us-office-setup.md`](../tailscale-us-office-setup.md)
(419 satır).

### 13.2 Özet mimari

```
[ABD Ofis cihazları] → [us-gw Pi] →(Tailscale)→ [tr-server] → Helpdesk
                        ^                         ^
                        | ABD LAN IP aralığını   | TR LAN IP aralığını
                        | kendi ağında kullanır   | advertise eder
```

- ABD ofis kullanıcıları sadece router DNS'i us-gw'ye yönlendirir.
- us-gw Tailscale subnet router modunda ayakta.
- Trafik şifreli WireGuard üzerinden TR'ye iletilir.

### 13.3 İlk kurulum kontrol listesi

1. Tailscale admin console'da ACL düzenle — Auth key hazırla.
2. us-gw Pi'ye Tailscale kur:
   ```bash
   # deployment/scripts/tailscale/install-tailscale.sh kullan
   sudo bash install-tailscale.sh
   sudo tailscale up --advertise-routes=192.168.1.0/24 --accept-routes
   ```
3. Admin console → us-gw cihazını onayla → "Subnet Router" approve.
4. ABD ofis router DNS ayarlarını us-gw Pi'ye yönlendir
   (`helpdesk.deltabrands.internal` → us-gw IP → Tailscale → tr-server).
5. TR tarafında tr-server Tailscale kurulu olmalı ve
   `tailscale up --accept-routes` yapılmış olmalı.

### 13.4 Doğrulama

Herhangi bir ABD ofis cihazından:
```bash
# DNS
dig helpdesk.deltabrands.internal  # router DNS → us-gw → cevap
# HTTPS
curl -kv https://helpdesk.deltabrands.internal/api/method/ping
```

us-gw Pi üzerinde:
```bash
./deployment/scripts/verify_network_access.sh --vpn-only
```

Bkz. [`../TAILSCALE-KURULUM.md`](../TAILSCALE-KURULUM.md) — genel
Tailscale kurulum notları.

### 13.5 Lisans ve maliyet

- Tailscale **Starter** ($6/kullanıcı/ay) subnet router için yeterli.
- Sadece **admin'lerin Tailscale hesabı olması yeterli** — us-gw Pi
  üzerinden bağlananlar "user" sayılmaz.
- Daha fazla: `../tailscale-us-office-setup.md` § "Maliyet Hesabı".

---

## 14. İki-Stack Yönetimi

Detay: [`../Iki-Stack-Erisim.md`](../Iki-Stack-Erisim.md).

### 14.1 Hangisini ne zaman kullanmalı

- **Original (frappe-*):** Production. Tüm müşteri ticket'ları burada.
- **Full Suite (frappe-full-*):** CRM, HRMS, Insights, Builder için.
  Ticket verisi DOES NOT replicate — Insights ile okunur.

### 14.2 Paralel çalıştırma

Her iki stack aynı anda çalışabilir:
```bash
docker compose -f deployment/prod/docker-compose.yml up -d
docker compose -f deployment/prod-full/docker-compose.yml up -d
```

Farklı Docker image, farklı DB, farklı port, farklı site name.

### 14.3 Cross-stack veri erişimi

- Insights (full stack) için original stack'ten veri: Frappe API veya
  direct MariaDB read-only user.
- ÖN: `frappe-mariadb`'ye `insights_reader` user ekle (sadece SELECT).

---

## 15. Güncelleme Prosedürü

### 15.1 Frappe + apps upgrade

```bash
# 1. Backup!
./deployment/scripts/backup.sh

# 2. Image build (güncel upstream ile):
./deployment/scripts/build-image.sh
./deployment/scripts/build-image-full.sh

# 3. Container recreate
docker compose -f deployment/prod/docker-compose.yml up -d --force-recreate

# 4. Migration
docker exec frappe-backend bench --site helpdesk.deltabrands.internal migrate

# 5. Hard refresh cache
docker exec frappe-backend bench --site helpdesk.deltabrands.internal clear-cache
```

### 15.2 Breaking change kontrolü

- Frappe / Helpdesk / ERPNext release notes oku.
- Staging'te önce test.
- Custom field, workflow, server script'lere etki var mı kontrol et.

### 15.3 Rollback

```bash
git checkout <önceki-image-tag>
./deployment/scripts/build-image.sh
docker compose -f deployment/prod/docker-compose.yml up -d --force-recreate
```

---

## 16. Security Hardening Checklist

Detay: [`../PRODUCTION-HARDENING-SUMMARY.md`](../PRODUCTION-HARDENING-SUMMARY.md)
+ [`../SECURITY-POLICY.md`](../SECURITY-POLICY.md).

### 16.1 Kritik kontroller (aylık)

- [ ] Tüm şifreler 90 günde bir rotasyon (kullanıcı + API + DB).
- [ ] 2FA System Manager + Support Manager için **zorunlu**.
- [ ] Email Account şifreleri `.env` içinde, repo'ya commit edilmedi.
- [ ] `/api/method/*` public endpoint whitelist dışı kapalı.
- [ ] Firewall: sadece 443/TCP+UDP, 22 sadece bastion IP'den.
- [ ] Tailscale ACL'de least-privilege (admin-only subnet-router access).
- [ ] MariaDB TDE (Transparent Data Encryption) etkin mi?
- [ ] Backup'lar şifreli (GPG) ve offsite (S3 encrypted bucket)?
- [ ] Docker image son 30 gün içinde rebuild (CVE kapatma)?
- [ ] Audit log son 90 gün'ü içeriyor mu?

### 16.2 TDE etkinleştirme

`../PRODUCTION-HARDENING-SUMMARY.md` §5'te adımlar:
1. `deployment/ssl/mariadb/setup-encryption.sh` çalıştır (encryption key üretir).
2. `prod/docker-compose.yml` içinde TDE satırlarını uncomment et.
3. Container'ı recreate et.
4. `ALTER TABLE` ile mevcut tabloları şifrele (uzun işlem, bakım penceresinde).

---

## 17. Komut Referans Kartı

| Eylem | Komut |
|---|---|
| Container listesi | `docker ps --format "table {{.Names}}\t{{.Status}}"` |
| Backend log | `docker logs -f frappe-backend` |
| Bench (orijinal) | `docker exec frappe-backend bench --site helpdesk.deltabrands.internal <cmd>` |
| Bench (full) | `docker exec frappe-full-backend bench --site delta.internal <cmd>` |
| Clear cache | `... bench --site <site> clear-cache` |
| Migrate | `... bench --site <site> migrate` |
| Yeni admin user | `... bench --site <site> add-system-manager <email>` |
| Backup | `./deployment/scripts/backup.sh` |
| Health check | `./deployment/scripts/health-check-full.sh` |
| Network verify | `./deployment/scripts/verify_network_access.sh` |
| Fixture uygula | `docker exec frappe-backend bench execute /tmp/apply_*.py` |
| Container recreate | `docker compose -f deployment/prod/docker-compose.yml up -d --force-recreate` |
| DB konsolü | `docker exec -it frappe-mariadb mariadb -uroot -p` |
| Redis (auth'lu) | `docker exec -it frappe-redis-cache redis-cli --user <u> --pass <p>` |
| Tailscale durumu | `tailscale status` |
| Tailscale ping | `tailscale ping us-gw` |

---

## 18. Troubleshooting (20 yaygın hata)

| # | Belirti | Olası Sebep | Çözüm |
|---|---|---|---|
| 1 | Sayfa açılmıyor, 502 | frappe-backend down | `docker logs frappe-backend`; recreate |
| 2 | Login döngüsü | Session / cookie sorunu | Tarayıcı çerezlerini temizle; session_expiry kontrol |
| 3 | Email gelmiyor | SMTP auth yanlış | Bootstrap script'i rerun; UI → Email Account → "Test" butonu |
| 4 | IMAP ticket oluşturmuyor | Incoming Email Account disable | Enable Incoming; `append_to=HD Ticket`; log: `email_sync_error` |
| 5 | Scheduler çalışmıyor | scheduler disabled | `bench --site <s> enable-scheduler`; container'ı restart |
| 6 | Queue backup (>5000) | Worker crash | `docker restart frappe-queue-short frappe-queue-long`; log kontrol |
| 7 | Disk dolu | backup artıkları / log şişmesi | `docker system prune -a`; logrotate |
| 8 | MariaDB corrupt | hard shutdown sonrası | `innodb_force_recovery=1` ile başlat, dump al, fresh import |
| 9 | Redis auth error | ACL yanlış | `.env` REDIS_PASSWORD güncel mi; recreate |
| 10 | Permission denied | Rol / DocPerm yanlış | `apply_rbac.py --force`; User Permission override var mı |
| 11 | Custom field kayboldu | migrate fixture silmedi | `apply_custom_fields.py --force` |
| 12 | Safety/Medical auto-escalate çalışmıyor | Server Script disabled | Setup → Server Script → enable; `install_hooks.py` rerun |
| 13 | Workflow geçişi reddedildi | allowed role yanlış | `fixtures/ticket_workflow.json` kontrol et, güncelle |
| 14 | LAN'dan erişilmiyor | DNS / firewall | `verify_network_access.sh --lan-only` |
| 15 | ABD ofisten erişilmiyor | Tailscale subnet | `tailscale ping us-gw`; advertise-routes durumunu kontrol |
| 16 | Certificate uyarısı (LAN) | mkcert CA cihazda yok | `mkcert -install` her cihazda + CA sertifikayı dağıt |
| 17 | Slow query | index eksik / N+1 | `slow.log` analizi, `EXPLAIN`; gerekirse custom index |
| 18 | Websocket bozuk | frappe-websocket down | `docker restart frappe-websocket`; 9000 port firewall mu |
| 19 | CSAT email gelmiyor | Notification disabled | Setup → Notification → enable; test çalıştır |
| 20 | AI özellikleri çalışmıyor | API key yok veya expire | `.env` kontrol; rotasyon |

---

## Yol Haritası / Related Docs

- [DEPLOYMENT_GUIDE.md](../DEPLOYMENT_GUIDE.md) — kurulum baseline
- [PRD-GAP-Analizi.md](../PRD-GAP-Analizi.md) — ürün gereksinimleri karşılanma durumu
- [INCIDENT-RESPONSE.md](../INCIDENT-RESPONSE.md) — olay müdahale runbook
- [LAN-SETUP.md](../LAN-SETUP.md) — yerel ağ HTTPS kurulumu
- [tailscale-us-office-setup.md](../tailscale-us-office-setup.md) — ABD ofis VPN kurulum
- [SECURITY-POLICY.md](../SECURITY-POLICY.md) — güvenlik politikası
- [PRODUCTION-HARDENING-SUMMARY.md](../PRODUCTION-HARDENING-SUMMARY.md) — hardening fazları
- [Mail-UI-Kurulum.md](../Mail-UI-Kurulum.md) — email UI kurulum
- [fixtures/complaint-enums.md](../../fixtures/complaint-enums.md) — enum/dropdown kaynağı

### İlgili scriptler

```
deployment/scripts/
  apply_custom_fields.py        — Custom Field migration
  apply_rbac.py                 — Rol & izin migration
  backup.sh                     — Günlük backup
  backup-encrypted.sh           — GPG şifreli backup
  bootstrap_email_accounts.py   — Email account bootstrap
  e2e_smoke.py                  — E2E smoke test
  health-check.sh               — Eski health-check (orijinal stack)
  health-check-full.sh          — Genişletilmiş her iki stack
  install_hooks.py              — Hooks + workflow + notification kurulumu
  restore.sh                    — Backup restore
  seed_master_data.py           — Brand + complaint type seed
  verify_network_access.sh      — LAN + Tailscale erişim doğrulama
  tailscale/install-tailscale.sh — Tailscale kurulum
```
