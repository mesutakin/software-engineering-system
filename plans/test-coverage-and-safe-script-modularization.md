# 05 — Gerçek Test Kapsama Boşlukları ve Güvenli Betik Modülerleştirmesi (SES v0.6.0 Spesifikasyonu)

**Durum:** Taslak Teknik Spesifikasyon (salt analiz; v0.5.1 kaynak kodu değiştirilmedi)  
**Hedef Sürüm:** `0.6.0`  
**Kapsam:** Mevcut birleşik test dosyalarının gerçek kapsama analizi, kopya test üretmeden yalnızca kanıtlanmış coverage gap'lerinin kapatılması, `install.py` ve diğer çekirdek Python betiklerinin sorumluluk/bağımlılık/test-patch sınırlarına dayalı güvenli modülerleştirme yolu ve `SKILL.md` bağlam bütçesinin token/yükleme davranışıyla gerekçelendirilmesi.

---

## 1. Mevcut Kaynak ve Satır Kanıtı

### 1.1 Mevcut Test Organizasyonu (Gerçek Kapsama Haritası)
`SOURCE/PACKAGE_MANIFEST.json` (133 dosya) içinde 9 test dosyası listelenir; bu iş paketindeki `SOURCE/tests/` dizininde 5 dosya doğrudan incelenmiştir (diğer 4 dosya `test_command_catalog.py`, `test_evaluation.py`, `test_evaluation_comparison.py`, `test_security_report.py` tam v0.5.1 paketinde yer alır ve `BASELINE_VERIFICATION.md` L12 gereği toplam 118 test 6.157 saniyede PASS verir).

**Kritik Düzeltme:** `INPUT_REPORTS/GEMINI-core-recommendations.md` (Bölüm 1.2 ve Spesifikasyon D) `capability_router.py`, `discover_capabilities.py` ve `project_memory.py` için adlandırılmış dosya yokluğunu "izole birim test eksikliği" olarak yorumlamıştır. Kaynak kod incelemesi bu modüllerin **halihazırda kapsamlı biçimde test edildiğini** kanıtlar:

| Kaynak Betik | Boyut / Satır | Mevcut Test Konumu (Dosya ve Satır) | Mevcut Test Sayısı | Halihazırda Test Edilen Davranışlar |
|---|---|---|---|---|
| `scripts/install.py` | 60,795 B / 1,376 L | `tests/test_install.py` (`InstallerTests`, L30–L582) | 39 test | Fresh/update/force, manifest tampering, legacy v0.2, symlink/junction escape, overlap, EXDEV cross-device backup/corrupt copy, EACCES, KeyboardInterrupt rollback, failed rollback, Cursor/Codex/DeepSeek dedup, `ses-help`, `--no-help`, `--dry-run`, `NO_COLOR`. |
| `scripts/project_bootstrap.py` | 26,681 B / 466 L | `tests/test_project_engine.py` (`ProjectBootstrapTests`, L18–L110) | 8 test | Read-only `inspect()`, `slugify()`, plan mode no-write, `--apply` memory+adapter scaffold, optional `--subskills`, collision preservation, preflight symlink check, symlinked adapter refusal. |
| `scripts/capability_router.py` | 15,028 B / 295 L | `tests/test_project_engine.py` (`CapabilityRouterTests`, L113–L186) | 5 test | Name match weighting & platform filter, empty query terms, external catalog runtime metadata without execution, token redaction, unknown field rejection. |
| `scripts/project_memory.py` | 21,759 B / 419 L | `tests/test_security_hardening.py` (`ProjectMemorySecurityTests`, L46–L158) | 9 test | Prompt injection & secret check without value echo, symlink escape, project marker / `--force-root`, `.git` file indirection, symlinked exclude, restrictive permissions, preserve existing dir perms, non-markdown rejection, symlinked memory file. |
| `scripts/discover_capabilities.py` | 10,887 B / 265 L | `tests/test_security_hardening.py` (`CapabilityDiscoverySecurityTests`, L161–L211) | 3 test | Untrusted metadata sanitization + duplicate flag, symlinked skill skip, non-exact closing frontmatter delimiter rejection. |
| `scripts/validate_skill.py` | 25,974 B / 481 L | `tests/test_security_hardening.py` (`PackageValidatorSecurityTests`, L214–L270) | 5 test | Folded description acceptance, unlisted extra file rejection, symlinked package entry rejection, invalid UTF-8 without traceback, oversized multiline description rejection. |
| `scripts/ses_cli.py` | 3,423 B / 71 L | `tests/test_ses_cli.py` (`SesCliTests`, L12–L36) | 4 test | Help entry/routes listing, topic aliases, unknown topic graceful handling, `--json` catalogue output. |
| `scripts/update_manifest.py` | (tam pakette) | `tests/test_release.py` (`ManifestUpdateTests`, L15–L57) | 3 test | Manifest hashes + local state exclusion, root manifest covering `bundles/ses-help/PACKAGE_MANIFEST.json`, symlink refusal. |

