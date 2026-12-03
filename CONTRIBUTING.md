# Git ile Nasıl Çalışıyoruz

## Temel kurallar

1. **Pratik olalım:** küçük işler doğrudan `main`'e commit'lenir. **Büyük işler** kendi branch'inde yapılır ve PR ile merge edilir.
2. `main` her zaman çalışan halde kalır: push etmeden önce kodun çalıştığından emin ol.
3. Büyük işin PR'ını mümkünse diğer kişi gözden geçirir (kısa bir bakış yeter). Acil durumda kendin merge edebilirsin.
4. Merge sonrası branch'i sil (GitHub'daki "Delete branch" butonu).

| Doğrudan `main` (küçük) | Branch + PR (büyük) |
|---|---|
| Doküman düzeltmesi, `PHASES.md` işaretleme | Yeni model / algoritma (MILP, SA, …) |
| `requirements.txt`, `.gitignore` | Veri hattı (OSM, yol ağı) |
| Tek satırlık bug fix, küçük parametre değişikliği | Yeni deney script'i + sonuçları |
| | Paper bölümleri, birden fazla dosyayı etkileyen değişiklikler |

İkimiz aynı anda çalışıyorsak ve aynı dosyaya dokunma ihtimali varsa küçük iş için de branch açın.

## Branch isimleri

| Önek | Ne için | Örnek |
|---|---|---|
| `feature/` | Yeni kod / özellik | `feature/milp-model`, `feature/simulated-annealing` |
| `exp/` | Deney script'leri ve sonuçları | `exp/scalability`, `exp/pareto-fairness` |
| `paper/` | Paper bölümleri | `paper/formulation`, `paper/results` |
| `fix/` | Hata düzeltme | `fix/time-window-bug` |
| `docs/` | Doküman (model.md, README…) | `docs/model-formulation` |

Hangi görevin hangi branch'te yapılacağı `PHASES.md`'de yazıyor.

## Ne zaman commit atılır?

**Atılır:**
- Bir özellik, fonksiyon veya dosya çalışır hale geldiğinde
- Anlamlı bir ara adım tamamlandığında (ör. "kısıtlar eklendi, henüz amaç yok ama model kuruluyor")
- Bir deney sonuç ve figür ürettiğinde
- Paper'da bir bölüm bittiğinde
- Günün sonunda, iş yarım bile olsa (o durumda mesajda belirt: `wip:`)

**Atılmaz:**
- Her küçük satır değişikliğinde (tek seferde 10 mini commit yerine 1 anlamlı commit)
- Tüm projeyi biriktirip tek dev commit hâlinde

Kabaca: **bir commit = birinin tek cümleyle anlatabileceği bir değişiklik.**

## Commit mesajı formatı (Conventional Commits, İngilizce)

```
<tip>: <kısa açıklama, emir kipinde, ≤ 50 karakter>

<gerekirse: neden yapıldı, 1-3 satır>
```

| Tip | Ne zaman |
|---|---|
| `feat` | Yeni özellik / model / algoritma |
| `fix` | Hata düzeltme |
| `exp` | Deney script'i veya sonucu |
| `docs` | Doküman, model.md, README |
| `paper` | Paper LaTeX değişiklikleri |
| `refactor` | Davranışı değiştirmeyen kod düzenlemesi |
| `test` | Test ekleme |
| `chore` | requirements, .gitignore, klasör düzeni |

Örnekler:
```
feat: add time-indexed MILP model with weather constraints
fix: forbid outdoor venues in stormy slots
exp: add scalability experiment (venues 10-200)
docs: write full MILP formulation in model.md
paper: draft problem formulation section
```

## Günlük akış

```bash
# 1. main'i güncelle
git checkout main
git pull

# 2. yeni branch aç
git checkout -b feature/milp-model

# 3. çalış, anlamlı noktalarda commit at
git add src/model_milp.py
git commit -m "feat: add MILP decision variables and constraints"

# 4. GitHub'a gönder
git push -u origin feature/milp-model

# 5. GitHub'da Pull Request aç → diğer kişi (Cem ↔ Nisa) baksın → merge
```

Uzun süren bir branch'te `main` ilerlediyse:
```bash
git checkout feature/milp-model
git pull origin main      # main'deki değişiklikleri kendi branch'ine al
```

## Çakışmayı (conflict) önlemek için

- İkimiz aynı anda aynı dosyayı düzenlemeyelim. `PHASES.md`'de kimin hangi dosyada çalıştığı yazıyor.
- `requirements.txt` veya `PHASES.md` gibi ortak dosyaları değiştirince hemen PR açıp merge edin.
- Büyük veri dosyalarını commit'lemeyin (`data/raw/` git'e girmez, bkz. `.gitignore`). Veri bir script'ten üretilebilmeli.

## AI kullanımı

AI aracı (Claude, ChatGPT, Copilot…) kod, metin veya fikir için kullanıldıysa **aynı commit'te** `docs/ai_usage.md`'ye bir satır ekleyin. Ders politikası gereği beyan edilmeyen kullanım intihal sayılıyor.
