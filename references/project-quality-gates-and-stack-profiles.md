# 04 — Proje Kalite Kapıları ve Stack Profil Sözleşmesi (SES v0.6.0 Spesifikasyonu)

**Durum:** Taslak Teknik Spesifikasyon (salt analiz; v0.5.1 kaynak kodu değiştirilmedi)  
**Hedef Sürüm:** `0.6.0`  
**Kapsam:** SES deposunun kendi CI doğrulamaları ile SES kullanan hedef projelerin kalite kapılarının ayrıştırılması, tekil gate durum sözleşmesi ve `profiles/stacks/*.md` için standart bölüm/keşif sözleşmesi.

---

## 1. Mevcut Kaynak ve Satır Kanıtı

### 1.1 SES Deposu vs. Hedef Proje Doğrulama Ayrışması Eksikliği
* `BASELINE_VERIFICATION.md` (L7–L15): Yerel doğrulama yalnızca SES paketinin kendi bütünlüğünü (`validate_skill.py`, `validate_evaluation.py`, `validate_security_report.py`, `py_compile`, 118 unit test, `ses_cli.py`) kapsar; Windows/macOS GitHub Actions, gerçek browser/device veya hedef uygulama stack doğrulamaları çalıştırılmamıştır.
* `SOURCE/SKILL.md` (L104–L110, L126–L137): Bölüm 9 (`Verification and visual QA`) ve `Quality gates` genel prensipleri belirtir; ancak SES'in kendi CI doğrulamaları ile SES ile geliştirilen uygulama projelerinin kalite kapıları arasında yapısal bir durum/rapor ayrımı tanımlamaz.
* `SOURCE/references/testing-and-verification.md` (L22–L38, L50–L56): Çok katmanlı test stratejisi (`Unit`, `Integration`, `Contract/schema`, `Property/fuzz`, `End-to-end/smoke`) ve `unverified` raporlama ilkesi vardır; ancak `PASS`, `FAIL`, `BLOCKED`, `NOT_APPLICABLE`, `NOT_RUN` durumları için makinece tutarlı bir durum makinesi ve gate toplama (aggregation) kuralı tanımlı değildir.
* `SOURCE/references/engineering-workflow.md` (L27, L92–L94): Faz 6 (`Multi-layer verification`) ve `Completion Gate` yalnızca "actual test and analysis evidence is available; unrun checks are disclosed" ifadesini taşır; baseline-aware teknik borç ve gate karar kuralları eksiktir.
* `SOURCE/references/code-quality-and-review.md` (L23–L30, L80–L90): 40–60 mantıksal satır ve 5–7 parametre eşikleri doğru biçimde "review signal" olarak konumlandırılmıştır (L27). Ancak cyclomatic vs. cognitive complexity ayrımı, generated/migration/vendor kod muafiyetleri ve stack profili çelişki önceliği sistematik olarak belgelenmemiştir.

