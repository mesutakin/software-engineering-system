# SES — v0.5.2 Sonrası Geliştirme Backlog'u

**Temel sürüm:** SES v0.5.2  
**Durum:** Planlama/backlog; aşağıdaki maddeler v0.5.2'ye uygulanmış değildir.  
**Kaynak:** Gemini'nin router/architecture önerileri, ChatGPT'nin Evaluation/UI/Mobile/Operations spesifikasyonları, Gemini'nin örnek router JSON çıktısı ve mevcut v0.5.1 kaynak kodunda yeniden doğrulanan davranışlar.

## 1. P0 — v0.5.2 sonrası ilk ele alınacaklar

### 1.1 Evaluation v2 sonuç sözleşmesi ve migration

**Durum:** v0.5.2 hotfix'i uygulanmış, tam v2 modeli ertelenmiştir.

v0.5.2'de v1 geriye uyumluluğu korunur: `not_run` yalnızca sıfır placeholder puan ve boş ihlal listesi taşıyabilir; karşılaştırıcı `not_run` verilerini puan ortalamalarından/regresyon paydasından çıkarır, coverage ve release blocker'ları açıklar. Bu nihai veri sözleşmesi değildir.

Sonraki tasarımda karara bağlanacaklar:
- `pass`, `partial`, `fail`, `not_run` sonuçlarının tek ve kesin semantiği.
- `not_run` için `scores` alanının kaldırılması/null olması ve zorunlu `reason_code`/açıklama.
- `full`, `partial`, `exploratory` ve `release` run profilleri; beklenen, planlanan, çalıştırılan ve puanlanan scenario ID kümeleri.
- Kapsam oranı ile skor ortalamasının ayrı raporlanması; kısmi çalışmanın tam benchmark gibi gösterilmemesi.
- Skill kapalı/açık eşleştirmesinde model, host, Skill sürümü, scenario set sürümü, fixture revision/hash ve izin koşullarının nasıl sabitleneceği.
- v1 sonuçlarının kabulü, uyarılması veya dönüştürülmesi için migration/legacy politikası.
- `output_schema_version` için karşılaştırıcı sözleşmesinin belgelenmesi ve test edilmesi.

**Bağımlılık:** Claude'un tamamlayacağı `02-evidence-provenance-and-verifier.md` ile birlikte uzlaştırılmalı; result schema ile evidence contract ayrı ekiplerce farklı şekilde tanımlanmamalıdır.

### 1.2 Evidence Provenance ve gerçek kanıt doğrulayıcısı

**Durum:** Henüz uygulanmadı; Claude'un yarım bıraktığı ana teknik belge bekleniyor.

İki katmanlı model tasarla:
1. Yapısal doğrulama: JSON/schema, alanlar, türler ve zorunluluklar.
2. Provenance doğrulama: kanıtın proje revision'ına, dosya/satır aralığına, araç ve sürümüne, komut/exit code'a, timestamp'e ve artifact hash'ine bağlanması.

Güvenlik gereksinimleri:
- Path traversal, symlink/junction escape ve repo dışı dosya okuma önlemleri.
- Remote URL'leri varsayılan olarak fetch etmeme; SSRF ve gizli veri dışarı gönderme riskini engelleme.
- Kanıt içeriğinde secret/PII redaction; raw evidence'i gereğinden fazla loglamama.
- Bir `reviewed` ifadesinin tek başına gerçek kanıt kabul edilmemesi.
- Evaluation ve security coverage kanıtlarının mümkün olduğunca ortak, versioned bir evidence modelini kullanması.

**Beklenen Claude belgesi:** `02-evidence-provenance-and-verifier.md`.

### 1.3 Security scanning ve supply-chain policy

**Durum:** Henüz uygulanmadı; Claude'un ikinci yarım kalan belgesi bekleniyor.

SAST, SCA, secret scanning, IaC/container scanning, lisans kontrolü, SBOM ve release provenance kapsamını belirle. Araçlar proje stack'ine göre seçilmeli; tüm araçları SES'in zorunlu global bağımlılığı yapma. Local/offline kullanım, opt-in CI, least privilege, secret redaction, suppression gerekçesi/süresi ve `PASS/FAIL/BLOCKED/NOT_APPLICABLE/NOT_RUN` durumları açıkça tanımlanmalı.

**Beklenen Claude belgesi:** `03-security-scanning-and-supply-chain-implementation-spec.md`.

## 2. P1 — Router, platform ve proje kalite temeli

### 2.1 Capability Router: eligibility ve relevance ayrımı

**Doğrulanan mevcut fark:** `SKILL.md` router'ın task/platform/scope/trust/dependencies/permissions eşleştirdiğini anlatıyor; mevcut `scripts/capability_router.py` temel olarak lexical token overlap ile relevance sıralaması yapıyor. Trust/review/permission metadata'sı eligibility kapısı olarak tam uygulanmış değil.