### 1.2 Kanıtlanmış Gerçek Coverage Gap'leri
Mevcut testler tekrarlanmadan incelendiğinde, **gerçekten test edilmemiş** davranışlar ve dallar şunlardır:

1. **`scripts/capability_router.py` (Gerçek Boşluklar):**
   * `SKILL.md` (L66) vs. implementasyon uyuşmazlığı (`BASELINE_VERIFICATION.md` L37–L44): `VALID_PLATFORMS` (L22) yalnızca `{"all", "antigravity", "claude", "codex"}` içerir; `cursor`, `github-copilot`, `deepseek`, `windsurf` desteklenmez ve test edilmemiştir.
   * `read_catalog()` (L55–L154): 1 MiB dosya boyutu aşımı (L68, L78), `MAX_CATALOG_ITEMS = 500` aşımı (L90), symlinked catalog reddi (L57), `review_state == "rejected"` elemesi (L136–L137), geçersiz `id`/`permissions`/`task_domains`/`platform` doğrulamaları (L107–L135).
   * `discover()` (L175–L188) ve `main()` (L238–L291): Subprocess hata dönüş kodu (L181–L182), `--limit` sınır dışı (`0` veya `6`, L251–L252), `route` alt komutu uyumluluğu (L240–L241), metin modu çıktı formatı ve exit code `2` hata yolu (L262–L264, L276–L290).
   * `rank()` (L191–L235): Tüm sorgu terimleri eşleştiğinde `+3` bonus (L218–L219), `duplicate_name` çapraz kaynak (yerel + harici katalog) tespiti (L196–L201, L228), deterministic tie-breaker sıralaması (L234).
2. **`scripts/discover_capabilities.py` (Gerçek Boşluklar):**
   * `parse_frontmatter()` (L80–L124): `>` ve `|` çok satırlı block scalar açıklamalar (L109–L119), tırnaklı `name`/`description` değerleri (L104–L105, L120–L121), 64 KiB (`MAX_FRONTMATTER_BYTES`) dosya boyutu sınırı (L63, L73).
   * `_glob_add_agents()` (L181–L187) ve plugin yolları (L210–L216): Workspace agent (`*.md`, `*/agent.md`) ve workspace plugin (`*/skills/*/SKILL.md`, `*/agents/*.md`) keşfi, `CODEX_HOME` ortam değişkeni override'ı (L219–L220), `--no-global` olmadan kullanıcı dizini dedup (`seen_skills`/`seen_agents`, L151–L154) ve düz metin çıktı biçimi (L248–L260).
3. **`scripts/project_memory.py` (Gerçek Boşluklar):**
   * `status()` (L341–L394): Başlatılmamış projede `status` (exit 0) vs. `check` (exit 1) farkı (L343–L345); `INDEX.md` > 250 kelime sınırı uyarısı ve `check` altında exit 1 (L372–L375); doldurulmamış şablon (`"Not initialized"` / `"Unknown — verify"`) reddi (L381–L383); eksik scaffold dosyası tespiti (`expected_missing`, L366, L370–L371, L378); başarılı `check` dönüşü (exit 0, L391).
   * `scan_memory_content()` (L259–L291): 1 MiB tekil dosya limiti (L242–L253), 5 MiB toplam bellek limiti (L274–L276), HTML comment (`<!--`/`-->`, L279) ve ANSI/Cf/Cc gizli karakter tespiti (L281–L284).
   * `init()` (L294–L338): `--shared` modunda güvenlik taraması başarısız olduğunda exit 1 ve reddetme (L321–L323), mevcut dosyaların korunması (`preserved`, L308–L314), home dizini koruması ve filesystem root reddi (L88–L91).