### 1.2 Stack Profillerinin Mevcut Yapısal Dağınıklığı
* `SOURCE/profiles/README.md` (L1–L11): Yalnızca 11 satır (550 bayt). 4 profil listelenir (`php-mysql.md`, `react-typescript.md`, `python-backend.md`, `native-mobile.md`); profillerin hangi zorunlu başlıkları taşıyacağı veya generic kurallarla çakışırsa öncelik sırasının ne olacağı sözleşmeye bağlanmamıştır.
* `SOURCE/profiles/stacks/php-mysql.md` (L1–L23, 1,986 bayt): 3 başlık (`PHP application checks`, `MySQL and persistence checks`, `Verification`). Somut versiyon okuma kaynağı, lockfile keşfi, araç komutları, `BLOCKED`/`NOT_RUN` davranışı veya kanıt formatı yok.
* `SOURCE/profiles/stacks/react-typescript.md` (L1–L24, 1,653 bayt): 4 başlık (`Components and state`, `Security and data`, `Performance and UX`, `Verification`). `package.json`/lockfile üzerinden mevcut runner (`npm`/`pnpm`/`yarn`/`bun`) keşfi veya koşullu E2E/a11y tetikleyicileri tanımsız.
* `SOURCE/profiles/stacks/python-backend.md` (L1–L20, 1,401 bayt): 3 başlık (`Application structure`, `Security and reliability`, `Verification`). `pyproject.toml`/`requirements*.txt`/venv keşfi ve `ruff`/`mypy`/`pytest` araç önceliği yok.
* `SOURCE/profiles/stacks/native-mobile.md` (L1–L24, 1,686 bayt): 4 başlık (`Platform behavior`, `Interface quality`, `Security and resilience`, `Verification`). iOS/Android/cross-platform tespit sinyalleri, gerçek cihaz/emülatör yoksa `BLOCKED` semantiği ve WCAG 2.2 AA (`24×24 CSS px` minimum + spacing) ile ergonomik AAA (`44×44 CSS px`) ayrımı açık değil.
* `SOURCE/scripts/project_bootstrap.py` (L20–L32, L118–L147): `inspect()` halihazırda kök dizinde `MARKERS` ile 11 dil/ekosistem için lockfile/manifest ipucu toplar (`pyproject.toml`, `package.json`, `tsconfig.json`, `composer.json`, `Package.swift`, `build.gradle.kts` vb.) ve yalnızca `package.json` ile `composer.json` içindeki `name`/`scripts` alanlarını salt okunur okur. Ancak bu çıktıyı 4 stack profiline eşleyen açık bir sözleşme yoktur.
* `SOURCE/scripts/validate_skill.py` (L42–L44, L418–L427): 4 profil dosyasının varlığını (`REQUIRED_FILES`) ve genel Markdown başlık seviye atlamalarını doğrular; ancak profillerin ortak bölüm sözleşmesine uyup uymadığını kontrol etmez. Ayrıca `INPUT_REPORTS/08-code-quality-and-stack-profiles.md` (L81–L84) dokümantasyon notu gereği `references/frontend-ui-ux-and-mobile-standards.md` içindeki tekrarlı `## 7` / `## 8` başlık numaralandırması mevcut seviye-atlama kontrolünden kaçmaktadır.

---

## 2. Hedef Davranış

### 2.1 İki Ayrı Kalite Kapısı Alanı (Domain Separation)
SES dokümantasyonu, CI workflow isimleri ve mühendislik raporları iki kalite alanını birbirinden kesin olarak ayırır:

| Alan | Amaç | Sorumlu Varlık | Kapsam | Yanlış Algı Önlemi |
|---|---|---|---|---|
| **Alan A — SES Repository Quality CI** | SES paketinin, şemalarının, manifest bütünlüğünün ve yardımcı Python araçlarının sağlamlığını doğrular. | SES deposu CI (`.github/workflows/validate-skill.yml`, `release.yml`) | `validate_skill.py`, `validate_evaluation.py`, `validate_security_report.py`, `py_compile`, `unittest`, `bundles/ses-help/` eşleşmesi, Python 3.9–3.13 + Linux/macOS/Windows matrisi. | Çıktı başlığı açıkça `[SES-PACKAGE-CI]` taşır; hiçbir hedef uygulama projesinin kalitesini kanıtlamaz. |
| **Alan B — Target Project Quality Gates** | SES'in üzerinde çalıştığı kullanıcı uygulamasının stack'ine özgü kod kalitesi, test, güvenlik ve build kapılarını yönetir. | Kullanıcı projesi yerel çalıştırması ve kullanıcının kendi CI hattı | Repo içi keşfedilen formatter, linter, type-check, unit/integration/contract test, build, SAST/SCA, opsiyonel browser/device kontrolü. | Çıktı `[TARGET-PROJECT-GATE]` taşır; SES global bağımlılık kurmaz, yalnızca proje içi mevcut araçları çalıştırır. |

