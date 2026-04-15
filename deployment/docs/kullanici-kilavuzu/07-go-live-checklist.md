# 07 — Go-Live Checklist

Delta Brands Helpdesk'in canlıya alınma (production cutover) süreci için
adım adım kontrol listesi. T-7 gün öncesinden T+7 gün sonrasına kadar
tüm kritik aksiyonları kapsar.

> **Kullanım:** Bu dokümanı yazdırın veya ekranda açın. Her adım için
> kutucuğu işaretleyin. Atlayan / açıkta kalan bir madde varsa go-live
> tarihini erteleyin. "Sorumlu" sütunu atanmış kişiyi gösterir.

---

## 0. Rol Atamaları

İlk olarak aşağıdaki rolleri atayın. Bir kişi birden fazla rol alabilir.

| Rol | Kişi | Email / Slack |
|---|---|---|
| Go-Live Koordinatörü | _____ | _____ |
| Sistem Yöneticisi (admin) | _____ | _____ |
| Support Manager | _____ | _____ |
| İletişim / PR | _____ | _____ |
| On-Call (go-live günü + 48 saat) | _____ | _____ |

---

## T-7 gün — Altyapı Doğrulama

### Ağ ve Sunucu

- [ ] Sunucu donanımı: CPU / RAM / Disk hedef yükü karşılıyor mu? (Sistem Yön.)
- [ ] Disk kullanımı < %60 (alan yeterli olmalı) (Sistem Yön.)
- [ ] Docker daemon auto-start kontrolü (`systemctl is-enabled docker`) (Sistem Yön.)
- [ ] `docker ps` çıktısı beklenen 20 konteyneri gösteriyor (Sistem Yön.)
- [ ] Konteyner `restart: unless-stopped` politikası ayarlı mı (Sistem Yön.)

### DNS

- [ ] `helpdesk.deltabrands.internal` → sunucu IP
  - TR ofis router DNS ayarlı (`dns/ROUTER-DNS.md`)
  - `/etc/hosts` dağıtımı yapıldıysa `dns/update-hosts.sh`
- [ ] `delta.internal` → sunucu IP (full stack için)
- [ ] Test: `dig` veya `nslookup` ile resolves onaylandı (Sistem Yön.)

### SSL / TLS

- [ ] Caddy mkcert CA sertifikası üretti
- [ ] CA root cihazlara dağıtıldı (tüm ofis bilgisayarları + mobile)
- [ ] `curl -v https://helpdesk.deltabrands.internal` sertifika OK
- [ ] HTTP/3 (UDP 443) çalışıyor

### Tailscale (ABD ofis erişimi)

- [ ] Tailscale Starter subscription aktif (Sistem Yön.)
- [ ] us-gw Raspberry Pi satın alındı ve TR'den test edildi
- [ ] us-gw Pi ABD ofisine gönderildi, lokal LAN'a bağlandı
- [ ] us-gw `tailscale up --advertise-routes=...` yapıldı
- [ ] Tailscale admin console → us-gw subnet onaylandı
- [ ] tr-server `tailscale up --accept-routes` yapıldı
- [ ] Test: ABD ofis'ten PC'den `ping helpdesk.deltabrands.internal` başarılı

### Health baseline

- [ ] `./deployment/scripts/health-check-full.sh` — FAIL=0
- [ ] `./deployment/scripts/verify_network_access.sh` — FAIL=0
- [ ] Mevcut metrik baseline kaydedildi (ekran görüntüsü, `docker stats`)

---

## T-3 gün — Backup ve Monitoring

### Backup

- [ ] `backup.sh` çalışıyor (manuel test) (Sistem Yön.)
- [ ] Cron job: `0 2 * * *` veya uygun saat kurulu (Sistem Yön.)
- [ ] `backup-encrypted.sh` GPG ile şifreleniyor (Sistem Yön.)
- [ ] Offsite backup (S3/B2/rclone) çalışıyor (Sistem Yön.)
- [ ] **Restore testi:** son backup'tan restore test ortamına uygulandı,
      login başarılı (Sistem Yön.)