4. **`scripts/validate_skill.py` (Gerçek Boşluklar):**
   * `bundles/ses-help/` doğrulama bloğu (L351–L416): `ses-help/VERSION` sürüm uyuşmazlığı (L369–L370), `ses-help/command-catalog.json` bayt farkı (L403–L407), `ses-help/PACKAGE_MANIFEST.json` hash uyuşmazlığı veya fazla dosya (L380–L401), `ai-platform-file-map.md` eksik/bozuk içerik (L408–L414). Not: `bundles/ses-help/LICENSE` ile kök `LICENSE` bayt eşitliği şu an hiç kontrol edilmiyor (uygulama boşluğu).
   * Markdown kontrolleri (L311–L316, L418–L458): Ham ANSI (`\x1b`) ve gizli Unicode `Cf`/`Cc` reddi, başlık seviyesi atlaması (`H1 -> H3`, L425–L426), kök dışına kaçan link (`Link escapes package root`, L445), kırık link (L458), `bundles/ses-help/` içindeki `../ses/...` çapraz link çözümlemesi (L438–L439).
   * Çalıştırılabilir bit (executable bit) kuralı (L115–L117): `scripts/*.py` dışındaki dosyalarda `+x` izninin reddedilmesi.
   * `VERSION` / `CHANGELOG.md` / `PACKAGE_MANIFEST.json` sürüm senkronizasyonu (L336–L349).
5. **`scripts/project_bootstrap.py` (Gerçek Boşluklar):**
   * `inspect()` (L107–L162): `MAX_ROOT_ENTRIES = 600` kesme bayrağı (`entry_listing_truncated`, L112–L116), bozuk JSON içeren `package.json`/`composer.json` dayanıklılığı (L133–L136), home/root dizini reddi (L57–L60), düz metin `_format_report()` (L450–L462).
   * `bootstrap()` (L340–L406): Proje işaretçisi yoksa `--force-root` olmadan reddetme (L342–L348), `--shared-memory` bayrağının `project_memory.py` alt sürecine iletilmesi (L368–L369).
6. **`scripts/install.py` (Gerçek Boşluklar — 39 güçlü teste rağmen):**
   * `installation_lock()` (L935–L955): Mevcut kilit dosyası çakışması (`FileExistsError` → `InstallerError` eşzamanlı kurulum engeli).
   * `destinations()` (L958–L999): `windsurf` ve `github-copilot` hedef yol çözünürlüğü (hem user hem project scope) ve `antigravity` / `claude` özel kapsamları.
   * `ConsoleReporter` (L80–L138): `--quiet` ve `--color=always/never/auto` kombinasyonları (`NO_COLOR` testi mevcut, diğer dallar eksik).
7. **`scripts/ses_cli.py` (Gerçek Boşluklar):**
   * `load_catalog()` (L15–L22): Bozuk JSON veya `schema_version != 1` durumunda exit code `1` ve `stderr` hata mesajı (L64–L66).

### 1.3 Tekrarlanan Kod (Cross-Script Duplication) Kanıtı
Doğrudan AST incelemesiyle 6 farklı betiğe kopyalanmış ortak yardımcılar saptanmıştır:
* `_is_link_or_junction()` (12 satır, birebir kopya): `capability_router.py` L41–L52, `discover_capabilities.py` L24–L35, `install.py` L269–L280, `project_bootstrap.py` L39–L50 (`is_link_or_junction`), `project_memory.py` L65–L76, `validate_skill.py` L67–L78.
* `_sha256()` (6 satır, birebir kopya): `install.py` L372–L377, `validate_skill.py` L122–L127.
* `REPOSITORY_ONLY_FILES`: `install.py` L48, `validate_skill.py` L19.
* `SECRET_PATTERNS` / `_sanitize()`: `capability_router.py` L25–L38, `discover_capabilities.py` L17–L21 & L127–L141 (ayrıca `project_memory.py` L46–L54 daha geniş regex seti kullanır).
* `PROJECT_MARKERS`: `project_bootstrap.py` L33–L36 (set), `project_memory.py` L40–L44 (tuple — aynı 13 işaretçi).
* Sınırlı `O_NOFOLLOW` güvenli dosya okuma (`os.open` + `fstat` + `S_ISREG` + byte cap): `capability_router.py` L59–L85, `discover_capabilities.py` L51–L77, `project_bootstrap.py` L64–L92, `project_memory.py` L231–L256.

### 1.4 `install.py` (1,376 Satır) Sorumluluk Sınırları ve Test Patch Yüzeyi
`install.py` **sırf 60.8 KB / 1,376 satır olduğu için bölünmemelidir**. AST çağrı grafiği analizi, dosyanın 6 doğal sorumluluk kümesine sahip olduğunu ve `tests/test_install.py` dosyasının hangi dahili sembollere doğrudan bağımlı olduğunu göstermektedir:

| Sorumluluk Kümesi | Mevcut Semboller ve Satır Aralıkları | Bağımlılıklar | `tests/test_install.py` Doğrudan Bağlılığı |
|---|---|---|---|
| **1. CLI, Hata & Raporlama** | `InstallerError` (L62–L77), `ConsoleReporter` (L80–L138), `build_arg_parser` (L1205–L1237), `run_installer` (L1274–L1368), `main` (L1371–L1372) | Tüm diğer kümeleri orkestre eder | `install.EXIT_*`, `install.InstallerError`, `install.run_installer` |
| **2. Platform Hedef Çözümleme** | `SUPPORTED_TARGETS` (L29), `destinations` (L958–L999), `_resolve_destinations` (L1240–L1271) | `InstallerError`, `Path.home()`, `os.environ` | `install.destinations` |
| **3. Yol Güvenliği & Kaynak/Hedef Doğrulama** | `_lexists`, `_is_within`, `_paths_overlap`, `_resolve_leaf`, `skill_name_from_root`, `_is_skill_root`, `validate_source_root`, `_unsafe_target_reason`, `_is_link_or_junction`, `_lexical_absolute`, `validate_target_path` (L141–L330) | `verify_package_manifest` | `install.validate_source_root` |
| **4. Paket & Kurulum Manifest İncelemesi** | `_entry_map`, `_sha256`, `verify_package_manifest`, `_fingerprint`, `_source_fingerprints`, `TargetInspection`, `_safe_manifest`, `inspect_target`, `write_install_manifest` (L333–L609, L648–L660) | Küme 3 (`_is_link_or_junction`, `_is_within`, `_lexists`) | `install._entry_map`, `install._sha256`, `install.verify_package_manifest`, `install.inspect_target`, `install.MANIFEST_FILENAME`, `install.PACKAGE_MANIFEST_NAME`, `install.SKILL_NAME` |
| **5. Atomik Yedekleme, Swap, Rollback & Kilit** | `_copy_source_to_stage`, `_preserve_extra_entries`, `_tree_snapshot`, `_contains_junction`, `_copy_path_no_follow`, `_safe_remove`, `generate_unique_path`, `move_to_backup`, `restore_from_backup`, `perform_atomic_swap`, `installation_lock`, `_validate_backup_location` (L612–L955, L1002–L1035) | Küme 3 + Küme 4 (`_entry_map`, `_fingerprint`, `_sha256`) | **KRİTİK MONKEYPATCH SINIRI:** `test_install.py` L322, L353, L373, L397, L416, L443 `mock.patch.object(install.os, "replace", ...)` ve L398 `mock.patch.object(install, "_copy_path_no_follow", ...)` kullanır! |
| **6. Etkileşimli Onay & Tekil Hedef Orkestrasyonu** | `prompt_destructive_confirmation` (L1038–L1070), `_read_version` (L1073–L1074), `_install_one` (L1077–L1197) | Küme 2–5 | `run_installer()` üzerinden dolaylı |

**Önemli Risk Tespiti:** `move_to_backup()` ve `perform_atomic_swap()` bir alt modüle taşınıp o alt modülde doğrudan `os.replace()` çağrılırsa, `test_install.py` içindeki `mock.patch.object(install.os, "replace", ...)` patch'i **sessizce boşa düşebilir** (aynı `os` modül nesnesi paylaşılıyorsa çalışır, fakat `_copy_path_no_follow` için `mock.patch.object(install, "_copy_path_no_follow", ...)` alt modül içi yerel referansı yakalamaz ve **kesin kırılır**!).

### 1.5 `SKILL.md` Bağlam Bütçesi Analizi (10.5 KB Sabit Limiti Neden Kanıtsızdır?)
`INPUT_REPORTS/GEMINI-core-recommendations.md` (Spesifikasyon A) `SKILL.md < 10,500 bayt` sabit sınırını önermiştir; ancak bu sayı için hiçbir bağlam penceresi, token maliyeti veya host yükleme ölçümü sunulmamıştır (`BASELINE_VERIFICATION.md` L52).

`SOURCE/SKILL.md` (12,225 bayt / 137 satır / 1,498 kelime) bölüm bazlı gerçek ölçümü:

| Bölüm | Satır | Bayt | Kelime | Tahmini Token (~bayt/4) | Yükleme Davranışı |
|---|---:|---:|---:|---:|---|
| Frontmatter + Başlık (L1–L9) | 9 | 559 B | 68 | ~140 | **Her oturumda** host keşfi sırasında okunur (`name` + `description`: ~345 B). |
| Mission + Quick entry + Principles (L10–L37) | 28 | 2,565 B | 350 | ~641 | Yalnızca `ses` aktive edildiğinde yüklenir. |
| Bölümler 1–11 (L38–L125) | 88 | 8,408 B | 969 | ~2,102 | Yalnızca `ses` aktive edildiğinde yüklenir; alt kurallar `references/*.md` dosyalarına yönlendirilir. |
| Quality gates (L126–L137) | 12 | 693 B | 111 | ~173 | Yalnızca `ses` aktive edildiğinde yüklenir. |
| **Toplam `SKILL.md`** | **137** | **12,225 B** | **1,498** | **~3,056 (~2,000–2,400 BPE)** | 128K–1M context penceresinin yalnızca **%0.2–%2.4'ü**. |