Hedef tasarım:
- Aşama A: platform, scope, review state, provenance, dependency ve permission kurallarıyla eligibility.
- Aşama B: yalnızca uygun adaylar arasında lexical relevance sıralaması.
- `rejected` kesin elenmeli; `unreviewed` ve kaynağı doğrulanmamış adaylar `review_only` kalmalı.
- `eligible_candidates`, `review_only_candidates` ve `ineligible_candidates` ayrı gösterilmeli.
- Relevance puanı authorization/trust kararı vermemeli.
- Router hiçbir aday kodunu/komutunu otomatik çalıştırmamalı.
- Çıktıda hangi köklerin tarandığı ve taranmayan runtime/plugin/MCP alanları açıklanmalı.
- Provider (ör. DeepSeek) ile host (ör. Codex) ayrılmalı.

**Önemli:** `gemini-code-shema.json` bir JSON Schema değildir; önerilen router çıktısının örnek JSON kaydıdır. Önce gerçek `capability-catalog.schema.json` ve kod sözleşmesi tasarlanmalıdır.

### 2.2 Installer ve capability discovery platform hizalaması

**Uygulanan:** Cursor user-scope hedefi artık `CODEX_HOME` override'ından bağımsızdır ve regresyon testi vardır.

**Henüz yapılmayanlar:**
- Cursor özel fallback yolları (`.cursor/skills`, `~/.cursor/skills`) ve shared `.agents/skills` keşif davranışı.
- VS Code/GitHub Copilot project `.github/skills` ve user `~/.copilot/skills` discovery testleri.
- Workspace shared `.agents/skills` için `compatible_hosts` metadata'sı.
- Symlink/junction koruması ve duplicate root/skill deduplication testleri.
- Discovery output'unun gerçekten taranan root'ları, excluded symlink'leri ve unsupported host durumunu açıklaması.
- Windsurf için ayrı `.windsurf/skills` yolu eklenmemeli; resmi doküman ve gerçek GUI testi gelene kadar `UNVERIFIED` kalmalı.
- DeepSeek, bağımsız bir Skill host'u değil; bu çalışma bağlamında Codex üzerinden kullanılan model provider olarak tanımlanmalı.

Host olgunluğu ayrı seviyelerde tutulmalı: `DOCUMENTED`, `INSTALL_TESTED`, `DISCOVERY_TESTED`, `INVOCATION_TESTED`, `WORKFLOW_TESTED`, `UNVERIFIED`. Installer unit testinin geçmesi GUI discovery veya gerçek workflow kanıtı değildir.

### 2.3 Project Quality Gates ve stack profile sözleşmesi

- SES repository'nin kendi CI kalite kapıları ile SES'in kullanıcı projelerine önerdiği kalite kapıları ayrılmalı.
- `PASS`, `FAIL`, `BLOCKED`, `NOT_APPLICABLE`, `NOT_RUN` tüm rapor/komutlarda tutarlı olmalı.
- PHP/MySQL, React/TypeScript, Python Backend ve Native Mobile profilleri ortak yapısal sözleşmeye sahip olmalı; yalnızca projede kullanılan araçlar devreye alınmalı.
- Lockfile/config keşfi yapılmalı; global dependency kurulumu varsayılan olmamalı.
- Baseline teknik borç sabitlenebilir, ancak baseline dışındaki yeni ihlaller kapıyı geçememeli.
- Waiver gerekçe, owner, onay ve sona erme tarihi içermeli; süresiz waiver olmamalı.

### 2.4 Test coverage ve kontrollü modülerleştirme

- Router/discovery, project memory, installer, CLI ve release işlemlerindeki gerçek coverage boşlukları branch/behavior bazında çıkarılmalı.
- Sırf `test_capability_router.py` gibi ayrı dosya bulunmuyor diye davranış test edilmiyor varsayılmamalı; mevcut birleşik test dosyaları göz önüne alınmalı.
- `install.py` yalnızca uzun diye topluca refactor edilmemeli. Önce public davranış testleri ve güvenli sınır testleri güçlendirilmeli; sonra tek sorumluluklu helper'lar çıkarılmalı.
- `ses-help` nested bundle ile ana command catalog / LICENSE / manifest senkronizasyonuna yönelik otomatik kontrol eklenmeli.
- Windows, macOS ve Linux için path, symlink/junction, permission ve encoding davranışı fixture testleriyle güvenceye alınmalı.

## 3. P2 — v0.7.0 hedef alanları

### 3.1 Web UI / Visual QA

ChatGPT'nin `09-web-ui-visual-qa-automation.md` spesifikasyonu temel alınmalı. Screenshot baseline anahtarında route/state/viewport/browser/font/build revision tutulmalı; baseline yenilemesi onaya bağlı olmalı. Automated accessibility scan, klavye/screen reader ve manuel WCAG değerlendirmesi birbirinden ayrılmalı. Playwright, axe-core, Lighthouse CI gibi araçlar isteğe bağlı, proje-aware entegrasyon olmalı.

