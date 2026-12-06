# Görev listesi

Görevler yukarıdan aşağıya yapılır. Her görev `GOREV_SABLONU.md`'ye uyar. Yapılan görev `[x]` ile işaretlenir.
Biten görevler (G-001 … G-092 ve sonrası) `BACKLOG_ARSIV.md`'de; bağımlılık satırı ("Önce G-0xx bitmeli") arşivdeki görevi bitmiş sayar.

## Yeni hedef: TradingView benzeri özel site (2026-11-29, Yağız onayı)

Onaylanan ekran taslağında üç ekran var: grafik ve atölye, yapay zeka araştırması, Finansallar. Kararlar ve gerekçeleri `KARARLAR.md`'de (2026-11-29 · Yeni hedef). Sıra:
1. Veri ve web iskeleti (G-073 … G-077).
2. Ekranın parçaları (aşağıdaki taslak).
3. En son giriş, kod yalıtımı ve yayın.

"**Yapan:** Claude" yazan görevleri ajan almaz (bkz. `KARARLAR.md`).

## Durma noktası (2026-12-01, Yağız)

Ajan G-093 ve G-094 bitince durur. Yeni `## [ ]` görevi Yağız onaylamadan eklenmez (Claude dahil).
- **Neden çalışır:** Ajan, model çağırmadan önce sıradaki görevi seçer (`ajan.py --sec`). Bekleyen görev yoksa
  çalışma birkaç saniyede biter: model isteği yok, ücretli Gemini'ye geçilmez, para harcanmaz.
- **Saatlik çalışma:** Sürer ama boşta biter; depo herkese açık olduğu için GitHub Actions ücretsiz.
- **Bölünen görev:** Bir görev bölünürse kalan parçası aynı işin devamıdır ve yapılır; yeni konu açılmaz.
- **Yeniden başlatmak için:** Yağız'ın onayladığı görevler `## [ ]` başlığıyla buraya eklenir.

## Çekirdeği ekrana bağlama turu (2026-12-06, Yağız onayı: "bu adımları uygulayalım")

Program gerçek işlem yapmaz (Yağız, 06.12): sadece takip, izleme ve strateji testi. Sıra: G-111 test varsayımları → G-112 parametre taraması → G-113 sonuçları saklama ve karşılaştırma → G-114 izleme listesinde son fiyat ve günlük değişim → G-115 dış veri katmanı (faiz, enflasyon, kur). İş bölümü (Yağız, 06.12: "Gemini'yi kullan; kilit kısımları sen yaz ve tasarla"): Claude tasarımı, kabul testlerini, güvenlik ve final dönemi korumasını, kod çalıştıran bölümü ve web ekranını yazar; saf Python hesapları ve veri katmanı ajana (Gemini) görev olarak verilir.

## [x] G-112: Parametre taraması hesabı (`sweep_report`)

**Hedef:** Bir Python stratejisinin parametre kombinasyonlarının sonuçlarından tarama raporu çıkaran saf fonksiyon: kombinasyon tablosu, en iyinin deflated Sharpe'ı ve kayan pencere (eğitimde seç, sonraki yılda ölç). API yolu (`web/sweep_api.py`), kodu çalıştıran `run_strategy_code_grid` ve güvenlik hazır (Claude yazdı); bu görev sadece hesabı yazar.

**Bitme şartı (test):**
- Yeni modül `src/stratlab/validation/code_sweep.py`, tek dışa açık fonksiyon:
  `sweep_report(results, close, cost_bps=0.0, options=None, train_years=3, test_years=1) -> dict`
  - `results`: `run_strategy_code_grid(...)["results"]` biçiminde liste: `{"params": dict, "positions": pd.Series | None, "error": str | None}`.
  - `close`: ölçüm kapanış serisi (tarih indeksli). `options`: `run_backtest`'e aynen geçen ek seçenekler (`execution`, `open_prices`, `borrow_bps`); `None` ise boş.
- Her çalışan kombinasyon (`error` yok) için:
  - sermaye = `run_backtest(close, positions, cost_bps=cost_bps, **options)["equity"]`;
  - `total_return`, `sharpe`, `max_drawdown` = `stratlab.metrics.equity_metrics(sermaye)`; `trades` = `trade_count(positions)` (int).
  - Sayılar `stratlab.metrics.finite_or_none` ile temizlenir; **Sharpe sonlu değilse 0.0 yazılır** (hiç pozisyon almayan kombinasyon: getiri 0, Sharpe 0).