- [ ] Retention politikası aktif (30 günlük + 12 haftalık + 12 aylık)

### Monitoring

- [ ] `health-check-full.sh` her 15 dakikada bir cron'da çalışıyor
- [ ] Alert channel: Slack webhook / email alertmanager
- [ ] Disk uyarısı: %80 WARN, %95 FAIL
- [ ] MariaDB slow query log aktif, `long_query_time=2s`
- [ ] Redis bellek alarmı
- [ ] Sentry / error tracking bağlı (opsiyonel)
- [ ] Log retention: 30 günlük (logrotate konfigüre)

---

## T-1 gün — Konfigürasyon Uygulaması

### Custom Fields + Master Data

- [ ] `apply_custom_fields.py --dry-run` → plan gözden geçirildi
- [ ] `apply_custom_fields.py` çalıştırıldı (idempotent, zaten var ise SKIP)
- [ ] `seed_master_data.py --dry-run` → plan gözden geçirildi
- [ ] `seed_master_data.py` çalıştırıldı
- [ ] **Doğrulama:** HD Ticket formunda tüm yeni alanlar görünüyor
- [ ] **Doğrulama:** Delta Brand list 9 marka içeriyor
- [ ] **Doğrulama:** HD Ticket Type list 6 complaint type içeriyor

### RBAC (Rol ve İzin)

- [ ] `apply_rbac.py --dry-run` → plan gözden geçirildi
- [ ] `apply_rbac.py` çalıştırıldı
- [ ] **Doğrulama:** Role list'te 4 Delta rolü var
- [ ] **Doğrulama:** Her rol için DocPerm uygulandı (spot check)

### Email Account

- [ ] `.env` içinde SMTP/IMAP credentials doğru (Sistem Yön.)
- [ ] `bootstrap_email_accounts.py --dry-run` → plan gözden geçirildi
- [ ] `bootstrap_email_accounts.py` çalıştırıldı
- [ ] **Doğrulama:** Test email gönder → inbox'a düştü
- [ ] **Doğrulama:** Test email `record_new_complaint@deltabrands.com`'a
      gönderildi → HD Ticket otomatik oluştu

### Hooks + Workflow + Notifications

- [ ] `install_hooks.py --dry-run` → plan gözden geçirildi
- [ ] `install_hooks.py` çalıştırıldı
- [ ] **Doğrulama:** Server Script list'te 3 Delta-prefix script var, hepsi
      enabled
- [ ] **Doğrulama:** Workflow "Delta HD Ticket Workflow" enabled
- [ ] **Doğrulama:** Notification list'te 3 Delta notification var, enabled
- [ ] **Test:** Safety/Medical complaint_type ile test ticket → priority
      Urgent, risk Critical otomatik olarak set edildi
- [ ] **Test:** Aynı Message-ID ile 2 kez Communication oluştur →
      ikinci reject

### Kullanıcı Onboarding

- [ ] Tüm agent / manager / customer kullanıcıları oluşturuldu
- [ ] Role Profile atamaları doğru
- [ ] 2FA zorunlu rollere etkin (Admin, Support Manager)
- [ ] Welcome email gönderildi, herkes şifre belirledi
- [ ] Profile picture, signature, dil (TR/EN) ayarlandı

### Smoke Test

- [ ] `e2e_smoke.py` çalıştırıldı, PASS=7 (veya SKIP nedeni kabul edilebilir)
- [ ] Rapor `deployment/reports/e2e-smoke-golive-test.md`'e kaydedildi
- [ ] Eksik SKIP'ler için kök neden belgelendi

---

## Go-Live Günü (T-0)

### Sabah