**Mühendislik Değerlendirmesi:**
* Agent Skills mimarisinde (`references/cross-platform-compatibility.md` L20–L22) host ilk aşamada yalnızca frontmatter (`name` + `description`, 559 B) okur; gövde yalnızca Skill seçildiğinde yüklenir.
* Asıl bağlam baskısı 12.2 KB'lık `SKILL.md` değil, seçici yükleme yapılmadan açılan büyük referans dosyalarıdır (ör. `security-and-threat-modeling.md` 43.2 KB ≈ ~10,800 token; `github-research-and-adoption.md` 25.3 KB ≈ ~6,300 token).
* Bu nedenle keyfi bir `10.5 KB` bayt tavanı yerine **iki aşamalı, token ve yükleme davranışına dayalı rehber bütçe** uygulanmalıdır:
  1. **Always-on Discovery Bütçesi (Frontmatter):** `description <= 1,024 karakter` (mevcut `validate_skill.py` L333–L334 sözleşmesiyle uyumlu; ~250 token tavanı — tüm oturumlarda maliyet oluşturduğu için sert sınır).
  2. **On-Invocation Router Bütçesi (`SKILL.md` gövdesi):** Hedef **≤ 3,500 tahmini token (~14 KB veya ≤ 180 satır)** yumuşak uyarı (soft budget); yeni prosedür/checklist eklenmek istendiğinde `SKILL.md` yerine `references/` modüllerine taşınır. Hard fail sınırı yalnızca gereksiz prosedürel gövde sızıntısını önlemek için gerekçeli bir üst tavan (ör. 16 KB / ~4,000 token) olarak tartışılabilir — mevcut 12,225 B dosya bu bütçe içinde sağlıklıdır ve yapay olarak kırpılarak netlik kaybedilmemelidir.

---

## 2. Hedef Davranış

### 2.1 İki Aşamalı Güvenli Modülerleştirme Prensibi
1. **Kopya Kodun Ortak Çekirdeğe Alınması (`scripts/_ses_common/`):**
   * Yalnızca **gerçekten 2+ betikte tekrarlanan**, standart kütüphane dışı bağımlılık gerektirmeyen, saf ve güvenli yardımcılar ortak pakete alınır:
     * `scripts/_ses_common/fs_safety.py`: `is_link_or_junction()`, `lexists()`, `path_has_link_component()`, `read_regular_file_bounded()` (`O_NOFOLLOW` + `S_ISREG` + byte cap).
     * `scripts/_ses_common/integrity.py`: `sha256_file()`, `REPOSITORY_ONLY_FILES`, `PROJECT_MARKERS`, `validate_relative_posix_path()`.
     * `scripts/_ses_common/sanitize.py`: `SECRET_PATTERNS`, `sanitize_untrusted_text()`.
   * **Python `-I` (Isolated Mode) Uyumluluğu:** SES tüm yardımcı betikleri `python -I scripts/<name>.py` ile çalıştırır (`SKILL.md` L20, L58; `capability_router.py` L177; `project_bootstrap.py` L367). Python `-I` modunda `sys.path[0]` (script dizini) eklenmez! Bu nedenle her üst düzey CLI betiği, `scripts/_ses_common` import etmeden önce `Path(__file__).resolve().parent` yolunu kontrollü olarak yüklemeli veya import sözleşmesini test altında doğrulamalıdır. **Bu kritik `-I` kısıtı çözülmeden hiçbir alt paket import'u eklenmemelidir.**