- Dönen sözlüğün anahtarları tam olarak: `combos`, `best`, `benchmark`, `deflated_sharpe`, `walk_forward`.
  - `combos`: çalışanlar Sharpe'a göre büyükten küçüğe (eşitlikte `results` sırası korunur), her biri `{"params", "total_return", "sharpe", "max_drawdown", "trades"}`; sonra hata verenler `results` sırasıyla, her biri `{"params", "error"}`.
  - `best`: `combos[0]`.
  - `benchmark`: al-tut, `run_buy_and_hold(close, cost_bps=cost_bps, **options)` sermayesinin `{"total_return", "sharpe", "max_drawdown"}` metrikleri.
  - `deflated_sharpe`: çalışan kombinasyon sayısı 2'den azsa `None`. Değilse `stratlab.validation.dsr.deflated_sharpe(en iyinin günlük getirileri, n_trials=çalışan sayısı, var_sr=günlük Sharpe'ların varyansı)`; günlük getiri = `sermaye.pct_change().dropna()`; bir kombinasyonun günlük Sharpe'ı = ortalama / standart sapma (standart sapma 0 ise 0.0); varyans `numpy.var(..., ddof=1)`. Sonuç `float`.
  - `walk_forward`: `walk_forward_splits(close.index, train_years=train_years, test_years=test_years)` pencere vermezse `None`. Verirse:
    - Her pencerede (eğitim, test): her çalışan kombinasyonun eğitim Sharpe'ı = `stratlab.metrics.sharpe(sermaye.loc[eğitim])` (sonlu değilse 0.0); en büyüğü seçilir (eşitlikte `combos` sırasında önce gelen).
    - `test_return` = seçilenin `sermaye.loc[test[-1]] / sermaye.loc[eğitim[-1]] - 1`; `bench_return` = aynı hesap al-tut sermayesiyle; `beat` = `test_return > bench_return` (Python `bool`).
    - `windows`: her pencere `{"train_start", "train_end", "test_start", "test_end"` (YYYY-AA-GG), `"params", "test_return", "bench_return", "beat"}`.
    - `count` (pencere sayısı), `beat` (geçilen pencere sayısı, int), `oos_total_return` = `∏(1 + test_return) - 1`, `oos_bench_return` = `∏(1 + bench_return) - 1`, `distinct_params` (seçilen farklı parametre takımı sayısı).
- Çalışan kombinasyon yoksa `ValueError`, mesajda "çalışan kombinasyon yok".
- Dönen değerlerin hepsi JSON'a yazılabilir olmalı: `float`, `int`, `bool`, `str`, `None`, `list`, `dict` (numpy türü yok).
- Kendi testlerin `tests/test_code_sweep.py`'de: sıralama ve hatalıların sonda olması; Sharpe'ı tanımsız kombinasyonun 0.0 olması; `options`'ın stratejiye ve al-tut'a geçmesi; deflated Sharpe'ın tek kombinasyonda `None` olması; kayan pencerede seçimin sadece eğitim verisine bakması (test yılının verisi değişince seçim değişmemeli); kısa veride `walk_forward` `None`.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g112.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli (ikinci bölümü `POST /api/strategy/sweep` yolunu senin fonksiyonunla uçtan uca dener).

**Dokunulacak dosyalar:** `src/stratlab/validation/code_sweep.py`, `tests/test_code_sweep.py`

**Kapsam dışı:** `src/stratlab/web/` altındaki her şey (yol hazır; `app.py` ve `sweep_api.py` değişmez), `strategies/sandbox.py`, `validation/sweep.py` (kayıtlı klasik stratejilerin taraması; ayrı modül, değişmez), ekran (G-116), final dönemi.

**Örnek girdi → çıktı:** iki kombinasyon (hep içeride, hep dışarıda) + yükselen 6 yıllık seri → `combos[0]["params"]` hep içeride olan; `walk_forward["count"]` → `3`; `deflated_sharpe` 0 ile 1 arasında.

## [x] G-116: Web ekranı: parametre taraması sekmesi

**Yapan:** Claude (Yağız onayı, 06.12). Ajan bu görevi almaz.

Önce G-112 bitmeli.

**Hedef:** Strateji panelinde "Parametre taraması" sekmesi: ızgara yazılır (koddan önerilir), "Tara"ya basılır; kombinasyon tablosu, en iyinin şans eseri olma olasılığı ve kayan pencere özeti görülür.

**Bitme şartı (test):**
- `sweep-grid.js` (saf, `tests/js/sweep-grid.test.mjs`): `parseGrid("hizli=10,20; yavas=50:150:50")` → `{hizli: [10, 20], yavas: [50, 100, 150]}`; hatalı yazımda Türkçe hata; `suggestGrid(kod)`: koddaki `parametreler={...}` sayılarından öneri.
- Tarayıcı (`tests/tarayici/test_strateji_paneli.py`): sekme, ızgara alanı, "Tara", özet kartları, kombinasyon tablosu, kayan pencere özeti; hatalı ızgarada Türkçe mesaj; test varsayımları (G-111) taramada da kullanılır.
- `sweep_api.py`'deki geçici "hesap henüz yazılmadı" (501) yolu kaldırılır; içe aktarma dosyanın başına alınır.

**Dokunulacak dosyalar:** `src/stratlab/web/static/js/sweep-grid.js`, `src/stratlab/web/static/js/strategy-sweep.js`, `src/stratlab/web/static/js/strategy.js`, `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/sweep_api.py`, `tests/js/sweep-grid.test.mjs`, `tests/tarayici/test_strateji_paneli.py`

**Kapsam dışı:** Final döneminde tarama, çok sembollü tarama, en iyi parametreyi koda otomatik yazma.

**Örnek girdi → çıktı:** `hizli=10,20,30; yavas=50,100` → 6 satır; üstte "En iyi Sharpe 1,12 · Deflated Sharpe 0,71 · Kayan pencere: 3 / 5 yılda al-tut'tan iyi".

## [x] G-113: Sonuç geçmişi ve karşılaştırma (`results/history.py`)

**Hedef:** Ekrandan yapılan testlerin sonuçları (tek sembol, toplu, tarama) kalıcı olarak saklansın ve seçilen sonuçlar yan yana, deflated Sharpe ile karşılaştırılabilsin. Bu görev saf Python kaydı ve hesabı yazar; API yolları ve ekran ayrı görevde (G-117, Claude).

**Bitme şartı (test):**
- Yeni modül `src/stratlab/results/history.py`. Kayıtlar deneme veritabanındaki (`results/db.py` ile aynı SQLite dosyası) yeni `history` tablosunda durur; `trials` ve `runs` tablolarına dokunulmaz. Sözlük alanları JSON metni olarak saklanır ve okurken sözlüğe çevrilir.
- `record_result(db_path, entry) -> int` (yeni kaydın `id`'si). `entry` anahtarları:
  - zorunlu: `kind` (`"tek"` | `"toplu"` | `"tarama"`), `strategy` (boş olmayan metin), `target` (sembol ya da liste adı), `period` (`"gelistirme"` | `"final"`), `cost_bps` (≥ 0), `assumptions` (sözlük), `params` (sözlük), `metrics` (sözlük: `total_return`, `sharpe`, `max_drawdown`, `trades`), `benchmark` (sözlük: `total_return`, `sharpe`, `max_drawdown`), `start`, `end` (YYYY-AA-GG);
  - isteğe bağlı: `stats` (sözlük `sr_daily`, `skew`, `kurt`, `n_days` ya da `None`), `code` (metin ya da `None`), `created_at` (ISO; verilmezse şimdiki UTC zamanı, saat dilimiyle).
  - Eksik zorunlu anahtar, geçersiz `kind`/`period`, boş `strategy`, negatif `cost_bps`, sözlük olmayan `metrics` → `ValueError`; mesajda alanın adı geçer; hiçbir şey kaydedilmez. Veritabanının klasörü yoksa oluşturulur.
- `list_results(db_path, kind=None, strategy=None, target=None, limit=200) -> list[dict]`: en yeni önce (`created_at`, eşitlikte `id` büyükten küçüğe); filtreler tam eşleşme; her satırda `id` ve `code` dışındaki bütün alanlar. Veritabanı dosyası yoksa `[]` döner ve dosya **oluşturulmaz**.
- `get_result(db_path, id) -> dict`: `code` dahil bütün alanlar; yoksa (ya da dosya yoksa) `KeyError`.
- `delete_result(db_path, id)`: siler; yoksa `KeyError`.
- `daily_stats(equity) -> dict | None`: sermaye eğrisinin günlük getirilerinden (`pct_change().dropna()`) `sr_daily` (ortalama / standart sapma), `skew`, `kurt` (`kurt() + 3`), `n_days`; 30 günden az getiri ya da standart sapma 0 ise `None`. Değerler Python `float`/`int` (numpy türü değil).
- `comparison(db_path, ids) -> list[dict]`: verilen sırada satırlar; her satır tam olarak şu anahtarlar: `id`, `created_at`, `kind`, `strategy`, `target`, `period`, `params`, `cost_bps`, `assumptions`, `start`, `end`, `total_return`, `sharpe`, `max_drawdown`, `trades`, `bench_total_return`, `bench_sharpe`, `excess_return` (= `total_return − bench_total_return`), `beat` (`sharpe > bench_sharpe`, Python `bool`; biri `None` ise `False`), `deflated_sharpe`, `n_trials`. Olmayan `id` → `KeyError`.
  - `n_trials` = `max(count_trials(db_path, dönem), o dönemdeki geçmiş kaydı sayısı)` (dönem: satırın `period`'u; `count_trials` bütün kaynakları sayar).
  - `deflated_sharpe`: satırın `stats`'ı yoksa `None`. Aynı dönemdeki `stats`'lı kayıt sayısı 2'den azsa `None`. Değilse `probabilistic_sharpe(sr_daily, expected_max_sharpe(n_trials, var_sr), n_days, skew, kurt)`; `var_sr` = aynı dönemdeki bütün `stats`'lı kayıtların `sr_daily` değerlerinin `numpy.var(..., ddof=1)`'i. Sonuç `float`.
- Kendi testlerin `tests/test_history.py`'de: her madde; ayrıca iki ayrı veritabanı dosyasının birbirini etkilemediği ve aynı dosyaya art arda 50 kaydın sırasının korunduğu.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g113.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/stratlab/results/history.py`, `tests/test_history.py`

