# 06 — Mimari Fitness Invariant'ları ve Evrim Kontrolü (SES v0.7.0 Spesifikasyonu)

**Durum:** Taslak Teknik Spesifikasyon (salt analiz; v0.5.1 kaynak kodu değiştirilmedi)  
**Hedef Sürüm:** `0.7.0`  
**Kapsam:** Mimari prensiplerin puan/skor üretmeden az sayıda ölçülebilir invariant'a, açık sahiplik (owner) ve süreli muafiyet (waiver/expiry) politikasına, kontrat uyumluluk kapılarına ve yaşam döngülü ADR sürecine dönüştürülmesi.

---

## 1. Mevcut Kaynak ve Satır Kanıtı

### 1.1 Mevcut Mimari ve Evrim Dokümanları
* `SOURCE/references/architecture-and-design.md` (L14–L34, L47–L57, L84–L86): Yüksek cohesion/düşük coupling, pragmatik SOLID/DRY/KISS, 5 tasarım deseni karar tablosu, API/data contract kuralları (boundary parsing, additive evolution, idempotency, bounded resources, standardized errors, version compatibility) ve ADR yönlendirmesi tanımlıdır. **Eksik:** Bu sınırların otomatik/tekrarlanabilir invariant kontrollerine bağlanması, modül ownership haritası ve kontrat diff/compatibility gate tanımı yoktur.
* `SOURCE/references/maintainability-and-evolution.md` (L14–L64): Güvenli refactoring (karakterizasyon testi + küçük adımlar), büyük evrim desenleri (`Branch by Abstraction`, `Strangler`, `Expand → Migrate → Contract`), 4 kategorili teknik borç tablosu (`Structural`, `Operational`, `High-churn friction`, `Dormant`), semantik sürümleme ve 4 adımlı deprecation yaşam döngüsü mevcuttur. **Eksik:** Teknik borç / mimari ihlal için zaman sınırlı waiver/expiry mekanizması ve drift tetikleyicisi yoktur.
* `SOURCE/references/project-memory-system.md` & `SOURCE/scripts/project_memory.py` (L22, L24, L36): `.project-memory/architecture.md` içinde `Boundaries and invariants` bölümü, `known-issues.md` ve `decisions/README.md` şablonları hazırdır; ancak `owner`, `allowed_dependencies`, `forbidden_dependencies`, `revisit_trigger` ve `waiver_expiry` gibi yapısal alanlar tanımlı değildir.
* `SOURCE/references/cross-platform-compatibility.md` (L1–L22, 1,456 bayt): Platform-nötr çekirdek ilkesini belirtir (L5), ancak Windows/macOS/Linux yol ayırıcısı, satır sonu (`LF`/`CRLF`), UTF-8 zorunluluğu ve dosya izin sınırları için doğrulanabilir mimari invariant içermez.

### 1.2 SES Paketinin Kendi İçinde Gözlenen Mimari Drift Örnekleri (Pilot Kanıt)
Mimari invariant tasarımını soyut bırakmamak için SES v0.5.1'in kendi kaynaklarında tespit edilen somut drift vakaları referans alınmıştır:
1. **Doküman–Kod Sözleşme Drift'i:** `SKILL.md` L66, router'ın platform/trust/permissions/dependencies eşleştirmesi yaptığını belirtirken `scripts/capability_router.py` L22 ve L191–L235 yalnızca 3 platformda lexical overlap uygular (`BASELINE_VERIFICATION.md` L37–L44).
2. **Paket–Alt Paket Senkronizasyon Drift Riski:** `bundles/ses-help/` kendi `VERSION`, `LICENSE`, `PACKAGE_MANIFEST.json`, `command-catalog.json` ve `ai-platform-file-map.md` kopyalarını taşır; `validate_skill.py` L366–L414 `VERSION` ve `command-catalog.json`'ı denetlerken `LICENSE` eşitliğini denetlemez.
3. **Çapraz Betik Kopyalama Drift'i:** `_is_link_or_junction()` 6 betikte, `PROJECT_MARKERS` 2 betikte, `SECRET_PATTERNS` 3 betikte farklı varyasyonlarla tekrarlanır (`project_memory.py` L46–L54 beş desen içerirken `capability_router.py` L25–L29 ve `discover_capabilities.py` L17–L21 yalnızca üç desen içerir).
4. **Şema–Doğrulayıcı Semantik Drift'i:** `BASELINE_VERIFICATION.md` L19–L31 gereği `not_run` evaluation kaydı 5/5 puanla `validate_evaluation.py` ve `compare_evaluations.py`'den geçebilmektedir.

---

## 2. Hedef Davranış

### 2.1 Mimari Skor Yasağı — Az Sayıda Ölçülebilir Invariant Modeli
SES **asla** "Mimari Sağlık Puanı: 87/100" veya "A/B/C/D notu" gibi tekil bileşik skor üretmez (`INPUT_REPORTS/09-architecture-fitness-and-evolution.md` L63–L74; `BASELINE_VERIFICATION.md` L47–L50). Bileşik skorlar kritik bir sınır ihlalini kozmetik iyileştirmelerle maskeler.