### 2.2 Tekil ve Tutarlı Durum Sözleşmesi (Gate Status Contract)
Tüm kalite kapıları, evaluation karşılaştırmaları ve doğrulama raporları aşağıdaki 5 durumluk kapalı küme (closed enum) sözleşmesini kullanır:

| Durum | Tanım | Başarı Sayılır mı? | Gate Toplama (Rollup) Etkisi | Zorunlu Kanıt Alanları |
|---|---|---|---|---|
| `PASS` | Kontrol fiilen çalıştı, `exit_code == 0` döndü ve politika eşiğini sağladı. | Evet | Zorunlu kapılar için geçer. | `tool`, `tool_version`, `command`, `exit_code`, `scope`, `artifact_or_log_ref` |
| `FAIL` | Kontrol fiilen çalıştı ve politika ihlali veya çalışma hatası buldu (`exit_code != 0` veya eşik ihlali). | Hayır | Zorunlu kapıda release/merge **engellenir**; koşullu kapıda tetikleyici aktifse engeller. | `tool`, `tool_version`, `command`, `exit_code`, `failing_summary`, `artifact_or_log_ref` |
| `BLOCKED` | Kontrol geçerli ve gerekliydi; ancak executable/runtime/lockfile/credential/emülatör/cihaz ortamda mevcut olmadığından çalıştırılamadı. | **Hayır** | Asla `PASS` sayılmaz. Release gate'i **tamamlanmamış/engelli** (`INCOMPLETE_BLOCKED`) işaretler; manuel veya hedef ortam kanıtı gerektirir. | `blocked_reason`, `missing_prerequisite`, `recommended_command`, `target_environment` |
| `NOT_APPLICABLE` | Kontrol mevcut stack veya değişen yüzey için geçerli değil (ör. salt backend SQL değişikliğinde Lighthouse). | **Hayır** (paydadan çıkarılır) | Zorunlu kapıyı bozmaz; fakat `rationale` olmadan kullanılamaz ve coverage paydasından açıkça düşülür. | `applicability_rule`, `rationale` |
| `NOT_RUN` | Kontrol geçerli ve ortamda çalıştırılabilir olmasına rağmen (zaman/kapsam/yetki/kullanıcı kısıtı nedeniyle) çalıştırılmadı. | **Hayır** | Asla `PASS` sayılmaz. Değişiklik özetinde açık borç/unverified olarak raporlanır; release gate'inde zorunlu kontrol `NOT_RUN` ise geçemez. | `not_run_reason`, `planned_command`, `owner` |

**Sözleşme Kuralları:**
1. **Payda (Denominator) Kuralı:** Başarı oranı gösterilecekse yalnızca `applicable_gates = total - NOT_APPLICABLE` üzerinden hesaplanır; `PASS / applicable_gates` yanında `FAIL`, `BLOCKED` ve `NOT_RUN` sayıları ayrı sütunlarda verilir. Örnek: `3 PASS, 0 FAIL, 1 BLOCKED, 0 NOT_RUN (1 NOT_APPLICABLE)` — asla "100% geçti" yazılmaz.
2. **Global Kurulum Yasağı:** Eksik bir linter, type-checker veya test runner tespit edildiğinde SES kesinlikle `pip install`, `npm i -g`, `composer global require` veya sistem paket yöneticisi çalıştırmaz; durumu doğrudan `BLOCKED` kaydeder ve proje içi kurulum/çalıştırma komutunu önerir.
3. **Evaluation Tutarlılığı:** `BASELINE_VERIFICATION.md` (L19–L31) bulgusuyla paralel olarak `NOT_RUN` kayıtları puanlanamaz (`scores: null`) ve ortalama/gate paydasına başarılıymış gibi dahil edilemez.