**Kapsam dışı:** `src/stratlab/results/db.py` (değişmez; `count_trials` oradan içe aktarılır), `src/stratlab/web/` altındaki her şey, ekran, sonuçların otomatik kaydı (G-117), sermaye eğrisinin saklanması.

**Örnek girdi → çıktı:** `record_result(db, {...})` → `1`; `list_results(db)[0]["strategy"]` → `"Ortalama kesişimi"`; `comparison(db, [1])[0]["excess_return"]` → `0.12`.

## [x] G-114: İzleme listesinde son fiyat ve günlük değişim

**Yapan:** Claude (Yağız onayı, 06.12). Ajan bu görevi almaz.

**Hedef:** Sağ paneldeki listede her sembolün yanında son kapanış fiyatı ve günlük değişimi görünsün (takip ve izleme).

**Bitme şartı (test):**
- API `GET /api/quotes?symbols=A,B,C` (`src/stratlab/web/quotes_api.py`, `tests/test_quotes_api.py`): her sembol için `{symbol, close, prev_close, change, date}`; `change` = son kapanış / önceki kapanış − 1. Veri grafiğin kullandığı depodan (gerekirse yenilenir). Verisi alınamayan sembol `close: null` ve `error` ile döner; diğerleri etkilenmez. Bilinmeyen sembol reddedilmez, hata satırı olur. En fazla 60 sembol; boş liste 422.
- Ekran (`tests/tarayici/test_listelerim.py`): liste satırında fiyat ve renkli yüzde değişim; liste ya da sembol değişince korunur; fiyatlar gelmeden liste kullanılabilir (satırlar hemen çizilir, fiyatlar sonradan dolar); kullanıcı listelerinde de görünür.

**Dokunulacak dosyalar:** `src/stratlab/web/quotes_api.py`, `src/stratlab/web/app.py`, `src/stratlab/web/static/js/list-panel.js`, `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/js/state.js`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `tests/test_quotes_api.py`, `tests/tarayici/test_listelerim.py`

**Kapsam dışı:** Canlı (gün içi) fiyat, kendiliğinden yenileme, değişime göre sıralama, fiyat alarmı.

**Örnek girdi → çıktı:** `GET /api/quotes?symbols=THYAO.IS` → `[{"symbol": "THYAO.IS", "close": 158.82, "prev_close": 151.61, "change": 0.0475, "date": "2026-11-27"}]`.

## [x] G-115: Dış veri katmanı: yayın tarihli makro seriler (`data/macro.py`)

**Hedef:** Enflasyon gibi dış seriler **yayın tarihiyle** saklansın ve "o gün bilinen değer" sorulabilsin; böylece testler ve ileride nedensellik sınamaları geleceğe bakmaz. Sermaye eğrisi enflasyondan arındırılabilsin (reel getiri). Bu görev saf Python katmanını yazar; gerçek veriyi indiren iş akışı ve ekran ayrı görevde (Claude).