- [ ] Tüm ekip (admin, support, on-call) online ve hazır
- [ ] Bir önceki gece backup başarılı
- [ ] `health-check-full.sh` — FAIL=0
- [ ] Son smoke test — PASS
- [ ] Staging'teki datayı production'a geçirme (gerekirse)
- [ ] Eski SharePoint/Forms kaynak kapatma planı (read-only'e alma tarihi belirle)

### Cut-over

- [ ] Kullanıcılara "sistem canlı" duyurusu (email + Slack)
- [ ] Tüm ekibin login olduğu doğrulandı
- [ ] İlk canlı ticket'lar gelmeye başlıyor mu (monitoring)
- [ ] Yönetim kurulu bilgilendirme email'i

### İletişim

- [ ] Müşterilere "yeni email adresi" duyurusu
  (`record_new_complaint@deltabrands.com`)
- [ ] Eski müşteri destek email'ine auto-reply: "Lütfen yeni adrese yazın"
- [ ] Satış temsilcileri kendi müşterilerini bilgilendirdi

### Anlık İzleme (ilk 4 saat)

- [ ] Queue depth normal mi (<500)
- [ ] SLA breach sıfır mı (ilk ticket'lara yetişildi mi)
- [ ] Email intake çalışıyor mu (her 30 dk'da bir control)
- [ ] CPU / Memory / Disk normal mi
- [ ] Kullanıcı support ticket'ları (sistem hakkında) limit altında mı

---

## T+1 gün — First-Day Issues

- [ ] First-day-issues log oluşturuldu, tüm raporlar tek yerde
- [ ] SLA compliance ilk 24 saatte ≥95%
- [ ] CSAT ilk yanıtlar (varsa) ≥4
- [ ] Agent'lardan "nasıl gidiyor" geri bildirimi toplandı
- [ ] Acil bug fix'ler (varsa) hotfix commit + deploy
- [ ] On-call rotası aktif, 24 saat kapsıyor

---

## T+7 gün — İlk Hafta Review

- [ ] Haftalık rapor üretildi (`/Reports → Delta Weekly Review`)
- [ ] Ticket volume / SLA / CSAT metrikleri baseline'a karşı değerlendirildi
- [ ] Top 5 issue fix planı
- [ ] Post-mortem yazıldı (go-live'ın kendisi için)
- [ ] Next-phase roadmap güncellendi (hangi iyileştirmeler Q2'de?)
- [ ] Kullanıcı memnuniyet anketi (internal — ekibe) gönderildi
- [ ] Backup doğrulama (2. test restore)
- [ ] Tüm ekip "good job" ve öğrenilenler retrospective toplantısı

---

## Rollback Planı

Eğer go-live sırasında kritik bir sorun oluşursa:

### Seviye 1: Yazılım hatası

- Son iyi commit'e checkout:
  ```bash
  cd /home/bkabak/workspace/SupExample/helpdesk
  git checkout <son-iyi-commit>
  docker compose -f deployment/prod/docker-compose.yml up -d --force-recreate
  ```

### Seviye 2: Data corruption

- Son başarılı backup'tan restore:
  ```bash
  ./deployment/scripts/restore.sh /var/backups/helpdesk/<date>/
  ```

### Seviye 3: Tam geri dönüş

- Eski SharePoint/Forms sistemi geçici olarak aç
- Kullanıcılara duyuru: "teknik bakım, eski sistemi kullanın"
- Delta sistemine geri dönüş için yeni tarih planla

---

## İmza Alanı

- Go-Live Koordinatörü: ______________________  Tarih: __________
- Sistem Yöneticisi:   ______________________  Tarih: __________
- Support Manager:     ______________________  Tarih: __________
- Yönetim Onayı:       ______________________  Tarih: __________

---

## İlgili Dokümantasyon

- [04 — Sistem Yöneticisi Rehberi](./04-sistem-yoneticisi-rehberi.md) — komut detayları
- [06 — SSS + Sorun Giderme](./06-sss-sorun-giderme.md) — hata kataloğu
- [`../LAN-SETUP.md`](../LAN-SETUP.md) — LAN kurulum
- [`../tailscale-us-office-setup.md`](../tailscale-us-office-setup.md) — VPN kurulum
- [`../INCIDENT-RESPONSE.md`](../INCIDENT-RESPONSE.md) — olay yönetimi