Bunun yerine her proje bağlamında **en fazla 5–7 adet ikili/ölçülebilir invariant** seçilir. Her invariant şu 7 alanla tanımlanır:
* `invariant_id` (ör. `INV-DEP-01`)
* `statement` (net, yanlışlanabilir kural)
* `scope` (etkilenen modüller/dizinler)
* `owner` (birey veya ekip rolü)
* `verification_method` (otomatik araç/test veya tekrarlanabilir review kontrolü; araç yoksa `BLOCKED`)
* `failure_action` (`FAIL` / `WARN_WITH_EXPIRY`)
* `waiver_policy` (kim onaylar, maksimum geçerlilik süresi)

#### Çekirdek Invariant Kataloğu (Referans Seti — Proje İhtiyacına Göre Alt Küme Seçilir)

| Invariant ID | Kategori | Ölçülebilir Kural | Otomatik / Tekrarlanabilir Kontrol | Varsayılan Eşik |
|---|---|---|---|---|
| `INV-DEP-01` | Modül Sınırı | Yasaklı yönlü import (ör. domain → transport/UI veya core → adapter) sayısı = `0`. | Python (`import-linter` / AST test), TS (`eslint-plugin-boundaries` / `dependency-cruiser`), PHP (`deptrac`), Go/Java (package visibility / ArchUnit). | Yeni ihlal = `0` (`FAIL`) |
| `INV-DEP-02` | Döngüsellik | Modül/paket arası döngüsel bağımlılık (cycle) sayısı = `0` (veya süreli baseline). | Statik import grafı kontrolü (mevcut araçla; araç yoksa `BLOCKED`). | Artış = `0` (`FAIL`) |
| `INV-CTR-01` | Public Contract | OpenAPI / JSON Schema / CLI bayrak-çıkış kodu / DB şemasında onaysız breaking diff = `0`. | Schema/OpenAPI diff + consumer contract testi + deprecation ADR referansı. | Onaysız breaking = `0` (`FAIL`) |
| `INV-MIG-01` | Veri Evrimi | Şema/durum migration'ları Expand → Migrate → Contract veya belgelenmiş rollback/forward-fix testiyle uyumlu. | Migration up/compatibility testi (`old app + new schema` veya fixture replay). | Test = `PASS` (aksi `FAIL`/`BLOCKED`) |
| `INV-SEC-01` | Güvenlik Sınırı | Auth, tenant izolasyonu, güven sınırı veya izin modeli değişikliği ilgili ADR + negatif test olmadan birleştirilemez. | PR/değişiklik kapsamı kontrolü + güvenlik negatif testi. | ADR + negatif test zorunlu |
| `INV-OWN-01` | Sahiplik | Kritik modüller ve paylaşımlı kütüphaneler için `architecture-map.md` veya `CODEOWNERS` üzerinde tanımlı owner mevcut. | Basit metadata/map doğrulayıcısı. | Sahipsiz kritik modül = `0` |

### 2.2 SES'in Kendi Deposu İçin Pilot Invariant Seti (Örnek Uygulama)
SES v0.7.0'a geçerken bu modeli önce **kendi deposunda** (3 somut invariant ile) doğrular:
1. `SES-INV-01` (**Standart Kütüphane ve `-I` İzolasyonu**): `scripts/*.py` üçüncü parti (stdlib dışı) import içeremez ve `python -I` altında çalışmalıdır. (Sahip: Core Maintainer; Doğrulama: AST taraması + `test_isolated_mode.py`).
2. `SES-INV-02` (**Tek Kaynak Senkronizasyonu**): `bundles/ses-help/` (`VERSION`, `LICENSE`, `command-catalog.json`) ve `PACKAGE_MANIFEST.json` kök kaynaklarla %100 eşleşmelidir; `SKILL.md` ve `command-catalog.json` içinde referans verilen her dosya/platform gerçek kaynakta var olmalıdır. (Sahip: Release Maintainer; Doğrulama: `validate_skill.py`).
3. `SES-INV-03` (**Yönlü Bağımlılık**): `scripts/_ses_common/` hiçbir üst düzey CLI betiğini (`install.py`, `validate_skill.py` vb.) import edemez (sıfır döngü). (Sahip: Core Maintainer; Doğrulama: stdlib `ast` tabanlı hafif architecture testi).

### 2.3 Waiver (Muafiyet) ve Expiry (Süre Sonu) Politikası
False positive veya geçici legacy geçiş ihtiyaçları, kuralı tamamen kapatmak yerine denetlenebilir bir muafiyet kaydıyla yönetilir:

```yaml
waivers:
  - id: WAIVER-2026-001
    invariant_id: INV-DEP-01
    scope: "src/billing/legacy_adapter.py -> src/http/session.py"
    owner: "@backend-lead"
    approved_by: "@arch-reviewer"
    rationale: "Legacy oturum taşıması Expand-Migrate-Contract Faz 2 tamamlanana kadar geçici köprü gerektiriyor."
    created_at: "2026-11-24"
    expires_at: "2027-01-15"   # Maksimum 90 gün; süresiz waiver yasaktır
    tracking_ref: "ADR-0012 / issue-482"