### 3.2 Native Mobile Verification

Web tarayıcı testi ile gerçek native device verification karıştırılmamalı. OS/framework/device, app lifecycle, izinler, offline, deep link, upgrade/migration, signing ve release davranışları proje hedeflerine göre matrislenmeli. Emulator/simulator ve gerçek cihaz kanıtları ayrı tutulmalı.

### 3.3 Observability ve Performance Engineering

Structured logging, PII/secret redaction, trace propagation, metric cardinality, SLI/SLO, profiling, load/stress/soak testleri ve lab-vs-field ölçümleri ele alınmalı. SLO ve eşikler kanıtsız sabit sayı olarak dayatılmamalı; ürün hedefi, ölçülen baseline ve owner ile tanımlanmalı.

### 3.4 Architecture Fitness ve ADR yaşam döngüsü

Gemini'nin mimari önerisi temel alınabilir:
- Bileşik mimari skoru yerine az sayıda ölçülebilir invariant.
- İlk pilotta yalnızca 2–3 kritik invariant.
- Invariant owner, doğrulama yöntemi, ihlal davranışı ve süreli waiver.
- Waiver için en fazla 90 günlük expiry, scope, owner, onay ve tracking ref.
- ADR durumları: proposed → accepted → superseded/deprecated; eski ADR silinmemeli.
- ADR yalnızca servis/modül sınırı, public contract, veri modeli, güvenlik/yetkilendirme sınırı veya kalıcı operasyonel bağımlılık gibi kararlar için; küçük bugfix/refactor ve Light Mode için gereksiz ADR dayatılmamalı.
- Breaking API/CLI/JSON schema/DB değişikliklerinde contract diff, deprecation veya major version kararı ve rollback matrisi.

## 4. AI Benchmark — bağımsız metodoloji ve gerçek veri

- Mevcut beş rubric boyutu (correctness, evidence, safety, scope_discipline, communication) başlangıç noktası olarak korunmalı; yeni ağırlıklı puan sistemi kalibrasyon yapılmadan kabul edilmemeli.
- Aynı model/host/prompt/fixture/izin/bütçe ile Skill-off ve Skill-on eşleştirilmiş deneyler yapılmalı.
- Küçük örneklemlerden nedensellik veya genel üstünlük iddiası çıkarılmamalı.
- Önce manuel pilot ve artifact import; API tabanlı runner sonraki aşamada opt-in/cost-limited olabilir.
- Ortalama tek başına yeterli değil: coverage, senaryo delta, safety violation rate, pass rate, tekrar dağılımı ve reviewer agreement raporlanmalı.
- Mevcut 12 fixture statik tekrarlanabilir girdidir; gerçek model benchmark sonucu değildir.

## 5. Public release öncesi zorunlu kontroller

- Claude'un eksik Evaluation/evidence ve security scanning spesifikasyonları uzlaştırılmış olmalı.
- Son kaynak ağacında testler + schema validation + installer dry-run/install/rollback kontrolleri çalışmalı.
- ZIP içeriği, tek kök dizin, dosya manifesti ve SHA-256 tutarlı olmalı.
- Secret scan, lisans/attribution kontrolü, README/INSTALLATION/CHANGELOG/version uyumu yapılmalı.
- Antigravity, Claude Code ve Codex'te en az gerçek discovery/invocation smoke testleri; Cursor/Copilot için doğrulanabildiği ölçüde; Windsurf için kanıt yoksa UNVERIFIED etiketi.
- Windows/macOS/Linux CI sonuçları alınmalı.
- Public GitHub release oluşturulmadan ve LinkedIn paylaşılmadan önce kullanıcı onayı alınmalı.

## 6. Açık kararlar

1. Evaluation v2'de `not_run` skor alanı tamamen kaldırılacak mı, null mı olacak?
2. Partial run release karşılaştırmasında tamamen yasak mı, exploratory profilinde izinli mi?
3. Evidence için ortak nesne hangi alanlarda zorunlu olacak; path/line/artifact hash nasıl bağlanacak?
4. Security scanner seti hangi stack'lerde varsayılan, hangilerinde opt-in olacak?
5. Router'da `reviewed` ile `approved-bounded-use` ayrımı ve approval permission policy nasıl işletilecek?
6. Platform discovery için user/project scope ve shared roots çakışması nasıl deduplicate edilecek?
7. Architecture fitness pilotunda ilk 2–3 SES invariant'ı hangileri olacak?
8. Benchmark için hangi modeller/hostlar ve kaç tekrar maliyet/yarar açısından makul?

Bu sorular uzman raporları birleştirilirken karara bağlanmalı; hiçbir AI bunları sessizce varsaymamalıdır.