**Bitme şartı (test):**
- Yeni modül `src/stratlab/data/macro.py`. Klasör: `STRATLAB_MAKRO_DIR` ortam değişkeni, yoksa depo kökündeki `veri/makro` (`data/rates.py`'deki `_REPO_RATES_DIR` gibi dosyanın yerinden hesaplanır).
- Dosya biçimi `<klasör>/<ad>.csv`, sütunlar tam olarak `period,value,published`: `period` değerin ait olduğu dönem (YYYY-AA-GG), `published` değerin kamuya açıklandığı gün. Seri adı `^[a-z0-9_]{1,40}$`; değilse okurken `KeyError`, yazarken `ValueError` (mesajda "ad").
- `load_series(name) -> pd.DataFrame`: sütunlar `period`, `value`, `published` (tarihler `datetime64`, `value` `float`), `period`'a göre sıralı, indeks 0..n-1. Dosya yoksa `KeyError` (mesajda ad). Doğrulama hataları `ValueError`, Türkçe mesajla:
  - eksik sütun → mesajda sütunun adı; `period` artan sırada değil → "sıralı"; aynı `period` iki kez → "iki kez"; `published < period` → "yayın tarihi"; sayı olmayan `value` → "sayı".
- `save_series(name, frame)`: aynı doğrulamadan geçirir, sonra atomik yazar (geçici dosya + `os.replace`; hata olursa eski dosya bozulmaz, `.tmp` kalmaz). Tarihler `YYYY-AA-GG`, satır sonu `\n`, değerler `repr(float)` gibi (`310.0`, `311.5`).
- `as_of(series, index) -> pd.Series`: `series` ad ya da `load_series` tablosu. Her gün için **o gün ya da daha önce yayımlanmış** satırlar arasından `period`'u en yeni olanın değeri; hiçbiri yayımlanmamışsa `NaN`. Dönen serinin indeksi `pd.DatetimeIndex(index)`, adı serinin adı (tablo verildiyse `None`).
- `list_series() -> list[dict]`: `<klasör>/seriler.csv` kataloğundaki sırayla (sütunlar `name,title,unit,frequency,source`); her biri bu beş alan + `rows` (dosyadaki satır sayısı; dosya yoksa 0), `last_period`, `last_published` (YYYY-AA-GG; dosya yoksa `None`). Katalog yoksa `[]`.
- `parse_fred_csv(text, lag_days) -> pd.DataFrame`: FRED'in CSV çıktısını (`observation_date,<KOD>` başlıklı; eksik değer `.`) tabloya çevirir; eksik değerli satırlar atlanır; `published = period + lag_days gün`. Başlık FRED biçiminde değilse `ValueError` (mesajda "FRED"); `lag_days < 0` → `ValueError` (mesajda "lag_days").
- `real_equity(equity, price_index) -> pd.Series`: `equity / (price_index / price_index.iloc[0])`. İndeksler aynı değilse `ValueError` (mesajda "tarih"); `price_index`'te `NaN` varsa `ValueError` (mesajda "enflasyon verisi").
- Kendi testlerin `tests/test_macro.py`'de: her madde; ayrıca `as_of`'un aynı gün yayımlanan iki dönemde en yeni dönemi seçtiği ve boş indeksle boş seri döndürdüğü.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g115.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/stratlab/data/macro.py`, `tests/test_macro.py`

**Kapsam dışı:** Gerçek veri dosyaları ve internetten indirme (sayı uydurma: `veri/makro/` altına dosya ekleme), `data/rates.py` (faiz verisi; değişmez), `src/stratlab/web/` altındaki her şey, ekran.

**Örnek girdi → çıktı:** Ocak TÜFE'si 5 Şubat'ta yayımlandıysa `as_of("tufe_tr", ["2024-02-04", "2024-02-05"])` → `[NaN, 100.0]`.

## [x] G-118: Gerçek enflasyon verisi ve strateji sonucunda reel getiri

**Yapan:** Claude (Yağız onayı, 06.12: "devam"). Ajan bu görevi almaz.

Önce G-115 bitmeli.

**Hedef:** ABD, Türkiye, Almanya ve Birleşik Krallık TÜFE'si kaynaktan (FRED, OECD) indirilip `veri/makro/` altında dursun; strateji testinin sonucu enflasyondan arındırılmış (reel) getiriyi de göstersin.

**Bitme şartı (test):**
- Katalog `veri/makro/seriler.csv` (G-115 sütunları + `provider`, `code`, `lag_days`, `currency`): `cpi_us` (FRED CPIAUCSL, USD), `tufe_tr` (OECD, TRY), `cpi_de` (OECD, EUR), `cpi_uk` (OECD, GBP); gecikme 45 gün.
- `python -m stratlab.data.macro_update` (`update_all(fetch, folder)`): katalogdaki serileri indirir (FRED ve OECD çıktısı ayrı ayrıştırılır; OECD çıktısında birden fazla seri varsa hata), `published = dönem + lag_days` ile yazar. Kaynak bozuk, boş, eskisinden kısa ya da pozitif olmayan değerli ise o seri yazılmaz ve eski dosya kalır; bir serinin hatası diğerlerini durdurmaz; değişiklik yoksa dosya değişmez.
- İş akışı `.github/workflows/makro-veri.yml`: ayda bir ve elle; fark varsa `altyapi/makro-<tarih>` dalında öneri açar, kendiliğinden birleştirmez. Betik değişen önerilerde canlı kaynakla denenir (öneri açmadan).
- `POST /api/strategy/test` cevabında `real`: `series`, `title`, `last_period`, `inflation`, `total_return`, `benchmark_total_return`. Seri ölçüm para birimine göre seçilir (USD ölçümü ya da USD varlık → `cpi_us`; TRY → `tufe_tr`; EUR → `cpi_de`; GBP → `cpi_uk`) ve her gün **o gün yayımlanmış** son değerle hizalanır.
- Veri yoksa, para birimi için seri tanımlı değilse, test seriden önce başlıyorsa ya da seri testin sonunu kapsamıyorsa (son yayından 75 günden fazla sonra) `real` `null` olur ve nedeni `notes`'ta yazar; son değer ileri taşınmaz.
- Ekran: özet kartlarının altında tek satır "Reel getiri · Reel al-tut · Enflasyon (dönem)"; notlarda hangi seriyle arındırıldığı. Veri yokken satır görünmez, not görünür.
- Testlerde makro klasörü geçicidir (`STRATLAB_MAKRO_DIR`); testler depodaki veriye bağlı değildir.

**Dokunulacak dosyalar:** `src/stratlab/data/macro_update.py`, `src/stratlab/web/real_returns.py`, `src/stratlab/web/app.py`, `src/stratlab/web/static/js/strategy.js`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/index.html`, `veri/makro/seriler.csv`, `veri/makro/README.md`, `.github/workflows/makro-veri.yml`, `tests/conftest.py`, `tests/test_macro_update.py`, `tests/test_real_returns.py`, `tests/tarayici/test_strateji_paneli.py`

**Kapsam dışı:** Toplu test, tarama ve geçmiş sayfasında reel getiri; reel Sharpe ve reel düşüş; euro bölgesi ortalaması (EUR için Almanya kullanılır); makro serileri grafikte gösterme; faiz verisi (`data/rates.py`).

**Örnek girdi → çıktı:** nominal +%100, dönemde enflasyon +%60 → `real.total_return` = `2.0 / 1.6 − 1` = `0.25`.

## [x] G-117: Web ekranı: sonuç geçmişi ve karşılaştırma

**Yapan:** Claude (Yağız onayı, 06.12). Ajan bu görevi almaz.

Önce G-113 bitmeli.

**Hedef:** Tek sembol, toplu test ve tarama sonuçları kendiliğinden geçmişe kaydedilsin; "Geçmiş" sayfasında listelensin, seçilenler yan yana (deflated Sharpe ile) karşılaştırılsın, silinebilsin.

**Bitme şartı (test):**
- API (`src/stratlab/web/history_api.py`): `GET /api/history`, `GET /api/history/{id}`, `DELETE /api/history/{id}` (kendi sayfamızdan), `POST /api/history/compare`. Test, toplu test ve tarama yolları başarılı sonucu `record_result` ile kaydeder.
- Ekran: üst çubukta "Geçmiş" sayfası; tablo (tarih, strateji, hedef, dönem, getiri, Sharpe, al-tut); satır seçip "Karşılaştır"; "Kodu aç" stratejiyi editöre yükler; iki basışla silme.

**Dokunulacak dosyalar:** `src/stratlab/web/history_api.py`, `src/stratlab/web/app.py`, `src/stratlab/web/batch_api.py`, `src/stratlab/web/sweep_api.py`, `src/stratlab/web/static/js/history.js`, `src/stratlab/web/static/js/pages.js`, `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `tests/test_history_api.py`, `tests/tarayici/test_gecmis_sayfasi.py`

**Kapsam dışı:** Sermaye eğrilerini saklama ve üst üste çizme, dışa aktarma.

**Örnek girdi → çıktı:** iki test yap → "Geçmiş"te iki satır → ikisini seç, "Karşılaştır" → yan yana tablo.

## [x] G-111: Test varsayımları: ertesi gün açılışı, ödünç maliyeti, USD bazında ölçüm

**Yapan:** Claude (Yağız onayı, 06.12). Ajan bu görevi almaz.

**Hedef:** Strateji testi ve toplu test, geçmişteki varsayılan alım satımı daha gerçekçi hesaplayabilsin. Çekirdek hazır (G-056 … G-058); bu görev ekrana bağlar. Gerçek emir gönderilmez; bunlar sadece testin hesap varsayımlarıdır.

**Bitme şartı (test):**
- `src/stratlab/web/assumptions.py`: `Assumptions` (`execution`: `close` | `next_open`; `borrow_bps` 0–5000; `currency`: `local` | `USD`), fiyatları ölçüm para birimine çeviren ve motor seçeneklerini üreten yardımcılar.
- `POST /api/strategy/test` ve `POST /api/strategy/batch` isteğe bağlı `assumptions` alır (`tests/test_assumptions_api.py`):
  - `next_open`: sonuç, motorun açılış fiyatıyla hesabına eşit ve `close` sonucundan farklı. Açılış fiyatı olmayan günlerde önceki kapanış kullanılır ve not düşülür.
  - `borrow_bps`: açığa satan stratejide getiriyi düşürür; sadece alan stratejide etkisizdir.
  - `USD`: TRY varlık USD/TRY, EUR varlık EUR/USD kuruyla çevrilir; strateji kodu yine yerel fiyatı görür (pozisyonlar değişmez). Kur verisi yoksa Türkçe hata (tek sembolde 400, toplu testte o sembol `errors`'ta).
  - Geçersiz değer 422. Verilmezse eski davranış (kapanış, 0, yerel): var olan testler değişmeden geçer.
  - Cevapta `assumptions` ve `notes`.
- Ekran (`tests/tarayici/test_strateji_paneli.py`): "Varsayımlar" düğmesi ve penceresi (işlem zamanı, ödünç maliyeti, ölçüm para birimi); seçim tarayıcıda saklanır; özet başlığında görünür; hem "Test et" hem "Toplu test et" kullanır. Ekranın varsayılanı ertesi gün açılışı.

**Dokunulacak dosyalar:** `src/stratlab/web/assumptions.py` (yeni), `src/stratlab/web/app.py`, `src/stratlab/web/batch_api.py`, `src/stratlab/web/static/js/assumptions.js` (yeni), `strategy.js`, `strategy-batch.js`, `api.js`, `index.html`, `app.css`, testler.

**Kapsam dışı:** Nakit getirisi (faiz) seçeneği: G-115'teki veriyle. Araştırma ajanının değerlendirmesi (kapanışta işlem varsayar; ayrı karar). Saatlik veride test.

**Örnek girdi → çıktı:** `assumptions: {"execution": "next_open", "currency": "USD"}` + THYAO.IS → sonuç USD bazında, işlemler ertesi gün açılışından.

## [x] G-110: Sadeleştirme 2: ön yüzde `app.js`'yi bölmek ve ortak yardımcıları tek yere toplamak

**Yapan:** Claude (Yağız onayı, 06.12: sınırlı sadeleştirme turu). Ajan bu görevi almaz.

**Hedef:** Her web görevinin dokunduğu `app.js` (1026 satır) konu başına modüllere bölünsün; sayfa modüllerinde kopyalanmış yardımcılar tek yerde dursun. Ekranın davranışı değişmez.

**Bitme şartı (test):**
- Var olan bütün tarayıcı testleri (`tests/tarayici`) **değişmeden** geçer.
- `app.js` en fazla 550 satır. Yeni modüller: `state.js` (ortak durum), `dom.js` (`$`, `element`, `span`, `card`, durum mesajı), `indicator-panel.js` (grafikteki göstergeler ve ayar penceresi), `financials-view.js` (Finansallar sekmesi), `list-panel.js` (sağ paneldeki listeler).
- `$` ve `element` sadece `dom.js`'de tanımlı; `isMissing`, `percent`, `decimal`, `tone`, `isoDay` sadece `format.js`'de (`tests/test_web_frontend.py`).
- `format.js`'ye taşınan biçim fonksiyonlarının birim testleri (`tests/js/format.test.mjs`): `percent(0.123, true)` → `+%12,3`; `decimal(null)` → `–`; `tone(-1)` → `asagi`; `isoDay("2024-11-29")` → `29.11.2024`.
- Tarayıcı konsolunda hata yok (tarayıcı testleri bunu zaten sınar).

**Dokunulacak dosyalar:** `src/stratlab/web/static/js/` altındaki dosyalar, `tests/test_web_frontend.py`, `tests/js/format.test.mjs`.

**Kapsam dışı:** Davranış ya da görünüş değişikliği, `index.html`, `app.css`, sunucu tarafı. Tarayıcı sayfasındaki tek ondalıklı RSI biçimi ve fiyat biçimleri yerel kalır (farklı hane sayısı).

**Örnek girdi → çıktı:** `import { $, element } from './dom.js'` her sayfa modülünde aynı.

## Faiz ve reel getiri turu (2026-12-06, Yağız onayı: "şimdi sırayla devam et")

Sorun: ekrandaki testlerde boşta duran para faiz kazanmıyor ve Sharpe faiz düşülmeden ölçülüyor. Faiz yüksekken (TRY) bu, çoğu zaman nakitte duran stratejileri olduğundan kötü, Sharpe'ı ise olduğundan iyi gösterir. Çekirdekte karşılığı var (`run_backtest(cash_returns=…)`, `sharpe(cash_returns=…)`, `data/rates.py`; G-051, G-052); bu tur onu ekrandaki bütün testlere bağlar ve reel getiriyi toplu test, tarama ve geçmişe taşır. Sıra: G-119, G-120, G-121 (ajan; birbirinden bağımsız saf Python) → G-122 (Claude; API ve ekran).

## [x] G-119: Nakit getirisi serileri (`data/cash.py`)

**Hedef:** Bir test için iki günlük seri tek çağrıyla hazırlansın: boşta duran paranın kazandığı getiri (ölçüm para biriminde) ve Sharpe'ın ölçüleceği risksiz getiri. Faiz verisi eksikse sessizce 0 sayılmasın, not düşülsün.

**Bitme şartı (test):**
- Yeni modül `src/stratlab/data/cash.py`, tek dışa açık fonksiyon:
  `cash_series(index, asset_currency, measure_currency=None, usd_per_unit=None, rates_dir=None) -> dict`
  - Döner: `{"idle": pd.Series, "risk_free": pd.Series, "notes": list[str]}`; iki serinin indeksi `pd.DatetimeIndex(index)`, `NaN` yok.
  - `measure_currency` verilmezse `asset_currency` sayılır. `rates_dir` aynen `stratlab.data.rates.load_rates`'e geçer (`None` ise varsayılan klasör).
  - Yerel nakit getirisi = `stratlab.data.rates.daily_cash_returns(index, load_rates(asset_currency, rates_dir))` (yeniden yazma; bu iki fonksiyonu kullan).
  - Ölçüm parası varlığın parasıyla aynıysa: `idle` = `risk_free` = yerel nakit getirisi (`usd_per_unit` kullanılmaz).
  - Ölçüm parası `"USD"`, varlığın parası başka ise: `idle` = `(1 + yerel) × (usd_per_unit / usd_per_unit.shift(1)) − 1` (ilk gün 0); `risk_free` = USD'nin nakit getirisi (`daily_cash_returns(index, load_rates("USD", rates_dir))`). `usd_per_unit`: 1 birim yerel paranın dolar değeri, `index` ile aynı tarihlerde.
- Hatalar (`ValueError`):
  - ölçüm parası varlığın parası da `"USD"` de değilse → mesajda "USD";
  - çevrim gerekirken `usd_per_unit` verilmemişse, tarihleri `index` ile aynı değilse, `NaN` ya da pozitif olmayan değer içeriyorsa → mesajda "usd_per_unit".
- Notlar (önce varlığın parası, sonra ölçüm parası; aynı para bir kez; `index` boşsa not yok):
  - faiz dosyası yok ya da boş → `"{PARA} için faiz verisi yok; nakit getirisi 0 sayıldı."`
  - `index[0]` ilk faiz tarihinden önce → `"{PARA} faiz verisi {YYYY-AA-GG} tarihinde başlıyor; daha eski günlerde nakit getirisi 0 sayıldı."`
- Kendi testlerin `tests/test_cash.py`'de: aynı para; USD ölçümü (kur sabitken `idle` yerel getiriye eşit); her hata; iki not; boş indeks.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g119.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/stratlab/data/cash.py`, `tests/test_cash.py`

**Kapsam dışı:** `src/stratlab/data/rates.py` ve `veri/faiz/` (değişmez), `src/stratlab/web/` altındaki her şey, kur verisini okumak (kur dışarıdan verilir), enflasyon.

**Örnek girdi → çıktı:** TRY faizi %45, ardışık iki işlem günü → `cash_series(index, "TRY")["idle"].iloc[1]` = `1.45 ** (1/365) − 1`.

## [x] G-120: Tarama raporunda ve sonuç istatistiğinde Sharpe faize göre (`risk_free`)

**Hedef:** Parametre taraması ve sonuç geçmişi, Sharpe'ı risksiz getirinin üstündeki fazla getiriyle ölçebilsin; böylece çoğu zaman nakitte durup faiz toplayan kombinasyon "en iyi" görünmesin.

**Bitme şartı (test):**
- `src/stratlab/validation/code_sweep.py`: `sweep_report(..., risk_free: pd.Series | None = None)` (yeni, sonda, adla verilen parametre). `None` ise bütün çıktılar bugünküyle aynı.
- `risk_free` verilmişse (günlük risksiz getiri, `close` ile aynı tarihlerde):
  - tarihleri `close.index` ile aynı değilse ya da `NaN` içeriyorsa `ValueError` (mesajda "risk_free");
  - her kombinasyonun ve al-tut'un `sharpe` değeri `stratlab.metrics.equity_metrics(sermaye, risk_free)["sharpe"]` (yani `sharpe(sermaye, cash_returns=risk_free)`); `total_return` ve `max_drawdown` değişmez; sıralama ve `best` bu Sharpe'a göre;
  - deflated Sharpe: günlük getiri yerine günlük **fazla** getiri (`sermaye.pct_change().dropna() − risk_free`) kullanılır; hem kombinasyonların günlük Sharpe'larında (fazla getirinin ortalaması / getirinin standart sapması; `metrics.basic.sharpe` ile aynı payda — ajanın seçimi, 06.12'de kabul edildi, bkz. `KARARLAR.md`) hem `deflated_sharpe`'a verilen en iyi seride;
  - kayan pencere: eğitim Sharpe'ı `sharpe(sermaye.loc[eğitim], cash_returns=risk_free)`; `test_return` ve `bench_return` hesabı değişmez.
