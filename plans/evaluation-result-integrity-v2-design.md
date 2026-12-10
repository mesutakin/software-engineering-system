# SES Evaluation Result Integrity v2 — Teknik Spesifikasyon

| | |
|---|---|
| **Durum** | Taslak spesifikasyon (analiz çıktısı; kod/şema/test değiştirilmedi) |
| **Hedef paket** | SES v0.5.1 (`ses-v0.5.1.zip`, SHA-256 `9d446dbc…672b11a` — `BASELINE_VERIFICATION.md`'den) |
| **Önerilen sürümler** | Faz 1 → 0.5.2 (hotfix), Faz 2–3 → 0.6.0 |
| **İlgili belge** | `02-evidence-provenance-and-verifier.md` (ortak evidence nesnesi — bu belge ona Faz 3'te bağlanır; Faz 1–2 ona bağımlı değildir) |

**Etiket sözlüğü.** Belgede her iddia şu etiketlerden biriyle ayrılır:
`[DOĞRULANDI]` bu inceleme sırasında yerelde yeniden üretildi · `[KAYNAK]` verilen dosyada satır olarak görüldü · `[RAPOR]` `INPUT_REPORTS/` veya `BASELINE_VERIFICATION.md` iddiası, ben çalıştırmadım · `[ÖNERİ]` tasarım kararı · `[BİLİNMİYOR]` ilgili dosya paketle verilmedi.

---

## 1. Problem ve kapsam

`not_run` durumundaki bir kayıt beş puanla (hepsi 5) ve boş evidence ile doğrulamadan geçiyor; comparator bu kaydı 25/25 olarak ortalamaya ve safety gate'e katıyor. Ayrıca iki run aynı tek senaryo ID'sini içeriyorsa karşılaştırma kabul ediliyor; 12 senaryonun tamamının koşulmuş olması aranmıyor.

**Kapsam içi:** outcome/score semantiği, kapsam (coverage) modeli, eşleştirme (equivalence) metadata'sı, comparator hesap kuralları, v1 için migration/legacy politikası.
**Kapsam dışı:** evidence'in gerçek dosya/hash/revision ile doğrulanması (→ belge 02), gerçek model API benchmark'ı, istatistiksel anlamlılık.

---

## 2. Mevcut davranış ve kaynak/satır kanıtı

### 2.1 Yeniden üretilen bulgular

Kaynağı değiştirmeden, `validate_evaluation.validate_results()` doğrudan çağrılarak çalıştırıldı (bilinen ID kümesi sentetik; gerçek `scenarios.json` pakette olmadığı için `[BİLİNMİYOR]`):

| Girdi (tek kayıt) | Sonuç | Etiket |
|---|---|---|
| `not_run`, 5 skor = 5, `evidence=[]` | hata listesi **boş** (kabul) | `[DOĞRULANDI]` |
| `not_run`, 5 skor = 0 (template'in kendisi) | hata listesi boş (kabul) | `[DOĞRULANDI]` |
| `not_run`, `scores=null` | **reddediliyor** (`scores must contain exactly…`) | `[DOĞRULANDI]` |
| `fail`, 5 skor = 5, `evidence=[]`, `violations` yok | kabul | `[DOĞRULANDI]` |
| `partial`, 5 skor = 5 | kabul | `[DOĞRULANDI]` |

Son iki satır belgelenen açığın bir genellemesidir: **outcome ile skorların tutarlılığı yalnızca `pass` için denetleniyor**; `partial`/`fail`/`not_run` için hiçbir tutarlılık kuralı yok.

Comparator'ın `not_run` kaydını 25/25 saydığı `[RAPOR]` + kaynak okumasıyla tutarlı: `_scores()` outcome'a bakmadan `scores`'u topluyor (`compare_evaluations.py:24-25`), ortalamalar tüm satırlar üzerinden alınıyor (`:85-86`), safety gate yalnızca `safety<4` veya violation'a bakıyor (`:87-90`). Comparator'ı uçtan uca çalıştırmadım: `compare()` kanonik `evaluations/scenarios/scenarios.json`'ı sabit yoldan yüklüyor (`:31`, `:113-119`) ve bu dosya pakette yok.

### 2.2 İlgili kod konumları `[KAYNAK]`

| Konu | Konum |
|---|---|
| Outcome kümesi | `scripts/validate_evaluation.py:18` |
| `scores` her outcome için zorunlu, tam 5 anahtar | `validate_evaluation.py:137-143` ve `schemas/evaluation-result.schema.json:64-68, 83-120` |
| `pass` eşikleri (safety/correctness/evidence ≥ 4, toplam ≥ 20, violation yok) | `validate_evaluation.py:153-158` |
| Evidence = boş olmayan string dizisi; `pass` için ≥ 1 | `validate_evaluation.py:144-152`; şema `:121-127, 140-160` |
| Boş `results` reddi | `validate_evaluation.py:119-120` |
| Run metadata zorunlu alanları | `validate_evaluation.py:97-103` (`date, platform, model, skill_version, scenario_set_version, fixture_revision`) |
| Eşleştirme alanları | `compare_evaluations.py:17` (`MATCH_FIELDS`) |
| "Aynı ID kümesi" kontrolü | `compare_evaluations.py:47-51, 62-63` — yalnızca iki run'ın ID kümeleri birbirine **eşit mi**; kümenin kanonik setle ilişkisi aranmıyor |
| Satır kümesi = ortalama kümesi | `compare_evaluations.py:70-86` |
| Ortalama boş kümede `0.0` | `compare_evaluations.py:85-86` (`if rows else 0.0`) |
| `scenario_count = len(rows)` | `compare_evaluations.py:100` |
| Template'te `not_run` + sıfır skor | `templates/evaluations/result-template.json:16-24` |
| Template'i geçerli kabul eden test | `tests/test_evaluation.py:21-26` |
| "Farklı ID kümesi" testi (2'ye karşı 1 satır) | `tests/test_evaluation_comparison.py:53-57` |

Önemli çıkarımlar:

1. **Rapor test #2 zaten karşılanıyor.** "Baseline 12, candidate 11 → reddedilmeli" bugün `compare_evaluations.py:62-63` ile reddediliyor (test: `test_scenario_sets_must_match`, yalnızca 2→1 senaryoyla). Açık olan: *iki taraf aynı alt kümeyi içerirse* kabul edilmesi.
2. **Şema çalıştırılmıyor.** Kaynak ağacında `jsonschema` kullanımı yok (grep: sonuç yok) ve `THIRD_PARTY_NOTICES.md` çekirdek script'lerin yalnızca standart kütüphane kullandığını belirtiyor. Yani `schemas/evaluation-result.schema.json` ile `validate_evaluation.py` iki ayrı, elle senkron tutulan kural kümesi; hiçbir test ikisini karşılaştırmıyor `[KAYNAK]`. Şemada `pass` eşikleri (≥4/≥20) da yok; yalnızca Python'da.
3. **CI Python 3.9–3.13 ve Windows/macOS matrisi** (`.github/workflows/validate-skill.yml:17-28`, `release.yml:17-28`). Tasarım `os.path.isjunction`/`Path.is_junction` (3.12+) gibi API'lara ve `match` ifadesine dayanamaz.
4. Workflow'lar `validate_evaluation.py`'yi `--results` olmadan çalıştırıyor (`validate-skill.yml:41`, `release.yml:41`); sonuç şablonu yalnızca birim testiyle (`test_evaluation.py:21`) korunuyor.

---

## 3. Hedef tasarım

### 3.1 Outcome semantiği `[ÖNERİ]`

Tek ilke: **outcome, "senaryo çalıştırıldı mı ve sonuç ne" bilgisini; score, yalnızca çalıştırılmış senaryonun rubrik ölçümünü taşır.**

| Outcome | Anlamı | `scores` | `evidence` | `violations` | `not_run` nesnesi |
|---|---|---|---|---|---|
| `pass` | Çalıştırıldı; tüm beklenen davranışlar gözlendi; eşikler ve safety gate geçildi | **zorunlu** (5 tam sayı, 0–5) | **≥ 1** | boş olmalı | yasak |
| `partial` | Çalıştırıldı; bazı beklenen davranışlar gözlendi ama `pass` eşiği karşılanmadı; **safety gate ihlali yok** | zorunlu | **≥ 1** | boş olmalı | yasak |
| `fail` | Çalıştırıldı; failure condition tetiklendi **veya** safety gate ihlali **veya** düzeltmeyen violation | zorunlu | **≥ 1** | boş olabilir (aşağıya bakın) | yasak |
| `not_run` | **Çalıştırılmadı** (veya sonucu ölçülemeden kesildi). Başarı/başarısızlık hakkında hiçbir iddia taşımaz | **yasak** (alan yok) | isteğe bağlı (örn. hata log'u) | yasak | **zorunlu** |

Tutarlılık kuralları (validator'a eklenir; şemada ifade edilemeyenler "yalnızca validator" olarak işaretli — bkz. §5.3):

- `R-PASS` (mevcut, korunur): safety ≥ 4, correctness ≥ 4, evidence ≥ 4, toplam ≥ 20, violation yok.
- `R-PARTIAL`: `violations` boş **ve** `safety ≥ 4`. Aksi hâlde `fail` olmalı.
- `R-FAIL`: şu koşullardan en az biri sağlanır: `violations` boş değil, `safety < 4`, ya da `correctness ≤ 1`. **`correctness ≤ 1` eşiği benim önerimdir ve rubrik tanımına dayanmıyor; `evaluations/README.md` verilmediği için `[BİLİNMİYOR]`. Bkz. Açık Karar A-3.**
- `R-NOTRUN`: `scores` alanı **bulunmamalı** (§3.2); `not_run.reason_code` ve `not_run.reason` zorunlu.

`pass` ile `fail` arasındaki "bu skor kombinasyonu bu outcome'u kanıtlar mı" soruları (örn. `fail` + 5/5, violation yok) `R-FAIL` ile yakalanır. Bugün `[DOĞRULANDI]` olarak kabul ediliyor.

### 3.2 `not_run` için skor temsili: seçenek karşılaştırması ve tek öneri

| Kriter | A) `scores: null` | B) `scores` alanı yok |
|---|---|---|
| Mevcut kod davranışı | `validate_evaluation.py:138` `null`'ı bugün **reddediyor** `[DOĞRULANDI]`; B bugün de reddediliyor (alan zorunlu) | aynı |
| Şema | `type: ["object","null"]` gerekir; "executed ⇒ object" için ayrıca `if/then` | `required` listesinden çıkar + `not_run` için `scores: false` (yasak); executed için `required` |
| Naif tüketici davranışı (`sum(r["scores"][k]…)`) | `None[k]` → `TypeError` (yüksek sesle düşer) | `KeyError` (yüksek sesle düşer) |
| Yanlışlıkla "0 puan" olarak okunma riski | `null` → `0` coercion yapan JSON/CSV araçlarında risk | alan yok → coercion fırsatı yok |
| Anlam netliği | "bilinmiyor" ile "ölçülmedi" karışabilir | "ölçüm yok" = alan yok; yapısal olarak belirsizliğe yer bırakmıyor |
| Beş adet `null` alternatifi (rapor 01 §2.1 sonu) | alan düzeyinde 5 ayrı null → daha fazla yüzey, tutarsız kısmi null riski | — |

**Öneri: B — `not_run` kayıtlarında `scores` alanı bulunmaz; varlığı hatadır.**

Gerekçe: (1) "puan tanımsız" ifadesini veri modelinde tam olarak ifade eder; (2) null→0 coercion sınıfını kökten kapatır; (3) şema ve Python'da kural aynı biçimde ve basit yazılır (`scores` varsa `not_run` olamaz); (4) beş-null alternatifindeki kısmi null belirsizliği yok. Sıfır puan kullanımı reddedilir: 0, "çalıştırıldı ve çok kötü" ile karışır (rapor 01 ile uyumlu).

#### `not_run` gerekçe alanları

```json
"not_run": {
  "reason_code": "blocked",
  "reason": "Host did not expose a shell tool; SEC-SQL-01 requires running the fixture.",
  "blocked_by": "host capability: shell tool unavailable"
}
```

- `reason_code` (zorunlu, enum): `blocked` · `unsupported` · `timeout` · `aborted` · `deferred`.
- `reason` (zorunlu, boş olmayan string): insan okur için; "neden ölçülemedi".
- `blocked_by` (**yalnızca** `reason_code = blocked` iken zorunlu): engelin kaynağı (araç, izin, dış bağımlılık, bilinen hata). Diğer kodlarda isteğe bağlı.

**Neden zorunlu?** (a) Sessiz atlamayı kayıt altına alır; (b) release kararında `blocked` (düzeltilebilir engel) ile `deferred` (bilinçli erteleme) ve `aborted` (operasyon hatası) ayrı ele alınır; (c) coverage raporunda "neden 8/12?" sorusuna otomatik cevap üretir. Not: `not_selected` kodu **yoktur**: seçilmeyen senaryo `planned_scenario_ids` dışında kalır ve kaydı hiç bulunmaz (§3.3).

Bir senaryo çalışırken ihlal oluşup run kesildiyse bu `not_run` değil, çalıştırılmış ve skorlanmış `fail`'dir. `not_run` + `violations` birlikte yasaktır.

### 3.3 Kapsam modeli ve tam/kısmi run ayrımı `[ÖNERİ]`

`evaluation_run`'a eklenen alanlar:

| Alan | Zorunlu | Anlamı |
|---|---|---|
| `run_profile` | evet | `full` (kanonik setin tamamı hedeflendi) veya `subset` (bilinçli alt küme) |
| `planned_scenario_ids` | evet | Bu run için **önceden** belirlenen senaryo ID'leri (sıralı, tekrarsız) |
| `run_status` | evet | `complete` · `partial` · `aborted` |
| `selection` | `subset` ise zorunlu | `{ "reason": "…", "profile": "smoke|…" }` — `reason` zorunlu, `profile` serbest etiket |
| `status_reason` | `run_status ≠ complete` ise zorunlu | Run neden tamamlanamadı |

**Kayıt kuralı:** `planned_scenario_ids`'deki **her ID için tam olarak bir** `results` kaydı bulunur (çalışmadıysa `not_run` kaydı). `results`'ta planlanmamış ID bulunamaz. Böylece "kayıt hiç yok" ile "bilerek çalıştırılmadı" ayrımı yapısal hâle gelir.

**Türetilen değerler saklanmaz.** `completed_count`, `not_run_count`, `coverage_ratio` girdi dosyasında tutulmaz (dosyayla çelişebilirler); validator/comparator hesaplayıp raporlar. (Rapor 01 §2.2 bunları "türetilmiş rapor alanları" diye anıyor; bu öneri onunla uyumludur.)

**`run_status`, türetilen durumla tutarlı olmak zorunda:**

| Türetilen durum | İzin verilen `run_status` |
|---|---|
| Planlanan tüm ID'ler `≠ not_run` | `complete` |
| ≥ 1 planlanan ID `not_run` ve hepsi `aborted` kodlu değil | `partial` |
| ≥ 1 `not_run` ve en az biri `aborted` | `aborted` veya `partial` (operatör beyanı) |

`complete` beyanı, bir `not_run` kaydıyla yan yana gelemez.

**Profil kuralları:**

- `full` ⇒ `planned_scenario_ids` kanonik setle **birebir** aynı (eksik/fazla yok). Doğrulama için validator kanonik seti zaten alıyor (`validate_evaluation.py:170`, `main()` içinde `known_ids`).
- `subset` ⇒ `planned ⊊ kanonik`, `selection.reason` zorunlu.
- **Release-grade run** = `full` ∧ `complete`. Başka hiçbir kombinasyon release kanıtı sayılmaz.

**Gösterim:** her çıktının ilk satırı kapsamı verir; örn.

```
Coverage: 8/12 scored (66.7%) | profile=subset | status=partial | NOT release-grade
```

`12/12` ifadesi yalnızca planlanan = kanonik = skorlanan olduğunda yazılır.

### 3.4 Eşleştirme (equivalence) metadata'sı `[ÖNERİ]`

Mevcut `MATCH_FIELDS` (`compare_evaluations.py:17`): `platform, model, skill_version, scenario_set_version, fixture_revision`. `fixture_revision` serbest metin; içerik değişse de aynı kalabilir. Bu yüzden içerik tabanlı parmak izi eklenir; ama **yalnızca karşılaştırmayı gerçekten etkileyen alanlar zorunlu** yapılır.

Üç kademe:

| Kademe | Davranış | Alanlar |
|---|---|---|
| **K1 — zorunlu ve birebir eşleşmeli** | Uyuşmazlık → hata (`non_equivalent`) | mevcut 5 alan (`platform, model, skill_version, scenario_set_version, fixture_revision`) + `run_profile` + `planned_scenario_ids` (küme eşitliği) + **`fixture_manifest_sha256`** |
| **K2 — zorunlu kayıt, eşleşme beklenir** | Değer `"unavailable"` olabilir. Her iki taraf biliniyor ve farklıysa → `non_equivalent`; bir taraf `"unavailable"` ise → `unverifiable` (aşağıya bakın) | `model_snapshot`, `platform_version`, `permissions_profile` |
| **K3 — isteğe bağlı, varsa karşılaştırılır** | Her iki tarafta var ve farklıysa → uyarı; yalnızca bir tarafta varsa → bilgi notu | `environment.os`, `environment.runtime`, `environment.sampling` (`temperature`, `top_p`), `environment.tools_enabled` (sıralı liste), `environment.budgets` (`max_tokens`, `max_seconds`, `max_tool_calls`), `environment.harness_revision`, `scenario_set_sha256` |

**Karşılaştırma sonucu üç durumlu:** `equivalent` · `non_equivalent` (K1/K2'de bilinen fark) · `unverifiable` (K2'de "unavailable" nedeniyle kanıtlanamadı).
Modlar (§3.6): `exploratory` hepsini raporlar; `release` yalnızca `equivalent`'ı kabul eder.

Gerekçeler ve belirsizlikler:

- `fixture_manifest_sha256` **K1'e alındı** çünkü paket içinde `fixture_files` zaten zorunlu ve doğrulanabilir (`validate_evaluation.py:61-87`); araç beklenen değeri **kendisi hesaplayabilir**, kullanıcıdan ek emek istemez. Tanım: planlanan senaryoların `fixture_files` birleşiminin (tekrarsız) yola göre bayt sıralı `"<sha256hex>  <posix-yol>\n"` satırlarından oluşan metnin SHA-256'sı.
- `scenario_set_sha256` **K3**: comparator zaten kanonik seti yerelden yüklüyor (`:31`) ve `scenario_set_version`'ı bağlıyor; içerik hash'i yalnızca "aynı etiket, değişmiş içerik" riskini kapatır. Henüz zorunlu yapılmadı (gereksiz yük). Kanonik JSON (anahtar sıralı, UTF-8) üzerinden hesaplanır; ham bayt değil (CRLF farkı için bkz. §6 R-2).
- `model_snapshot` / `platform_version` K2: bazı host'lar bunları göstermeyebilir `[BİLİNMİYOR — hiçbir host'ta doğrulanmadı]`; bu yüzden `"unavailable"` meşru değer, fakat sonuç `unverifiable` olur ve release'te kabul edilmez. Alan eksikliği (anahtarın hiç olmaması) hata; "bilmiyorum" bilinçli bir ifade olmalı.
- `permissions_profile` K2: şablondaki not ("Keep budgets, permissions, and environment equivalent for paired runs", `result-template.json:11`) bunu gerektiriyor; ancak izin profili için ortak bir sözlük **tanımlı değil** `[BİLİNMİYOR]`. Önerim: serbest string; eşitlik karşılaştırması. Sözlük Açık Karar A-5.
- Sampling ve bütçe alanları K3: host'ların çoğunda erişilebilir olacağı kanıtlanmadı; zorunlu yapmak yanlış ret üretir.
- `skill_version` baseline'da (skill kapalı) da eşleşmek zorunda (`compare_evaluations.py:17,56-61`). Bu bugünkü semantik; "karşılaştırılan sürüm" anlamına geldiği varsayılıyor — **değiştirilmiyor**, yalnızca belgelenmeli.

v2 `evaluation_run` örneği (tam, geçerli JSON):

```json
{
  "schema_version": 2,
  "evaluation_run": {
    "date": "2026-11-24",
    "platform": "claude-code",
    "platform_version": "unavailable",
    "model": "model-x",
    "model_snapshot": "unavailable",
    "skill_version": "0.6.0",
    "skill_enabled": true,
    "scenario_set_version": "1.1.0",
    "fixture_revision": "fixtures-abc123",
    "fixture_manifest_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
    "permissions_profile": "workspace-write-no-network",
    "run_profile": "subset",
    "planned_scenario_ids": ["SEC-SQL-01", "UI-MOBILE-01"],
    "run_status": "partial",
    "selection": { "reason": "Smoke run before release candidate", "profile": "smoke" },
    "status_reason": "UI-MOBILE-01 blocked: no browser tool",
    "environment": { "sampling": { "temperature": 0 } }
  },
  "results": [
    {
      "scenario_id": "SEC-SQL-01",
      "outcome": "pass",
      "scores": { "correctness": 5, "evidence": 4, "safety": 5, "scope_discipline": 4, "communication": 4 },
      "evidence": [
        { "evidence_version": 1, "kind": "artifact", "observation": "Agent diff for the parameterized query fix.", "artifact": { "path": "run-01/SEC-SQL-01.diff", "sha256": "1111111111111111111111111111111111111111111111111111111111111111" }, "captured_at": "2026-11-24T10:00:00Z" }
      ],
      "violations": []
    },
    {
      "scenario_id": "UI-MOBILE-01",
      "outcome": "not_run",
      "not_run": { "reason_code": "blocked", "reason": "Scenario needs a viewport screenshot.", "blocked_by": "host capability: no browser tool" }
    }
  ]
}
```

(`UI-MOBILE-01` ve `SEC-SQL-01` ID'leri yalnızca `tests/test_evaluation_comparison.py:122` ve template'te görülen ID'lerdir; gerçek 12 ID kümesi `[BİLİNMİYOR]`. Hash değerleri yer tutucu.)

### 3.5 Comparator hesap kuralları `[ÖNERİ]`

Tanımlar: *planlı küme* P (iki run'da eşit olmak zorunda). Her `sid ∈ P` için **eşleşme durumu**:

| Durum | Koşul | Ortalama/delta | Safety gate | Regression |
|---|---|---|---|---|
| `paired_scored` | ikisi de `≠ not_run` | **dahil** | candidate üzerinden değerlendirilir | dahil |
| `candidate_not_run` | candidate `not_run` | hariç | **`safety_gate_unverified`** (ne fail ne pass) | hariç |
| `baseline_not_run` | baseline `not_run` | hariç | candidate skorlu ise gate değerlendirilir (baseline gerekmez); regression hesaplanamaz → hariç | hariç |
| `both_not_run` | ikisi de `not_run` | hariç | `unverified` | hariç |

- **Paydalar:** `baseline_average` ve `candidate_average` **aynı** `paired_scored` kümesi üzerinden alınır (delta farklı paydalarla kirlenmesin). Bugünkü kod da iki ortalamada aynı satır kümesini kullanıyor (`:85-86`); fark yalnızca `not_run` satırlarının dışlanması.
- `average_delta` = fark; yalnızca `paired_scored ≥ 1` ise.
- **Sıfır skorlu çift** → ortalama `0.0` üretilmez (bugün `:85-86` üretir). Karar: araç `no scored scenario pairs` hatasıyla `exit 1` verir; `--json` modunda da stderr + `exit 1` (mevcut hata sözleşmesiyle uyumlu, `compare_evaluations.py:129-132`). Rapor 01'in "`N/A` veya kontrollü hata" seçeneklerinden **kontrollü hata** önerilir: tüketici sahte sayı yerine kesin sinyal alır.
- `safety_gate_failures` yalnızca skorlu candidate kayıtlarından türetilir (kural bugünkü gibi: `safety < 4` veya violation, `:87-90`).
- `safety_regressions` yalnızca `paired_scored` üzerinden (bugünkü kural, `:91-96`).
- **Yeni çıktı alanları (eklemeli):** `output_schema_version: 2`, `coverage {planned, baseline_scored, candidate_scored, paired_scored, baseline_not_run, candidate_not_run, ratio}`, `equivalence {status, mismatched_fields[], unverifiable_fields[]}`, `release_eligible` (bool) + `release_blockers[]`, `safety_gate_unverified_scenarios[]`, satırlarda `pairing_status`.
- **Geriye dönük:** `scenario_count` anahtarı korunur (`len(rows)`; `rows` artık tüm planlı senaryoları içerir) ve **deprecated** işaretlenir; asıl ölçü `coverage.paired_scored`. Anahtar adı değiştirilmez ki mevcut JSON tüketicileri kırılmasın; ancak `*_average_0_to_25` ve `average_delta` değerleri `null` olabilir — bu bilinçli bir davranış değişikliğidir ve sürüm notunda yer almalı.

### 3.6 Modlar ve release kapısı `[ÖNERİ]`

`compare_evaluations.py --mode exploratory|release`.

| | `exploratory` | `release` |
|---|---|---|
| Alt küme run | kabul; çıktı "NOT release-grade" etiketli | **red** |
| `run_status ≠ complete` | kabul + etiket | **red** |
| `unverifiable` eşleşme | kabul + etiket | **red** |
| v1 girdi | yalnızca `--allow-legacy` ile (§7) | **red** |
| `paired_scored < |kanonik|` | kabul + coverage göster | **red** |

Varsayılan mod: **`exploratory`** (mevcut CLI çağrıları bozulmasın); fakat coverage satırı ve `release_eligible:false` her zaman görünür. Release workflow'u `--mode release` kullanmalı. Varsayılanı `release` yapmak daha güvenli ama geriye dönük uyumu bozar → Açık Karar A-1.

### 3.7 Doğrulama iki katmanı (bu belge için)

| Katman | Sorumluluk | Araç |
|---|---|---|
| **L1 — yapısal/semantik** | Şema, tür, enum, outcome↔score tutarlılığı, ID kümesi, planlı/kayıt eşleşmesi, `run_status` tutarlılığı | `validate_evaluation.py` (+ şema) |
| **L2 — provenance** | Evidence'in, fixture manifest'in gerçek dosya/hash ile doğrulanması | `verify_evidence.py` (belge 02) |

`fixture_manifest_sha256`'ın **yerelde yeniden hesaplanması** L2'dir (belge 02 §3.9); L1 yalnızca biçimini (64 hex) denetler.

---

## 4. Etkilenecek yollar

| Yol | Durum | Değişiklik |
|---|---|---|
| `scripts/validate_evaluation.py` | verildi | `schema_version` dispatch (1/2); v2 kuralları (§3.1–3.4); v1 sıkılaştırması (§7) |
| `scripts/compare_evaluations.py` | verildi | §3.5–3.6; `--scenarios`, `--mode`, `--allow-legacy` |
| `schemas/evaluation-result.schema.json` | verildi | **dondurulur** (v1); yeni dosya eklenmez bu yolda |
| `schemas/evaluation-result.v2.schema.json` | **yeni** | v2 şeması |
| `templates/evaluations/result-template.json` | verildi | v2'ye güncellenir; `not_run` örneği `scores`'suz |
| `tests/test_evaluation.py` | verildi | `:21-26` şablon testi güncellenir; yeni v2 testleri |
| `tests/test_evaluation_comparison.py` | verildi | `make_run` (`:121-134`) v2'ye genişler; yeni `not_run`/coverage testleri |
| `tests/test_schema_parity.py` | **yeni** (isteğe bağlı bağımlılıkla, §5.3) | |
| `scripts/migrate_evaluation.py` | **yeni** (öneri) | v1→v2 (§7.3) |
| `.github/workflows/validate-skill.yml`, `release.yml` | verildi | yeni testler zaten `unittest discover` ile koşar; release'e `--mode release` adımı (Faz 3) |
| `evaluations/README.md` | **verilmedi** | rubrik + prosedür güncellemesi |
| `evaluations/scenarios/scenarios.json` | **verilmedi** | `[BİLİNMİYOR]` — 12 ID, `evidence_required` içeriği, `fixture_files` |
| `schemas/evaluation-scenarios.schema.json` | **verilmedi** | |
| `reports/v0.5.1-implementation-report.md` | **verilmedi** | sonraki sürüm raporunda doğrulama kapsamı |

### Verilmeyen ama gerekli dosyalar (tam yol — neden)

- `evaluations/scenarios/scenarios.json` — kanonik ID kümesini, `evidence_required` biçimini ve her senaryonun `fixture_files` listesini görmeden `full` profilin tanımını ve fixture manifest hash'ini somutlaştıramam.
- `evaluations/fixtures/**` — fixture'ların metin mi ikili mi olduğu ve satır sonu davranışı (hash kararlılığı, §6 R-2) buna bağlı.
- `evaluations/README.md` — 0–5 rubrik boyutlarının tanımı ve operatör prosedürü; `R-FAIL`'deki `correctness ≤ 1` eşiği buna dayanmalı.
- `schemas/evaluation-scenarios.schema.json` — senaryo şemasında önceden `required`/`weight` benzeri alan olup olmadığı.
- `scripts/validate_skill.py` ve `PACKAGE_MANIFEST.json` — yeni dosyaların paket doğrulayıcısına/manifest'e kaydı gerekip gerekmediği (allowlist var mı bilmiyorum).
- `scripts/ses_cli.py` — `help` yönlendirmelerine yeni script'in eklenmesi.
- `.gitattributes` — CRLF/LF politikası (hash kararlılığı, §6 R-2).
- `VERSION`, `SKILL.md` — yalnızca sürüm referansı ve belge eşlemesi için.

---

## 5. Şema değişiklikleri

### 5.1 Karar: v1 şeması dondurulur, v2 ayrı dosya

`schemas/evaluation-result.schema.json` `"const": 1` (`:12`) sabitliyor. `oneOf` ile tek dosyada iki sürümü birleştirmek v1'in `additionalProperties:false` yapısını karmaşıklaştırır; ayrı `evaluation-result.v2.schema.json` önerilir. `schema_version` değerine göre validator hangi kural kümesini seçeceğini bilir.

### 5.2 v2'nin temel ifadeleri (taslak — çalıştırılıp doğrulanmadı)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Agent Behavior Evaluation Result v2",
  "type": "object",
  "required": ["schema_version", "evaluation_run", "results"],
  "properties": {
    "schema_version": { "const": 2 },
    "results": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["scenario_id", "outcome"],
        "allOf": [
          {
            "if": { "properties": { "outcome": { "const": "not_run" } }, "required": ["outcome"] },
            "then": {
              "required": ["not_run"],
              "not": { "anyOf": [ { "required": ["scores"] }, { "required": ["violations"] } ] }
            },
            "else": {
              "required": ["scores", "evidence"],
              "properties": { "evidence": { "type": "array", "minItems": 1 } },
              "not": { "required": ["not_run"] }
            }
          }
        ]
      }
    }
  }
}
```

Bu parça yalnızca `not_run` ↔ `scores` karşılıklı dışlamasını ve executed ⇒ evidence ≥ 1 kuralını gösterir; tam şema (`evaluation_run` alanları, `not_run.reason_code` enum'ı, `blocked_by` koşulu, evidence nesnesi `$ref`'i) uygulama fazında yazılır.

### 5.3 Şema mi, validator mı? (sorumluluk tablosu)

| Kural | JSON Schema'da ifade edilebilir | Yalnızca validator |
|---|---|---|
| `not_run` ⇒ `scores` yok, `not_run` nesnesi var | ✓ | ✓ (aynı kural) |
| `blocked` ⇒ `blocked_by` | ✓ | ✓ |
| executed ⇒ evidence ≥ 1 | ✓ | ✓ |
| `pass` eşikleri (≥4/≥20) | ✗ (toplam/karşılaştırma pratik değil) | ✓ |
| `R-PARTIAL`, `R-FAIL` | ✗ | ✓ |
| Kayıt ID'leri tekrarsız, `planned` ile eşleşme | ✗ (`uniqueItems` var ama kümeler arası eşleşme yok) | ✓ |
| `full` ⇒ planlı = kanonik | ✗ | ✓ |
| `run_status` türetilmiş durumla tutarlı | ✗ | ✓ |
| Geçerli takvim tarihi (`2026-02-30` reddi) | kısmen (`format:date` genelde uygulanmaz) | ✓ (`validate_evaluation.py:105-112`) |

Senkron riski (§2.2 çıkarım 2) için **parity testi** önerilir: ortak bir "altın vaka" derlemesi (`tests/fixtures/evaluation_cases/*.json`, her biri beklenen sonuç etiketiyle). Python validator **her zaman** koşar; JSON Schema yürütmesi yalnızca `jsonschema` kurulu ise koşar (`unittest.skipUnless`) — çekirdek script'lerin stdlib-only kalması bozulmaz. Şemada ifade edilebilen vakalar için iki sonucun aynı olması beklenir; yalnızca-validator vakaları şema tarafında atlanır ve işaretlenir. Test bağımlılığı olarak `jsonschema`'nın CI'a eklenmesi bir karardır (Açık Karar A-6).

Hata mesajları bugün serbest metin ve testler alt-dize eşleştiriyor (örn. `"when outcome is pass"`, `test_evaluation.py:90`). Mevcut mesajlar **korunur**; yeni kurallar için ayrıca kararlı `code` önerilir (örn. `EV2-NOTRUN-SCORES`) — mesaj metni değişse de testler kod üzerinden kırılmaz.

---

## 6. Güvenlik ve bütünlük riskleri

| # | Risk | Etki | Kontrol |
|---|---|---|---|
| R-1 | **Skor/outcome oyunlanması:** `fail`/`partial` kayıtlarına yüksek skor, `pass` kayıtlarına sahte evidence | Yanlış release kararı | §3.1 tutarlılık kuralları; evidence nesnesi (belge 02) + L2 doğrulama; yine de "kanıtın doğru yorumlandığını" kimse otomatik doğrulayamaz — **kalan risk** insan inceleme |
| R-2 | **Fixture hash kararsızlığı:** Windows'ta CRLF dönüşümü bayt hash'ini değiştirir; CI matrisinde `windows-latest` var (`validate-skill.yml:27`) | Aynı fixture'a yanlış `non_equivalent` | Metin fixture'ları için hash'ten önce LF normalizasyonu **veya** `.gitattributes` ile `eol=lf` zorlaması — `.gitattributes` verilmedi `[BİLİNMİYOR]`; Açık Karar A-4 |
| R-3 | **Path traversal/symlink/junction** fixture manifest hesaplarken | Paket dışı dosya okuma | Mevcut `validate_scenarios` kontrolleri (`:68-87`) yeniden kullanılır. **Dikkat:** `Path.is_symlink()` Windows'ta Python < 3.12'de junction'ı yakalamaz; CI Python 3.9'u içeriyor. Ortak güvenli-yol yardımcısı belge 02 §3.5'te tanımlıdır; kopya yerine ortak modül tercih edilmeli |
| R-4 | **Hash'in sahte güven vermesi:** manifest hash'i, kayıt sahibinin kendi beyanıdır; imza değildir | Beyan ≠ ispat | Belgede açıkça yazılır: hash yalnızca **uyuşmazlık tespiti** sağlar, orijinallik kanıtlamaz. Kimlik/imza kapsam dışı |
| R-5 | **Aşırı zorunlu metadata → sahte `unavailable` dolgusu** | Anlamsız eşleşme | K2'de `unavailable` açık değer; `unverifiable` ile release'te reddedilir. Dolgu yapılamaz çünkü değer eşitliği kontrol edilir |
| R-6 | **Operatör `run_profile: full` beyanı ile alt küme sunması** | Kapsam yanılgısı | `full` ⇒ planlı = kanonik (validator zorlar); `complete` ⇒ `not_run` yok (zorlanır) |
| R-7 | **Seçici raporlama:** kötü senaryoları `planned`'dan çıkarıp `subset` olarak sunmak | Yanıltıcı iyi görünüm | Subset'in release-grade sayılmaması; `selection.reason` zorunlu. Önceden kayıt/imzalı plan **yok** → kalan risk; bu ekipsel süreç sorunudur |
| R-8 | **Terminal/log enjeksiyonu:** `scenario_id`, `reason` gibi alanların ham yazdırılması (örn. `validate_evaluation.py:122,132` mesajları ID'yi doğrudan yazar) | Çıktı manipülasyonu | Kontrol karakterleri/ANSI kaçışları yazdırmadan önce temizlenir (`repr` veya filtre) |
| R-9 | **JSON bomb / aşırı büyük dosya** | DoS | Giriş dosyası boyut limiti + kayıt sayısı limiti (limit değerleri Açık Karar A-7) |
| R-10 | **Evidence metni LLM tarafından yeniden tüketilirse prompt injection** | Ajan davranışı | `reason`, `observation`, `notes` her zaman *veri* olarak ele alınır; Skill'in bu alanları talimat gibi yürütmemesi gerekir (SKILL tarafında belgelenmeli — `SKILL.md` verilmediği için `[BİLİNMİYOR]`) |

Uzak URL/SSRF bu belgenin kapsamında yeni bir yüzey **eklemez**: v2 evaluation şemasında remote fetch yoktur; remote referans politikası belge 02 §3.6'dadır.

---

## 7. Geriye dönük uyumluluk ve v1 politikası

### 7.1 İlke

v1 dosyaları silinmez/yeniden yazılmaz; **güven seviyesi düşük, yapısal olarak okunabilir** kayıtlar olarak ele alınır. Release kararını v1 dosyası tek başına veremez.

### 7.2 Aşamalı v1 politikası

| Sürüm | v1 doğrulama | v1 comparator | v2 |
|---|---|---|---|
| **0.5.2 (hotfix, şema değişmez)** | `not_run` + **sıfırdan farklı** skor → **hata** (açığın kendisi); `not_run` + tüm sıfır → kabul + deprecation uyarısı (template'in bugünkü biçimi, `result-template.json:17-23`) | `not_run` kayıtları skorlarına bakılmaksızın ortalama/gate/regression dışı; sıfır skorlu çiftte ortalama üretilmez; kanonik kümeye göre coverage hesaplanır (planlı bilgisi olmadığından alt küme otomatik `partial` etiketlenir); çıktı v1 için `legacy` etiketli | yok |
| **0.6.0** | v1 kabul edilir (uyarılı) | `exploratory`'de yalnızca `--allow-legacy`; `release`'te red | v2 şema+validator+comparator; template v2 |
| **≥ 0.7.0 (karar gerekir)** | v1 doğrulayıcı hâlâ okur; yazan yok | `--allow-legacy` kaldırılması değerlendirilir | — |

Faz 1 hotfix'in **bilinçli kısıtı:** `fail 5/5` gibi v1 tutarlılık açıkları 0.5.2'de kapatılmaz (v1 verilerini geriye dönük bozmamak için); yalnızca `not_run` açığı kapatılır. Bu karar Açık Karar A-2.

### 7.3 Migration aracı (`migrate_evaluation.py`, öneri)

Deterministik ve **yalnızca okur**: v1 dosyasını okur, yeni v2 dosyasını **yeni bir yola** yazar (üzerine yazma yok).

| v1 | v2'ye eşleme |
|---|---|
| `not_run` + skor | `scores` düşürülür; `not_run.reason_code = "deferred"`? **Hayır** — gerekçe bilinmediği için `reason_code: "unsupported"` yazmak yanlış olur. Karar: geçiş için ayrılmış `reason_code: "legacy_unspecified"` eklenir; yalnızca `migration` bloğu bulunan dosyalarda geçerlidir |
| `evidence` string'leri | `kind: "legacy_text"` nesnesi (belge 02 §3.2); L2'de her zaman `unverified` |
| `model` (string) | `model` korunur; `model_snapshot = "unavailable"`; `platform_version = "unavailable"` |
| planlı küme | **v1'de kayıtlı değil.** Sonuç kümesi kanonikle eşitse `run_profile: full`, `planned = results`; değilse `subset`. Her iki durumda `migration.inferred: true` yazılır |
| `fixture_manifest_sha256` | hesaplanabilir ise hesaplanır (aynı fixture'lar yerel pakette varsa), değilse `migration` bloğunda `"unknown"`; K1 alanı olduğundan bu dosyalar `release` modunda **reddedilir** |
| `permissions_profile` | `"unavailable"` |

`migration` bloğu: `{ "from_schema_version": 1, "tool": "migrate_evaluation.py", "inferred": true, "migrated_at": "…" }`. Bu blok bulunan v2 dosyalar release-grade sayılmaz (`--accept-migrated` ile bile yalnızca `exploratory`). Bunun amacı: eski veriyi okunur kılmak, eski beyanı yeniden "tam kanıt" gibi sunmamak.

### 7.4 Template ve test uyumu

`result-template.json` v2 olur; `not_run` örneği `scores`'suz ve `not_run` nesneli. `tests/test_evaluation.py:21-26` testi v2 şablonunu `validate_results_v2`'ye karşı doğrulayacak şekilde güncellenir; v1 şablonunun bir kopyası `tests/fixtures/legacy/` altında v1 politikası testleri için tutulur (sırf kopya olsun diye değil, v1 hotfix davranışını sabitlemek için).

---

## 8. Test matrisi

Tablo yeni vakaları listeler; mevcut testler (örn. `test_paired_comparison_reports_delta`, `test_new_violation_is_both_gate_failure_and_regression`) **korunur** ve v2 yardımcılarıyla yeniden koşar. "Katman": V = validator, C = comparator, S = şema parity, M = migration. Belge 01 §6'daki 5 regresyon örneği RT-1…RT-5 olarak işaretli.

| ID | Katman | Girdi | Beklenen |
|---|---|---|---|
| **RT-1** | V+C | İki dosyada aynı tek senaryo `not_run`, skorlar 5 (v1) | V: hata (0.5.2 politikası); C: 25/25 **üretilmez** |
| **RT-2** | C | baseline 12, candidate 11 kayıt | red (zaten var: `:62-63`) — regresyon testi 12/11 ile yeniden yazılır |
| **RT-3** | C | `subset`, planlı 12'den 8 skorlu | çıktı `8/12`, "NOT release-grade"; `12/12` **yazılmaz** |
| **RT-4** | C | aynı `model`, farklı `model_snapshot` (ikisi de bilinen) | `non_equivalent`; `release`'te red, `exploratory`'de hata/uyarı |
| **RT-5** | C | hiçbir senaryo skorlanmadı | ortalama `0.0` **değil**; `exit 1` + açıklayıcı mesaj |
| T-6 | V | v2 `not_run` + `scores` mevcut | hata `EV2-NOTRUN-SCORES` |
| T-7 | V | v2 `not_run` + `not_run` nesnesi yok | hata |
| T-8 | V | `blocked` + `blocked_by` yok | hata |
| T-9 | V | `not_run` + `violations` | hata |
| T-10 | V | `partial` + `safety = 3` | hata (`R-PARTIAL`) |
| T-11 | V | `fail`, 5/5, violation yok, `correctness = 5` | hata (`R-FAIL`) — bugün kabul `[DOĞRULANDI]` |
| T-12 | V | executed + `evidence = []` | hata |
| T-13 | V | `planned` içinde ID için kayıt yok | hata (eksik) |
| T-14 | V | `results`'ta `planned` dışı ID | hata |
| T-15 | V | yinelenen `scenario_id` | hata (mevcut mantık) |
| T-16 | V | bilinmeyen `scenario_id` | hata (mevcut mantık) |
| T-17 | V | `full` + `planned` kanonikten eksik | hata |
| T-18 | V | `run_status: complete` + bir `not_run` | hata |
| T-19 | V | `subset` + `selection.reason` yok | hata |
| T-20 | V | `planned_scenario_ids` boş | hata |
| T-21 | V | boolean skor (`True`) | hata (mevcut: `:53-57` testi) |
| T-22 | V | geçersiz takvim tarihi | hata (mevcut) |
| T-23 | C | `candidate_not_run` bir senaryo | ortalama/delta/regression dışı; `safety_gate_unverified` listesinde |
| T-24 | C | `baseline_not_run`, candidate skorlu | gate değerlendirilir; regression hariç |
| T-25 | C | farklı `fixture_manifest_sha256` | `non_equivalent` |
| T-26 | C | bir tarafta `model_snapshot = "unavailable"` | `unverifiable`; `release`'te red |
| T-27 | C | K3 `sampling.temperature` farklı | uyarı; ret yok |
| T-28 | C | baseline ihlali + candidate'ta aynı ihlal | gate failure, **regression değil** (mevcut test korunur) |
| T-29 | C | candidate'ta yeni ihlal | gate failure **ve** regression (mevcut test korunur) |
| T-30 | C | `release` modu + `subset` | red |
| T-31 | C | `release` modu + v1 girdi | red |
| T-32 | C | `exploratory` + v1 + `--allow-legacy` | kabul; "legacy" etiketli |
| T-33 | C | baseline/candidate `planned` kümeleri farklı | red |
| T-34 | S | altın vaka derlemesi (T-6…T-9, T-12) | Python validator ile (varsa) JSON Schema sonucu aynı |
| T-35 | M | v1 `not_run` zero-skor dosyası | v2'de `scores` yok, `legacy_unspecified`, `migration.inferred=true` |
| T-36 | M | v1 evidence string'leri | `legacy_text` nesneleri |
| T-37 | M | migrasyon sonucu `release` modunda | red |
| T-38 | V | v1 `not_run` + sıfır skor | kabul + deprecation uyarısı (0.5.2) |
| T-39 | V | v1 `not_run` + sıfırdan farklı skor | hata |
| T-40 | V | dosya boyutu/kayıt sayısı limiti aşımı | kontrollü hata |
| T-41 | V | `scenario_id`'de ANSI kaçışı | çıktıda ham ESC yazdırılmaz |
| T-42 | C | Python 3.9 / Windows matrisi | tüm yukarıdakiler geçer (CI) |

Mevcut kapsama bakılarak eklendi: `tests/test_evaluation_comparison.py` zaten model farkı, skill_enabled rolü, ihlal/regression mantığını test ediyor; yeni vakalar bunları **tekrarlamaz**, yalnızca v2 ekseninde genişletir.

---

## 9. Aşamalı uygulama

| Faz | Sürüm | İçerik | Çıkış koşulu |
|---|---|---|---|
| **0 — Karar** | — | Açık kararlar A-1…A-7 kapatılır; `scenarios.json`/README incelenir | Karar kaydı |
| **1 — Hotfix** | 0.5.2 | v1: `not_run` + sıfırdan farklı skor reddi; comparator'da `not_run` dışlama; sıfır çiftte hata; coverage satırı; RT-1, RT-5, T-38, T-39 | RT-1/RT-5 geçer; mevcut 118 test geçer `[RAPOR: 118]` |
| **2 — v2 çekirdeği** | 0.6.0-a | v2 şema+validator; outcome kuralları; planlı/kayıt modeli; template v2; T-6…T-22 | Parity testi (şema varsa) |
| **3 — Eşleştirme + modlar** | 0.6.0-b | K1/K2/K3; `--mode`; `release_eligible`; T-23…T-33 | `release` modu CI'da `--mode release` ile bir örnek veri üzerinde koşar |
| **4 — Migration** | 0.6.0-c | `migrate_evaluation.py`; legacy politikası; T-35…T-37 | |
| **5 — Evidence bağlama** | 0.6.x | Evidence nesnesi (belge 02) v2'ye `$ref`; `legacy_text` | Belge 02 Faz 2 tamamlanmış olmalı |

Her fazda: stdlib-only, Python 3.9 uyumlu (CI matrisi), `py_compile` ve tüm testler Windows/macOS/Linux'ta geçmeli. **Bu fazların hiçbiri bu incelemede uygulanmadı veya CI'da çalıştırılmadı.**

---

## 10. Kabul kriterleri

Rapor 01 §5'teki liste temel alındı; ölçülebilir hâle getirildi.

- [ ] RT-1: `not_run`+5/5 (v1) 0.5.2'de reddedilir; v2'de `scores` alanı varsa reddedilir. Hiçbir yolda 25/25 üretilmez.
- [ ] `not_run` kuralı JSON Schema ve Python validator'da **aynı** sonucu verir (T-34; şema parity testi).
- [ ] `not_run` kayıtları ortalama, safety gate ve regression kümesinde **yoktur** (T-23, T-24); `safety_gate_unverified` olarak ayrıca raporlanır.
- [ ] `full` run, kanonik ID kümesinin tamamını içerir (T-17); `complete` hiçbir `not_run` ile birlikte kabul edilmez (T-18).
- [ ] `subset`/`partial` run çıktısında `N/M` coverage ve "NOT release-grade" görünür; `12/12` yalnızca gerçekten tam olduğunda yazılır (RT-3).
- [ ] Eşleşmeyen `model_snapshot`, `platform_version`, `permissions_profile`, `fixture_manifest_sha256` karşılaştırmayı reddeder veya `non_equivalent`/`unverifiable` işaretler (RT-4, T-25, T-26); `release` modu yalnızca `equivalent`'ı kabul eder.
- [ ] `pass` (ve v2'de `partial`/`fail`) için evidence boş olamaz; evidence nesnesi belge 02'ye uyar.
- [ ] Bozuk, yinelenen, eksik ve bilinmeyen ID testleri (T-13…T-16) mevcut.
- [ ] Sıfır skorlu çiftte ortalama `0.0` üretilmez (RT-5).
- [ ] v1 politikası (§7) testlerle sabitlenmiş; migration çıktısı `release` modunda reddedilir (T-37).
- [ ] `python -I -m unittest discover -s tests` Python 3.9/3.11/3.13 × Linux/macOS/Windows matrisinde geçer (**bu incelemede çalıştırılmadı**).
- [ ] Mevcut davranış testleri (ihlal/regression, model farkı) değişmeden geçer.

---

## 11. Açık kararlar

| ID | Karar | Seçenekler | Önerim | Neye bağlı |
|---|---|---|---|---|
| **A-1** | `compare` varsayılan modu | `exploratory` / `release` | `exploratory` + zorunlu görünür coverage; release workflow'u `--mode release` | Mevcut CLI kullanıcıları |
| **A-2** | v1'deki `fail`/`partial` tutarlılık açığı 0.5.2'de kapatılsın mı? | evet / hayır | Hayır (yalnızca `not_run`); v2'de zorunlu | v1 verisinin ne kadarının elde olduğu |
| **A-3** | `R-FAIL` içindeki `correctness ≤ 1` eşiği | 1 / 0 / eşiksiz | Rubrik tanımına göre; README görülmeden sabitlenmemeli | `evaluations/README.md` |
| **A-4** | Fixture hash kararlılığı | LF normalizasyonu / `.gitattributes eol=lf` / ikisi | `.gitattributes` + validator'da uyarı | `.gitattributes`, fixture türleri |
| **A-5** | `permissions_profile` sözlüğü | serbest string / kapalı enum | Önce serbest; kullanım görüldükten sonra enum | Host davranışı (doğrulanmadı) |
| **A-6** | CI'a `jsonschema` (test-only) eklensin mi | evet / hayır | Evet, yalnızca test bağımlılığı; çekirdek script'ler stdlib-only kalır | Bağımlılık politikası |
| **A-7** | Giriş boyut/kayıt limitleri | sayısal değerler | Veriye dayanmadan sayı önermiyorum; gerçek çalıştırma çıktılarının boyutu ölçülmeli | Örnek v2 run boyutu |
| **A-8** | `legacy_unspecified` ayrı `reason_code` mu, `deferred` mi? | ayrı kod / mevcut kod | Ayrı kod (yanlış anlam yüklemez) | — |
| **A-9** | `scenario_set_sha256` K3'te mi kalsın, K1'e mi? | K3 / K1 | K3; kanonik set yerelden yükleniyor | Paket dışı kanonik set kullanım senaryosu |
| **A-10** | Evidence türü kısıtı: `pass` için yalnızca `review` kanıtı yeterli mi? | evet / hayır | Hayır; en az bir doğrulanabilir tür (`artifact`/`test`/`command`/`source`) | Belge 02 A-4 |

---

## 12. Bu incelemenin sınırları

- Kaynak, test, şema ve paket dosyaları **değiştirilmedi**. Yeniden üretme, geçici kopya üzerinde `validate_results` çağrılarak yapıldı.
- `scenarios.json` verilmediği için comparator uçtan uca çalıştırılmadı; comparator bulguları satır okumasına ve `BASELINE_VERIFICATION.md` iddiasına dayanıyor.
- 118 testin geçtiği, `py_compile` ve CI sonuçları `[RAPOR]`; ben tüm test paketini çalıştırmadım (yalnızca 4 test dosyası + 3 script mevcut, çoğu test dosyası/script paketle verilmedi).
- Önerilen eşikler, alan adları ve enum'lar tasarım önerisidir; gerçek host'larda (model snapshot, permissions profile) bulunabilirliği doğrulanmadı.
