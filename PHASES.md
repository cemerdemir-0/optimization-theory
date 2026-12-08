# Proje Fazları ve Takvim

**Başlangıç:** 2 Aralık 2026 · **Teslim:** 13 Aralık 2026 · **Sunum:** 15. hafta (15 dk + canlı demo)

Her faz için: ne yapılacak, hangi branch'te, bitince elimizde ne olacak ("bitti" kriteri).
Görev bitince kutucuğu işaretleyin (`[x]`) ve bu dosyayı da commit'leyin.

> **Altın kural:** 7 Aralık akşamı **kod donar** (code freeze). Sonrasında sadece bug fix ve paper.
> Paper için en az 3 tam gün kalmalı.

**Kişiler:** **A** = Cem · **B** = Nisa. Atamalar öneridir, ihtiyaca göre değiştirin.

> **Son durum (8 Aralık akşam):** Faz 1–4 bitti. Kod: MILP (big-M + flow), LP, brute force, Greedy, Simulated
> Annealing (`src/heuristics.py`), harita çizimi (`src/plotting.py`), **gerçek veri**: OSM'den 861 Antalya mekanı
> (`data/processed/venues.csv`) ve yol ağı + Dijkstra (`src/network.py`, grafik `data/raw/`'a ilk çalıştırmada iner).
> **Deneyler E1–E7 bitti** (`experiments/`, sonuçlar `results/*.csv`, figürler `figures/*.pdf`; hepsi
> `python -m experiments.run_all [--plot]`). Ana bulgular: MILP 100 mekana kadar optimal (~40 s), 150–200'de 300 s
> sınırına takılıyor ve SA (0,4 s) ondan iyi; flow formülasyonu big-M'den 13–90× hızlı; SA 20k iterasyonda %90+
> optimum, Greedy %30–40 geride; adaletin bedeli ort. %2,4; fırtına %40 fayda kaybı; trafiksiz yapılan plan yoğun
> saatte 10'da 7 uygulanamaz; LP duali LP'yi iyi, MILP'i kötü tahmin ediyor; Δ=5 dk planı %1 iyileştiriyor, 11× yavaş.
> **Sıradaki:** Faz 6 paper (Overleaf/IEEE şablonu, related work), graphical abstract, demo notebook.
> Açık konu: CBC 2 kez zaman sınırından çok önce optimal olmayan çözümle durdu (tekrarlanamadı) → yeniden
> çözme koruması var (D17).
>
> Hızlı başlangıç: `python -m pytest -q` (testler) · `python -m src.generator --help` (örnek üretici) ·
> model: `docs/model.md` · kararlar ve nedenleri: `docs/decisions.md` · kod: `src/model_milp.py`, `src/solution.py`.

---

## Faz 0 — Kurulum · 2 Aralık

| Görev | Kim | Branch |
|---|---|---|
| [x] Repo iskeleti, README, CLAUDE.md, PHASES.md, CONTRIBUTING.md | A | `main` (ilk commit) |
| [ ] Herkes repoyu klonlar, `venv` kurar, `pip install -r requirements.txt` çalışır | A + B | — |
| [ ] Hocaya konu onayı mesajı (MS Teams) | A | — |
| [ ] Overleaf'te IEEE conference şablonu açılır, ikimiz de erişebiliriz | B | — |

**Bitti kriteri:** İkimizin bilgisayarında da `python -c "import pulp, networkx, osmnx"` hatasız çalışıyor.

---

## Faz 1 — Modelleme ve Veri · 2–3 Aralık

| Görev | Kim | Branch |
|---|---|---|
| [x] Matematiksel formülasyon: kümeler, parametreler, karar değişkenleri, amaç, kısıtlar, problem sınıfı → `docs/model.md` | A | `docs/model-formulation` |
| [x] OSM'den Antalya mekanları (restoran, kafe, park, sinema, bowling…): kategori, iç/dış mekan, tahmini fiyat, açılış saatleri → `data/processed/venues.csv` | B | `feature/osm-data` |
| [x] Yol ağı + Dijkstra ile seyahat süresi matrisi (`src/network.py`). Yedek plan: kuş uçuşu × 1.3 | B | `feature/osm-data` |
| [x] Sentetik grup üretici: üye evleri, kategori tercihleri, bütçeler; grup tipleri: *uyumlu*, *çatışmalı*, *büyük* (`src/instances.py`) | A | `feature/instance-generator` |
| [x] Hava senaryoları (saatlik *açık / yağmurlu / fırtına*) + trafik profili (saat bazlı yoğunluk katsayısı φ_t) | A | `feature/instance-generator` |
| [ ] Related work için 6–8 makale (orienteering, TOPTW, group recommender, context-aware POI recommendation) → `docs/related_work.md` | B | `docs/related-work` |

**Bitti kriteri:** `docs/model.md` ikimiz tarafından okundu ve onaylandı. Küçük bir örnek (5 kişi, 20 mekan) diske yazılabiliyor.

---

## Faz 2 — Exact Çözüm (MILP) · 4 Aralık

| Görev | Kim | Branch |
|---|---|---|
| [x] PuLP/CBC MILP modeli (`src/model_milp.py`) | A | `feature/milp-model` |
| [x] Amaç varyantları: ortalama fayda, max-min (adalet), ağırlıklı karışım (λ) | A | `feature/milp-model` |
| [x] LP gevşetmesi: üst sınır + kısıtların dual değerleri (shadow price) | A | `feature/milp-model` |
| [x] Çözüm doğrulayıcı + brute force (küçük örneklerde MILP'i doğrular) (`src/solution.py`) | A | `feature/milp-model` |
| [x] Çözümü haritada çizen fonksiyon (`src/plotting.py`, folium/matplotlib): evler, mekanlar (iç/dış farklı renk), seçilen rota, durak saatleri. Faz 5'teki demo bunu kullanacak (bkz. `docs/decisions.md` D12) | B (Nisa; başlamazsa A) | `feature/plotting` |

**Bitti kriteri:** Küçük örnekte MILP optimum buluyor, doğrulayıcı "feasible" diyor. Yağmurlu senaryoda açık hava mekanı seçilmiyor.

---

## Faz 3 — Heuristic'ler · 5 Aralık

| Görev | Kim | Branch |
|---|---|---|
| [x] Greedy baseline: her adımda en yüksek "fayda / ek süre" oranı (`src/heuristics.py`, `rule="ratio"`/`"gain"`) | B | `feature/greedy` |
| [x] Simulated Annealing: komşuluk hamleleri (ekle, çıkar, değiştir, yer değiştir, zaman kaydır), geometrik soğutma; ceza yerine uygunsuz komşu reddediliyor (bkz. D14) | A (Nisa yaptı) | `feature/simulated-annealing` |
| [ ] (Opsiyonel) Genetik Algoritma | — | `feature/genetic-algorithm` |
| [x] Birim testler: heuristic çıktıları doğrulayıcıdan geçiyor (`tests/test_heuristics.py`) | B | `feature/greedy`, `feature/simulated-annealing` |

**Bitti kriteri:** Aynı örnekte MILP, Greedy ve SA çalışıyor. SA sonucu MILP'e yakın (gap raporlanıyor).

---

## Faz 4 — Deneyler · 6 Aralık

Her deney `experiments/` altında ayrı bir script. Çıktılar `results/*.csv` ve `figures/*.pdf`. Branch: `exp/<isim>`.

| # | Deney | Paper'daki soru | Kim |
|---|---|---|---|
| [x] E1 | **Ölçeklenme:** durak sayısı S=1→4 (S=1 = basit sayım baseline), mekan sayısı 10→200, üye sayısı 3→12; MILP / Greedy / SA süre ve amaç değeri | Neden optimizasyon gerekli? Exact yöntem nerede tıkanıyor? | A |
| [x] E2 | **Optimality gap:** SA ve Greedy'nin MILP'e (ve LP sınırına) uzaklığı, 10 seed | Heuristic ne kadar iyi? | A |
| [x] E3 | **Adalet Pareto eğrisi:** λ taranır, ortalama fayda vs en mutsuz üyenin faydası | Adaletin bedeli ne? | B |
| [x] E4 | **Bağlam etkisi:** hava (açık / yağmurlu / fırtına) ve trafik (sabit vs yoğun saat) senaryolarında plan ve fayda kaybı | Bağlam (context) planı nasıl değiştiriyor? | B |
| [x] E5 | **Sensitivity:** bütçe kısıtının shadow price'ı (LP) vs gerçek MILP değişimi (zaman kısıtı yapılmadı, bkz. D17) | Kısıt gevşerse ne kazanılır? Dual integer problemde ne kadar güvenilir? | A |
| [x] E6 | **Grup tipleri:** uyumlu / çatışmalı / büyük grup | Sonuçlar tercih varsayımına ne kadar duyarlı? (robustness) | B |
| [x] E7 | **Zaman çözünürlüğü:** Δ = 5 / 10 / 15 / 30 dk; model boyutu, süre, çözüm kalitesi | Hassasiyet ile hesaplama maliyeti arasındaki denge | A |

**Bitti kriteri:** Tüm figürler ve tablolar tek komutla yeniden üretilebiliyor.

---

## Faz 5 — Tampon + Code Freeze · 7 Aralık

| Görev | Kim | Branch |
|---|---|---|
| [ ] Eksik deneyler, bug fix | A + B | `fix/...` |
| [ ] Canlı demo notebook'u (`notebooks/demo.ipynb`), app değil, Jupyter içinde (bkz. D12): | A | `feature/demo-notebook` |
| &nbsp;&nbsp;[ ] `ipywidgets` kontrolleri: hava, λ (adalet), bütçe, durak sayısı → değiştir → MILP çöz → harita yenilenir (`ipywidgets` o gün `requirements.txt`'ye eklenecek) | A | 〃 |
| &nbsp;&nbsp;[ ] folium haritası (`src/plotting.py`'yi kullanır) + yanında kişi başı mutluluk çubukları (matplotlib) | A | 〃 |
| &nbsp;&nbsp;[ ] Zaman simülasyonu: folium `TimestampedGeoJson` ile akşamın 18:00 → 24:00 oynatılması (grup nerede, yağmur ne zaman) | A | 〃 |
| &nbsp;&nbsp;[ ] (Opsiyonel) "Tahmin yanılırsa": yağmur 1 saat erken başlarsa plan bozuluyor mu, yeniden planlama ne kazandırır → paper'da eleştirel değerlendirmeye de girer | A | 〃 |
| &nbsp;&nbsp;[ ] Demo güvenliği: küçük örnek (20–30 mekan, < 2 sn çözüm); büyük örnekler önceden çözülüp kaydedilir; internet yoksa diye önceden kaydedilmiş HTML/PNG haritalar | A | 〃 |
| [ ] README'de "Reproducing the results" komutları güncellenir | B | `docs/readme-update` |
| [ ] **Code freeze** → `main` üzerinde `v1.0-code` tag'i | A | — |

---

## Faz 6 — Paper · 8–10 Aralık

IEEE conference şablonu, maksimum 10 sayfa. LaTeX kaynağı `paper/` klasöründe (Overleaf ile senkron). Branch: `paper/<bölüm>`.

Yazım sırası (kolaydan zora, sonuçlar hazırken):

| Gün | Bölüm | Kim |
|---|---|---|
| 8 Ara | [ ] III. Problem Formulation (`docs/model.md`'den) · [ ] V. Experimental Setup | A · B |
| 9 Ara | [ ] IV. Method · [ ] VI. Results and Discussion | A · A+B |
| 10 Ara | [ ] II. Related Work · [ ] I. Introduction · [ ] VII. Conclusion and Limitations · [ ] Abstract + Index Terms | B · A · B · A |

Kontrol listesi:
- [ ] Problem sınıfı açıkça yazıldı (MILP, NP-hard, TOPTW varyantı)
- [ ] Yöntem seçimi gerekçelendirildi ("neden bu yöntem bu yapıya uyuyor?")
- [ ] Baseline'lar var (greedy, LP sınırı)
- [ ] Eleştirel değerlendirme: sınırlılıklar, LP dualinin integer problemde yaklaşık olması, sentetik tercih verisi
- [ ] Her figür ve tablo bir script'e bağlı
- [ ] **AI Usage Statement** (`docs/ai_usage.md`'den)

---

## Faz 7 — Graphical Abstract + Teslim Hazırlığı · 11 Aralık

| Görev | Kim |
|---|---|
| [ ] Graphical abstract: tek görsel, problem → model → yöntem → ana sonuç (`figures/graphical_abstract.pdf`/`.png`). Demo haritalarından (açık hava vs yağmur rotası) yararlanılabilir | B |
| [ ] Repo temizliği: gereksiz dosyalar, README son hali, `requirements.txt` sabit sürümler | A |
| [ ] Temiz bir ortamda baştan kurulum + tüm deneyleri çalıştırma testi | B |

---

## Faz 8 — Son Okuma + Teslim · 12–13 Aralık

- [ ] Paper'ı ikimiz baştan sona okuruz (dil, sayfa sınırı, referans formatı, figür okunurluğu)
- [ ] PDF + repo linki + graphical abstract teslim edildi
- [ ] `main` üzerinde `v1.0-submission` tag'i

---

## Sonra: Sunum (15. hafta)

- [ ] 15 dakikalık slaytlar (paper figürlerinden)
- [ ] Canlı demo provası: hava "yağmurlu" yapılınca haritadaki rotanın değişmesi, λ kaydırılınca adil plana geçiş, zaman simülasyonunun oynatılması
- [ ] Yedek: internet/solver sorununa karşı önceden kaydedilmiş haritalar hazır
- [ ] Olası sorulara hazırlık: *Neden MILP? Neden SA? Gap neden bu kadar? Dual değerler integer problemde ne anlama geliyor? Bu neden bir bilgisayar mühendisliği problemi?*

---

## Kesilecekler listesi (zaman yetmezse, sırayla)

1. Genetik Algoritma
2. Demo: "tahmin yanılırsa" senaryosu, ardından zaman simülasyonu (harita + kontroller kalır)
3. Gerçek yol ağı → kuş uçuşu × katsayı
4. E6 (grup tipleri) → E2 içine küçük bir alt deney olarak
5. Stokastik hava modeli (zaten opsiyonel)