- `src/stratlab/results/history.py`: `daily_stats(equity, risk_free: pd.Series | None = None)`. Verilmişse dört istatistik (`sr_daily`, `skew`, `kurt`, `n_days`) fazla getiri serisinden (`equity.pct_change().dropna() − risk_free`) hesaplanır; `risk_free` getirinin bütün günlerini kapsamıyorsa ya da `NaN` içeriyorsa `ValueError` (mesajda "risk_free"). `None` döndüren koşullar aynı kalır (30 günden az ya da standart sapma ~0), fazla getiri üzerinden: hep nakitte duran sermaye için `None`.
- Kendi testlerin `tests/test_code_sweep_risk_free.py`'de: `risk_free=None` ile çıktının değişmediği; sıfırlardan oluşan `risk_free` ile Sharpe'ların aynı kaldığı; hatalar; `daily_stats`'ın iki hali.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g120.py` (parametreler eklenene kadar kendini atlar; görev bitince **atlanmadan** geçmeli).

**Dokunulacak dosyalar:** `src/stratlab/validation/code_sweep.py`, `src/stratlab/results/history.py`, `tests/test_code_sweep_risk_free.py`

**Kapsam dışı:** `src/stratlab/metrics/` (değişmez; `sharpe` ve `equity_metrics` zaten `cash_returns` alıyor), `src/stratlab/validation/dsr.py`, `record_result` ve `comparison` (değişmez), `src/stratlab/web/` altındaki her şey.