### 2.3 Baseline-Aware Politika Sözleşmesi (Legacy Debt Yönetimi)
Mevcut eski projelerde sıfır-hatalı tam geçiş yerine artımlı (ratchet) politika uygulanır:
* **Yeni kod kuralı:** Değişen dosya/satırlarda yeni `high`/`critical` güvenlik veya tip/lint ihlali = `FAIL`.
* **Ratchet kuralı:** Mevcut baseline bulgu sayısı (`baseline_count`) artarsa (`candidate_count > baseline_count`) = `FAIL`.
* **Muafiyet (Waiver / Baseline Entry) zorunlu şeması:** Her baseline kaydı veya geçici muafiyet en az `id`, `rule_or_tool`, `scope_path`, `owner`, `rationale`, `created_at`, `expires_at` (azami 90 gün önerilir) alanlarını taşır. Süresi dolmuş (`expires_at < today`) muafiyet otomatik olarak `FAIL` üretir.
* **Kapsam Dışı Kod Politikası:** `generated/`, `migrations/` (tarihsel), `vendor/`, `node_modules/`, `dist/` gibi dizinler formatter/complexity kapılarından açık konfigürasyonla hariç tutulur; ancak migration'lar için şema uyumluluk ve güvenlik incelemesi ayrı kapı olarak kalır.

### 2.4 Stack Profili Ortak Bölüm Sözleşmesi (10 Zorunlu Bölüm)
Mevcut 4 stack profilinin (`php-mysql.md`, `react-typescript.md`, `python-backend.md`, `native-mobile.md`) tamamı aşağıdaki **aynı 10 bölüm sözleşmesini** izler. **Yeni ekosistem profilleri (Go, Rust, Java, .NET vb.) yalnızca gerçek proje/bakım talebi ve doğrulanmış pilot repo kanıtı oluştuğunda eklenir; liste uzatmak için boş şablon profil eklenmez.**

1. `## 1. Detected Stack & Discovery Signals` — Hangi dosya/lockfile/config varlığıyla stack'in kesinleştiği.
2. `## 2. Version & Runtime Source` — Gerçek dil/framework sürümünün nereden okunacağı (asla tahmin edilmez).
3. `## 3. Architecture & Layer Boundaries` — Katman sınırları, durum/I/O ayrımı ve hata zarfı (error envelope) beklentileri.
4. `## 4. Formatting & Linting` — Projede halihazırda tanımlı araçların öncelik sırasıyla keşfi ve çalıştırma komutu.
5. `## 5. Type & Static Analysis` — Mevcut tip/statik analiz araçları ve strictlik sinyalleri.
6. `## 6. Testing Strategy` — Unit / integration / contract / E2E ayrımı ve zorunlu vs. koşullu tetikleyiciler.
7. `## 7. Security & Data Integrity` — Stack'e özgü SAST/SCA/secret, authz, SQL/XSS/IPC ve persistence kontrolleri.
8. `## 8. Performance & Resource Checks` — Yalnızca ölçülebilir ve ilgili değişikliklerde tetiklenen kontroller.
9. `## 9. Build, Migration & Release Gates` — Production build, migration uyumluluğu ve artifact doğrulaması.
10. `## 10. Failure Semantics & Evidence Contract` — Tool yoksa `BLOCKED`, çalıştırılmadıysa `NOT_RUN`, ilgisizse `NOT_APPLICABLE` ve zorunlu kanıt alanları (`tool_version`, `command`, `exit_code`, `artifact_path`).

**Öncelik Sırası (Precedence) Kuralı:**
`1. Hedef projenin yerel talimatları ve kilitli config/lockfile'ları` > `2. İlgili profiles/stacks/<stack>.md profili` > `3. Genel references/code-quality-and-review.md ve testing-and-verification.md rehberleri`. Çelişki varsa proje içi kanıt kazanır ve raporda belgelenir.

### 2.5 Mevcut 4 Stack İçin Araç/Lockfile/Config Keşif Matrisi (Global Kurulum Yok)

