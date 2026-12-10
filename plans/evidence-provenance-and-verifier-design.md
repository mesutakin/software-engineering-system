# SES Evidence Provenance ve Verifier — Teknik Spesifikasyon

| | |
|---|---|
| **Durum** | Taslak spesifikasyon (analiz çıktısı; kod/şema/test değiştirilmedi) |
| **Hedef paket** | SES v0.5.1 |
| **Önerilen sürüm** | 0.6.0 (şema + verifier), sonrası aşamalı sıkılaştırma |
| **İlgili belge** | `01-evaluation-result-integrity-v2.md` (evaluation tarafı; bu belgedeki evidence nesnesini Faz 5'te kullanır) |

**Etiketler:** `[DOĞRULANDI]` bu incelemede yerelde yeniden üretildi · `[KAYNAK]` verilen dosyada görüldü · `[RAPOR]` girdi raporu iddiası, çalıştırılmadı · `[ÖNERİ]` tasarım kararı · `[BİLİNMİYOR]` dosya paketle verilmedi / doğrulanmadı.

---

## 1. Problem ve kapsam

Bugün hem evaluation hem security raporlarında "kanıt" ya serbest metin dizisidir ya da yalnızca `path` + `observation` metnidir. Validator'lar bunların **biçimini** doğruluyor; kanıtın var olduğunu, aynı revision'a ait olduğunu veya yeniden üretilebildiğini doğrulamıyor. Bu bir validator hatası değil, eksik bir **ikinci doğrulama katmanı**.

**Kapsam içi:** ortak evidence nesnesi, tür-koşullu zorunlu alanlar, şema ↔ provenance katman ayrımı, `verify_evidence.py` tasarımı, yol/symlink/junction/uzak URI güvenliği, redaction, legacy politikası.
**Kapsam dışı:** imzalama/attestation (rapor 04 konusu), tarayıcı/SAST entegrasyonu, komutların yeniden çalıştırılması, uzak artifact indirme (varsayılan olarak yasak, §3.6).

---

## 2. Mevcut davranış ve kaynak/satır kanıtı

| Konu | Konum | Etiket |
|---|---|---|
| Security `coverage[].evidence` = string dizisi; `checked` için ≥ 1 | `scripts/validate_security_report.py:45-49`; `schemas/security-findings.schema.json:56-62, 65-85` | `[KAYNAK]` |
| Finding `evidence[]` = `{path, observation, location?}`; `path` ve `observation` yalnızca "boş olmayan string" | `validate_security_report.py:75-81`; şema `:137-160` | `[KAYNAK]` |
| `location` serbest string (örn. `get_account()`); satır aralığı alanı yok | şema `:151-153`; `templates/security-findings.example.json` (`"location": "get_account()"`) | `[KAYNAK]` |
| Rapor düzeyinde `revision` zorunlu ama serbest string (örnekte `"commit-or-release-id"`) | `validate_security_report.py:46-47` yakın `target/revision/scope` kontrolü; şema `:21-24` | `[KAYNAK]` |
| Evidence düzeyinde revision/hash/tool/exit code/timestamp alanı yok | şema bütünü (`additionalProperties:false`, `:159`) | `[KAYNAK]` |
| Evaluation evidence = string dizisi; yalnızca `pass` için ≥ 1 | `scripts/validate_evaluation.py:144-152` | `[KAYNAK]` |
| `["reviewed"]` türü ifade `checked` coverage için yapısal olarak yeterli | `BASELINE_VERIFICATION.md` iddiası; kod okuması tutarlı (`validate_security_report.py:46-49` yalnızca boş-olmayan-string bakar) | `[RAPOR]` + `[KAYNAK]` |
| Fixture yolu için traversal/symlink kontrolü **var** (yalnızca fixture'lar için) | `validate_evaluation.py:68-87` (`..`, mutlak yol, `\`, `is_symlink`, `resolve(strict=True).relative_to`) | `[KAYNAK]` |
| Symlink **ve junction** reddini iddia eden testler başka modüllerde | `tests/test_security_hardening.py:89, 121, 250` mesajları ("symlink or junction") | `[KAYNAK]`; uygulayan modül paketle **verilmedi** `[BİLİNMİYOR]` |
| Rapor hash'i/dosya hash'i için mevcut yardımcı: yalnızca release arşivi SHA-256 | `scripts/build_release.py:62-63, 78` | `[KAYNAK]` |
| CI matrisi Python 3.9–3.13, Linux/macOS/Windows | `.github/workflows/validate-skill.yml:17-28` | `[KAYNAK]` |

Çıkarımlar:

1. **Evidence bugün tamamen beyandır.** Var olmayan `path` ile yazılmış verified finding validator'dan geçer (kod yalnızca `isinstance(str)` ve `.strip()` bakar, `validate_security_report.py:79-81`). Bu bulguyu bu inceleme ortamında örnek raporla çalıştırmadım; kod okumasına dayanıyor.
2. Yol güvenliği mantığı tek bir yerde (fixture doğrulaması) var ve `Path.is_symlink()` ile sınırlı; **Windows + Python < 3.12'de junction `is_symlink()` ile yakalanmaz** `[BİLİNMİYOR — bu ortamda Windows ile denenmedi; Python dokümantasyon davranışına dayanıyor]`. CI 3.9'u içerdiği için ayrı bir reparse-point kontrolü gerekir.
3. Security raporunda **revision** rapor düzeyinde mevcut; bu, evidence düzeyi revision alanını çoğu durumda "miras alınan" değer yapar (§3.2).

---

## 3. Hedef tasarım

### 3.1 İki katman ve çıktı durumları `[ÖNERİ]`

| Katman | Soru | Araç | Girdi |
|---|---|---|---|
| **L1 — yapısal** | "Rapor biçimsel olarak geçerli mi? Alanlar tür-koşullu olarak tam mı?" | `validate_security_report.py`, `validate_evaluation.py` (+ `schemas/evidence.schema.json`) | Yalnızca JSON |
| **L2 — provenance** | "Evidence gerçek mi, mevcut mu, aynı revision'a mı ait, hash tutuyor mu?" | **`verify_evidence.py`** (yeni) | JSON + dosya sistemi (+ isteğe bağlı git) |

L1 geçerli ≠ L2 doğrulanmış. Raporlar ve CI çıktıları bu ikisini **ayrı satırlarda** gösterir.

**Kanıt başına doğrulama durumları** (L2 çıktısı; rapora geri yazılmaz — §3.11):

| Durum | Anlam | Örnek |
|---|---|---|
| `verified` | Kanıt, ulaşılan seviyede (§3.3) doğrulandı | Hash eşleşti; satır aralığı dosya içinde |
| `unverified` | Doğrulanamadı; kanıtın **yanlış olduğu** anlamına gelmez | Referans verilen dosya yok; yalnızca serbest metin; revision kaynağı yok |
| `mismatch` | Kanıt, doğrulanabilir bir olguyla **çelişiyor** | Hash uyuşmuyor; evidence `target_revision` ≠ rapor `revision`; aralık EOF dışında |
| `rejected` | Referans güvensiz; **açılmadı** | `../`, mutlak yol, symlink/junction kaçışı, yasak şema (`http:` fetch) |
| `blocked` | Doğrulama bir kısıt yüzünden yapılamadı | `git` yok; artifact kökü verilmedi; boyut limiti |

Rapor düzeyi sözlük (üst özet): `VERIFIED` · `UNVERIFIED` · `FAILED` · `BLOCKED` · `NOT_TESTED`.
`NOT_TESTED` = L2 hiç çalıştırılmadı; **`PASS`/`VERIFIED` ile asla aynı etikette gösterilmez**. Girdi raporu kabul kriteri: "kanıtın bulunamaması bulgunun yanlış olduğunu değil, kanıtın doğrulanamadığını gösterir" → eksik dosya `unverified`, `mismatch` değil.

### 3.2 Ortak, sürümlü evidence nesnesi `[ÖNERİ]`

Yeni dosya: `schemas/evidence.schema.json` (`evidence_version: 1`). Hem evaluation (belge 01 Faz 5) hem security tarafından `$ref` edilir.

**Ortak alanlar:**

| Alan | Zorunlu | Tür / kural |
|---|---|---|
| `evidence_version` | evet | `1` |
| `kind` | evet | `source` · `test` · `command` · `scan` · `screenshot` · `device_record` · `review` · `artifact` · `legacy_text` |
| `observation` | evet | Kısa, **redacted**, boş olmayan string (üst uzunluk Açık Karar A-6) |
| `target_revision` | tür-koşullu (tabloya bakın) | Yoksa rapor düzeyi `revision`'dan **miras alınır**; varsa ona **eşit olmak zorunda** (değilse `mismatch`) |
| `captured_at` | tür-koşullu | RFC 3339, saat dilimi (`Z` veya ofset) zorunlu |
| `artifact` | tür-koşullu | `{ "path"?, "uri"?, "sha256", "size_bytes"?, "media_type"? }` — `path` ile `uri` birlikte olamaz |
| `reviewer` / `runner_id` | tür-koşullu | string |

**Tür başına zorunlu alanlar** (✓ zorunlu · ○ isteğe bağlı · — anlamsız):

| Alan \ kind | source | test | command | scan | screenshot | device_record | review | artifact | legacy_text |
|---|---|---|---|---|---|---|---|---|---|
| `path` | ✓ | ○ | — | ○ | — | — | — | — | — |
| `line_start`/`line_end` | ○ (ikisi birlikte) | — | — | — | — | — | — | — | — |
| `symbol` | ○ | — | — | — | — | — | — | — | — |
| `content_sha256` (aralık/dosya içeriği) | ○* | — | — | — | — | — | — | — | — |
| `command` | — | ✓ | ✓ | ✓ | — | — | — | — | — |
| `tool_name`, `tool_version` | — | ✓ | ✓ | ✓ | — | ○ | — | — | — |
| `exit_code` | — | ✓ | ✓ | ✓ | — | — | — | — | — |
| `config_sha256`, `scope` | — | — | — | ✓ | — | — | — | — | — |
| `target_revision` | ✓ (mirasla) | ✓ | ○ | ✓ | ✓ | ✓ | ✓ | ○ | — |
| `captured_at` | ○ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | — |
| `artifact.sha256` (+ `path`/`uri`) | — | ○ (log) | ○ | ✓ (çıktı raporu) | ✓ | ✓ | ○ | ✓ | — |
| `viewport` / `device` / `app_revision` | — | — | — | — | ✓ | ✓ | — | — | — |
| `redaction_applied` (bool) | — | — | — | — | ✓ | ✓ | — | ○ | — |
| `reviewer` | — | — | — | — | — | — | ✓ | — | — |
| `independent` (bool) | — | — | — | — | — | — | ○ | — | — |

\* `source` için `content_sha256`: `verified` bulgular için **öneri** (Faz 3: uyarı, Faz 4: zorunlu — Açık Karar A-2). Bu alan olmadan satır aralığı yalnızca "geçerli aralık" seviyesine (P1) çıkabilir, revision'a bağlanamaz (§3.3).

`legacy_text`: yalnızca migration/legacy yolunda; alanlar `{ "evidence_version": 1, "kind": "legacy_text", "observation": "<eski string>" }`. L2'de her zaman `unverified`; release kapısı için yeterli sayılmaz.

Tam, geçerli örnekler:

```json
{
  "evidence_version": 1,
  "kind": "source",
  "path": "src/api/accounts.py",
  "line_start": 41,
  "line_end": 58,
  "symbol": "get_account",
  "target_revision": "0123456789abcdef0123456789abcdef01234567",
  "content_sha256": "2222222222222222222222222222222222222222222222222222222222222222",
  "observation": "Record is loaded by request identifier; no ownership check before return."
}
```

```json
{
  "evidence_version": 1,
  "kind": "scan",
  "tool_name": "example-sast",
  "tool_version": "1.2.3",
  "command": "example-sast --config sast.yml src/",
  "exit_code": 0,
  "config_sha256": "3333333333333333333333333333333333333333333333333333333333333333",
  "scope": "src/ (excluding tests)",
  "target_revision": "0123456789abcdef0123456789abcdef01234567",
  "captured_at": "2026-11-24T10:15:00Z",
  "artifact": { "path": "scan-output/sast-report.json", "sha256": "4444444444444444444444444444444444444444444444444444444444444444", "media_type": "application/json" },
  "observation": "0 findings reported by this tool, version and configuration; this is not proof of absence."
}
```

(Örnekteki araç adı ve hash'ler kurgusaldır. Son örnekteki gözlem cümlesi rapor 04'ün "0 finding ≠ güvenli" ilkesini yansıtır.)

**Eski → yeni eşleme (security finding evidence):** `{path, location, observation}` → `kind: "source"`, `path`, `symbol` (≈ `location`), `observation`. `location` serbest metin olduğu için `line_start/line_end`'e **otomatik çevrilmez**.

### 3.3 Provenance seviyeleri (aşırı iddiayı önlemek) `[ÖNERİ]`

Verifier her kanıt için ulaştığı **en yüksek** seviyeyi raporlar; seviyeden fazlasını ima etmez.

| Seviye | Ad | Ne kanıtlar | Ne **kanıtlamaz** |
|---|---|---|---|
| **P0** | declared | Şema biçimi geçerli | Dosya, hash, revision |
| **P1** | resolved | Yol güvenli; dosya var; satır aralığı geçerli; (varsa) artifact/`content_sha256` çalışma ağacı dosyasıyla eşleşiyor | Dosyanın **raporlanan revision'daki** içerik olduğu |
| **P2** | revision-bound | İçerik, git'te çözümlenen commit blob'uyla eşleşiyor (veya revision-bağlı manifest) | Komutun gerçekten o çıktıyı ürettiği |
| **P3** | reproduced/attested | Bağımsız yeniden çalıştırma veya imzalı attestation | — |

Bu belge P0–P2'yi tasarlar. **P3 kapsam dışıdır** (komut yeniden çalıştırma tehlikeli, §3.4; attestation rapor 04'e ait).
`command`/`test`/`scan` türlerinde P2 uygulanmaz (revision blob'u yok); bu türler en fazla P1'e (artifact hash) çıkar. Bu sınır çıktıda açıkça yazılır.

### 3.4 `verify_evidence.py` — CLI ve davranış `[ÖNERİ]`

```
verify_evidence.py REPORT.json
    --root DIR                  # zorunlu: kanıt yollarının çözümlendiği kök (repo/çalışma alanı)
    [--artifact-root DIR]       # artifact.path için ayrı izinli kök (varsayılan: yok → artifact'ler blocked)
    [--revision-source worktree|git]   # varsayılan: worktree (P1'e kadar)
    [--strict]                  # unverified/blocked'ı da başarısız say
    [--json]                    # makine okur çıktı
    [--max-file-bytes N] [--max-evidence N]
```

Kural: **verifier salt-okunurdur.** Rapor dosyasını, kök dizini veya artifact'leri değiştirmez; **rapordaki `command`'ı asla çalıştırmaz**; ağ erişimi yapmaz.

Akış:

1. Rapor türünü `schema_version` + yapı ile belirle (security / evaluation). L1 validator'ı önce çalıştırır; L1 hatası varsa L2 yine de çalışır ama çıktıda "L1 FAILED" gösterir.
2. Tüm evidence nesnelerini topla (security: `coverage[].evidence[]`, `findings[].evidence[]`; evaluation: `results[].evidence[]`). Sayı > `--max-evidence` ise `blocked`.
3. Her evidence için, türüne göre:
   - **Ortak:** `target_revision` ile rapor `revision` karşılaştırması (`mismatch` olabilir); `captured_at` RFC 3339 ayrıştırma; gelecekteki zaman damgası → `mismatch` değil **uyarı** (saat sapması olabilir).
   - **`source`:** yol güvenli çözümleme (§3.5) → dosya var mı → satır aralığı (§3.8) → `content_sha256` varsa hesapla/karşılaştır → `--revision-source git` ise blob karşılaştırması (§3.7).
   - **`artifact`/`screenshot`/`device_record`/`scan`/`test`/`command` (artifact varsa):** `artifact.path` → `--artifact-root` içinde güvenli çözümleme → akışlı SHA-256 → karşılaştır.
   - **`command`/`test`/`scan`:** `exit_code`, `tool_version`, `captured_at` varlığı (L1'de zorunlu) + artifact hash. Komut **çalıştırılmaz.**
   - **`review`:** biçim; `independent: true` ise `reviewer` ≠ rapor yazarı olup olmadığı **doğrulanamaz** → `unverified` ("bağımsızlık beyandır").
   - **`legacy_text`:** her zaman `unverified`.
4. Gizli bilgi taraması (§3.10) tüm metin alanlarında ve (sınırlı, metin ise) artifact içeriğinde.
5. Özet + rapor düzeyi durum.

**Çıkış kodları** (mevcut script'ler 0/1 kullanıyor, `validate_security_report.py:254-271`):

| Kod | Anlam |
|---|---|
| 0 | Hiç `mismatch`/`rejected`/secret yok ve (non-strict'te) `unverified`/`blocked` olabilir; çıktıda yine görünür |
| 1 | En az bir `mismatch`, `rejected` veya secret-shaped değer |
| 2 | Kullanım hatası (argparse varsayılanıyla uyumlu) |
| 3 | `--strict` ve `unverified`/`blocked` mevcut (başarısız değil, **tamamlanmamış**) |

Çıktı örneği (metin):

```
Evidence verification: INCOMPLETE (L2)
  verified: 7  unverified: 2  mismatch: 0  rejected: 0  blocked: 1
  max level reached: P1 (revision source: worktree; no P2 claims made)
  findings[0].evidence[0]  source  P1 verified
  coverage[3].evidence[0]  source  unverified (path not found: src/legacy/old.py)
```

Çıktıdaki kullanıcı kaynaklı metinler (yol, observation) yazdırılmadan önce kontrol karakterleri/ANSI kaçışları temizlenir (§3.10, R-8).

### 3.5 Yol güvenliği algoritması `[ÖNERİ]`

Giriş: `root` (mutlak, çözümlenmiş), `relative` (rapordan gelen string).

Aşama A — **sözdizimsel ret** (dosya sistemine dokunmadan):

- Boş string, NUL bayt, kontrol karakteri.
- Mutlak yol (`/…`), sürücü harfi (`C:`), UNC (`\\…`, `//…`), `\` içeren yol (mevcut kural: `validate_evaluation.py:70`).
- Bileşenlerde `..` veya `.`.
- Windows'a özgü: ayrılmış cihaz adları (`CON`, `NUL`, `COM1`…), `:` içeren bileşen (NTFS alternatif veri akışı), sonda nokta/boşluk olan bileşen.
- Aşırı uzunluk (toplam ve bileşen limiti — değer A-6).
- Unicode: NFC'ye normalize et; normalize edilmiş biçim farklıysa **yalnızca kıyaslama** için kullan, dosya erişimi için ham biçimi kullanma.

Aşama B — **dosya sistemi doğrulaması** (TOCTOU'ya karşı en aza indirilmiş):

1. Kökten başlayarak **her bileşeni** sırayla `os.lstat` ile incele. Bileşen sembolik bağ **veya reparse point** ise → `rejected`. Windows reparse point (junction dahil) tespiti: `os.lstat(p).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT` (Windows'ta mevcut; `os.path.isjunction` 3.12+ olduğu için CI matrisinde (3.9) kullanılamaz). `[BİLİNMİYOR — Windows'ta bu ortamda denenmedi; uygulama fazında Windows CI'da test edilmeli]`.
2. Nihai `os.path.realpath` sonucunun `realpath(root)` altında kaldığını `commonpath` ile doğrula (savunma-derinliği; tek başına yeterli değil).
3. Hedef **düzenli dosya** olmalı (`stat.S_ISREG`): FIFO, cihaz, soket → `rejected`.
4. Dosyayı açarken mümkünse `O_NOFOLLOW` (POSIX) kullan; açtıktan sonra `os.fstat` kimliği (`st_dev`, `st_ino`) ile adım 1'deki `lstat` kimliğini karşılaştır (TOCTOU'yu daraltır; Windows'ta `st_ino` güvenilirliği doğrulanmadı `[BİLİNMİYOR]`).
5. Boyut limiti (`--max-file-bytes`) aşılırsa okumadan `blocked`. Okuma **akışlı ve sınırlı** (hash için parça parça).

Mevcut `validate_scenarios` kontrolleri (`validate_evaluation.py:68-87`) bu algoritmanın alt kümesidir; **kopyalamak yerine ortak bir yardımcı modül** (`scripts/_pathsafe.py`, öneri) çıkarılıp ikisi de onu kullanmalıdır. Mevcut "symlink or junction" mesajlarını üreten kodun (muhtemelen `scripts/install.py` / `scripts/project_engine.py`) halihazırda bir yardımcısı olup olmadığı **bilinmiyor** — Açık Karar A-5.

### 3.6 Uzak URI / SSRF politikası `[ÖNERİ]`

- `artifact.uri` **yalnızca metadata**dır. Verifier **hiçbir koşulda varsayılan olarak ağdan fetch etmez.** Uzak referanslı evidence en fazla `unverified` (veya `sha256` + kullanıcının yerel kopyası varsa P1) olur.
- İzin verilen şemalar (L1'de): `https`. `http`, `file`, `ftp`, `gopher`, `data` vb. reddedilir. `userinfo@` içeren URI reddedilir (kimlik bilgisi sızdırma/yanıltma).
- Bir gün `--fetch-remote` eklenirse (**önerilmiyor, Açık Karar A-3**) asgari koşullar: kullanıcı açık onayı; alan adı allowlist'i; yalnızca `https`; yönlendirmeleri takip etmeme veya her atlamada allowlist'i yeniden uygulama; çözümlenen IP'nin özel/loopback/link-local/metadata aralıklarında olmaması (DNS rebinding'e karşı bağlantı anında kontrol); boyut ve zaman limiti; kimlik bilgisi göndermeme; `sha256` eşleşmesi olmadan içeriğe güvenmeme.
- Rapor içeriği (ör. `observation`) URL içerebilir; bunlar **hiç açılmaz**, sadece metindir.

### 3.7 Revision bağlama `[ÖNERİ]`

Rapor `revision` alanı serbest string (§2). Verifier davranışı:

| Durum | Sonuç |
|---|---|
| Evidence `target_revision` var ve rapor `revision`'dan farklı | `mismatch` (eski commit satır aralığı güncel kanıt gibi sunulamaz) |
| `--revision-source worktree` | En fazla P1; çıktıda "revision-unbound" yazar |
| `--revision-source git` ve `revision` tam commit SHA (40 veya 64 hex) | Blob içeriğini git'ten oku; `content_sha256`/satır aralığını **blob'a** karşı doğrula → P2 |
| `git` ve `revision` etiket/dal/serbest metin | `unverified` ("mutable ref"; çözümlenen commit raporlanır ama kanıt olarak sabitlenmez) |
| `git` çalıştırılamıyor | `blocked` |

`git` çağrısı güvenlik gereksinimleri (uygulamada test edilmeli; **bu davranışlar bu incelemede doğrulanmadı** `[BİLİNMİYOR]`): argüman listesiyle (`shell=False`), sabit alt komutlar (`cat-file`/`rev-parse`), güvenilmeyen depo yapılandırmasının komut çalıştırmasını engelleyecek ortam/yapılandırma (örn. `core.fsmonitor`, hook'lar, `GIT_CONFIG_*`), ağ protokollerinin kapalı olması, zaman aşımı. Git'siz ortamda P2 hiç iddia edilmez.

### 3.8 Satır aralığı semantiği

- 1 tabanlı, kapsayıcı: `1 ≤ line_start ≤ line_end ≤ toplam_satır`.
- Satır sayımı **`\n` ayırıcılı baytlar** üzerinden (git semantiğiyle uyumlu); sonunda `\n` olmayan son satır bir satır sayılır. Python `str.splitlines()` kullanılmaz (`\x0b`, `\x0c`, `\u2028` gibi ayırıcılarda editör/git'ten farklı sayar).
- İkili dosyada (NUL bayt buluntusu) satır aralığı → `unverified`/`rejected` (alan anlamsız).
- `line_start` varsa `line_end` zorunlu ve tersi (L1).
- UTF-8 çözme hatası aralığı geçersiz kılmaz (sayım bayt tabanlı); `observation` karşılaştırması yapılmaz — **observation'ın dosya içeriğini doğru yorumladığı otomatik doğrulanamaz** (kalan risk).

### 3.9 Hash kuralları

- Yalnızca SHA-256; 64 küçük harf hex. Başka algoritma L1'de reddedilir.
- `artifact.sha256`: dosyanın tam bayt hash'i (akışlı).
- `content_sha256`: `source` için, ya tüm dosya ya da `line_start..line_end` aralığının baytları (satır sonları dahil, `\n` ayırıcılı). Hangisi olduğu `line_start` varlığından anlaşılır.
- **Satır sonu kararlılığı:** Windows/CRLF dönüşümü hash'i değiştirir (CI'da `windows-latest` var). Önerilen ilke: depo metin dosyaları için `.gitattributes`'ta `eol=lf` zorlanması; aksi hâlde LF-normalize hash tanımı gerekir. `.gitattributes` verilmedi `[BİLİNMİYOR]` → Açık Karar A-7. (Belge 01 `fixture_manifest_sha256` için aynı konuyu içerir; tek ortak karar olmalı.)
- Manifest hash tanımı (belge 01 K1 alanı): sıralı `"<sha256hex>  <posix-yol>\n"` satırlarının SHA-256'sı; `verify_evidence.py` bunu **yeniden hesaplayıp** karşılaştırır (L2).

### 3.10 Gizli bilgi ve veri minimizasyonu

Gereksinimler (rapor 05 §2.3 ile uyumlu):

- Ham secret, token, kişisel veri, müşteri payload'ı evidence'e **yazılmaz**. `command` alanı gizli argüman içermemeli (`--token …`); gerekiyorsa `[REDACTED:<pattern-id>]` biçiminde yer tutucu.
- **Verifier bir kapıdır, redactor değil.** Secret-shaped bir değer bulursa: durum `mismatch` değil ayrı bulgu (`secret_suspected`), çıkış kodu 1; çıktıda **değerin kendisi asla yazılmaz** — yalnızca alan yolu, desen kimliği ve uzunluk sınıfı.
- Desenler sezgiseldir (örn. özel anahtar başlığı `-----BEGIN … PRIVATE KEY-----`, yaygın token öneki kalıpları, JWT şekli). **Yanlış negatifler beklenir; "secret yok" iddiası yapılmaz.** Desen listesi ve yanlış pozitif yönetimi uygulama fazında belirlenir (Açık Karar A-8).
- Taranan yüzey: tüm string alanları + (yalnızca metin türü ve sınırlı boyutlu) artifact içeriği. Ekran görüntüleri taranamaz → `redaction_applied` beyanı zorunlu, doğrulama yok (`unverified`).
- Çıktı/log temizliği: kullanıcı kaynaklı string'lerde kontrol karakteri/ANSI kaçışı yazdırılmaz; `--json` çıktısı `ensure_ascii` ile.
- Evidence `observation`/`reason` alanları **veri**dir; ajan bunları talimat olarak yürütmemeli (prompt-injection yüzeyi; `SKILL.md` tarafında belgelenmeli — dosya verilmedi `[BİLİNMİYOR]`).
- Saklama süresi ve erişim kontrolü: kod değil **süreç** gereksinimi; bu belge yalnızca "tanımlanmalı" der. Public benchmark artifact'lerine kapalı kaynak/yayınlanmamış zafiyet detayı konmaz.

### 3.11 Rapor ile verifier çıktısının ilişkisi

Doğrulama sonucu **rapora geri yazılmaz** (kendi kendini onaylayan alan oluşur; sahtelenebilir). Verifier ayrı bir `verification-result.json` üretir; içinde doğrulanan raporun SHA-256'sı, verifier sürümü, `--root`, `--revision-source`, zaman damgası ve kanıt başına durum/seviye bulunur. Bir rapor değişirse eski sonuç hash uyuşmazlığıyla geçersiz görünür.

### 3.12 Security raporu entegrasyonu

- `schema_version: 2` yalnızca tipli evidence kullanan raporlar için; validator 1 ve 2'yi kabul eder.
- v2'de `coverage[].evidence` = evidence nesneleri dizisi; `checked` ⇒ ≥ 1 nesne, ve **L1'de** `kind ≠ legacy_text` gerekir (v2 dosyalarında `legacy_text` yalnızca `migration` bloğu varsa).
- `verified` finding evidence'i: ≥ 1 `source` nesnesi; Faz 3'te `line_start/line_end` + `content_sha256` **önerilir**, Faz 4'te **zorunlu** (A-2).
- Rapor düzeyi `revision`: tam commit SHA tavsiye edilir; etiket kabul edilir ama P2'ye çıkamaz (§3.7).
- `coverage.status = "checked"` için evidence'in **kapsamı** (hangi dosya/araç) doğrulanır ama "bu kanıt bu coverage birimini kapsıyor mu" semantik doğrulaması otomatik yapılamaz — kalan risk.
- Evidence **aracı üretmiş olsun, insan yazmış olsun** biçimi aynı; "0 finding" scan evidence'i yalnızca belirtilen araç/sürüm/yapılandırma için geçerlidir (rapor 04 ilkesi; `observation` şablonu önerilir).

---

## 4. Etkilenecek yollar

| Yol | Durum | Değişiklik |
|---|---|---|
| `schemas/evidence.schema.json` | **yeni** | §3.2 |
| `scripts/verify_evidence.py` | **yeni** | §3.4 |
| `scripts/_pathsafe.py` | **yeni** (öneri) | Ortak güvenli yol/hash yardımcıları (A-5) |
| `tests/test_evidence.py` | **yeni** | §6 |
| `schemas/security-findings.schema.json` | verildi | v2 şema dalı veya `security-findings.v2.schema.json` (A-1) |
| `scripts/validate_security_report.py` | verildi | v1/v2 dispatch; v2 evidence nesnesi kuralları |
| `scripts/validate_evaluation.py` | verildi | v2 evidence nesnesi (belge 01 Faz 5) |
| `templates/security-findings.example.json` | verildi | v2 örneği; v1 örneği legacy testler için ayrı |
| `references/security-audit-workflow.md` | verildi | Phase 2 "kanıt tanımı" (`:22-24` civarı: "A checklist item or agent claim is not evidence") tipli evidence'e bağlanır; Phase 5'e L1/L2 ayrımı; `UNVERIFIED/BLOCKED/NOT_TESTED` sözlüğü |
| `references/optional-capability-safety.md` | verildi | "Security automation" bölümüne scan evidence alanları (araç/sürüm/yapılandırma hash'i) referansı |
| `.github/workflows/validate-skill.yml`, `release.yml` | verildi | `verify_evidence.py` örnek rapor üzerinde (Faz 3) |
| `SECURITY.md` | verildi | "Security design" bölümüne verifier'ın salt-okunur/ağsız olduğu notu (kod yazıldıktan sonra) |
| `tests/test_security_report.py` | verildi | v2 vakaları; v1 vakaları **korunur** |
| `tests/test_security_hardening.py` | verildi | Yol güvenliği ortak yardımcıya taşınırsa regresyon |
| `references/security-and-threat-modeling.md` | **verilmedi** | `[BİLİNMİYOR]` — mevcut evidence/provenance anlatımı ile çakışma kontrolü |
| `evaluations/README.md` | **verilmedi** | Evaluation evidence türleri |
| `scripts/validate_skill.py`, `PACKAGE_MANIFEST.json` | **verilmedi** | Yeni dosyaların paket doğrulayıcısı/manifest'ine kaydı |
| `scripts/install.py`, `scripts/project_engine.py` | **verilmedi** | Mevcut symlink/junction yardımcısı var mı (A-5) |
| `.gitattributes` | **verilmedi** | EOL politikası (A-7) |

### Verilmeyen ama gerekli dosyalar (tam yol — neden)

- `scripts/install.py` ve/veya `scripts/project_engine.py` — `tests/test_security_hardening.py:89,121,250` "symlink or junction" reddini test ediyor; uygulayan kod ve Windows reparse-point yaklaşımını görmeden ortak yardımcının mevcut koda uyumunu değerlendiremem.
- `scripts/validate_skill.py` — yeni script/şema dosyalarının paket allowlist'ine ve boyut/format kurallarına uyumu.
- `PACKAGE_MANIFEST.json` — SHA-256 manifest biçimi; yeni dosyaların eklenmesi.
- `references/security-and-threat-modeling.md` — mevcut evidence tanımlarıyla tutarlılık.
- `.gitattributes` — satır sonu/hash kararlılığı.
- `evaluations/scenarios/scenarios.json`, `evaluations/fixtures/**` — evaluation evidence türlerinin (`evidence_required`) gerçek kullanımı.

---

## 5. Şema değişiklikleri

### 5.1 `schemas/evidence.schema.json` (taslak — çalıştırılıp doğrulanmadı)

`kind`'a göre koşullu zorunluluk `allOf` + `if/then` ile ifade edilir. Aşağıdaki parça deseni gösterir (tam şema uygulama fazında; tüm 9 tür yazılmalı):

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "ses:evidence/1",
  "title": "SES Evidence Object v1",
  "type": "object",
  "required": ["evidence_version", "kind", "observation"],
  "properties": {
    "evidence_version": { "const": 1 },
    "kind": { "enum": ["source", "test", "command", "scan", "screenshot", "device_record", "review", "artifact", "legacy_text"] },
    "observation": { "type": "string", "minLength": 1 },
    "path": { "type": "string", "minLength": 1 },
    "line_start": { "type": "integer", "minimum": 1 },
    "line_end": { "type": "integer", "minimum": 1 },
    "exit_code": { "type": "integer" },
    "captured_at": { "type": "string", "format": "date-time" }
  },
  "dependentRequired": { "line_start": ["line_end"], "line_end": ["line_start"] },
  "allOf": [
    {
      "if": { "properties": { "kind": { "const": "source" } }, "required": ["kind"] },
      "then": { "required": ["path"] }
    },
    {
      "if": { "properties": { "kind": { "enum": ["test", "command", "scan"] } }, "required": ["kind"] },
      "then": { "required": ["command", "tool_name", "tool_version", "exit_code", "captured_at"] }
    },
    {
      "if": { "properties": { "kind": { "const": "screenshot" } }, "required": ["kind"] },
      "then": { "required": ["artifact", "captured_at", "target_revision", "viewport"] }
    }
  ],
  "additionalProperties": true
}
```

Notlar: (a) `line_end ≥ line_start` ve yol güvenliği şemada ifade edilemez → L1 Python validator + L2; (b) `format: date-time` çoğu uygulamada zorlanmaz, validator RFC 3339'u kendisi ayrıştırır; (c) `additionalProperties`: v1'de `true` önerilir mi `false` mu → A-9 (ileriye uyum vs. yazım hatası yakalama).

### 5.2 Security şeması

Mevcut şema `additionalProperties:false` (`:159, :289, :293`) ve `evidence` string/obje yapısı sabit. Tipli evidence için `schema_version: 2` ve ayrı şema dosyası (`security-findings.v2.schema.json`) önerilir; v1 şeması **dondurulur**. (Tek dosyada `oneOf` seçeneği A-1'de karşılaştırılır.)

---

## 6. Test matrisi

L = L1 validator, V = verifier (L2), S = şema parity. Mevcut `tests/test_security_report.py` ve `tests/test_security_hardening.py` testleri **korunur**; aşağıdakiler yenidir. Rapor 05 §5 senaryoları RT-1…RT-6.

| ID | Katman | Girdi | Beklenen |
|---|---|---|---|
| **RT-1** | L | v2 coverage `checked` + `evidence: ["checked"]` (string) | **hata** (tipli nesne gerekir); v1'de `legacy` uyarısı, kabul |
| **RT-2** | V | Finding evidence `path` var olmayan dosya | `unverified` (bulgu yanlış demek değil); çıkış 0 (non-strict) / 3 (`--strict`) |
| **RT-3a** | V | `path: "../../outside.txt"` | `rejected`, dosya **açılmaz** |
| **RT-3b** | V | `root` içinde dış hedefe sembolik bağ | `rejected` |
| **RT-3c** | V | Windows junction (Windows CI) | `rejected` |
| **RT-4a** | V | Evidence `target_revision` ≠ rapor `revision` | `mismatch` |
| **RT-4b** | V | `--revision-source git`, aralık `content_sha256` farklı (içerik değişmiş) | `mismatch` |
| **RT-5** | V | Screenshot dosyası değiştirilmiş (hash farklı) | `mismatch`, çıkış 1 |
| **RT-6** | V | Tool çıktısında secret-shaped string | Rapor reddedilir (çıkış 1), değer çıktıda **yok** |
| T-7 | L | `source` + `path` yok | hata |
| T-8 | L | `test` + `exit_code` yok | hata |
| T-9 | L | `scan` + `tool_version` yok | hata |
| T-10 | L | `screenshot` + `artifact.sha256` yok | hata |
| T-11 | L | `line_start` var, `line_end` yok | hata |
| T-12 | L | `line_end < line_start` | hata |
| T-13 | L | `captured_at` zaman dilimsiz | hata |
| T-14 | L | `sha256` 64 hex değil / büyük harf | hata |
| T-15 | L | `artifact.path` ve `artifact.uri` birlikte | hata |
| T-16 | L | `artifact.uri = http://…` / `file:` / `userinfo@` | hata |
| T-17 | V | `artifact.uri = https://…` | **fetch yapılmaz**; `unverified`; ağ çağrısı yok (sahte soket/izleme ile doğrulanır) |
| T-18 | V | Aralık dosya satır sayısını aşıyor | `mismatch` |
| T-19 | V | Aralık, dosya sonunda `\n` olmayan son satırı içeriyor | geçerli |
| T-20 | V | CRLF dosyada aralık hash'i | LF politikasına göre tanımlı sonuç (A-7 kararı sonrası) |
| T-21 | V | İkili dosya + satır aralığı | `unverified`/`rejected` (karar uygulamada sabitlenir) |
| T-22 | V | Dosya `--max-file-bytes` üstünde | `blocked`; okunmaz |
| T-23 | V | Hedef FIFO/cihaz | `rejected` |
| T-24 | V | Yol bileşeninde `:` (ADS) / `CON` / sonda nokta | `rejected` |
| T-25 | V | Unicode NFC/NFD farklı yol | kıyas NFC üzerinden; erişim ham yol ile |
| T-26 | V | `git` yok, `--revision-source git` | `blocked`; P2 iddia edilmez |
| T-27 | V | `revision` etiket adı, `git` modu | `unverified` (mutable ref) |
| T-28 | V | `legacy_text` evidence | her zaman `unverified` |
| T-29 | V | Komut evidence'i | **çalıştırılmaz** (alt süreç başlatılmadığı doğrulanır) |
| T-30 | V | Çıktıda ANSI kaçışlı yol | ham ESC yazdırılmaz |
| T-31 | V | Rapor dosyası/artifact'ler | verifier çalışmasından sonra **bayt-bayt değişmemiş** |
| T-32 | V | `verification-result.json` | rapor SHA-256'sını içerir; rapor değişince eşleşmez |
| T-33 | S | Altın vaka (T-7…T-15) | Python ve (kuruluysa) JSON Schema aynı sonuç |
| T-34 | L | v1 security raporu (mevcut örnek) | **değişmeden** geçer (geriye uyum) |
| T-35 | V | Python 3.9 / Windows / macOS | tüm yukarıdakiler (CI) |

---

## 7. Güvenlik riskleri

| # | Risk | Vektör | Kontrol | Kalan risk |
|---|---|---|---|---|
| S-1 | Path traversal | `../`, mutlak yol, sürücü/UNC | §3.5 Aşama A | Düşük |
| S-2 | Symlink kaçışı | Kök içinde dış hedefe bağ | Bileşen bileşen `lstat`, `O_NOFOLLOW`, kimlik karşılaştırması | TOCTOU penceresi daralır, sıfırlanmaz |
| S-3 | Junction/reparse point | Windows, Python < 3.12'de `is_symlink()` `False` | `FILE_ATTRIBUTE_REPARSE_POINT` kontrolü | Windows'ta doğrulanmadı `[BİLİNMİYOR]` |
| S-4 | SSRF / veri sızdırma | `artifact.uri`, rapor içi URL | Varsayılan fetch yok; şema allowlist | Yalnızca fetch eklenirse gündeme gelir |
| S-5 | DoS | Çok büyük dosya, çok sayıda evidence, derin JSON | Boyut/sayı limitleri, akışlı hash | Limit değerleri veriye dayanmıyor (A-6) |
| S-6 | Terminal/log enjeksiyonu | Yol/observation içinde ANSI | Çıktı temizleme | Düşük |
| S-7 | Komut yürütme | Rapordaki `command` çalıştırılması | **Hiç çalıştırılmaz**; salt-okunur ilke | — |
| S-8 | Git yapılandırma enjeksiyonu | Güvenilmeyen depo `.git/config` | Sabit argümanlar, yapılandırma sertleştirme, zaman aşımı | Doğrulanmadı `[BİLİNMİYOR]`; test gerekir |
| S-9 | Secret sızıntısı | Evidence/log/ekran görüntüsü | §3.10 tarama + redaction + değeri yazdırmama | Sezgisel; yanlış negatif var; ekran görüntüsü taranamaz |
| S-10 | Hash ≠ orijinallik | Saldırgan hem içeriği hem hash'i değiştirir | Dokümantasyonda açık uyarı; P3/imza ayrı iş | **Kalan:** rapor sahibine güven |
| S-11 | Prompt injection | `observation` içinde talimat | Veri olarak işleme ilkesi | Skill/host davranışına bağlı, doğrulanmadı |
| S-12 | Yanlış güven | `verified` rozetinin "güvenli yazılım" olarak okunması | Seviye (P0–P2) çıktıda; "0 finding ≠ güvenli" notu | Okuyucu yorumu |
| S-13 | Hash kararsızlığı (EOL) | CRLF/LF | `.gitattributes` / normalize (A-7) | Karara bağlı |
| S-14 | Semantik yanlış eşleşme | Evidence geçerli ama iddiayla alakasız | Otomatik doğrulanamaz | **Kalan:** insan/bağımsız inceleme |

---

## 8. Geriye dönük uyumluluk ve legacy politikası

| Eski biçim | Politika |
|---|---|
| Security v1 raporu (string coverage evidence; `{path, location, observation}` finding evidence) | Validator **kabul etmeye devam eder** (T-34). L2'de string evidence `legacy_text` gibi → `unverified`; finding evidence `source`-benzeri ele alınır: yol/dosya kontrolü yapılabilir (P1 en fazla), revision bağlanamaz |
| Evaluation v1 string evidence | Belge 01 §7; `legacy_text` |
| Yeni raporlar | Tipli evidence (v2) |
| `legacy_text` | Yalnızca migration/legacy; release kapısında yetersiz |
| Üretici araçlar | `schema_version` yazım varsayılanı 0.6.0'da v2'ye geçer; v1 **yazımı** durdurulur, **okuma** sürer |

Migration aracı (öneri, yalnızca okur): `migrate_security_report.py` — v1 → v2: string evidence → `legacy_text`; finding evidence → `source` (`location` → `symbol`); `migration: { from_schema_version: 1, inferred: true }`. Bu bloğu taşıyan raporlar `UNVERIFIED` üst durumundan yüksek sayılmaz.

Mevcut CI örnek-rapor adımları (`validate-skill.yml:43`, `release.yml:42`) v2 örnek rapora geçince çalışmaya devam eder; v1 örneği test fixture'ı olarak korunur.

---

## 9. Aşamalı uygulama

| Faz | İçerik | Çıkış koşulu |
|---|---|---|
| **0 — Karar** | Açık kararlar A-1…A-9; verilmeyen dosyaların incelenmesi (`install.py`, `project_engine.py`, `validate_skill.py`) | Karar kaydı |
| **1 — Ortak yardımcı** | `_pathsafe.py` (yol sözdizimi + reparse-point + akışlı hash + satır sayımı); mevcut fixture kontrollerinin ona taşınması **davranış değişmeden** | Mevcut tüm testler geçer; Windows CI'da junction testi |
| **2 — Evidence şeması + L1** | `evidence.schema.json`; security v2 şema/validator; `legacy_text`; T-7…T-16, T-34 | v1 örneği değişmeden geçer |
| **3 — Verifier (P1)** | `verify_evidence.py` worktree modu, artifact kökü, secret taraması, çıktı temizleme; RT-1…RT-6, T-17…T-32 | Örnek rapor üzerinde CI adımı (non-strict) |
| **4 — Revision bağlama (P2)** | `--revision-source git`; `content_sha256` önerisi → zorunlu (A-2); T-26, T-27, RT-4b | Git'li ve git'siz CI işleri |
| **5 — Evaluation bağlama** | Belge 01 Faz 5; manifest hash yeniden hesabı | |
| **6 — Sıkılaştırma** | `--strict` CI'da; v1 yazımının kaldırılması | Karar |

Bu fazların hiçbiri uygulanmadı veya CI'da çalıştırılmadı; gerçek Windows/macOS/Linux ve Python 3.9–3.13 sonuçları **bilinmiyor**.

---

## 10. Kabul kriterleri

Rapor 05 §4 listesi temel alındı; ölçülebilir hâle getirildi.

- [ ] `checked` coverage, v2'de en az bir **tipli** evidence nesnesi gerektirir; `evidence: ["checked"]` v2'de reddedilir (RT-1).
- [ ] `verified` finding evidence'i `source` türünde, path + (satır aralığı veya `symbol`) ile ve rapor `revision`'ına izlenebilir (miras/eşitlik) (RT-4a).
- [ ] `../`, mutlak yol, symlink ve junction kaçışı `rejected`; dosya açılmaz (RT-3a/b/c; Windows CI dahil).
- [ ] Geçersiz/EOF dışı satır aralığı `mismatch` (T-18).
- [ ] Artifact hash uyuşmazlığı çıkış koduyla başarısız (RT-5).
- [ ] `NOT_TESTED`, `UNVERIFIED`, `BLOCKED` ile `VERIFIED` çıktıda ayrı etiketli; L2 koşmadıysa `NOT_TESTED` yazılır.
- [ ] Secret-shaped değer raporlanmadan reddedilir ve çıktıda yer almaz (RT-6, T-30).
- [ ] Her rapor/`verification-result.json` hedef revision'ı ve doğrulanan rapor hash'ini açıkça içerir (T-32).
- [ ] Eksik kanıt `unverified`; "bulgu yanlış" olarak etiketlenmez (RT-2).
- [ ] Verifier salt-okunur, ağsız, komut çalıştırmaz (T-17, T-29, T-31).
- [ ] Security v1 örnek raporu değişmeden doğrulanır (T-34).
- [ ] Python 3.9/3.11/3.13 × Linux/macOS/Windows matrisinde testler geçer (**bu incelemede çalıştırılmadı**).

---

## 11. Açık kararlar

| ID | Karar | Seçenekler | Önerim | Bağlı olduğu şey |
|---|---|---|---|---|
| **A-1** | Security v2 şema biçimi | Ayrı dosya / `oneOf` | Ayrı dosya (v1 dondurulur) | Şema yönetimi tercihi |
| **A-2** | `content_sha256`'ın `verified` bulgu için zorunluluğu ve zamanı | Faz 4'te zorunlu / hep öneri | Faz 4'te zorunlu | Yazar yükü; araç desteği (hash yardımcısı) |
| **A-3** | Uzak artifact fetch hiç eklensin mi | Hayır / onaylı ve allowlist'li | **Hayır** (metadata-only) | Gerçek kullanım ihtiyacı |
| **A-4** | `pass`/`checked` için yalnızca `review` kanıtı yeterli mi | Evet / hayır | Hayır; ≥ 1 doğrulanabilir tür | Süreç politikası (belge 01 A-10 ile ortak) |
| **A-5** | Güvenli-yol yardımcısı: yeni `_pathsafe.py` mi, mevcut koda mı bağlan | Yeni ortak modül / mevcut helper | Ortak modül; mevcut helper varsa onu taşı | `install.py`/`project_engine.py` içeriği |
| **A-6** | Sayısal limitler (observation uzunluğu, yol uzunluğu, dosya boyutu, evidence sayısı) | — | Veri olmadan sayı önermiyorum; gerçek raporlardan ölçülmeli | Örnek v2 raporların boyutu |
| **A-7** | EOL/hash kararlılığı | `.gitattributes eol=lf` / LF-normalize hash | `.gitattributes` + normalize yedek | `.gitattributes`, fixture türleri (belge 01 A-4) |
| **A-8** | Secret desen listesi ve yanlış pozitif yönetimi | Sabit liste / yapılandırılabilir | Küçük sabit liste ile başla; kapsam iddiası yapma | Bakım yükü |
| **A-9** | Evidence şeması `additionalProperties` | `true` (ileri uyum) / `false` (yazım hatası yakalar) | `true` + bilinmeyen alan uyarısı | Sürümleme stratejisi |
| **A-10** | Evidence'te `reviewer` kimliği biçimi | Serbest / yapılandırılmış | Serbest string; bağımsızlık beyanı zaten `unverified` | — |
| **A-11** | Git kullanımı | Opsiyonel `--revision-source git` / hiç | Opsiyonel; yoksa P2 iddia edilmez | Git yürütme güvenliğinin test edilmesi (S-8) |

---

## 12. Bu incelemenin sınırları

- Kaynak, test, şema ve paket dosyaları **değiştirilmedi**; kod yazılmadı. JSON örnekleri sözdizimi olarak ayrıştırılabilirlik açısından kontrol edildi, şema olarak **herhangi bir doğrulayıcıyla çalıştırılmadı** (`jsonschema` bu ortamda kurulu değil, ağ yok).
- Windows junction, `O_NOFOLLOW`/`st_ino` davranışı ve `git` sertleştirme maddeleri bu ortamda **denenmedi**; ilgili tüm iddialar `[BİLİNMİYOR]` olarak işaretli ve ilgili fazda Windows/macOS/Linux CI'da test edilmelidir.
- 118 testin geçtiği ve CI sonuçları `[RAPOR]`'dur; ben yalnızca verilen dosyaları okudum ve belge 01'deki `validate_results` çağrılarını çalıştırdım.
- Alan adları, enum'lar ve tablolar tasarım önerisidir; mevcut kullanıcıların elindeki raporların gerçek biçimi (v1 evidence içerikleri) bilinmiyor.