**Örnek girdi → çıktı:** günlük %0,06 faizde, on günde bir içeride olan kombinasyonun nominal Sharpe'ı 2,16, faize göre −0,22; hep içeride olanınki 1,73 ve 0,96 → `risk_free` ile `best` hep içeride olandır.

## [x] G-121: Portföy hesabında nakit getirisi (`run_portfolio`, `evaluate_candidate`)

**Hedef:** Toplu testin portföy özeti de boşta duran paraya faiz işletsin ve Sharpe'ı faize göre ölçsün (tek varlık motoru bunu zaten yapıyor).

**Bitme şartı (test):**
- `src/stratlab/engine/portfolio.py`: `run_portfolio(closes, weights, cost_bps=0.0, cash_returns: pd.Series | None = None)`.
  - `None` ise sonuç bugünküyle bit bit aynı.
  - Verilmişse: gün t (t ≥ 1) getirisine `(1 − Σ|w_{t−1}|) × cash_returns[t]` eklenir (açık pozisyon da sermaye kullanır: mutlak ağırlık). Maliyet hesabı ve çarpanların sırası değişmez.
  - `cash_returns` tarihleri `closes.index` ile aynı değilse ya da `NaN` içeriyorsa `ValueError` (mesajda "cash_returns").
  - Tek varlıklı portföy, aynı pozisyonlarla `run_backtest(close, positions, cost_bps, cash_returns=…)` (kapanışta işlem) ile aynı sermayeyi vermeli.
- `src/stratlab/research/evaluate.py`: `evaluate_candidate(frames, positions, cost_bps, cash_returns: pd.Series | None = None, risk_free: pd.Series | None = None)`.
  - İkisi de `None` ise çıktı bugünküyle aynı.
  - `cash_returns` (boştaki paranın getirisi) verilmişse dört `run_portfolio` çağrısının hepsine (strateji, eşit ağırlık, iki kat maliyetli ikisi) geçer.
  - Sharpe'ın ölçüldüğü seri: `risk_free` verilmişse o, verilmemişse `cash_returns`; `metrics` ve `benchmark` `equity_metrics(sermaye, o seri)` ile hesaplanır. (İkisi ayrı olabilir: dolar bazında ölçümde boştaki TL'nin dolar getirisi `cash_returns`, dolar faizi `risk_free`.)
  - `risk_free` sermayenin bütün günlerini kapsamıyorsa `sharpe`'ın `ValueError`'u çıkar.
  - `cash_returns` hizalanmış kapanışların (`align_closes(frames)`) tarihleriyle aynı olmalı; değilse `run_portfolio`'nun `ValueError`'u çıkar.
- Kendi testlerin `tests/test_portfolio_cash.py`'de: `None` ile değişmezlik; tam yatırımlı portföyde fark olmaması; hiç pozisyonsuz portföyün sermayesinin `(1 + cash_returns).cumprod()` olması; hatalar.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g121.py` (parametreler eklenene kadar kendini atlar; görev bitince **atlanmadan** geçmeli).

**Dokunulacak dosyalar:** `src/stratlab/engine/portfolio.py`, `src/stratlab/research/evaluate.py`, `tests/test_portfolio_cash.py`

**Kapsam dışı:** `src/stratlab/engine/backtest.py` ve `src/stratlab/metrics/` (değişmez), `src/stratlab/research/session.py` (araştırma ajanı şimdilik faizsiz çağırır), `src/stratlab/web/` altındaki her şey, ödünç maliyeti.

**Örnek girdi → çıktı:** ağırlıklar hep `{A: 0.5, B: 0}`, günlük nakit getirisi %0,05 → her gün getiriye `0.5 × 0.0005` eklenir.

## [x] G-122: Web: boştaki nakde faiz, Sharpe faize göre; reel getiri toplu test, tarama ve geçmişte

**Yapan:** Claude (Yağız onayı, 06.12: "şimdi sırayla devam et"). Ajan bu görevi almaz.

Önce G-119, G-120 ve G-121 bitmeli.

**Hedef:** Ekrandaki bütün testlerde (tek sembol, toplu test, tarama) boşta duran para faiz kazansın ve Sharpe faize göre ölçülsün; reel getiri toplu testte, taramada ve geçmiş sayfasında da görünsün.