| Stack Profili | Keşif ve Sürüm Kaynakları | Formatting / Lint (Mevcut Config Önceliği) | Type / Static Analysis | Test (Zorunlu / Koşullu) | Build & Security Kapıları |
|---|---|---|---|---|---|
| **`react-typescript.md`** | `package.json`, `tsconfig.json`, `pnpm-lock.yaml` / `yarn.lock` / `package-lock.json` / `bun.lock*`, `.nvmrc`, `engines.node` | `package.json#scripts` → `biome.json` / `eslint.config.*` / `.eslintrc.*` / `.prettierrc*` (proje yerel runner ile: `pnpm exec`, `npx --no-install`, `yarn`) | `tsc --noEmit` (mevcut `tsconfig.json` ile) | **Zorunlu:** `vitest` / `jest` (script'ten). **Koşullu (UI/route değiştiyse):** Playwright/Cypress, axe a11y, Lighthouse, bundle size. | `scripts.build`, lockfile audit (`npm/pnpm audit` ağ varsa, yoksa `BLOCKED`), public bundle secret taraması. |
| **`python-backend.md`** | `pyproject.toml`, `requirements*.txt`, `uv.lock` / `poetry.lock` / `Pipfile.lock`, `.python-version`, yerel `.venv` | `pyproject.toml` (`[tool.ruff]`, `[tool.flake8]`, `[tool.black]`) → yalnızca mevcut sanal ortam ikilisiyle (`<venv>/bin/ruff check`, `python -m ...`) | `[tool.mypy]` / `pyrightconfig.json` → mevcutsa `mypy` / `pyright` | **Zorunlu:** `pytest` veya `python -m unittest`. **Koşullu (parser/auth/migration):** property/fuzz (`hypothesis`), DB migration test. | Paket build/import smoke, SAST (`bandit` varsa), dependency audit (`pip-audit` varsa; yoksa `BLOCKED`). |
| **`php-mysql.md`** | `composer.json` (`require.php`), `composer.lock`, `phpunit.xml*`, `phpstan.neon*`, `psalm.xml`, `artisan` / framework config | `php -l` (mevcut PHP ikilisi), `vendor/bin/php-cs-fixer` / `vendor/bin/pint` / `vendor/bin/phpcs` | `vendor/bin/phpstan` veya `vendor/bin/psalm` (yalnızca `composer.json`'da tanımlıysa) | **Zorunlu:** `vendor/bin/phpunit` veya `vendor/bin/pest`. **Koşullu (şema/sorgu değiştiyse):** MySQL migration up/rollback + `EXPLAIN` plan incelemesi. | `composer validate --strict`, `composer audit` (ağ/lock varsa), web root dışı `.env` ve SQL allowlist/parameterization kontrolü. |
| **`native-mobile.md`** | `Package.swift` / `*.xcodeproj` / `Podfile.lock`, `build.gradle*` / `gradle.properties`, `pubspec.yaml` + `pubspec.lock`, `package.json` (`react-native`/`expo`) | SwiftLint (`.swiftlint.yml`), ktlint/detekt (`build.gradle*`), `dart analyze` (`analysis_options.yaml`), ESLint (RN) | Xcode/Swift compiler, Kotlin compiler, `dart analyze`, `tsc --noEmit` | **Zorunlu:** XCTest / JUnit / `flutter test` / Jest. **Koşullu (UI/izin/lifecycle değiştiyse):** XCUITest / Espresso / Detox, gerçek cihaz veya emülatör smoke (yoksa `BLOCKED`). | Release/debug build, signing/entitlement/manifest export kontrolü, dokunma hedefi (WCAG 2.2 AA `24×24 CSS px` minimum; mobil ergonomik hedef `44×44 pt/dp`). |

### 2.6 Kod Kalitesi Metrik Politikası Derinleştirmesi
`references/code-quality-and-review.md` içine eklenecek net ayrımlar:
* **Cyclomatic vs. Cognitive Complexity:** Cyclomatic complexity bağımsız yürütme yolu sayısını (test dalı alt sınırını), cognitive complexity ise iç içe geçme ve kontrol akışı kırılmalarının insan okunabilirliği yükünü ölçer; her ikisi de otomatik ceza değil **review sinyali**dir.
* **Duplication Ayrımı:** Yapısal benzerlik (aynı şablon, farklı domain kuralı) ile aynı iş kuralının kopyalanması (true policy duplication) birbirinden ayrılır; yalnızca ikincisi merkezileştirilir.
* **Coverage ve Mutation Testing:** Line/branch coverage yüzdesi tek başına kalite kapısı değildir; kritik domain/güvenlik dallarındaki zayıf assertion'lar için hedefli mutation testing opsiyonel olarak önerilir.

---

## 3. Dosya Bazlı Uygulama Planı

| Dosya | Eylem | Değişiklik Özeti |
|---|---|---|
| `references/testing-and-verification.md` | Güncelle | Bölüm 1.5'te Alan A (SES repo CI) vs. Alan B (target project gates) ayrımını ekle; Bölüm 4'ü 5 durumlu tekil sözleşmeye (`PASS`/`FAIL`/`BLOCKED`/`NOT_APPLICABLE`/`NOT_RUN`), payda kuralına ve baseline/waiver şemasına yükselt. |
| `references/engineering-workflow.md` | Güncelle | Faz 6 ve Bölüm 5 (`Completion Gate`) içinde 5 durum sözleşmesine ve baseline ratchet kuralına çapraz referans ekle. |
| `references/code-quality-and-review.md` | Güncelle | Bölüm 1.3'e cyclomatic vs. cognitive complexity, duplication ayrımı, coverage/mutation uyarısı ve generated/migration/vendor hariç tutma politikasını ekle; Bölüm 5'e öncelik sırasını (precedence) yaz. |
| `profiles/README.md` | Güncelle | 10 zorunlu bölüm sözleşmesini, yeni profil ekleme eşiğini (pilot repo + bakım sahibi şartı), global bağımlılık yasağını ve çelişki öncelik sırasını tanımla. |
| `profiles/stacks/php-mysql.md` | Yeniden yapılandır | Mevcut 23 satırlık kontrol listesini 10 zorunlu bölüm sözleşmesine taşı; `composer.json`/`vendor/bin/*`/`php -l` keşfi ve `BLOCKED` semantiğini ekle. |
| `profiles/stacks/react-typescript.md` | Yeniden yapılandır | 10 zorunlu bölüm sözleşmesine taşı; lockfile'a göre runner seçimi (`npx --no-install` / `pnpm exec`), zorunlu (`tsc`/lint/unit/build) vs. koşullu (Playwright/axe/Lighthouse) ayrımını ekle. |
| `profiles/stacks/python-backend.md` | Yeniden yapılandır | 10 zorunlu bölüm sözleşmesine taşı; `pyproject.toml`/venv keşfi, `ruff`/`mypy`/`pytest` önceliği ve failure semantics ekle. |
| `profiles/stacks/native-mobile.md` | Yeniden yapılandır | 10 zorunlu bölüm sözleşmesine taşı; iOS/Android/Flutter/RN keşif sinyalleri, gerçek cihaz yokluğunda `BLOCKED` ve WCAG 2.2 AA (`24×24`) vs. ergonomik (`44×44`) ayrımını netleştir. |
| `references/frontend-ui-ux-and-mobile-standards.md` | Küçük bakım | Tekrarlanan `## 7` ve `## 8` başlık numaralarını içeriği değiştirmeden ardışık hale getir. |
| `scripts/validate_skill.py` | Genişlet | `profiles/stacks/*.md` için 10 zorunlu başlık varlığını ve Markdown belgelerinde aynı seviye tekrarlı sayısal başlık uyarısını doğrulayan hafif kontrol ekle. |
| `.github/workflows/validate-skill.yml` & `README.md` | Netleştir | Workflow ve job adlarını `ses-package-ci` olarak belirginleştir; README'de SES repo CI ile hedef proje kalite kapıları arasındaki sınırı açıkça ayırt et. |
| `templates/engineering-report.md` | Güncelle | Doğrulama tablosunu `Check | Scope | Status (PASS/FAIL/BLOCKED/NOT_APPLICABLE/NOT_RUN) | Tool & Version | Exact Command | Exit Code | Evidence / Reason` sütunlarıyla hizala. |

---

## 4. Test Matrisi

| ID | Senaryo | Girdi / Koşul | Beklenen Durum ve Çıktı | Doğrulama Katmanı |
|---|---|---|---|---|
| `QG-01` | Eksik linter executable | `pyproject.toml`'da `ruff` tanımlı ama ortamda/venv'de ikili yok | Durum `BLOCKED`; global kurulum yapılmaz; `missing_prerequisite` ve yerel kurulum önerisi raporlanır. | Unit / Fixture |
| `QG-02` | Type-check hatası | `tsc --noEmit` veya `mypy` tip hatası döndürür (`exit_code = 1`) | Durum `FAIL`; exact command, tool version, exit code ve hata özeti kanıt olarak kaydedilir. | Integration / Fixture |
| `QG-03` | Çalıştırılmamış zorunlu test | Değişiklik yapılmış ama unit test hiç koşulmamış | Durum `NOT_RUN`; release gate özeti `PASS` üretmez; `not_run_reason` ve `planned_command` zorunlu. | Contract / Report Validator |
| `QG-04` | İlgisiz kontrol | Yalnızca Python backend dosyası değişmiş; browser Lighthouse kontrolü değerlendiriliyor | Durum `NOT_APPLICABLE`; `rationale` dolu; başarı paydasından hariç tutulur. | Contract / Unit |
| `QG-05` | Baseline ratchet ihlali | Baseline'da 12 medium warning, candidate'da 13 warning | Politika artışı yakalar ve `FAIL` verir; yeni satırdaki bulgu raporlanır. | Policy / Unit |
| `QG-06` | Süresi dolmuş muafiyet | Waiver kaydında `expires_at` bugünden eski | Muafiyet geçersiz sayılır ve kapı `FAIL` verir. | Policy / Unit |
| `QG-07` | Stack profili sözleşme kontrolü | `profiles/stacks/*.md` dosyalarından birinde 10 zorunlu başlıktan biri eksik | `validate_skill.py` sıfır dışı çıkış kodu ile eksik başlığı ve dosya yolunu raporlar. | Package Validator Unit |
| `QG-08` | Çoklu lockfile / runner çakışması | Repo'da `pnpm-lock.yaml` mevcut, global `npm` kurulu | Keşif `pnpm` runner'ını seçer; `pnpm` yoksa `npm` ile sessizce lockfile ezmez, `BLOCKED` raporlar. | Discovery / Unit |
| `QG-09` | Global bağımlılık yasağı | Eksik PHPStan durumunda profil çalıştırma önerisi | Komut önerisi yalnızca repo içi `vendor/bin/phpstan` referans verir; `composer global` üretmez. | Policy / Review |
| `QG-10` | SES CI vs. Proje Gate ayrımı | `validate-skill.yml` koşusu tamamlanır | Rapor/job adı yalnızca SES paket doğrulamasını belirtir; hedef uygulama kapısı yerine geçmez. | CI / Docs Review |

---

## 5. Riskler ve Azaltım Önlemleri

| Risk | Etki | Azaltım |
|---|---|---|
| **Profil şişmesi (context bloat):** 4 profilin her biri aşırı uzarsa token tüketimi artar. | Orta | Her profil için hedef 90–150 satır (~4–6 KB) sınırı koy; uzun framework rehberlerini tekrar etme, yalnızca karar ve keşif kurallarını tut. |
| **Gereksiz yeni profil birikimi:** Kullanılmayan 8–10 stack için boş şablon açılması bakım borcu yaratır. | Yüksek | `profiles/README.md` içine "yeni profil yalnızca doğrulanmış pilot repo + bakım sahibi ile eklenir" kapısı koy. |
| **Sahte `NOT_APPLICABLE` suistimali:** Zorlu kontrollerin (ör. güvenlik/a11y) kolayca `NOT_APPLICABLE` işaretlenmesi. | Yüksek | `NOT_APPLICABLE` için `rationale` zorunlu kıl ve tetikleyici matrisinde (ör. UI değişti → a11y uygulanabilir) mekanik kural tanımla. |
| **Yanlış araç/lockfile tahmini:** Monorepo veya çoklu paket yöneticisinde yanlış runner çalıştırma. | Orta | `project_bootstrap.py inspect` çıktısını yalnızca ipucu kabul et; belirsizlikte `BLOCKED` + net açıklama ver. |

---

## 6. Migration Yolu

1. **Faz 1 — Sözleşme ve Doküman Hizalama (Kırıcı olmayan):** `testing-and-verification.md`, `code-quality-and-review.md`, `engineering-workflow.md`, `profiles/README.md` ve `templates/engineering-report.md` güncellenir; 5 durum sözleşmesi canonical hale gelir.
2. **Faz 2 — 4 Mevcut Profilin 10 Bölüm Sözleşmesine Geçişi:** `php-mysql.md`, `react-typescript.md`, `python-backend.md`, `native-mobile.md` sırayla güncellenir ve her biri için gerçek bir örnek repo/fixture üzerinde keşif komutları doğrulanır.
3. **Faz 3 — Validator ve CI Etiketleme:** `validate_skill.py` içine profil bölüm sözleşmesi doğrulaması eklenir; `.github/workflows/validate-skill.yml` job adları SES paket CI'si olarak netleştirilir ve `PACKAGE_MANIFEST.json` güncellenir.
4. **Faz 4 — Opsiyonel Şablonlar (v0.6.x / v0.7.0):** Yalnızca ihtiyaç kanıtlanırsa `examples/` altında hedef projeler için kopyalanabilir CI gate şablonları sunulur (SES paketine hiçbir harici runtime bağımlılığı eklenmez).

---

## 7. Kabul Kriterleri

- [ ] SES deposu CI kontrolleri ile kullanıcı projesi kalite kapıları dokümantasyonda, CI iş adlarında ve mühendislik raporu şablonunda açıkça ayrılmıştır.
- [ ] `PASS`, `FAIL`, `BLOCKED`, `NOT_APPLICABLE`, `NOT_RUN` sözleşmesi `testing-and-verification.md`, `profiles/README.md` ve `templates/engineering-report.md` genelinde birebir tutarlıdır.
- [ ] `BLOCKED`, `NOT_RUN` ve `NOT_APPLICABLE` hiçbir özet veya değerlendirmede `PASS` olarak sayılmamakta; `NOT_APPLICABLE` paydadan gerekçeli olarak çıkarılmaktadır.
- [ ] Mevcut 4 stack profilinin tamamı aynı 10 zorunlu bölüm sözleşmesini izler; kullanılmayan ekosistemlere yapay profil eklenmemiştir.
- [ ] Her stack profili repo içi lockfile/config/version keşfini tanımlar ve eksik araç durumunda global kurulum yapmadan `BLOCKED` bildirir.
- [ ] Baseline muafiyetleri için `owner`, `rationale` ve `expires_at` alanları standartlaştırılmıştır.
- [ ] `validate_skill.py`, 4 stack profilinin bölüm sözleşmesine uygunluğunu ve `frontend-ui-ux-and-mobile-standards.md` başlık tutarlılığını doğrular.
- [ ] Tüm mevcut SES testleri (118 test) ve yeni kalite kapısı/profil sözleşmesi testleri yerel ortamda ağ erişimi gerektirmeden geçer.