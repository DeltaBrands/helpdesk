# Delta Brands Helpdesk — Kullanım Kılavuzu

Delta Brands Frappe Helpdesk sistemi için tam kullanım kılavuzu seti.
Rolünüze göre ilgili dokümanla başlayın.

---

## Rol Bazlı Hızlı Başlangıç

| Rol | Başlangıç Dokümanı |
|---|---|
| **Son Kullanıcı / Müşteri** | [01 — Son Kullanıcı Rehberi](./01-son-kullanici-rehberi.md) |
| **Destek Temsilcisi (Agent)** | [02 — Agent Rehberi](./02-destek-temsilcisi-rehberi.md) |
| **Takım Lideri / Manager** | [03 — Yönetici Rehberi](./03-yonetici-rehberi.md) |
| **IT / DevOps / Admin** | [04 — Sistem Yöneticisi Rehberi](./04-sistem-yoneticisi-rehberi.md) |
| **Full Suite (CRM/HRMS/Insights/Builder) Kullanıcısı** | [05 — Full Suite Rehberi](./05-full-suite-rehberi.md) |
| **Herhangi bir hata / şüphe** | [06 — SSS + Sorun Giderme](./06-sss-sorun-giderme.md) |
| **Go-live hazırlığı** | [07 — Go-Live Checklist](./07-go-live-checklist.md) |

---

## Doküman Listesi

| # | Doküman | Hedef Kitle | İçerik |
|---|---|---|---|
| 01 | [Son Kullanıcı Rehberi](./01-son-kullanici-rehberi.md) | Son kullanıcı, müşteri | Login, dashboard, ticket oluşturma (form/email/portal), yorum, ek dosya, durum takibi, FAQ |
| 02 | [Destek Temsilcisi Rehberi](./02-destek-temsilcisi-rehberi.md) | Agent | Inbox/kuyruk, triage, SLA, atama, macros, merge/split, deduction takibi, KPI |
| 03 | [Yönetici Rehberi](./03-yonetici-rehberi.md) | Support Manager | Team view, SLA config, eskalasyon, Helpdesk + Insights dashboards, haftalık AR rapor, CSAT, workflow onay, audit log |
| 04 | [Sistem Yöneticisi Rehberi](./04-sistem-yoneticisi-rehberi.md) | IT / DevOps | Kullanıcı/rol, email, custom field, master data, hooks, backup, monitoring, incident response, LAN+VPN, two-stack ops, upgrade, hardening, 20 troubleshoot |
| 05 | [Full Suite Rehberi](./05-full-suite-rehberi.md) | Tüm full stack kullanıcılar | ERPNext, CRM, HRMS, Insights, Builder — tanıtım, quick-start, Helpdesk entegrasyonu, cross-app akış örnekleri |
| 06 | [SSS + Sorun Giderme](./06-sss-sorun-giderme.md) | Herkes | 13 kategoride problem → sebep → çözüm tabloları (100+ giriş) |
| 07 | [Go-Live Checklist](./07-go-live-checklist.md) | Go-Live koordinatörü | T-7 → T+7 adım adım kontrol listesi, rollback planı |

---

## Sistem Bilgileri

- **Original Stack URL:** `https://helpdesk.deltabrands.internal`
  (Site: `helpdesk.deltabrands.internal`, Apps: frappe, erpnext, telephony, helpdesk)
- **Full Suite URL:** `https://delta.internal:8443`
  (Site: `delta.internal`, Apps: + crm, hrms, insights, builder)
- **Şikâyet Intake Email:** `record_new_complaint@deltabrands.com`
- **Acil Teknik Destek:** `#helpdesk-support` (Slack) · `it-support@deltabrands.com`

---

## Ağ Erişim Özeti

| Ağ | Nasıl erişilir |
|---|---|
| TR Ofis LAN | Doğrudan — yerel DNS + HTTPS (mkcert CA) |
| ABD Ofis LAN | Tailscale Subnet Router üzerinden (cihaza VPN kurulumu gerekmez) |
| Dışarıdan (evden, seyahatte) | Tailscale client (sadece yetkilendirilmiş kullanıcılar) |

Detay: [`../LAN-SETUP.md`](../LAN-SETUP.md) ve
[`../tailscale-us-office-setup.md`](../tailscale-us-office-setup.md).

---

## İlgili Teknik Dokümantasyon

Bu kılavuz son kullanıcı ve yönetici odaklıdır. Daha derin teknik içerik:

- [`../DEPLOYMENT_GUIDE.md`](../DEPLOYMENT_GUIDE.md) — Docker deployment baseline
- [`../PRD-GAP-Analizi.md`](../PRD-GAP-Analizi.md) — Ürün gereksinim karşılanma durumu
- [`../Mail-UI-Kurulum.md`](../Mail-UI-Kurulum.md) — UI üzerinden email setup
- [`../SECURITY-POLICY.md`](../SECURITY-POLICY.md) — Güvenlik politikası
- [`../PRODUCTION-HARDENING-SUMMARY.md`](../PRODUCTION-HARDENING-SUMMARY.md) — Hardening fazları
- [`../INCIDENT-RESPONSE.md`](../INCIDENT-RESPONSE.md) — Incident runbook
- [`../Iki-Stack-Erisim.md`](../Iki-Stack-Erisim.md) — İki stack kullanımı
- [`../LAN-SETUP.md`](../LAN-SETUP.md) — Yerel ağ HTTPS kurulum
- [`../TAILSCALE-KURULUM.md`](../TAILSCALE-KURULUM.md) — Tailscale genel kurulum
- [`../tailscale-us-office-setup.md`](../tailscale-us-office-setup.md) — ABD ofis subnet router

### Fixture ve Scriptler

```
deployment/fixtures/
  complaint-enums.md             — Master dropdown reference (source of truth)
  complaint_custom_fields.json   — HD Ticket custom fields
  brand_master_data.json         — Delta Brand DocType + 9 brand
  complaint_type_master.json     — 6 complaint type + risk→SLA map
  roles_and_permissions.json     — 4 Delta roles + DocPerm matrix
  ticket_workflow.json           — HD Ticket workflow (7 states, 13 transitions)
  notifications.json             — 3 Delta notifications

deployment/scripts/
  apply_custom_fields.py         — Custom Field migration
  apply_rbac.py                  — Rol/DocPerm migration
  bootstrap_email_accounts.py    — Email account bootstrap (env-driven)
  seed_master_data.py            — Brand + complaint type seed
  install_hooks.py               — Hooks + workflow + notification install
  helpdesk_custom_hooks.py       — Hook function implementations
  e2e_smoke.py                   — End-to-end smoke test (7 tests)
  health-check-full.sh           — Both-stack health check
  verify_network_access.sh       — LAN + Tailscale verify
  backup.sh / backup-encrypted.sh / restore.sh
```

---

## Versiyon ve Güncelleme

- **Kılavuz versiyonu:** 1.0
- **Son güncelleme:** 2026-04-15
- **Hedef Helpdesk sürümü:** 1.22.1
- **Değişiklik önerisi:** PR açın veya IT ekibine email atın.

---

## Yardım

- **İlk başvuru:** [06 — SSS + Sorun Giderme](./06-sss-sorun-giderme.md)
- **Slack:** `#helpdesk-support`
- **Email:** `it-support@deltabrands.com`
- **Acil (SEV-1/SEV-2):** On-call admin telefonu (IT paneli)