**Bitme şartı (test):**
- Test varsayımlarına `cash` eklenir: `"none"` (eski davranış; API'nin varsayılanı) ya da `"rate"` (ekranın varsayılanı). `"rate"`: boştaki nakit varlığın para biriminin faizini kazanır (USD ölçümünde kurla çevrilir); Sharpe ölçüm para biriminin faizine göre ölçülür (`cash_series`, G-119).
- `/api/strategy/test`, `/api/strategy/batch` (satırlar ve portföy özeti, G-121) ve `/api/strategy/sweep` (G-120) bu varsayımı uygular; faiz verisi eksikse cevabın `notes` alanında yazar.
- Geçmişe yazılan istatistik (deflated Sharpe için) faize göre hesaplanır (`daily_stats(risk_free=…)`, G-120).
- Reel getiri: toplu testte sembol satırlarında ve portföy özetinde; taramada en iyi kombinasyon ve al-tut için; geçmiş kayıtlarında (`metrics.real_total_return`) ve geçmiş sayfasında sütun olarak. Veri eksikse boş kalır, nedeni not olur.
- Ekran: "⚙" penceresinde "Boştaki nakit: faiz kazanır / kazanmaz"; düğme etiketinde görünür; Sharpe kartının açıklamasında "faize göre" yazar.
- Tarayıcı testleri: varsayım değişince sonuç değişir; faiz verisi yokken not görünür; toplu test ve geçmiş tabloları yeni sütunla çalışır.

**Dokunulacak dosyalar:** `src/stratlab/web/assumptions.py`, `src/stratlab/web/app.py`, `src/stratlab/web/batch_api.py`, `src/stratlab/web/sweep_api.py`, `src/stratlab/web/history_api.py`, `src/stratlab/web/real_returns.py`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/assumptions.js`, `src/stratlab/web/static/js/strategy.js`, `src/stratlab/web/static/js/strategy-batch.js`, `src/stratlab/web/static/js/strategy-sweep.js`, `src/stratlab/web/static/js/history.js`, `tests/test_assumptions_api.py`, `tests/test_batch_api.py`, `tests/test_sweep_route.py`, `tests/test_history_api.py`, `tests/test_real_returns.py`, `tests/test_cash_assumption.py`, `tests/tarayici/test_strateji_paneli.py`, `src/stratlab/web/static/js/dom.js`, `src/stratlab/research/evaluate.py` ve `src/stratlab/results/history.py` (sadece modül açıklamaları)

**Kapsam dışı:** Faiz dosyalarını kendiliğinden güncellemek (`veri/faiz/` elle güncelleniyor); araştırma ajanının değerlendirmesi (`research/session.py`); reel Sharpe.

**Örnek girdi → çıktı:** TRY faizi %40 iken yılın yarısında nakitte duran strateji: `cash: "none"` ile o yarıda getiri 0; `cash: "rate"` ile yaklaşık +%18.

## [x] G-123: Yapay zeka araştırması ekrandaki testlerle aynı varsayımlarla; faizli ve faizsiz karşılaştırma

**Yapan:** Claude (Yağız onayı, 06.12: "bir faizli bir de faizsiz şekilde karşılaştırma seçeneği koyalım"). Ajan bu görevi almaz.

Önce G-122 bitmeli.

**Hedef:** Araştırma sayfası adayları strateji paneliyle aynı test varsayımlarıyla (işlem zamanı, para birimi, nakit faizi) değerlendirsin ve her adayın faizli ve faizsiz sonucu yan yana görülebilsin.

**Bitme şartı (test):**
- `/api/research/start` isteğinde `assumptions` (G-111/G-122 ile aynı model); verilmezse eski hesap (kapanışta işlem, faizsiz). Oturumla birlikte saklanır (`research_sessions.assumptions`; eski veritabanına sütun eklenir, eski oturumlarda boş kalır ve eski hesap kullanılır).
- Adayın sonucu toplu testin portföy özetiyle aynı hesaptan çıkar (`web/portfolio_measure.py`; toplu test de bunu kullanır): aynı kod, evren, maliyet ve varsayımla `metrics.total_return` ve `metrics.sharpe` eşittir.
- Her aday ayrıca öteki nakit varsayımıyla da ölçülür: `result.alt` (`cash`, `metrics`, `benchmark`, `stats`, `windows`, `cost`). Özet her aday için `alt_deflated_sharpe` ve `alt_decision` verir. Karşılaştırma ayrı deneme sayılmaz; "final testine hazır" kararı oturumun kendi varsayımına göre verilir.
- Final testi oturumun varsayımlarıyla yapılır ve o da `alt` içerir.
- Eksik faiz verisi ve portföy yaklaşımları sonucun `notes` alanında yazar.
- Ekran: araştırma ayarlarında "⚙ Varsayımlar" (strateji panelindeki pencereyi açar) ve seçimin özeti; durum satırında oturumun varsayımları; "Faizli ve faizsiz hesabı karşılaştır" kutusu (açıkken her adayın altında öteki hesabın satırı; seçim saklanır); aday ayrıntısında karşılaştırma ve notlar.

**Dokunulacak dosyalar:** `src/stratlab/web/portfolio_measure.py`, `src/stratlab/web/research_api.py`, `src/stratlab/web/batch_api.py`, `src/stratlab/research/session.py`, `src/stratlab/research/store.py`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/research.js`, `src/stratlab/web/static/js/assumptions.js`, `tests/test_research_assumptions.py`, `tests/tarayici/test_arastirma.py`

**Kapsam dışı:** Modele verilen istek metni (`research/gemini.py`); adayların reel getirisi; portföy motorunda açılış fiyatı ve ödünç maliyeti.

**Örnek girdi → çıktı:** TRY faizi %40, "ortalama üstü" adayı: faizli hesapta toplam getiri faizsiz hesaptakinden yüksek (nakitteki günler faiz kazanır); "hep içeride" adayında getiri aynı, Sharpe faizli hesapta düşük.

## Yeni hedef – sonraki görevler (taslak; ajan bunları almaz, sırayla şablona çevrilecek)

Ekranın parçaları:
- Göstergeler (G-078, G-081), saatlik zaman dilimleri (G-082) ve kendi listelerim (G-083, G-084) göreve çevrildi (30.11).
- **Gösterge parametre penceresi** (G-081'den sonra): göstergenin parametreleri düzenlenir, renk seçilir.
- **İzleme listesi 2** (G-084'ten sonra): sürükleyerek sıralama, bölüm başlıkları, son fiyat ve günlük değişim.
- **Çizim araçları 1:** G-096 olarak yapıldı (05.12).
- **Çizim araçları 2:** G-100 olarak yapıldı (05.12).
- **Python strateji arayüzü:** çekirdeği G-085 olarak göreve çevrildi (30.11).
- **Kodu ayrı süreçte çalıştırma ve strateji testi API'si:** G-093, G-094 olarak göreve çevrildi (01.12).
- **Strateji testi paneli:** G-095 olarak yapıldı (05.12).
- **Kayıtlı stratejilerim:** G-103 olarak yapıldı (05.12); bir listenin bütün sembollerinde toplu test G-108 (05.12).
- **Sadeleştirme turu (06.12, Yağız onayı):** G-109 (kullanılmayan kod, arşiv), G-110 (`app.js`'yi bölmek, ortak JS yardımcıları).
- **Finansallar sekmesi:** API G-087, özet ve tablolar G-089 … G-092 (G-088 bölündü, 01.12); grafikler ve bilgi kutuları G-102 (05.12).
- **Tarayıcı sayfası:** G-101 olarak yapıldı (05.12).
- **Yapay zeka araştırma sayfası:** G-097 … G-099 olarak yapıldı (05.12). Kalan Faz 3: nedensellik kartları, kaynak tarama.
- **Streamlit arayüzünü kaldırmak:** G-107 olarak yapıldı (05.12, Yağız'ın kararı). Web ekranında karşılığı olmayanlar `KARARLAR.md`'de listeli.

Giriş ve yayın (en son):
- **Hesaplar ve giriş:**
  - Davetli kullanıcılar; parola özeti, oturum çerezi.
  - Her kullanıcının kendi listeleri, çizimleri ve stratejileri.
- **Gerçek yalıtım:** kullanıcı kodu ağsız, salt okunur, CPU/bellek/süre sınırlı bir konteynerde çalışır. Site açılmadan önce şart.
- **Barındırma:** seçenekler ve aylık maliyet karşılaştırılır, Yağız seçer. Hesapları Yağız açar.

## Faz 3 – Nedensellik kartları (taslak, 2026-12-05; Yağız onaylayınca göreve çevrilir, ajan bunları almaz)

Kaynak: `HEDEF.md` Faz 3. Araştırma ajanı (planlayıcı) G-097 … G-099 ile yapıldı; kalan: nedensellik kartı ve kaynak tarama.
Sınır: Faz 3 kartı sadece **yazar ve saklar**. Kartın veriyle sınanması (olay çalışması, gecikmeli ilişki, kontrol değişkenleri) Faz 4'tür.

Önerilen parçalar (sırayla; her biri tek öneri):

1. **Kart veri modeli ve saklama** (saf Python): `stratlab/causal/cards.py`.
   - Alanlar: neden, sonuç, beklenen yön (artırır / azaltır), beklenen gecikme (gün aralığı), mekanizma (neden böyle olmalı), kaynak, oluşturan (insan / model), durum (taslak / onaylı), tarih.
   - Neden ve sonuç sembol listesinden seçilir (ör. `CL=F` → `THYAO.IS`); böylece Faz 4'te veriyle sınanabilir. Listede olmayan neden (ör. ECB faizi) serbest metin olarak yazılır ve "verisi yok" diye işaretlenir.
   - Saklama `veri/nedensellik/<ad>.json`; doğrulama, listeleme, kaydetme, silme. Durum "destekleniyor / desteklenmiyor / belirsiz" Faz 4'te eklenir.
2. **API**: `GET/POST/PUT/DELETE /api/causal/cards`; yazan istekler sadece kendi sayfamızdan.
3. **Web sayfası "Nedensellik"** (Tarayıcı ve Yapay zeka araştırması yanında üçüncü sayfa): kart listesi ve kart formu. `HEDEF.md`'deki örnekler (petrol → THYAO, USD/TRY → ihracatçılar, ECB faizi → bankalar, altın ↔ reel faiz) "örnek kart" olarak sunulur; kullanıcı seçip düzenler.
4. **Kaynak tarama** (isteğe bağlı, en son): arXiv q-fin özetleri → Gemini kart taslağı çıkarır (durum: taslak, oluşturan: model) → insan sayfada onaylar ya da siler. Model karar vermez; onaysız kart hiçbir yerde kullanılmaz.

Yağız'ın karar vereceği noktalar:
- 1. ve 2. parçayı ajan mı yazsın (saf Python'da güvenilir; ücretsiz Gemini kotası harcar), Claude mu?
- Kaynak tarama şimdi mi, Faz 4'ün ilk testi yazıldıktan sonra mı? (Öneri: sonra; sınanamayan kart birikmesin.)
- Listede olmayan nedenler (faiz, enflasyon) için makro veri Faz 4'ün işi; Faz 3'te serbest metin yeterli mi?

## Faz 2 – Sonraki görevler (taslak, ajan bunları almaz; şablona çevrilecek)

Sıra (2026-11-29, ikinci güncelleme): G-056 … G-061 göreve çevrildi (ertesi gün açılışında işlem, ödünç maliyeti, döviz çevirimi, portföy motoru, parametre taraması, Sharpe farkı testi). Kalanlar:

- ~~Reel getiri: TÜFE verisi ve enflasyona göre reel sonuç~~ → G-118 (veri `veri/makro/` altında, kaynak FRED ve OECD).
- Döviz çevirimini ve portföy motorunu toplu çalıştırmaya ve deney tanımına bağlamak.
- Portföy düzeyindeki stratejiler: varlık sınıfları arasında trend takibi, volatilite hedefleme, kesitsel momentum.
- Tam endeks bileşenleri (BIST 30, DAX 40, NASDAQ-100) ve hayatta kalma yanlılığı notu.
- Sharpe farkı testini karşılaştırma sayfasına eklemek.
- Haber başlığı arşivi (RSS): merkez bankası ve şirket duyurularının başlığı, bağlantısı ve yayın zamanı; sadece sona eklenen, zaman damgalı kayıt (G-054 ile aynı ilke). Metnin tamamı saklanmaz.
- Arayüze nakit getirisi, işlem zamanı ve para birimi seçenekleri.
- Deney geçmişi sayfası (tanım, kod sürümü, deneme sayısı, sonuç).
- Faz 3: strateji ve nedensellik kartı veri modeli ve arayüzden girişi; araştırma ajanı (günlük deney bütçesi, sadece geliştirme dönemi, JSON deney tanımı; final testini insan onaylar).

Not: `HEDEF.md` Faz 2'de yukarıdaki kayan pencere, parametre taraması ve döviz çevirimine ek olarak tam endeks bileşenleri (BIST 30, DAX 40, NASDAQ-100) de var. Faz 2 bunlar bitince biter.

## İleride – kullanıcı istekleri (2026-11-28; taslak, ajan bunları almaz)

Sıra (kullanıcı): grafik → gösterge seçimi → çekirdek sistem. Mevcut karşılaştırma sayfası şimdilik bir başlangıç; bu maddelerle geliştirilecek.

**1. TradingView benzeri grafik** → G-036, G-037 olarak göreve çevrildi (Plotly seçildi, bkz. KARARLAR).
- Mum grafiği (açılış, en yüksek, en düşük, kapanış) ve altında hacim; yakınlaştırma ve kaydırma.
- Fiyatın üstünde göstergeler (SMA/EMA, Bollinger); altta ayrı panellerde RSI ve MACD.
- Stratejinin al/sat noktaları grafikte işaretli; altta strateji ve al-tut sermaye eğrisi.
- Kütüphane kararı açık: Plotly (Streamlit'te yerleşik, test etmesi kolay) ya da TradingView'in açık kaynaklı Lightweight Charts kütüphanesi (görünüşü en yakın; Streamlit sarmalayıcıları daha az bakımlı, atıf şartı var). Karar `KARARLAR.md`'ye yazılacak.

**2. Göstergelerin ve parametrelerin değiştirilebilmesi** → G-038 … G-042 olarak göreve çevrildi.
- Arayüzde her stratejinin parametreleri seçilebilir (ör. hızlı/yavaş ortalama uzunluğu, RSI eşikleri); ortalama türü SMA ya da EMA.
- Yeni göstergeler: Stokastik, ADX, CCI, Williams %R, Donchian ve Keltner kanalları, OBV, Ichimoku.
- Basit kural kurucu: "gösterge A [büyüktür / küçüktür / yukarı keser / aşağı keser] gösterge B ya da eşik" → giriş ve çıkış kuralı; kurulan strateji kart olarak kaydedilir (Faz 3: arayüzden strateji kartı girişi).
- Aşırı uyum koruması: arayüzde denenen her parametre ve kural bir deneme olarak kaydedilir ve deflated Sharpe'ın deneme sayısına girer; elle denemeler de sayılır.

**3. Çekirdek sistem (HEDEF uzun vadeli hedef)**
- Nedensellik kartları (Faz 3), nedensellik testleri (Faz 4), hibrit karar sistemi (Faz 5). Sıra ve gerekçe: `KARARLAR.md`'ye yazılacak.