2. **`install.py` İçin Facade Koruyucu Aşamalı Ayrıştırma:**
   * İlk adımda `install.py` dışındaki kopya yardımcılar `_ses_common/`'a alınır ve `install.py` üzerinde eksik kalan kilit/hedef/reporter karakterizasyon testleri eklenir.
   * İkinci adımda (yalnızca bakım ihtiyacı kanıtlanırsa) `install.py` public/test API'sini **100% geriye dönük uyumlu facade** olarak koruyarak en fazla 3 kohezif iç modüle ayrılır:
     * `scripts/_installer/targets.py` (platform yolları ve çakışma/dedup kuralları — `SUPPORTED_TARGETS`, `destinations`, `_resolve_destinations`),
     * `scripts/_installer/manifest.py` (`_entry_map`, `verify_package_manifest`, `_safe_manifest`, `inspect_target`, `write_install_manifest`),
     * `scripts/_installer/transactions.py` (`_copy_path_no_follow`, `move_to_backup`, `restore_from_backup`, `perform_atomic_swap`, `installation_lock`).
   * `scripts/install.py` tüm public fonksiyonları ve testlerin patchlediği sembolleri yeniden dışa aktarır (re-export) ve `transactions.py` çağrıları patch edilebilir dependency injection (ör. `copy_fn=_copy_path_no_follow`, `replace_fn=os.replace`) veya facade hook üzerinden yapar; böylece mevcut 39 testin hiçbiri sahte yeşil (false green) üretmeden geçer.
3. **Capability Router Sözleşme Tutarlılığı:**
   * `SKILL.md` (L66) ile `capability_router.py` (L22, L191–L235) arasındaki fark açık bir kararla kapatılır:
     * Ya `VALID_PLATFORMS` tüm 7 adaptörle (`antigravity`, `claude`, `codex`, `cursor`, `copilot`, `deepseek`, `windsurf`) genişletilir ve `relevance`, `eligibility (platform/scope)`, `trust/review_state` ayrı alanlar olarak raporlanır (tek puanda birleştirilmez);
     * Ya da `SKILL.md` Bölüm 4, router'ın mevcut lexical-only + 3 platform kapsamını dürüstçe yansıtacak şekilde daraltılır.
   * `validate_skill.py` içine `bundles/ses-help/LICENSE` == kök `LICENSE` bayt eşitliği ve opsiyonel `--json` çıktı desteği eklenir.

---

## 3. Dosya Bazlı Plan

| Dosya | Eylem | Sorumluluk / Değişiklik |
|---|---|---|
| `tests/test_project_engine.py` | Genişlet | Mevcut `CapabilityRouterTests` ve `ProjectBootstrapTests` sınıflarına yalnızca gerçek boşlukları (katalog boyut/öğe limiti, `rejected` eleme, `main()` CLI hata kodları, `MAX_ROOT_ENTRIES` kesme, bozuk JSON, `--shared-memory`) ekle; kopya dosya açma. |
| `tests/test_security_hardening.py` | Genişlet | Mevcut `ProjectMemorySecurityTests`, `CapabilityDiscoverySecurityTests` ve `PackageValidatorSecurityTests` sınıflarına gerçek boşlukları (`INDEX.md` >250 kelime, `status` vs `check`, 1/5 MiB limit, block scalar frontmatter, agent/plugin keşfi, `ses-help` drift, link escape, executable bit, ANSI/Cf kontrolü) ekle. |
| `tests/test_install.py` | Genişlet | Kilit çakışması (`installation_lock`), `windsurf`/`github-copilot` hedef yolları ve `ConsoleReporter` `--quiet`/`--color` karakterizasyon testlerini ekle. |
| `tests/test_ses_cli.py` | Genişlet | Bozuk veya yanlış şema sürümlü `command-catalog.json` için exit code `1` hata testi ekle. |
| `tests/test_isolated_mode.py` | Yeni (küçük odak test) | Tüm `scripts/*.py` CLI giriş noktalarının `python -I` (isolated mode) altında import/yardım/doğrulama hatası vermeden çalıştığını doğrulayan tekil regresyon testi. |
| `scripts/_ses_common/fs_safety.py`, `integrity.py`, `sanitize.py` | Yeni (Faz 2) | 6 betikte tekrarlanan `_is_link_or_junction`, `_sha256`, `REPOSITORY_ONLY_FILES`, `PROJECT_MARKERS`, bounded `O_NOFOLLOW` okuma ve sanitizasyon yardımcılarının tekilleştirilmesi. |
| `scripts/_installer/{targets,manifest,transactions}.py` | Yeni (Faz 3 — opsiyonel, gate sonrası) | Yalnızca Faz 1–2 test güvencesi ve `-I` yükleme testi geçtikten sonra `install.py` içindeki 3 kohezif kümenin facade arkasında çıkarılması. |
| `scripts/validate_skill.py` | Güncelle | `bundles/ses-help/LICENSE` bayt eşleşmesi kontrolü, `REQUIRED_FILES` yeni ortak modül/test güncellemeleri ve tutarlı `--json` çıkış seçeneği. |
| `SKILL.md` & `references/token-efficiency.md` | Güncelle | `SKILL.md` için keyfi 10.5 KB sınırı yerine frontmatter (hard 1,024 char) + body (soft ~3,500 token) bütçe gerekçesini ve `capability_router.py` kapsam netleştirmesini belgele. |

---

## 4. Test Matrisi (Yalnızca Gerçek Coverage Gap'leri)

| ID | Hedef Modül | Test Dosyası | Senaryo | Beklenen Sonuç |
|---|---|---|---|---|
| `COV-01` | `capability_router.py` | `test_project_engine.py` | `review_state="rejected"` katalog girdisi + 501 öğeli katalog + >1 MiB katalog + symlink katalog | `rejected` sessizce elenir; 501 öğe / >1 MiB / symlink `ValueError` verir. |
| `COV-02` | `capability_router.py` | `test_project_engine.py` | `main()` CLI: `route` alt komutu, `--limit 0`/`6`, olmayan `--root`, metin ve `--json` çıktısı | Geçersiz limit argparse hatası; olmayan root hata; geçerli çağrı exit `0` + deterministik sıra. |
| `COV-03` | `discover_capabilities.py` | `test_security_hardening.py` | `>` / `\|` multiline frontmatter, tırnaklı alanlar, >64 KiB `SKILL.md` dosyası | Multiline açıklama tek satıra normalize edilir; >64 KiB dosya atlanır/boş açıklama döner. |
| `COV-04` | `discover_capabilities.py` | `test_security_hardening.py` | `.agents/agents/*.md`, `*/agent.md`, `.agents/plugins/*/skills/*/SKILL.md` ve `CODEX_HOME` | Agent ve plugin tanımları `untrusted-metadata` etiketiyle listelenir; duplicate isim bayraklanır. |
| `COV-05` | `project_memory.py` | `test_security_hardening.py` | Başlatılmamış projede `status` vs `check`; doldurulmuş geçerli bellekte `check`; `INDEX.md` >250 kelime | `status` exit `0`, `check` (uninit) exit `1`; geçerli bellek `check` exit `0`; >250 kelime `check` exit `1`. |
| `COV-06` | `project_memory.py` | `test_security_hardening.py` | HTML comment (`<!--`), ANSI `\x1b`, >1 MiB tek dosya, `--shared` modunda injection bulunan mevcut bellek | Tüm vakalar yakalanır; `--shared` modunda exit `1` döner ve paylaşım reddedilir. |
| `COV-07` | `validate_skill.py` | `test_security_hardening.py` | `bundles/ses-help/VERSION` farkı, `command-catalog.json` bayt farkı, `LICENSE` bayt farkı, `../ses/` kırık link | Her biri ayrı deterministik hata mesajı üretir; exit `1`. |
| `COV-08` | `validate_skill.py` | `test_security_hardening.py` | Markdown'da `H1 -> H3` atlama, kök dışına `../../etc` linki, `\x1b` karakteri, `README.md` üzerinde `+x` bit | Tüm ihlaller `validate_package()` hata listesinde raporlanır. |
| `COV-09` | `project_bootstrap.py` | `test_project_engine.py` | 605 dosyada `entry_listing_truncated=True`, bozuk `package.json`, marker'sız dizinde `--apply` | Kesme bayrağı `True`; bozuk JSON çökmez; marker'sız `--apply` `--force-root` olmadan reddedilir. |
| `COV-10` | `install.py` | `test_install.py` | Mevcut `.ses-install.lock` çakışması; `windsurf` & `github-copilot` hedef yolları; `--quiet` çıktısı | Kilit çakışması `InstallerError` üretir; hedef yollar sözleşmeyle eşleşir; `--quiet` sessiz çalışır. |
| `COV-11` | `ses_cli.py` | `test_ses_cli.py` | Geçersiz JSON veya `schema_version: 2` içeren katalog | Exit `1` ve `stderr`'de kontrollü `SES CLI:` hatası (traceback yok). |
| `COV-12` | Tüm `scripts/*.py` | `test_isolated_mode.py` | `python -I scripts/<script>.py --help` (ve `validate_skill.py`) | Tüm betikler `-I` yalıtılmış modda `ModuleNotFoundError` olmadan çalışır. |

---

## 5. Riskler ve Azaltım Önlemleri

| Risk | Etki | Azaltım |
|---|---|---|
| **Python `-I` (isolated mode) import kırılması:** `scripts/_ses_common` eklenince `python -I scripts/install.py` `ModuleNotFoundError` fırlatabilir. | Kritik | Her entrypoint'te kontrollü loader + `COV-12` (`test_isolated_mode.py`) zorunlu CI kapısı; ayrıca `install.py` kurulumunda `scripts/_ses_common/` ve `scripts/_installer/` dizinlerinin `PACKAGE_MANIFEST.json` ve `REQUIRED_FILES` kapsamına alınması. |
| **Test monkeypatch'lerinin sessizce bozulması:** `test_install.py` içindeki `mock.patch.object(install, "_copy_path_no_follow")` iç modüle taşınan çağrıyı yakalayamaz. | Kritik | `transactions.py` içine `copy_fn`/`replace_fn` parametre enjeksiyonu veya `install.py` facade üzerinden yönlendirme koy; refactor sonrası her fault-injection testinin hata enjekte ettiğini doğrulayan assertion'ları koru. |
| **Kopya test dosyası enflasyonu:** Mevcut birleşik testlerin yanına aynı senaryoları tekrarlayan yeni dosyalar açmak bakım maliyetini artırır. | Orta | Mevcut test dosyalarının yapısını koru; yalnızca gerçek coverage gap'lerini mevcut sınıflara ekle. |
| **`SKILL.md` yapay kırpması:** Kanıtsız 10.5 KB limitine uymak için güvenlik/onay kurallarının silinmesi kalite düşürür. | Yüksek | Sabit bayt limiti yerine frontmatter + token bütçesi kullan; yalnızca prosedürel detayları `references/` altına aktar. |

---

## 6. Migration Yolu

1. **Adım 1 — Önce Karakterizasyon Testleri (Sıfır Prod Kod Değişikliği):** `COV-01`–`COV-11` testleri mevcut test dosyalarına eklenir; 118 + yeni testlerin tamamının mevcut v0.5.1 davranışıyla yeşil olduğu doğrulanır.
2. **Adım 2 — Küçük Doğrulama Eksiklerinin Kapatılması:** `validate_skill.py` içine `ses-help/LICENSE` eşleşmesi eklenir; `capability_router.py` ile `SKILL.md` L66 arasındaki platform/filter farkı tek bir karara bağlanır.
3. **Adım 3 — Ortak Çekirdek (`scripts/_ses_common/`) Çıkarımı:** 6 betikteki kopya `_is_link_or_junction`, `_sha256`, bounded file reader ve sanitizasyon yardımcıları tekilleştirilir; `COV-12` (`python -I`) ve `update_manifest.py` / `validate_skill.py` tam geçer.
4. **Adım 4 — `install.py` Aşamalı Ayrıştırması (Branch by Abstraction):** Önce `targets.py`, ardından `manifest.py`, en son `transactions.py` (dependency-injected `replace_fn`/`copy_fn` ile) çıkarılır. Her alt adımda `test_install.py` (39+ test) ve `test_release.py` kırılmadan geçer.
5. **Adım 5 — Paket ve Doküman Güncellemesi:** `PACKAGE_MANIFEST.json`, `REQUIRED_FILES`, `CHANGELOG.md` ve `references/token-efficiency.md` güncellenir.

---

## 7. Kabul Kriterleri

- [ ] Mevcut birleşik test dosyalarındaki kapsama korunmuş, kopya test üretilmeden yalnızca kanıtlanmış 12 boşluk (`COV-01`–`COV-12`) kapatılmıştır.
- [ ] Tüm CLI betikleri `python -I` (isolated mode) altında harici paket ve ağ erişimi olmadan çalışır (`COV-12` PASS).
- [ ] `_is_link_or_junction`, `_sha256`, `REPOSITORY_ONLY_FILES`, `PROJECT_MARKERS` ve bounded `O_NOFOLLOW` dosya okuyucu tek bir ortak modülden gelir.
- [ ] `install.py` modülerleştirilmişse tüm public/test sembolleri facade üzerinden uyumludur ve `test_install.py` içindeki tüm EXDEV / EACCES / rollback / corruption fault-injection testleri gerçek hata enjeksiyonuyla geçer.
- [ ] `validate_skill.py`, `bundles/ses-help/` alt paketinin `VERSION`, `LICENSE`, `command-catalog.json` ve `PACKAGE_MANIFEST.json` senkronizasyonunu eksiksiz doğrular.
- [ ] `SKILL.md` Bölüm 4 iddiası ile `capability_router.py` gerçek davranışı arasında tutarsızlık kalmamıştır.
- [ ] `SKILL.md` boyut politikası keyfi 10.5 KB limiti yerine frontmatter + token/yükleme davranışıyla gerekçelendirilmiştir.
- [ ] Tüm test paketi yerel ortamda deterministik olarak ve <10 saniyede %100 PASS verir.