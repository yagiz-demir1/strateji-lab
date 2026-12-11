# Görev listesi

Görevler yukarıdan aşağıya yapılır. Her görev `GOREV_SABLONU.md`'ye uyar. Yapılan görev `[x]` ile işaretlenir.
Biten görevler (G-001 … G-123) `BACKLOG_ARSIV.md`'de; bağımlılık satırı ("Önce G-0xx bitmeli") arşivdeki görevi bitmiş sayar.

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

## [x] G-240: Tek testi hızlandırmak: Sharpe farkı testi, Monte Carlo ve işlem listesi (Yağız 11.12)

**Hedef:** "Test et" 20 yıllık günlük veride ~600 ms sürüyordu; 450 ms'si strateji değil üç yan hesaptı (Sharpe farkı testi 258 ms ve geçici ~260 MB bellek, Monte Carlo 167 ms, işlem listesi 25 ms). Üçü gün gün değil blok özetleriyle hesaplansın; sonuçlar aynı kalsın.

**Bitme şartı (test):** (`tests/test_tek_test_hizi.py`)
- Üç hesabın sonucu eski hesabın kopyasıyla aynı (göreli fark ≤ 1e-8; p değeri ve işlem listesi birebir)
- Sharpe farkı testi 20 yıllık seride 40 MB'tan az bellek ayırır (eski: ~260 MB)
- Monte Carlo aynı girdide eski hesaptan en az 5 kat hızlı
- İşlem listesi 20 yıllık seride gün başına okuma yapmaz (100'den az seri okuması; eski: ~11 bin)
- Sharpe farkı testinde tamamen düz örneklem (hep nakit) sayılmaz: eski kodda yuvarlama gürültüsü yüzünden sayılıyor, güven aralığının üst ucu 4e16 çıkabiliyordu

**Dokunulacak dosyalar:** `src/vela/validation/sharpe_test.py`, `src/vela/validation/monte_carlo.py`, `src/vela/ui/workshop.py`, `tests/test_tek_test_hizi.py`

**Kapsam dışı:** Yöntemler (örneklem sayısı, blok uzunluğu, tohum), sonuçların biçimi, arayüz, toplu test ve parametre taraması.

## [x] G-244: Parametre taramasını hızlandırmak: kayan pencere Sharpe'ları toplu (Yağız 11.12)

**Hedef:** Taramada her pencere × her kombinasyon için ayrı pandas Sharpe hesabı yapılıyordu (36 kombinasyon × 17 pencere = 612 çağrı, sürenin ~2/3'ü). Kombinasyonların getirileri tek tabloda tutulsun, pencere başına bir kez hesaplansın; seçilen parametreler ve getiriler aynı kalsın.

**Bitme şartı (test):** (`tests/test_tarama_hizi.py`)
- Kayan pencerede seçilen parametreler ve eğitim Sharpe'ları eski yöntemle aynı (nakit faizli, açığa satışlı ve sermayesi sıfıra inen adaylı durumlar dahil)
- 26 kombinasyon × 13 pencerede `sharpe()` pencere başına en fazla bir kez çağrılır (eski: 338 + 13)

**Dokunulacak dosyalar:** `src/vela/validation/walkforward.py` (G-241 walk-forward raporu birleşince hesap oraya taşındı), `tests/test_tarama_hizi.py`

**Kapsam dışı:** Kombinasyon başına backtest ve metrikler, deflated Sharpe, sağlamlık haritası, arayüz.

## [x] G-242: Küçük artıklar: kullanılmayan sabitler, dışa açık JS adları, üç kopya kod (Yağız 11.12)

**Hedef:** Ölü kod bekçisi sabitleri, `@property`'leri ve JS `export`'larını da denetlesin; bulduğu artıklar silinsin; üç yerde kopya olan kod tek yerde dursun.

**Bitme şartı (test):**
- `tests/test_olu_kod.py`: tanımı dışında kullanılmayan BÜYÜK_HARFLİ sabit ya da `@property` yok; hiçbir yerde kullanılmayan JS `export` yok
- `tests/test_download.py`: faiz, makro ve takvim güncellemeleri tek indirme yardımcısını (`data/download.py`) kullanır; yeniden deneme, hata mesajı ve başlıklar eskisi gibi
- Bütün eski testler geçer (parametre birleştirme `call_arguments`, dekoratör bulma `decorator_calls`)

**Dokunulacak dosyalar:** `src/vela/data/download.py` (yeni), `src/vela/data/{rates_fetch,macro_update,calendar_fetch,nightly}.py`, `src/vela/engine/risk.py`, `src/vela/strategies/{rules,python_strategy}.py`, `src/vela/indicators/{custom,formula}.py`, `src/vela/ui/saved_{strategies,indicators}.py`, `src/vela/web/assumptions.py`, `src/vela/web/static/js/drawings.js`, `tests/test_olu_kod.py`, `tests/test_download.py`, `tests/test_formula.py`

**Kapsam dışı:** Davranış değişikliği; `kur.bat` kurulum yolu ve Gemini ajanı dosyaları (Yağız 11.12: şimdilik kalsın).

## Faz 3 öncesi geliştirmeler (2026-12-06, Yağız onayı: "küçük olanları hallet; ikinci haricinde olanları yap; ekrandaki eksikleri ve çalışmayan düğmeleri tamamla; 2'ye geçmeden bekle")

Program gerçek işlem yapmaz; sadece takip, izleme ve strateji testi. Sıra: küçükler (Claude) → faiz dosyalarının kendiliğinden güncellenmesi → kayıtlı stratejilerin bugünkü durumu → hazır stratejiler ve kural kurucu → ekran denetimi. Portföy düzeyinde stratejiler bu turda yok (Yağız bekleyecek). Ajana üç bağımsız saf Python görevi (G-124, G-125, G-126); indirme betiği, iş akışı, API ve ekran Claude'da.

## [x] G-127: Küçükler: reel getiri karşılaştırmada ve araştırmada, istekte test koşulları, yenilemede açık sayfa, çizim testleri

**Yapan:** Claude. Ajan bu görevi almaz.

**Hedef:** Önceki turlardan kalan dört küçük eksik kapansın.

**Bitme şartı (test):**
- Geçmiş sayfasının karşılaştırma tablosunda "Reel" ve "Al-tut reel" sütunları (`POST /api/history/compare` satırlarında `real_total_return`, `bench_real_total_return`; eski kayıtta `None`).
- Yapay zeka araştırmasında her adayın (ve final testinin) reel getirisi; enflasyon verisi yoksa `None` ve not (`tests/test_research_assumptions.py`).
- Modele verilen istekte oturumun test koşulları (işlem zamanı, nakit faizi, para birimi, maliyet) yazılır (`tests/test_research_gemini.py`).
- Sayfa yenilenince açık sayfa (araştırma, tarayıcı, geçmiş) geri gelir (`tests/tarayici/test_gecmis.py`).
- Çizim tarayıcı testleri tıklamadan önce tuvallerin de yerleşmesini bekler; ekran görüntüsü karşılaştırmasında sabit bekleme yok.

**Dokunulacak dosyalar:** `src/vela/web/history_api.py`, `src/vela/web/portfolio_measure.py`, `src/vela/web/assumptions.py`, `src/vela/web/research_api.py`, `src/vela/research/gemini.py`, `src/vela/web/static/js/app.js`, `src/vela/web/static/js/history.js`, `src/vela/web/static/js/research.js`, testler.

**Kapsam dışı:** `src/vela/results/history.py` (G-113 kabul testi satır alanlarını sabitler; reel getiri API'de eklenir).

**Örnek girdi → çıktı:** Geçmiş sayfasında "Araştırma" açıkken F5 → "Araştırma" sayfası açık kalır.

## [x] G-128: Faiz dosyalarının kendiliğinden güncellenmesi (FRED, BIS)

**Yapan:** Claude. Ajan bu görevi almaz. Önce G-124 bitmeli.

**Hedef:** `veri/faiz/` elle güncellenmesin: yeni politika faizi kararları kaynaklardan gelsin ve öneri olarak eklensin.

**Bitme şartı (test):**
- `python -m vela.data.rates_fetch`: EUR (FRED `ECBDFR`), USD (FRED `DFEDTARU`/`DFEDTARL` orta noktası), TRY (BIS `WS_CBPOL` `D.TR`); kaynaklar 06.12.2026'da GitHub makinesinden denendi. Var olan satırlar ve biçimleri değişmez; sadece son tarihten sonraki kararlar eklenir; kaynak son dosya gününde farklı değer verirse uyarı; boş, 45 günden eski ya da akla yatkın olmayan kaynak yazılmaz; bir paranın hatası diğerlerini durdurmaz (`tests/test_rates_fetch.py`, ağ yok).
- `makro-veri.yml` faizleri de indirir (her pazartesi ve ayın 20'si), öneriye `veri/faiz` de girer.

**Dokunulacak dosyalar:** `src/vela/data/rates_fetch.py`, `.github/workflows/makro-veri.yml`, `veri/faiz/README.md`, `tests/test_rates_fetch.py`.

**Kapsam dışı:** GBP faizi, geçmiş satırların kaynaktan yeniden yazılması, TCMB sitesinden okuma.

**Örnek girdi → çıktı:** dosyanın son satırı `2026-10-23,36.00`, BIS'te 2026-12-12'den 34,5 → `2026-12-12,34.50` eklenir.

## [x] G-129: Hazır stratejiler ve kural kurucu (web)

**Yapan:** Claude. Ajan bu görevi almaz. Önce G-126 bitmeli.

**Hedef:** Kod yazmadan strateji başlatılabilsin: beş klasik strateji menüden editöre, kural kurucu kurallardan koda.

**Bitme şartı (test):**
- `src/vela/strategies/templates.py`: beş şablon; her biri yerleşik stratejiyle (`ui.params.build_strategy`, varsayılan parametreler) aynı pozisyonları verir, geleceğe bakmaz (`tests/test_templates.py`).
- `GET /api/strategy/templates`, `POST /api/strategy/rules-code` (`web/builder_api.py`; hatalı kural 400/422) (`tests/test_builder_api.py`).
- Kod sekmesinde "Hazır stratejiler ▾" menüsü ve "Kural kurucu…" penceresi; kod editöre tarayıcının metin ekleme komutuyla yazılır (Ctrl+Z eski kodu getirir) (`tests/tarayici/test_strateji_kurma.py`).

**Dokunulacak dosyalar:** `src/vela/strategies/templates.py`, `src/vela/web/builder_api.py`, `src/vela/web/app.py`, `src/vela/web/static/index.html`, `src/vela/web/static/css/app.css`, `src/vela/web/static/js/api.js`, `src/vela/web/static/js/strategy.js`, `src/vela/web/static/js/strategy-builder.js`, testler.

**Kapsam dışı:** Koddan kurallara geri çevirme; kural kurucuda NOT ve iç içe gruplar.

**Örnek girdi → çıktı:** "Hazır stratejiler ▾" → "RSI dönüşü (30/70)" → editörde `@strateji(ad="RSI dönüşü", …)`.

## [x] G-130: Stratejinin bugünkü durumu (web)

**Yapan:** Claude. Ajan bu görevi almaz. Önce G-125 bitmeli.

**Hedef:** Bir stratejinin (editördeki ya da kayıtlı) bir listenin her sembolünde şu an içeride mi, ne zamandan beri olduğu görülsün.

**Bitme şartı (test):**
- `POST /api/strategy/status` (`web/status_api.py`): bütün veri (final dönemi dahil) kullanılır; deneme sayılmaz, geçmişe yazılmaz; verisi olmayan sembol hata satırı olur (`tests/test_status_api.py`).
- Alt panelde "Durum" sekmesi: strateji ve liste seçimi, özet kartları, tablo (bugün değişenler üstte); satır grafiği açar (`tests/tarayici/test_strateji_kurma.py`).

**Dokunulacak dosyalar:** `src/vela/web/status_api.py`, `src/vela/web/app.py`, `src/vela/web/static/index.html`, `src/vela/web/static/css/app.css`, `src/vela/web/static/js/api.js`, `src/vela/web/static/js/strategy.js`, `src/vela/web/static/js/strategy-status.js`, testler.

**Kapsam dışı:** Getiri ölçümü, bildirim, zamanlanmış takip.

**Örnek girdi → çıktı:** "Ortalama kesişimi" + Emtia → her sembolde Uzun / Nakit, başlangıç günü, girişten beri değişim.

## [x] G-131: Strateji karşılaştırması: strateji × sembol tablosu (web)

**Yapan:** Claude. Ajan bu görevi almaz.

**Hedef:** Eski Streamlit karşılaştırma sayfasının karşılığı: birkaç strateji aynı listede yan yana, her sembolde Sharpe farkı ve "kaç sembolde al-tut'u geçti".

**Bitme şartı (test):**
- Toplu test sekmesinde "Karşılaştır…" penceresi (editördeki kod, hazır ve kayıtlı stratejiler); seçilen her strateji var olan toplu test yoluyla çalışır (her biri Geçmiş'e yazılır, her strateji × sembol bir deneme); sonuç strateji × sembol tablosu (`tests/tarayici/test_strateji_kurma.py`).

**Dokunulacak dosyalar:** `src/vela/web/static/index.html`, `src/vela/web/static/css/app.css`, `src/vela/web/static/js/strategy.js`, `src/vela/web/static/js/strategy-batch.js`, `src/vela/web/static/js/strategy-compare.js`, testler.

**Kapsam dışı:** Final dönemi (tek sembolde yapılır), strateji başına deflated Sharpe (toplu kayıtta günlük istatistik yok).

**Örnek girdi → çıktı:** Editördeki kod + MACD, Emtia → 2 sütunlu tablo; başlıkta "al-tut'tan iyi 3/6".

## [x] G-124: Faiz kararları dosyası için değişim noktaları ve birleştirme (`data/rates_update.py`)

**Hedef:** Günlük politika faizi serisi (FRED, BIS) `veri/faiz/<PARA>.csv` biçimine (sadece faizin değiştiği günler) çevrilsin ve var olan dosyaya güvenle eklensin. İndirme ve kaynak ayrıştırma Claude'da; bu görev sadece hesap.

**Bitme şartı (test):**
- Yeni modül `src/vela/data/rates_update.py`, üç dışa açık fonksiyon:
  - `change_points(daily: pd.Series) -> pd.DataFrame`: girdi tarih indeksli yıllık faiz (yüzde), `NaN` olabilir, sırasız olabilir. Çıktı sütunları `date` (metin, `YYYY-AA-GG`), `annual_pct` (float); indeks 0'dan başlar. `NaN` atılır, değerler 4 ondalığa yuvarlanır; ilk geçerli gün ve değerin bir önceki geçerli değerden farklı olduğu her gün bir satır. Boş ya da hepsi `NaN` girdi → aynı sütunlarla boş tablo. Aynı tarih iki kez → `ValueError` (mesajda "tarih").
  - `midpoint(upper: pd.Series, lower: pd.Series) -> pd.Series`: hedef aralığın orta noktası (Fed); iki serinin ortak günleri, `NaN` olan günler düşer.
  - `merge_rates(existing: pd.DataFrame, update: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]`: ikisi de `date,annual_pct`. Dosyadaki satırlar aynen kalır; kaynaktan sadece dosyanın son tarihinden **sonraki** satırlar eklenir ve bir önceki satırla aynı değeri taşıyan satır eklenmez (değişim noktası kalır). Kaynağın dosyanın son tarihindeki değeri (o güne kadarki son satır) dosyadaki son değerden farklıysa bir not: `"Kaynağın {tarih} değeri ({kaynak}) dosyadakinden ({dosya}) farklı."` (sayılar `:g` biçiminde). Kaynakta o güne kadar satır yoksa not yok. Dosya boşsa sonuç kaynağın değişim noktalarıdır. Girdiler değişmez.
- Kendi testlerin `tests/test_rates_update.py`'de: her fonksiyon, her kenar durumu.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g124.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/vela/data/rates_update.py`, `tests/test_rates_update.py`

**Kapsam dışı:** İnternetten indirme ve kaynak biçimlerini (CSV) okumak, `src/vela/data/rates.py`, `veri/faiz/` altındaki dosyalar, iş akışları, `src/vela/web/` altındaki her şey.

**Örnek girdi → çıktı:** dosya `2026-06-17,2.25`; kaynak `2026-06-17,2.25`, `2026-09-16,2.5`, `2026-12-10,2.5` → `2026-06-17,2.25`, `2026-09-16,2.5`; not yok.

## [x] G-125: Stratejinin bugünkü durumu (`results/status.py`)

**Hedef:** Bir stratejinin pozisyon serisinden "şu an içeride mi, ne zamandan beri, girişten bu yana ne oldu" özeti çıksın; izleme listesindeki her sembol için ekranda gösterilecek (API ve ekran Claude'da).

**Bitme şartı (test):**
- Yeni modül `src/vela/results/status.py`, iki dışa açık fonksiyon:
  - `position_status(positions: pd.Series, close: pd.Series) -> dict`: `positions` günlük 1 / 0 / −1 (int ya da float), `close` kapanış; ikisinin indeksi aynı. Döner (bütün değerler düz Python tipi: `str`, `int`, `float`, `bool`, `None`; numpy tipi yok):
    - `state`: son gündeki pozisyon: 1 → `"uzun"`, −1 → `"kisa"`, 0 → `"nakit"`.
    - `since`: son günle aynı pozisyondaki kesintisiz dönemin ilk günü (`YYYY-AA-GG`); `bars`: o dönemin gün sayısı (son gün dahil).
    - `previous_state`: o dönemden önceki pozisyonun adı; pozisyon hiç değişmediyse `None`.
    - `changed_today`: pozisyon son gün değiştiyse `True` (tek günlük seride `False`).
    - `last_date`: son gün.
    - `entry_price`: `state` uzun ya da kısa ise `since` günündeki kapanış, nakitte `None`. `change`: uzunda `son kapanış / entry_price − 1`, kısada bunun eksi işaretlisi, nakitte `None` (oran: 0,05 = %5). Kapanış `NaN` ise ikisi de `None`.
    - Hatalar (`ValueError`): boş seri (mesajda "boş"); indeksler aynı değil (mesajda "tarih"); 1, 0, −1 dışında değer (mesajda "pozisyon").
  - `summarize(rows: list[dict]) -> dict`: her satır `{"symbol", "status": <position_status çıktısı ya da None>, "error"?}`; döner `{"uzun", "kisa", "nakit", "changed_today", "errors"}` sayıları (`status` `None` ise hata sayılır).
- Kendi testlerin `tests/test_status.py`'de.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g125.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/vela/results/status.py`, `tests/test_status.py`

**Kapsam dışı:** Stratejiyi çalıştırmak (pozisyonlar dışarıdan gelir), `src/vela/forward/`, `src/vela/web/` altındaki her şey, işlem maliyeti, ertesi gün açılışı.

**Örnek girdi → çıktı:** pozisyonlar `[0, 0, 1, 1, 1, 1]`, kapanışlar `[100, 102, 101, 105, 110, 99]` → `state "uzun"`, `since` üçüncü gün, `bars 4`, `entry_price 101.0`, `change 99/101 − 1`.

## [x] G-126: Kural kurucudan Python strateji kodu (`strategies/rule_code.py`)

**Hedef:** Ekrandaki kural kurucu ("SMA(20) SMA(50)'yi yukarı keser" gibi) kod yazmadan strateji kursun; kurulan kurallar editöre giden, test, toplu test ve taramada aynen çalışan Python koduna çevrilsin.

**Bitme şartı (test):**
- Yeni modül `src/vela/strategies/rule_code.py`, tek dışa açık fonksiyon:
  `rules_to_code(name, entry, exit, entry_join="ve", exit_join="veya", direction="uzun") -> str`
  - `entry`, `exit`: kural sözlüklerinin listesi; biçim `vela.strategies.rules.rule_to_dict` çıktısı: `{"left": {"name", "params", "column"}, "op": ">" | "<" | "crosses_above" | "crosses_below", "right": <aynı biçimde gösterge> | sayı}`. `name == "close"` kapanış fiyatıdır (`f.close`); diğerleri gösterge kaydındaki adlar (`g.<ad>(...)`). Çok çıktılı göstergede `column` verilmezse ilk çıktı kullanılır (`rules.indicator_series` gibi).
  - Koşullar `entry_join` / `exit_join` ile birleşir: `"ve"` → `&`, `"veya"` → `|`. Her koşul `rules.rule_signal` ile aynı sonucu verir (kesişimler bir önceki günle karşılaştırılır; `NaN` → `False`).
  - Çıktı tek `@strateji(ad=..., parametreler={...}, yon=...)` fonksiyonu içeren kod: `vela.strategies.sandbox.check_code` ile geçer, `vela.strategies.python_strategy.compile_strategy` ile derlenir; `ad` ve `yon` aynen korunur (ad tırnak ve satır sonu içerebilir: güvenli yazılmalı, `json.dumps` gibi).
  - Parametreler: kuralda verilen her gösterge parametresi strateji parametresidir, adı `{gösterge}_{parametre}` (ör. `sma_window`); aynı ad başka bir tanım için gerekirse `_2`, `_3`… Aynı gösterge tanımı (aynı ad ve parametreler) tekrar geçerse aynı parametre ve aynı hesap kullanılır. Sayı olan sağ taraflar sırayla `esik_1`, `esik_2`… (önce giriş, sonra çıkış kuralları). Kuralda verilmeyen gösterge parametresi göstergenin varsayılanıyla hesaplanır ve parametre olmaz. `strategy.positions(prices, sma_window=10)` gibi geçersiz kılma çalışır.
  - Aynı girdi aynı kodu üretir.
  - Hatalar (`ValueError`): boş giriş listesi (mesajda "giriş"), boş çıkış listesi ("çıkış"), bilinmeyen işlem (mesajda işlemin kendisi), bilinmeyen gösterge (mesajda adı), göstergede olmayan çıktı (mesajda çıktı adı), bağlaç `ve` / `veya` dışında (mesajda verilen), yön `uzun` / `kisa` dışında (mesajda verilen), boş ad ("ad").
- Kendi testlerin `tests/test_rule_code.py`'de.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g126.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/vela/strategies/rule_code.py`, `tests/test_rule_code.py`

**Kapsam dışı:** `src/vela/strategies/rules.py`, `src/vela/strategies/python_strategy.py` ve `src/vela/strategies/sandbox.py` (değişmez), koddan kurallara geri çevirme, `src/vela/web/` altındaki her şey.

**Örnek girdi → çıktı:** giriş `sma(window=20) crosses_above sma(window=50)`, çıkış `sma(window=20) crosses_below sma(window=50)` → derlenen stratejinin pozisyonları `rules.rule_positions` ile aynı; `parametreler == {"sma_window": 20, "sma_window_2": 50}`.

## Genel uygulama turu (2026-12-06, Yağız onayı: "6'yı, 4'ü, 3'ü (şart), 2'yi kesinlikle yapalım")

Nedensellik (Faz 3) öncesi uygulamaya yeni işlevler. Onaylanan: (2) alarmlar, (3) kendi göstergesini Python'la yazmak, (4) karşılaştırmalı grafik ve dış seriler (faiz, enflasyon, reel faiz) alt panelde, (6) piyasa özeti sayfası. (1) haber ve duyuru arşivi düşünülecek; (5) olay işaretleri, (7) portföy takibi, (8) fikir defteri, (9) çoklu grafik onaylanmadı.
Tasarım kuralı: yeni her kayıt (alarm, gösterge, …) baştan `user` alanı taşır (varsayılan "ben"); hesaplar gelince taşıma gerekmez.
İş bölümü: saf Python hesapları ajanda (G-132 … G-135, birbirinden bağımsız). Claude'da (sonraki adımlar, ajan almaz):
- Kendi göstergesi: kodu ayrı süreçte çalıştırma (`sandbox.py`), kayıt klasörü (`veri/gostergeler/`), API, editör ekranı, grafikte çizim; kayıtlı göstergeler strateji kodunda (`g.<ad>`), kural kurucuda ve tarayıcıda da kullanılabilsin.
- Alarmlar: API (ekle, listele, aç/kapat, sil, kontrol), "Alarmlar" sayfası, grafikten hızlı alarm, açık sayfada periyodik kontrol ve tarayıcı bildirimi; Telegram isteğe bağlı (anahtar Yağız'da).
- Karşılaştırmalı grafik: ikinci sembolü yüzde olarak üst üste, oran grafiği; dış seriler alt panelde (`data/external.py`).
- Piyasa özeti sayfası: endeksler, kurlar, emtialar, faiz ve enflasyon, listede en çok yükselen/düşen, ısı haritası.

## [x] G-132: Kendi göstergesini Python'la yazmak: derleme ve hesap (`indicators/custom.py`)

**Hedef:** Kullanıcı ekranda strateji gibi Python koduyla gösterge yazabilsin; bu modül kodu derler, hesaplar ve geleceğe bakmayı yakalar. Kodu ayrı süreçte çalıştırma, kayıt ve ekran Claude'da.

**Bitme şartı (test):**
- Yeni modül `src/vela/indicators/custom.py`:
  - `compile_indicator(code: str) -> CustomIndicator`. Kod tam bir fonksiyonu `@gosterge(ad: str, parametreler: dict | None = None, panel: "alt" | "fiyat" = "alt", seviyeler: list[float] | None = None)` ile işaretler; fonksiyon `(f, g, p)` alır (`vela.strategies.python_strategy.ProxyF`, `ProxyG` kullanılır; `p` parametrelerin isim alanı). Derleme ortamında `gosterge`, `pd`, `np` vardır (`python_strategy.compile_strategy` gibi).
  - Derleme hataları (`ValueError`): sözdizimi (mesajda "Sözdizimi hatası: satır N"), işaretli fonksiyon yok ("@gosterge"), birden çok ("Birden fazla"), `panel` geçersiz (mesajda verilen), ad boş ("ad"), parametre değeri sayı değil ya da `bool` ("parametre").
  - `CustomIndicator` (dataclass): `name`, `func`, `params` (dict), `panel`, `levels` (float tuple; verilmezse `()`).
  - `CustomIndicator.compute(prices, **params) -> pd.DataFrame`: dönüş `pd.Series` ise tek sütun `"deger"`; `dict[str, Series]` ise sözlük sırasıyla sütunlar (1–8 çıktı, adlar `^[a-z_][a-z0-9_]*$`). Her çıktı `prices` ile aynı indeks; `bool` seri 0.0/1.0 olur; sütunlar `float64`. Hatalar (`ValueError`): Series ya da sözlük değil ("Series"), indeks/uzunluk farklı ("fiyat verisi"), sayı değil ("sayı"), geçersiz çıktı adı (mesajda ad), 0 ya da 8'den çok çıktı ("çıktı"), fonksiyon hata verirse ("çalışırken"), bilinmeyen parametre ("Bilinmeyen parametre").
  - `CustomIndicator.param_specs() -> dict`: her parametre için `{"type": "int" | "float", "default", "min", "max", "step"}`; tür varsayılan değerin türü; `min < default < max`, `step > 0` (geniş sınırlar yeterli).
  - `lookahead_dates(indicator, prices, **params) -> list[pd.Timestamp]`: `python_strategy.lookahead_dates` gibi; verinin kısaltılmış hâllerinde (%30 … %100, 20 nokta) hesaplanan değerler bütün veriyle hesaplananlardan farklıysa o günler (NaN eşit sayılır, küçük kayan nokta farkı yok sayılır); kısaltılmış veride hata verirse kesimin son günü.
- Kendi testlerin `tests/test_custom_indicator.py`'de.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g132.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/vela/indicators/custom.py`, `tests/test_custom_indicator.py`

**Kapsam dışı:** `src/vela/strategies/sandbox.py`, `src/vela/strategies/python_strategy.py`, `src/vela/indicators/registry.py` (değişmez), kayıt dosyaları, `src/vela/web/` altındaki her şey.

**Örnek girdi → çıktı:** `@gosterge(ad="Yumuşak RSI", parametreler={"n": 14, "yumusatma": 3}, panel="alt", seviyeler=[30, 70])` + `return g.rsi(p.n).rolling(p.yumusatma).mean()` → tek sütun `deger`, `levels == (30.0, 70.0)`.

## [x] G-133: Alarmlar: kayıt ve tetiklenme (`ui/alarms.py`)

**Hedef:** Fiyat, koşul ve strateji alarmları saklansın; yeni fiyat verisinde hangi günlerde tetiklendikleri hesaplansın, olaylar listelensin. API, ekran ve kontrol zamanlaması Claude'da.

**Bitme şartı (test):**
- Yeni modül `src/vela/ui/alarms.py`. Kayıt tek JSON dosyasında: `VELA_ALARM_DOSYASI` ortam değişkeni, yoksa `veri/alarmlar.json` (`ui/watchlists.py` gibi). Alarm numaraları artarak gider, silinen numara tekrar kullanılmaz.
- `add_alarm(spec: dict, user: str = "ben", now: datetime | None = None) -> dict`. Ortak alanlar: `id`, `user`, `symbol`, `kind`, `note` (varsayılan `""`, en çok 200 karakter), `repeat` (`"her_sefer"` varsayılan ya da `"bir_kez"`), `active` (`True`), `created_at` (`now`, saniye hassasiyetinde ISO), `last_checked` (`None`). Türe göre: `"fiyat"` → `op` (`"ustune"` | `"altina"`), `level` (> 0, float); `"kosul"` → `formula` (tarayıcının formül dili, `vela.indicators.formula.parse_formula` ile doğrulanır; hatası `ValueError` olur); `"strateji"` → `strategy` (kayıtlı strateji dosya adı, boş olamaz). Fiyat alarmının anahtarları tam olarak: `id, user, symbol, kind, op, level, note, repeat, active, created_at, last_checked`.
- Doğrulama hataları (`ValueError`, kayıt yazılmaz): sembol yok ("sembol"), bilinmeyen tür (mesajda verilen), geçersiz `op` (mesajda verilen), seviye ≤ 0 ("seviye"), boş koşul ("koşul"), strateji yok ("strateji"), uzun not ("not"), geçersiz `repeat` (mesajda verilen).
- `list_alarms(user="ben")` (numara sırasıyla), `set_active(id, active) -> dict`, `delete_alarm(id)`; olmayan numara `KeyError`.
- `trigger_dates(alarm, prices, positions=None) -> list[str]`: tetiklenen günler (`YYYY-AA-GG`, artan). Fiyat: kapanış seviyenin üstüne (ya da altına) **geçtiği** gün (o gün koşul doğru, bir önceki gün yanlış; eşitlik geçmek sayılmaz). Koşul: formülün yanlıştan doğruya döndüğü gün (`formula.evaluate`). Strateji: `positions` değiştiği her gün (ilk gün sayılmaz); `positions` yoksa `ValueError` ("pozisyon"). Sadece `created_at` gününden **sonraki** ve `last_checked`'ten sonraki günler.
- `record_check(id, checked_date: str, triggers: list[str]) -> dict`: `last_checked` yazılır; her tetik için olay `{"alarm_id", "symbol", "date", "text": describe(alarm), "seen": False}`; `bir_kez` alarm tetiklendiyse `active=False`. Dosyada en yeni 200 olay tutulur.
- `list_events(user="ben", limit=50)` (tarihe göre en yeni önce), `unseen_count(user="ben")`, `mark_events_seen(user="ben")`.
- `describe(alarm) -> str`: `"THYAO.IS kapanışı 103 üstüne çıktı"`, `"THYAO.IS kapanışı 99.5 altına indi"` (seviye `:g`), `"AKBNK.IS: rsi(close, 14) < 30 doğru oldu"`, `"GARAN.IS: macd stratejisinin sinyali değişti"`.
- Kendi testlerin `tests/test_alarms.py`'de (yalnızca `tmp_path`).

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g133.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/vela/ui/alarms.py`, `tests/test_alarms.py`

**Kapsam dışı:** Fiyat indirmek, stratejiyi çalıştırmak (pozisyonlar dışarıdan gelir), bildirim göndermek, `src/vela/indicators/formula.py` (değişmez), `src/vela/web/` altındaki her şey.

**Örnek girdi → çıktı:** 3 Kasım'da kurulan "THYAO.IS 103 üstüne", kapanışlar 4–13 Kasım `99, 102, 105, 104, 98, 97, 103, 106` → `["2026-11-06", "2026-11-13"]`.

## [x] G-134: Piyasa özeti hesapları (`data/market_summary.py`)

**Hedef:** Piyasa özeti sayfası için dönem değişimleri, küçük grafik noktaları ve faiz özeti tek yerden hesaplansın. API ve sayfa Claude'da.

**Bitme şartı (test):**
- Yeni modül `src/vela/data/market_summary.py` (bütün dönüş değerleri düz Python tipi):
  - `period_changes(close: pd.Series) -> dict`: NaN atılır, tarihe göre sıralanır; boşsa `ValueError` ("boş"). Anahtarlar: `last`, `last_date` (`YYYY-AA-GG`), `"1g"` (bir önceki geçerli kapanışa göre), `"1h"` (7 takvim günü önce), `"1a"` (1 ay), `"3a"` (3 ay), `"ybb"` (önceki yılın 31 Aralık'ı), `"1y"` (1 yıl). Her dönem: `son / (hedef gün ya da öncesindeki son kapanış) − 1`; o güne kadar veri yoksa `None`. Ay ve yıl `pd.DateOffset` ile.
  - `sparkline(close, days=90, points=60) -> list[[str, float]]`: son `days` takvim gününün kapanışları, en çok `points` noktaya eşit aralıkla seyreltilir; son nokta her zaman son kapanış; tarihler artan; boş seri `[]`.
  - `rate_summary(rates: pd.Series, as_of=None) -> dict | None`: `rates` faiz kararları (tarih → yıllık %). `as_of` (verilmezse son karar) gününe kadar: `{"rate", "since" (son kararın günü), "previous" (bir önceki karar ya da None), "change" (rate − previous ya da None)}`; karar yoksa `None`.
- Kendi testlerin `tests/test_market_summary.py`'de.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g134.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/vela/data/market_summary.py`, `tests/test_market_summary.py`

**Kapsam dışı:** Veri indirmek, enflasyon (G-135), `src/vela/web/` altındaki her şey.

**Örnek girdi → çıktı:** faiz kararları `45 (2024-01-26), 50 (2024-03-22), 47.5 (2024-12-27)` → `{"rate": 47.5, "since": "2024-12-27", "previous": 50.0, "change": -2.5}`.

## [x] G-135: Dış serileri mum tarihlerine oturtmak (`data/external.py`)

**Hedef:** Politika faizi, yıllık enflasyon ve reel faiz grafiğin her mum gününde "o gün bilinen" değerle verilsin (geleceğe bakmadan). Grafikte alt panel (Claude) ve ileride strateji kodu bunu kullanacak.

**Bitme şartı (test):**
- Yeni modül `src/vela/data/external.py`:
  - `available() -> list[dict]`: `{"name", "title", "unit": "%"}`; adlar `faiz:TRY`, `faiz:EUR`, `faiz:USD`, `enflasyon:tufe_tr`, `enflasyon:cpi_us`, `enflasyon:cpi_de`, `enflasyon:cpi_uk`, `reel:TRY`, `reel:EUR`, `reel:USD`; başlıklar Türkçe.
  - `on_bars(name, index, rates_dir=None, macro_dir=None) -> pd.Series` (`float64`, verilen `index` ve sırasıyla):
    - `faiz:<PARA>`: o gün geçerli politika faizi (`vela.data.rates.load_rates`; karar günü dahil); ilk karardan önce NaN; dosya yoksa bütün seri NaN.
    - `enflasyon:<seri>`: o gün **yayımlanmış** son dönemin yıllık enflasyonu, yüzde: `(değer / 12 ay önceki dönemin değeri − 1) × 100` (`vela.data.macro.load_series`; `published` sütunu). Yayın yoksa ya da 12 ay önceki dönem yoksa NaN; dosya yoksa bütün seri NaN.
    - `reel:<PARA>`: `((1 + faiz/100) / (1 + enflasyon/100) − 1) × 100`; enflasyon serisi TRY → `tufe_tr`, EUR → `cpi_de`, USD → `cpi_us`; biri NaN ise NaN.
    - Bilinmeyen ad `ValueError` (mesajda ad); boş `index` boş seri.
- Kendi testlerin `tests/test_external.py`'de.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g135.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/vela/data/external.py`, `tests/test_external.py`

**Kapsam dışı:** `src/vela/data/rates.py`, `src/vela/data/macro.py`, `veri/` altındaki dosyalar (değişmez), strateji koduna bağlamak, `src/vela/web/` altındaki her şey.

**Örnek girdi → çıktı:** TRY kararları `40 (2024-01-01)`, `50 (2024-03-15)` → 14 Mart'ta 40.0, 15 Mart'ta 50.0.

## [x] G-136: Veri sağlığı sayfası (`data/health.py`, Yağız 08.12)

**Hedef:** Bir listedeki sembollerin verisindeki sessiz hataları (veri yok, eski veri, eksik gün, sıfır/negatif fiyat, büyük sıçrama, donmuş hacim) uygulamada tek tabloda görmek.

**Bitme şartı (test):**
- Veri yoksa "hata" ve indirme hatası satırda; son mum 3 iş gününden eskiyse "uyari" (`tests/test_data_health.py`)
- Kapanış 0/negatifse "hata"; aynı borsadaki en az 3 eş işlem görürken eksik gün "uyari"; son bir yılda ±%40 hareket "uyari", eskisi "bilgi"
- `GET /api/data-health` `refresh=false` hiçbir şey indirmez, `refresh=true` önce indirir (`tests/test_data_health_api.py`)
- Piyasa bakışı → Veri sağlığı sayfası listeyi denetler, satırdan grafiğe geçer (`tests/tarayici/test_veri_sagligi.py`)

**Dokunulacak dosyalar:** `src/vela/data/health.py`, `src/vela/web/health_api.py`, `src/vela/web/app.py` (kayıt), `src/vela/web/static/{index.html,css/app.css,js/health.js,js/pages.js,js/api.js,js/app.js}`, testler

**Kapsam dışı:** Veriyi değiştirmek ya da otomatik düzeltmek (`data/quality.py` aynen kalır); gece veri hazırlama.

## [x] G-206: İleri test karnesinde zincir sayımı zincir karnesiyle aynı (Yağız 11.12)

**Yapan:** Claude. Ajan bu görevi almaz. Önce G-205 bitmeli.

**Hedef:** İleri test karnesi ile Nedensellik → Zincir karnesi aynı zincir için aynı sonucu gösterir.

**Bitme şartı (test):**
- `forward.scorecard.chain_summary` sonucu `chain_card.card` ile hesaplar: tek başına p < 0,05 ama düzeltmeden geçemeyen zincir "zayif" sayılır, "tutuyor" değil; tutma oranı düzeltmeden geçenlerden.
- `/api/karne/zincirler` karnenin şansla karşılaştırma özetini (`text`) verir; sayfa tabloda "Zayıf" sütununu ve özeti gösterir.

**Dokunulacak dosyalar:** `src/vela/forward/scorecard.py`, `src/vela/web/static/js/scorecard.js`, `src/vela/web/static/index.html`, `src/vela/web/static/i18n/en.json`, `tests/test_scorecard.py`

**Kapsam dışı:** Strateji satırlarının hükmü, `causal/forward.check`.

**Örnek girdi → çıktı:** 41 hükümlü zincirden biri p = 0,03 → Tutuyor 0, Zayıf 1.

## [x] G-205: Nedensellik zinciri karnesi: geçmiş ve ileri sonuç tek tabloda (Yağız 11.12)

**Yapan:** Claude. Ajan bu görevi almaz.

**Hedef:** İleri teste alınan her zincirin geçmişteki hükmü ile kayıttan sonraki sonucu tek tabloda, çoklu deneme düzeltmesiyle görünür; kullanıcının ve taramanın zincirleri de ileri teste eklenebilir.

**Bitme şartı (test):**
- `causal.chain_card.card(fdr_rows, forward_rows, today=...)` her ileri kayıt için bir satır verir: geçmiş hüküm (`verdict_now`, deneme numarasıyla eşlenir), geçen iş günü, olay sayısı, yol/taban oranı, p ve düzeltilmiş q.
- Sonuç: n < 30 → "erken"; yazıldığı yönde ve Benjamini-Hochberg q < 0,05 → "tutuyor"; tek başına p < 0,05 ama düzeltmeden geçemeyen → "zayif"; diğerleri "tutmuyor"; ölçülemeyen "hata".
- Özet: hükmü verilen zincirlerde tek başına tutma oranı, Wilson aralığı, şansla beklenen oran (α/2) ve tek yönlü binom p. Hükmü verilen zincir yoksa p yok.
- Geçmiş ve ileri: geçmişte "destekleniyor" olanlar ile diğerlerinin ileride tutma oranı; iki grupta da en az 10 hükümlü zincir yoksa test yapılmaz, metin bunu söyler.
- `GET /api/causal/chain-card` kartı verir; `POST /api/causal/forward` {trial_id} kayıttaki zinciri ileri teste ekler (ertesi iş gününden başlar), aynı zinciri ikinci kez eklemek 409, zinciri olmayan deneme 404.
- Arayüz: Kayıt bölümünde "Zincir karnesi" tablosu ve özet; Denemeler tablosunda izlenmeyen zincirlere "İleri teste ekle" düğmesi. Yeni metinler `en.json`'da.

**Dokunulacak dosyalar:** `src/vela/causal/chain_card.py`, `src/vela/web/causal_api.py`, `src/vela/web/static/js/causal.js`, `src/vela/web/static/js/api.js`, `src/vela/web/static/index.html`, `src/vela/web/static/i18n/en.json`, `tests/test_causal_chain_card.py`, `tests/test_causal_api.py`, `tests/tarayici/test_nedensellik.py`

**Kapsam dışı:** İleri test karnesi sayfası (`forward/scorecard.py`), zincir ölçüm motoru (`chain.py`, `forward.check`), Gemini istemleri.

**Örnek girdi → çıktı:** 40 hükümlü zincirden biri p = 0,03 → tek başına "tutuyor", karnede "zayif" (q ≈ 1).

## [x] G-182: Strateji denemesini hızlandırmak: hazır bekleyen süreç (Yağız 11.12)

**Hedef:** Her strateji/gösterge denemesi yeni süreç açıp pandas'ı yeniden yüklediği için ~0,8 sn (Yağız'ın bilgisayarı) bekliyordu. Bir sonraki süreç önceden açılıp yüklemeyi yapsın; iş gelince hemen başlasın. Yalıtım aynı kalsın: her iş kendi sürecinde, süreç tek kullanımlık.

**Bitme şartı (test):** (`tests/test_sandbox.py`)
- İkinci çalıştırma bekleyen süreci kullanır; kullanılan süreç kapanır, yerine yenisi bekler
- Bir çalıştırmadaki kod değişikliği (modüle yazılan değer) sonrakinde görünmez
- Ortam değişkenleri değişince bekleyen süreç iş almadan kapatılır
- Zaman sınırı ve hata mesajları aynı çalışır; `VELA_HAZIR_SUREC=0` ile kapatılabilir

**Dokunulacak dosyalar:** `src/vela/strategies/sandbox.py`, `tests/test_sandbox.py`

**Kapsam dışı:** Kod denetimi (`check_code`), bellek/zaman sınırlarının değerleri, uygulama açılışı.
## [x] G-204: Finansallar: benzer şirketlerle karşılaştırma (Yağız 11.12)

**Yapan:** Claude. Önce G-203 bitmeli (oranları kullanır).

**Hedef:** Şirketin oranları aynı pazar ve sektördeki şirketlerle tek tabloda görülsün; kullanıcı başka hisse de ekleyebilsin.

**Bitme şartı (test):** (`tests/test_fundamentals.py`, `tests/tarayici/test_sahte_finansal.py`, `tests/tarayici/test_finansallar.py`)
- Benzerler: aynı pazar (NASDAQ ve NYSE tek pazar) ve sektördeki hisseler, en çok 10; elle en çok 5 sembol eklenir
- Satır sırası: şirketin kendisi, sektör benzerleri, eklenenler; okunamayanlar ayrı listede, şirketin kendisi okunamazsa 502
- Ortanca şirketin kendisi hariç, eksik değerler sayılmaz; para birimi karışıksa piyasa değeri ortancası yazılmaz
- Tablo "Karşılaştır" düğmesiyle indirilir; şirket adı o şirketin finansallarını açar; eklenen satır çıkarılabilir; hisse olmayan sembolde bölüm yok

**Dokunulacak dosyalar:** `src/vela/data/fundamentals.py`, `src/vela/web/app.py`, `src/vela/web/static/{index.html,css/app.css,js/api.js,js/financials-view.js,i18n/en.json}`, testler

**Kapsam dışı:** Eklenen sembollerin saklanması; sıralama/süzme; finansal verinin strateji formülünde kullanılması.
## [x] G-203: Finansallar: yeni oranlar, çeyreklikte son 4 çeyrek, büyüme (Yağız 11.12)

**Yapan:** Claude.

**Hedef:** Finansallar sekmesi şirketin değerlemesini, kârlılığını, büyümesini ve borçluluğunu tek bakışta göstersin; çeyreklik görünümde de oranlar dolsun.

**Bitme şartı (test):** (`tests/test_fundamentals.py`, `tests/tarayici/test_finansallar.py`, `tests/js/financials-view.test.mjs`)
- Yeni oranlar: brüt, FAVÖK ve esas faaliyet marjı, FD/FAVÖK, serbest nakit verimi, net borç/FAVÖK, hasılat ve net kâr büyümesi; kaynak F/K vermezse piyasa değeri / net kâr
- Çeyreklikte akış kalemleri son 4 çeyreğin toplamı (art arda 4 çeyrek yoksa boş), bilanço son çeyrek; büyüme son çeyreğin geçen yılın aynı çeyreğine göre
- Zarardan çıkışta büyüme ve eksi FAVÖK/zararda kat boş
- Kartlar 4 grupta (Değerleme, Kârlılık, Büyüme, Borçluluk); altında oranların dönem dayanağı yazılı
- Gelir tablosunda hasılat ve net kârın altında "Yıllık değişim" satırı; yeni metinler `en.json`'da

**Dokunulacak dosyalar:** `src/vela/data/fundamentals.py`, `src/vela/web/static/{index.html,css/app.css,js/financials-view.js,i18n/en.json}`, `tests/test_fundamentals.py`, `tests/tarayici/test_finansallar.py`, `tests/js/financials-view.test.mjs`

**Kapsam dışı:** Benzer şirket karşılaştırması (sonraki görev); finansal verinin strateji formülünde kullanılması; marj trendi grafiği.
## [x] G-201: İlk açılış rehberi (Yağız 11.12)

**Yapan:** Claude.

**Hedef:** Yeni kullanıcı ilk açılışta 4 adımda Vela'nın ne olduğunu, veriyi, ilk stratejiyi ve ilk testi görsün.

**Bitme şartı (test):** (`tests/tarayici/test_ilk_acilis_rehberi.py`)
- İlk açılışta rehber görünür ("1 / 4"); ilk adımda "İşlem yapmaz" ve "yatırım tavsiyesi değildir" yazar
- Adım 2–4 sırayla sembol listesini, "Hazır stratejiler"i ve "Test et"i vurgular; Geri/İleri çalışır; son adımda "Bitir"
- Bitir, Geç ya da Escape kapatır, vurgu kalmaz; yenilemede rehber tekrar açılmaz
- Ayarlar → Rehber pencereyi kapatıp rehberi ilk adımdan açar

**Dokunulacak dosyalar:** `src/vela/web/static/{index.html,css/app.css,js/app.js,js/guide.js}`, `tests/tarayici/{conftest.py,sayfa.py,ekran_goruntusu.py,test_ayarlar.py,test_ilk_acilis_rehberi.py}`

**Kapsam dışı:** Örnek veriyle otomatik test çalıştırma; İngilizce metin (G-160 çevirisiyle gelir).
## [x] G-186: Yedekleme: kullanıcı verisi tek dosyaya yedeklenir ve geri yüklenir (Yağız 11.12, beta hazırlığı)

**Yapan:** Claude. Ajan bu görevi almaz. Önce G-185 bitmeli (Ayarlar düğmeleri ve klasör açma onu kullanır).

**Hedef:** Kullanıcı bilgisayar değiştirince ya da veri bozulunca stratejilerini, kağıt işlemlerini, alarmlarını ve ayarlarını kaybetmesin.

**Bitme şartı (test):** (`tests/test_backup.py`, `tests/tarayici/test_ayarlar.py`)
- Yedek (.zip) stratejiler, göstergeler, kağıt işlem, nedensellik kaydı, alarmlar, çizimler, izleme listeleri, ileri test günlüğü, deneme veritabanı ve `vela.*` arayüz ayarlarını içerir; anahtarlar ve kilit dosyaları girmez
- Geri yükleme yedekteki hâli koyar (sonradan eklenen strateji silinir, veritabanı eski satır sayısına döner); yedekte olmayan parça değişmez
- Geri yüklemeden önce şimdiki durum `…-geri-yukleme-oncesi.zip` olarak yedeklenir
- Manifest yok, başka uygulama, yeni biçim, `..`/mutlak yol, bilinmeyen dosya, bozuk zip, klasör dışı ad: reddedilir, hiçbir şey değişmez
- API: liste, yedek al, geri yükle, dosyadan ekle (geçersiz dosya kaydedilmez), klasörü aç; yazanlar sadece kendi sayfadan
- Ayarlar → Yedekleme: yedek al → strateji sil + ayar değiştir → geri yükle (onaylı) → ikisi de geri gelir

**Dokunulacak dosyalar:** `src/vela/web/backup.py`, `src/vela/web/app.py` (kayıt), `src/vela/web/static/{index.html,css/app.css,js/settings.js,js/api.js}`, `tests/helpers.py`, testler

**Kapsam dışı:** Fiyat verisinin yedeği, API anahtarlarının yedeği, zamanlanmış otomatik yedek, buluta yedek.

## [x] G-185: Hata kaydı: çökme ve hatalar bu bilgisayarda kaydedilir (Yağız 11.12, beta hazırlığı)

**Yapan:** Claude. Ajan bu görevi almaz.

**Hedef:** Beklenmeyen sunucu ve arayüz hataları kaybolmasın: bir dosyaya yazılsın, kullanıcı Ayarlar'da görüp kopyalayabilsin. Dışarı hiçbir şey gönderilmez.

**Bitme şartı (test):** (`tests/test_error_log.py`, `tests/tarayici/test_ayarlar.py`)
- Kayıt `veri/hatalar.jsonl` (`VELA_HATA_DOSYASI`); her satır zaman (UTC), kaynak, mesaj, ayrıntı, yer, sürüm; okuma en yeni önce, bozuk satır atlanır
- Dosya 512 KB'yi geçince en yeni kayıtlar kalır; uzun alanlar kesilir; anahtar/token/şifre değerleri `***`
- Yakalanmamış istek hatası yazılır ve 500 dönmeye devam eder; HTTPException yazılmaz
- İş parçacığı ve ana akış hataları yazılır; önceki kanca da çalışır; iki kez kurulum tek kayıt yazar
- `POST /api/hatalar` sadece kendi sayfadan ve dakikada en çok 30 kayıt; `GET /api/hatalar`, `/api/hatalar/metin`, `DELETE`, `POST /api/hatalar/klasor`
- Sayfadaki yakalanmamış JavaScript hatası kayda girer; Ayarlar → Hata kaydı satırında sayı, bölümde metin; Temizle boşaltır

**Dokunulacak dosyalar:** `src/vela/web/error_log.py`, `src/vela/web/app.py` (kayıt), `src/vela/web/static/{index.html,css/app.css,js/error-report.js,js/settings.js,js/api.js,js/app.js}`, `tests/helpers.py`, testler

**Kapsam dışı:** Dış hata toplama servisi (Sentry vb.; Yağız onayı gerekir), otomatik gönderme, `vela_gunluk.txt`'nin değişmesi.

## [x] G-200: Hazır strateji şablonları: 13 şablon, gruplar, kod yazmadan parametre formu (Yağız 11.12)

**Yapan:** Claude.

**Hedef:** Kod bilmeyen kullanıcı hazır bir stratejiyi seçip sayılarını formdan değiştirerek test edebilsin.

**Bitme şartı (test):** (`tests/test_templates.py`, `tests/test_builder_api.py`, `tests/tarayici/test_strateji_kurma.py`)
- 13 şablon (5 eski + EMA kesişimi, Supertrend, ADX trend filtresi, Parabolik SAR, Bollinger dönüşü, Stokastik dönüşü, Donchian kırılımı, Keltner kırılımı); ilk beşi yerleşik stratejiyle aynı pozisyonları verir
- Her şablonun grubu (Trend takibi, Ortalamaya dönüş, Momentum, Kırılım), "nasıl çalışır" ve "zayıf yanı" metni, parametre tanımları var; tanımlar koddaki sözlükle aynı
- Her şablon örnek veride hem içeride hem nakitte gün verir; gelecek sızıntısı yok
- `render_code(key, values)` yeni sayıları koda yazar; sınır dışı, bilinmeyen parametre ve bozuk sıra (ör. kısa ≥ uzun) Türkçe hata; `POST /api/strategy/template-code`
- Menü gruplu; şablon seçilince editörün üstünde form açılır; "Uygula ve test et" kodu yeni sayılarla yazıp testi çalıştırır; sınır dışı değer formda hata verir
- Metinlerde "tavsiye", "garanti", "al/sat sinyali" yok

**Dokunulacak dosyalar:** `src/vela/strategies/templates.py`, `src/vela/web/builder_api.py`, `src/vela/web/static/{index.html,css/app.css,js/api.js,js/strategy.js,js/strategy-builder.js}`, testler

**Kapsam dışı:** Kısa yönlü şablonlar; kural kurucunun değişmesi; ilk açılış rehberi (G-201).
## [x] G-173: Nedensellik ortak neden kontrolü (Yağız 11.12)

**Hedef:** Bir zincir için "bunu aslında ortak bir üçüncü neden mi üretiyor?" sorusu ölçülsün: adayın sert günleri çıkarılınca bağ sürüyor mu; adayları istenirse Gemini önersin (sonuç görmeden).

**Bitme şartı (test):** (`tests/test_causal_confound.py`, `tests/test_causal_api.py`, `tests/tarayici/test_nedensellik.py`)
- Ortak şokun ürettiği sahte zincirde hüküm "ortak neden olabilir"; gerçek zincir ilgisiz adayla "ilişki sürüyor"
- Sadece olay azaldığı için "ortak neden" denmez: fark temiz olaylarda en az yarı kalırsa "ilişki sürüyor"; yarıdan çok düşer ve adaylı olaylarda yol anlamlı sıksa (Fisher, α / (k+1)) "ortak neden olabilir", değilse "belirsiz"; hepsi birlikte de ayrıca ölçülür
- Seyrek değişen seri her günü sert saymaz; 7'den fazla aday ölçülmez ve bildirilir
- Olay 30'dan azsa "yetersiz"; zincir anlamlı değilse "zincir anlamlı değil"
- Aday bayrağı sadece o gün ve önceki gün hareketinden (ileriye bakmaz); `run_chain(exclude=…)` taban oranı değiştirmez
- Varsayılan adaylar (S&P 500, VIX, DXY, ABD 10Y) tabloda olan ve zincirde olmayanlar
- Gemini önerisi listedeki sütunlarla, en çok 3, gerekçeli; istemde sonuç yok; kontrol deneme kaydına girmez
- `POST /api/causal/confound` bulma ve doğrulama dönemini ayrı döndürür; zincir sekmesinde "Ortak nedeni kontrol et" düğmesi

**Dokunulacak dosyalar:** `src/vela/causal/{confound.py (yeni),chain.py}`, `src/vela/web/causal_api.py`, `src/vela/web/static/{index.html,js/api.js,js/causal.js}`, testler

**Kapsam dışı:** Ortak nedenin zincire eklenmesi ya da tarifin değiştirilmesi; kısmi korelasyon / regresyon modelleri.
## [x] G-171: İleri test karnesi (Yağız 11.12)

**Hedef:** İleri test sayfasının üstünde kağıt işlemlerin, GitHub'daki sabit stratejilerin ve nedensellik zincirlerinin gerçek zamanlı sonucu tek tabloda, belirsizliğiyle görünsün (Faz 6: "en az 3–6 ay" kanıt).

**Bitme şartı (test):** (`tests/test_scorecard.py`, `tests/tarayici/test_karne.py`)
- 63 iş gününden kısa kayıt "erken" kalır; 3 ve 6 aylık ilerleme yazılır
- Al-tut'tan belirgin iyi/kötü giden ayrılır, farksız olan "belirsiz"; al-tut'un kendisi hiç iyi/kötü değildir
- Hüküm alan satır sayısı arttıkça aralık genişler (Bonferroni); rastgele stratejide en az bir şans hükmü ≤ %8 (200 deneme × 5 satır)
- Kağıt satırı getirisi `paper.summary` ile, sabit strateji satırı `/api/forward` özetiyle aynı; isabet sadece pozisyondaki günlerden, Wilson aralığıyla
- Zincirler kaynağa göre sayılır, tutma oranı şans oranının (α/2) yanında; tablo kurulmadıysa ne yapılacağı yazar

**Dokunulacak dosyalar:** `src/vela/forward/scorecard.py` (yeni), `src/vela/web/scorecard_api.py` (yeni), `src/vela/web/app.py` (kayıt), `src/vela/web/static/{index.html,css/app.css,js/api.js,js/forward.js,js/paper.js,js/scorecard.js}`, testler

**Kapsam dışı:** `causal/*` dosyaları (nedensellik YZ karnesi G-169 ayrı); backtestle tutarlılık (kağıt ayrıntısında zaten var); karneyi dışa aktarma.
## [x] G-181: Vela.exe'yi küçültmek: DuckDB çıkar, pyarrow'un sadece Parquet parçaları (Yağız 11.12)

**Hedef:** Vela.exe'nin açılınca diske açtığı 237 MB'tan kullanılmayan parçalar çıksın: DuckDB (45 MB; tek kullanan `store.query`, uygulama çağırmıyordu) ve pyarrow'un Flight, S3/GCS/Azure/HDFS, ORC, C++ başlık ve `.lib` dosyaları (~35 MB). Ekranda hiçbir şey değişmez.

**Bitme şartı (test):** (`tests/test_masaustu.py`, `tests/test_store.py`)
- Derleme betiği `duckdb`'yi dışarıda bırakır ve `araclar/pyinstaller_hooks` kancasını verir
- Kanca Flight/S3/ORC/başlık/`.lib` dosyalarını almaz; Parquet, dataset, fs, compute parçalarını alır
- Kancanın almadığı modüller ve duckdb engellenince web uygulaması açılır ve Parquet yazıp okur
- `Vela.exe --test` Parquet yazıp okuyamazsa başarısız olur (Windows derlemesi denetler)

**Dokunulacak dosyalar:** `araclar/{exe_olustur.py,pyinstaller_hooks/hook-pyarrow.py (yeni)}`, `src/vela/web/masaustu.py`, `src/vela/data/store.py`, `requirements.txt`, testler

**Kapsam dışı:** Açılış süresinin kendisi (onefile yapısı), veri hattı, gece hazırlığı.
## [x] G-172: Nedensellik YZ karnesi (Yağız 11.12)

**Hedef:** Kayıt bölümünde kaynağa göre (Gemini, tarama, senin zincirin) kaç denemenin şans düzeltmesinden geçtiği, doğrulamada ve ileri testte tuttuğu görünsün; "Gemini taramadan iyi mi" sorusu sayıyla cevaplansın.

**Bitme şartı (test):** (`tests/test_causal_scorecard.py`, `tests/test_causal_api.py`, `tests/tarayici/test_nedensellik.py`)
- Her kaynak için: ölçülen zincir, ölçülemeyen (n < 30), taramanın taradığı tek adımlı aday sayısı (ayrı), düzeltmeden geçen ve oranı, bugün "destekleniyor" olan, ileri test durum sayıları
- Gemini ile tarama karşılaştırması tek yönlü Fisher testiyle; iki kaynakta da en az 20 ölçülen deneme yoksa karşılaştırma yapılmaz ve nedeni yazılır
- Kaynak bilinmeyen satır "diğer" sayılır; boş kayıtta bütün sayılar 0
- `GET /api/causal/scorecard` karneyi döndürür (tablo yoksa `forward_available: false`); Kayıt bölümünde karne tablosu görünür, ileri test ikinci kez ölçülmez

**Dokunulacak dosyalar:** `src/vela/causal/scorecard.py` (yeni), `src/vela/web/causal_api.py`, `src/vela/web/static/{index.html,js/api.js,js/causal.js}`, testler

**Kapsam dışı:** Doğrulama/ileri test sonucunu modele göstermek; ortak neden kontrolü (G-173); deneme kaydının biçimi.

## [x] G-180: Kullanılmayan kodu silmek ve ad kopyalarını birleştirmek (Yağız 11.12)

**Hedef:** Uygulamanın, iş akışlarının ve betiklerin hiç kullanmadığı, sadece kendi testlerinin çağırdığı kod silinsin; aynı işi yapan kopyalar tek fonksiyonda toplansın. Ekranda hiçbir şey değişmez.

**Bitme şartı (test):** (`tests/test_olu_kod.py`, `tests/test_symbols.py`)
- Her `src/vela` modülüne bir giriş noktasından (`vela.web`, iş akışlarının `python -m` modülleri, `.github` betikleri…) ulaşılır
- En üst düzeydeki her fonksiyon/sınıf `src/` kodunda ya da iş akışı/betiklerde kullanılır; istisnalar `IZINLI`'de nedeniyle
- `display_name`: listedeki ad, listede yoksa sembolün kendisi

**Dokunulacak dosyalar:** `src/vela/{validation/sweep.py (silinir),validation/walkforward.py,ui/workshop.py,ui/watchlists.py,forward/paper.py,indicators/formula.py,strategies/rules.py,strategies/builtin.py,engine/portfolio.py,data/macro.py,data/symbols.py,web/batch_api.py,web/status_api.py,web/forward_api.py}`, silinen kodun testleri, `tests/test_olu_kod.py` (yeni)

**Kapsam dışı:** Nedensellik (`causal/*`), veri hattı, gece hazırlığı, arşivler, iş akışları; `ui/compare.py` (gerçek veri iş akışı kullanıyor).



## [x] G-232: Tarihsel oynaklık geleceğe bakmasın; pivot/VWAP iri mumda çalışsın (11.12, G-200 incelemesi)

**Yapan:** Claude.

**Hedef:** (1) Tarihsel oynaklık gün içi grafikte yıllıklaştırmayı bütün seriden değil, o muma kadarki veriden bulsun. (2) Pivot aylık grafikte varsayılan (haftalık) dönemle boş kalmasın; VWAP haftalık grafikte haftalık dönemle her mumda sıfırlanmasın.

**Bitme şartı (test):** (`tests/test_gosterge_duzeltme.py`)
- Saatlik veride (ilk gün yarım) oynaklık, pivot: kesilmiş veri = bütün verinin başı (yarım günde kesilse de)
- Saatlik oynaklık biten günlerin mum sayısıyla yıllıklaşır (8 × 252); günlük değişmez (252)
- Aylık mumda haftalık pivot = önceki ayın pivotu; haftalık mumda haftalık VWAP ay içinde birikir
- Pivot ve VWAP aylık veride geleceğe bakmaz

**Dokunulacak dosyalar:** `src/vela/indicators/extra.py`, testler

**Kapsam dışı:** Sıkışma panelinde 0/1 çizgisinin ölçeği, dönemi seçenek listesiyle seçme.

## [x] G-230: Üçüncü gösterge paketi: 15 gösterge (Yağız 11.12, "ek paket")

**Yapan:** Claude.

**Hedef:** Grafik menüsünde ve strateji formülü/kodunda PPO, TRIX, Ultimate osilatör, Vortex, Chaikin osilatörü, Force endeksi, Choppiness, Ulcer endeksi, Coppock eğrisi, Fisher dönüşümü, Elder Ray, Connors RSI, ALMA, ZLEMA ve McGinley Dinamik kullanılabilsin.

**Bitme şartı (test):** (`tests/test_ek_gostergeler_3.py`, `tests/tarayici/test_gostergeler.py`, `tests/js/indicators.test.mjs`)
- 15 kayıt başlıklı, parametreleri sayı; varsayılan parametreyle son mumda sonlu değer verir; başlıkların İngilizcesi sözlükte
- Elle hesaplanan örnekler: PPO = yüzde MACD; TRIX düz seride 0; Ultimate kapanış tepede 100, dipte 0; Vortex düzenli yükselişte 1,5/0,5; Chaikin = A/D'nin EMA farkı; Force; Choppiness düz aralıkta 100, trendde 38,2 altı; Ulcer; Coppock (ROC sırası serbest); Fisher yükselişte pozitif, tetik bir mum geride, boşluktan sonra baştan; Elder Ray; Connors RSI üç parçası; ALMA ağırlıkları; ZLEMA doğruda gecikmesiz; McGinley ilk değer SMA, boş/0 kapanışta bozulmaz; Ultimate'te kısa < orta < uzun
- Formülde `crsi(3, 2, 100)`, `zlema(20)`, `vortex(column='vi_plus')` çalışır
- Geleceğe bakmama testi (`test_no_lookahead.py`) hepsini kendiliğinden kapsar
- Menüde gruplu; ALMA fiyat üstünde, Connors RSI ayrı panelde çizilir

**Dokunulacak dosyalar:** `src/vela/indicators/{extra.py,builtin.py}`, `src/vela/web/static/js/{indicator-panel.js,indicators.js}`, `src/vela/web/static/i18n/en.json`, testler

**Kapsam dışı:** Endekse göre göreli güç (ikinci sembolün fiyatı gerekir, G-231).

## [ ] G-231: Endekse göre göreli güç göstergesi (Yağız 11.12)

**Hedef:** Hissenin endekse (ör. XU100, S&P 500) göre göreli gücü grafikte alt panel olarak ve formülde kullanılabilsin.

**Bitme şartı (test):**
- Göreli güç = hisse kapanışı / endeks kapanışı (aynı günler; endekste olmayan gün önceki endeks değeriyle), isteğe bağlı oran ortalaması
- Endeks sayı koduyla seçilir (parametreler sadece sayı); 0 = sembolün kendi piyasasının endeksi
- Testler gerçek Yahoo'ya gitmez; endeks fiyatı sahte kaynakla verilir; geleceğe bakmama testi geçer
- Endeks verisi yoksa değer boş, hata yok

**Dokunulacak dosyalar:** `src/vela/indicators/`, `src/vela/web/app.py` (gösterge API'si), `src/vela/web/static/js/indicator-panel.js`, `src/vela/web/static/i18n/en.json`, testler

**Kapsam dışı:** Birden çok endeksle aynı anda karşılaştırma.

## [x] G-200: İkinci gösterge paketi: 10 gösterge (Yağız 11.12, "önerilen 10")

**Yapan:** Claude.

**Hedef:** Grafik menüsünde ve strateji formülü/kodunda VWAP, Pivot noktaları, Bollinger %B ve bant genişliği, Chandelier çıkışı, Sıkışma, Tarihsel oynaklık, KAMA, Z-skor, Doğrusal regresyon kanalı ve A/D çizgisi kullanılabilsin.

**Bitme şartı (test):** (`tests/test_ek_gostergeler_2.py`, `tests/tarayici/test_gostergeler.py`, `tests/js/indicators.test.mjs`)
- 11 kayıt (`vwap`, `pivot`, `bollinger_b`, `bollinger_width`, `chandelier`, `squeeze`, `hv`, `kama`, `zscore`, `linreg`, `ad`) başlıklı; varsayılan parametreyle son mumda değer verir
- Elle hesaplanan örnekler: VWAP haftalık/günlük sıfırlanır; pivot önceki **biten** haftadan; %B, genişlik, Z-skor, oynaklık, A/D formülleri; KAMA trendde yakın, gürültüde yavaş; regresyon kanalı doğruda kapanır
- Dönem kodu 0–3 dışında hata; formülde `vwap(1)`, `zscore(20)`, `squeeze(column='sikisma')` çalışır
- Geleceğe bakmama testi (`test_no_lookahead.py`) hepsini kendiliğinden kapsar
- Menüde gruplu (pivot "Destek ve direnç"); pivot fiyat üstünde, sıkışma ayrı panelde çizilir

**Dokunulacak dosyalar:** `src/vela/indicators/{extra.py,builtin.py}`, `src/vela/web/static/js/{indicator-panel.js,indicators.js}`, testler

**Kapsam dışı:** Ek paket (PPO, TRIX …), ZigZag ve ortalanmış DPO (geleceğe bakar), endekse göre göreli güç, seçenek listeli parametre (dönem şimdilik sayı kodu).

## [x] G-168: Gemini nedensellik önerisinde geri bildirim ve zorunlu JSON (Yağız 11.12)

**Hedef:** Gemini önceki turlarda neden reddedildiğini, hangi önerinin örneği yetersiz kaldığını ve hangi konuların zaten denendiğini görsün; cevabı JSON şemasıyla istensin. Boşa giden çağrı ve bozuk cevap azalsın.

**Bitme şartı (test):** (`tests/test_causal_feedback.py`)
- Reddedilen öneriler `oneri-redler.jsonl`'e yazılır; sonraki istemde nedenleriyle listelenir (en çok 10, en yeni)
- Bulma döneminde n < 30 olan önceki öneri istemde "örnek yetersiz" diye işaretlenir
- İstem bütün kaynaklardaki denemelerin konu özetini (neden → son adım, kaç deneme) verir; doğrulama p'si ve hüküm yine görünmez
- `GeminiProposer.ask(prompt, schema=...)` isteğe `responseMimeType: application/json` ve `responseJsonSchema` ekler; şemasız çağrıda eklenmez
- Model JSON modunu 400 ile reddederse aynı istek bir kez JSON modu olmadan tekrarlanır (sonraki çağrılarda da kapalı)
- İstekte `temperature` yok (Gemini 3 için önerilen varsayılan 1,0)
- `propose` ve `question.translate`, şema kabul eden `ask`'e şemayı verir; tek argümanlı `ask` aynen çalışır

**Dokunulacak dosyalar:** `src/vela/causal/{propose.py,question.py,loop.py}`, `src/vela/research/gemini.py`, `src/vela/web/causal_api.py`, `tests/test_causal_feedback.py`

**Kapsam dışı:** Doğrulama/ileri test sonucunu modele göstermek; çok turlu döngü; gizli ad modu; sert hareket etiketleme ve açıklama istemleri.

## [x] G-167: "Başlıkları güncelle" gizli arşivi ve KAP/NSM'yi okusun (Yağız 11.12)

**Hedef:** Nedensellik → Sert hareketler'deki "Başlıkları güncelle" sadece merkez bankası akışlarını değil, gizli `vela-veri` arşivinin tamamını (KAP, NSM, SEC dahil) ve KAP/NSM'yi doğrudan okusun; şirket bildirimleri o şirketin sert gününde aday başlık olsun.

**Bitme şartı (test):** (`tests/test_news_sync.py`, `tests/test_causal_api.py`, `tests/tarayici/test_nedensellik.py`)
- Anahtar varsa arşiv indirilir; satırlar kendi `first_seen_utc`'leriyle eklenir; aynı başlık tekrar eklenmez
- İleri tarihli, kimliği/bağlantısı/zamanı bozuk satır atlanır; başlık kısaltılır; sütunlar yanlışsa hata
- Anahtar yoksa ya da indirme düşerse resmi akışlar ve KAP/NSM yine okunur; durum ekranda tek satır
- KAP/NSM en fazla 30 dakikada bir okunur; okunamazsa "okundu" denmez
- Arşivden gelen KAP başlığı o hissenin sert gününde aday başlık olur

**Dokunulacak dosyalar:** `src/vela/data/news_sync.py` (yeni), `src/vela/web/{causal_api.py,app.py}`, `src/vela/web/static/{index.html,js/causal.js}`, `README.md`, testler

**Kapsam dışı:** Fiyat verisinin (`hizali.parquet`) indirilmesi, SEC'in doğrudan okunması (iletişimli ad ister), arşiv iş akışları (vela-veri).

## [x] G-166: Strateji çubuğunu sadeleştirme (Yağız 10.12)

**Hedef:** Strateji panelinin üst çubuğu 15 öğeden 7'ye insin, tek satırda kalsın; hiçbir özellik kaybolmasın.

**Bitme şartı (test):** (`tests/tarayici/test_sekme_ayarlari.py` ve güncellenen panel testleri)
- Sekmeler Kod, Sonuç, Kayıtlılar, Alarm, Durum, "Diğer ▾" (Toplu test, Tarama, Strateji karması, Karşılaştır…); İşlemler Sonuç'un içinde; Alarm Durum'un solunda kalır (G-165)
- Dönem, Maliyet, Varsayımlar, Risk "⚙ <özet> ▾" menüsünde; özet dönem, maliyet ve risk değişince güncellenir; test yapmayan sekmede menü yok
- Çubuk yüksekliği < 50 px (tek satır)

**Dokunulacak dosyalar:** `src/vela/web/static/{index.html,css/app.css,js/strategy.js}`, `tests/tarayici/{sayfa.py,test_sekme_ayarlari.py,test_strateji_paneli.py,test_risk_paneli.py,test_strateji_karsilastirma.py,test_portfoy_testi.py,test_rejim_bolgeleri.py,test_strateji_kurma.py}`

**Kapsam dışı:** Sekmelerin içerikleri.

## [x] G-165: Alarm grafiğin altındaki panele, "Portföy" sekmesinin adı "Strateji karması" (Yağız 10.12)

**Hedef:** Alarmlar ayrı sayfa olmasın; grafiğin altındaki panelde "Durum"un hemen solunda "Alarm" sekmesi olsun, tetiklenme sayısı sekmede görünsün. "Portföy" adı alım-satım platformu çağrıştırıyor (Vela değil): sekme ve içindeki yazılar "Strateji karması"/"Karma" olsun, araç aynı kalsın.

**Bitme şartı (test):** (`tests/tarayici/test_alarmlar_sayfasi.py`, `test_portfoy_testi.py`, `test_kaydirma_cubugu.py`)
- Üst çubukta "Alarmlar" düğmesi ve ayrı alarm sayfası yok; "Alarm" sekmesi "Durum"un hemen solunda, rozet sekmenin içinde
- Alarm kurma, aç/kapa, silme, kontrol, rozet eski testlerle aynı çalışır; grafik açık kalır
- Sekmenin adı "Strateji karması"; sekmede "Portföy" yazısı yok

**Dokunulacak dosyalar:** `src/vela/web/static/{index.html,css/app.css,js/alarms.js,js/pages.js,js/strategy.js,js/strategy-portfolio.js}`, `src/vela/web/portfolio_api.py` (iki hata/not metni), testler

**Kapsam dışı:** Alarm hesabı ve API'si; karma testinin hesabı; kod içi adlar (`portfoy`, `portfolio`); Toplu testteki "portföy özeti" yazısı.

## [x] G-164: Ayarlar → Tema (koyu/açık/sistem) ve satır satır Ayarlar listesi (Yağız 10.12)

**Hedef:** Ayarlar penceresi satır satır liste olsun (Tema, Dil, Saat, Veri, Hakkında, Çıkış; satır → bölüm, "‹" geri); Tema koyu, açık ya da sistemle aynı seçilsin, sayfa ve grafikler anında değişsin, seçim saklansın.

**Bitme şartı (test):** (`tests/tarayici/test_ayarlar.py`)
- Liste sırası Tema, Dil, Saat, Veri, Hakkında (Çıkış sadece masaüstünde); bölüm açılınca başlık bölüm adı, geri ile liste
- Açık temada sayfa zemini beyaz, grafik zemini açık; "Sistemle aynı" sistem değişince değişir; yenilemede seçim kalır

**Dokunulacak dosyalar:** `src/vela/web/static/{index.html,css/app.css,js/theme.js,js/settings.js,js/app.js,js/strategy.js,js/strategy-portfolio.js,js/research.js}`, testler

**Kapsam dışı:** Mum ve gösterge renkleri (iki temada da aynı), çizim renkleri.

## [x] G-170: Düzeltilmemiş (ham) kapanış: seviye kuralları geçmişte doğru ölçülsün (Yağız 11.12, altyapı taraması)

**Hedef:** Strateji kodu o gün işlem gören fiyatı görebilsin (`f.raw_close`): "fiyat 100 TL'yi geçerse" gibi kurallar eski yıllarda da ekrandaki fiyata baksın. Getiri ve göstergeler düzeltilmiş fiyatla kalır.

**Bitme şartı (test):** (`tests/test_raw_prices.py`, `.github/kontrol/test_sembol_kontrol.py`)
- Yahoo `auto_adjust=False` tablosundan düzeltilmiş OHLC eski hesapla aynı; `raw_close` = Close × sonraki bölünmelerin çarpımı
- `raw_close`'u olmayan eski önbellek bir kez baştan iner; ham fiyat vermeyen kaynakta sütun eklenmez (eski biçim)
- Depo, haftalık/aylık mumlar ve birim kırılması düzeltmesi `raw_close`'u taşır
- `f.raw_close` seviye kuralında ham fiyatı kullanır; yoksa düzeltilmiş kapanış; grafik JSON'u değişmez
- Gerçek veri: AAPL 2020-08-28 ve NVDA 2024-06-07'de ham/düzeltilmiş ≥ bölünme oranı (sembol kontrolü iş akışı)

**Dokunulacak dosyalar:** `src/vela/data/{loader.py,store.py,quality.py}`, `src/vela/strategies/python_strategy.py`, `src/vela/web/app.py` (`clean_candles`), `src/vela/research/gemini.py`, `src/vela/web/static/js/strategy.js`, `.github/kontrol/sembol_kontrol.py`, testler

**Kapsam dışı:** Gece veri tablosu (`nightly.py`), saatlik veri, grafikte ham fiyat gösterimi, tavan/taban kuralının ham fiyatla hesaplanması.

## [x] G-169: BIST tavan/taban kuralı (Yağız 11.12, altyapı taraması)

**Hedef:** Testte BIST hissesinin günlük ±%10 sınırı hesaba girsin: kapanışı tavanda kilitli günde alım, tabanda kilitli günde satım yapılamasın, işlem ertesi güne kalsın. Gerçek veride (BIST 100, 2000–2026) 20 günlük kırılımda yıllık getiri ortalama −0,7 puan, sert yükseliş takibinde −1,9 puan değişiyor.

**Bitme şartı (test):** (`tests/test_price_limits.py`)
- Kilitli gün: %9,5 ve üstü değişim + kapanış günün en yükseğinde (tavan) / en düşüğünde (taban); "next_open"da ertesi günün açılışı
- Engellenen işlem ertesi güne kalır; yön eşleşmiyorsa (tavanda satış) işlem olur
- Sadece BIST hissesi; endeks, ABD, emtia etkilenmez; sunucu varsayılanı eski davranış
- Tek test, toplu test, parametre taraması ve portföy özeti kuralı uygular ve not yazar

**Dokunulacak dosyalar:** `src/vela/engine/market_rules.py`, `src/vela/web/{assumptions.py,app.py,batch_api.py,sweep_api.py,portfolio_api.py,portfolio_measure.py}`, `src/vela/web/static/{index.html,js/assumptions.js}`, testler

**Kapsam dışı:** Kağıt işlem (ileri test) ve alarmlar; düzeltilmemiş fiyatla kesin sınır hesabı.

## [x] G-163: Ayarlar → Saat dilimi ve saat biçimi (Yağız 10.12)

**Hedef:** Takvim ve kayıt zamanlarındaki saatler seçilen saat diliminde (varsayılan: bilgisayarın saati) ve 24/12 saat biçiminde görünsün; seçim saklansın.

**Bitme şartı (test):** (`tests/tarayici/test_ayarlar.py`)
- 12:00 UTC: New York 24 saat "07:00", 12 saat "ÖÖ 07:00"; Tokyo "21:00"; sayfa yenilenince seçim kalır
- Takvim, sonuç geçmişi, kayıtlı stratejiler, kağıt işlem ve son güncelleme `clock.formatMoment` kullanır

**Dokunulacak dosyalar:** `src/vela/web/static/{index.html,js/clock.js,js/settings.js,js/calendar.js,js/history.js,js/strategy.js,js/paper.js}`, testler

**Kapsam dışı:** Günlük mum tarihleri (UTC gün), grafiğin saatlik ekseni (borsa saati).

## [x] G-162: Ayarlar → Veri: son güncelleme anı ve "Şimdi güncelle" (Yağız 10.12)

**Hedef:** Ayarlar penceresinde fiyat verisinin en son ne zaman güncellendiği görünsün; düğmeyle bu bilgisayarda kayıtlı bütün semboller taze olsa da yeniden indirilsin.

**Bitme şartı (test):** (`tests/test_veri_guncelleme_api.py`, `tests/test_loader_cache.py`, `tests/tarayici/test_ayarlar.py`)
- `GET /api/veri-guncelleme`: kayıtlı sembol sayısı, son yazma anı (ms), iş durumu; boş depoda 0 ve None
- `POST`: depodaki her sembol aynı gün içinde de kaynağa gider; hatalar sembolüyle listelenir; başka siteden 403
- `forget_latest_day`: önbellek aralığı son geçerli güne kısalır, sadece kuyruk yeniden indirilir
- Pencerede "Son güncelleme … · N sembol kayıtlı", düğmeyle "Güncelleniyor: k/N" → "Bitti: N/N"

**Dokunulacak dosyalar:** `src/vela/data/loader.py`, `src/vela/web/{data_refresh_api.py,app.py}`, `src/vela/web/static/{index.html,js/api.js,js/settings.js}`, testler

**Kapsam dışı:** Saatlik veri, finansallar, gece veri hazırlama (vela-veri).

## [x] G-161: Ayarlar → Hakkında: sürüm ve güncellemeleri denetle (Yağız 10.12)

**Hedef:** Ayarlar penceresinde kurulu sürüm görünsün; düğmeyle GitHub'da yeni Vela.exe sürümü olup olmadığı denetlensin.

**Bitme şartı (test):** (`tests/test_guncelleme_denetle.py`, `tests/tarayici/test_ayarlar.py`)
- Yeni sürüm "yeni" + etiket; aynı ya da daha eski sürüm "guncel"; GitHub'a ulaşılamazsa "ulasilamadi" (güncel denmez); kaynak kurulumda GitHub'a sorulmaz ("kaynak")
- `GET /api/guncelleme`; pencerede sürüm yazısı ve düğmeye basınca sonuç cümlesi

**Dokunulacak dosyalar:** `src/vela/web/{version.py,app.py}`, `src/vela/web/static/{index.html,css/app.css,js/app.js,js/api.js,js/settings.js}`, testler

**Kapsam dışı:** Uygulama içinden indirip kurmak (Vela.exe açılışta kendini günceller).

## [x] G-159: Ayarlar düğmesi ve penceresi: Çıkış, dil menüsü (Yağız 10.12)

**Hedef:** Üst çubuğun sağında ("özel çalışma alanı"nın sağı) içi boş dişli simgeli düğme bir Ayarlar penceresi açsın; pencerede dil menüsü ve masaüstü uygulamasını kapatan Çıkış düğmesi olsun.

**Bitme şartı (test):** (`tests/tarayici/test_ayarlar.py`, `tests/test_masaustu_cikis.py`)
- Düğme `.kullanici`'nin hemen sağında ve çubuğun sonunda; simge kontur (fill none, stroke 2), dişli + delik; dar ekranda da görünür
- Düğme pencereyi açar; Kapat ve Esc kapatır
- Çıkış tarayıcıda gizli; pywebview penceresinde görünür ve `api.cikis`'i çağırır; Python tarafı sunucuyu durdurup pencereyi kapatır
- Dil menüsü: Türkçe seçili, English seçilemez (çeviri G-160)

**Dokunulacak dosyalar:** `src/vela/web/static/{index.html,css/app.css,js/app.js,js/settings.js}`, `src/vela/web/masaustu.py`, testler

**Kapsam dışı:** Metinlerin çevirisi (G-160), başka ayarlar (tema, veri güncelleme, saat, hakkında: G-161…G-164).

## [ ] G-160: Arayüzü İngilizceye çevirme (Yağız 10.12: diller Türkçe + İngilizce; 11.12 "ayarlardan İngilizce yapalım")

**Hedef:** Ayarlar → Dil'den English seçilince arayüz metinleri İngilizce görünsün; seçim saklansın. Dört parça (G-160a…d); yöntem `KARARLAR.md` (11.12).

**Kapsam dışı:** Üçüncü bir dil; veri kaynaklarından gelen başlıklar (haber, bildirim), şirket adları ve kullanıcının yazdığı kod çevrilmez.

## [x] G-160a: Çeviri altyapısı, dil seçimi, ana ekran ve Ayarlar

**Hedef:** `js/i18n.js` + `static/i18n/en.json`; English seçilebilir ve saklanır; index.html'nin bütün metinleri ve ana ekranın JS metinleri (grafik bilgisi, zaman dilimleri, listeler, göstergeler, çizimler, olay ve rejim işaretleri, varsayım özeti, Ayarlar) çevrili.

**Bitme şartı (test):** (`tests/test_ceviri.py`, `tests/tarayici/test_dil.py`)
- index.html'deki her görünen metin ve ipucu sözlükte; sözlükte tekrar eden anahtar ve Türkçe harfli çeviri yok; kalıp yer tutucuları tutarlı
- Türkçe varsayılan; English seçilince sayfa yeniden yüklenir, İngilizce açılır, yeniden açılışta da İngilizce, Türkçeye dönülür
- İngilizce ana ekranda (şirket adları hariç) Türkçe harfli yazı yok; mum bilgisi O H L C
- Sonradan yazılan ve değişkenli metin çevrilir; sözlükte olmayan olduğu gibi kalır; "Açık" temada Light

**Dokunulacak dosyalar:** `src/vela/web/static/{index.html,i18n/en.json,js/i18n.js,js/app.js,js/settings.js,js/drawings.js,js/dom.js}`, testler

**Kapsam dışı:** Strateji paneli sonuçları ve atölye sayfaları (G-160b), piyasa/takvim/finansallar/nedensellik (G-160c), sunucu mesajları ve sayı/tarih biçimi (G-160d).

## [x] G-160b: Strateji paneli ve atölye sayfalarının çevirisi

**Hedef:** Strateji paneli (sonuç, toplu test, tarama, karma, karşılaştırma, durum, kayıtlılar, alarm, kural kurucu, kendi göstergen), gösterge menüsü, hazır stratejiler ve atölye (sonuç geçmişi, ileri test, kağıt işlem, yapay zeka araştırması) İngilizcede Türkçe yazı göstermesin; bu ekranlara sunucudan gelen notlar ve hatalar da çevrilsin; grafik seri adları (Al-tut, Strateji, Karma) çevrilsin. Varsayılan dil tek ayar olsun (Yağız 11.12: ileride English varsayılan olabilir).

**Bitme şartı (test):** (`tests/tarayici/test_dil.py`, `tests/test_ceviri.py`)
- İngilizcede strateji testi, tarama ve karma çalıştırılınca, öbür sekmeler ve atölye sayfaları açılınca Türkçe harfli yazı kalmaz (şirket adları hariç); sonuç kartları İngilizce
- Gösterge menüsü ve hazır stratejiler İngilizce
- Varsayılan dil `DEFAULT_LANGUAGE`'da; index.html'deki ilk betik aynı değeri kullanır

**Dokunulacak dosyalar:** `static/i18n/en.json`, `static/index.html`, `js/{i18n.js,strategy.js,strategy-portfolio.js}`, testler

**Kapsam dışı:** G-160c, G-160d; varsayılan strateji örneklerinin Python kodu.

## [x] G-160c: Piyasa bakışı, takvim, finansallar ve veri sağlığı çevirisi

**Hedef:** Piyasa bakışı (genel bakış, tarayıcı, veri sağlığı), ekonomik takvim ve finansallar sekmesi İngilizcede Türkçe yazı göstermesin (şirket adları hariç); endeks/emtia/döviz/tahvil adları, takvim olayları ve bu sayfalara sunucudan gelen notlar çevrilsin; takvimde gün ve saat İngilizce biçimde.

**Bitme şartı (test):** (`tests/tarayici/test_dil.py`)
- Genel bakış ve tarayıcı: Türkçe harfli yazı kalmaz; dönem başlıkları 1D/1W/1M/3M/YTD/1Y; tarama sonucu İngilizce
- Veri sağlığı: denetim sonucu ve seviye ("Warning") İngilizce
- Ekonomik takvim: gün adları İngilizce (Mon…Sun), ay adları İngilizce, olay adları çevrili
- Finansallar: özet kartları, birim ("billion ₺"), çeyrek etiketi ("2025 Q2"), endeks mesajı İngilizce

**Dokunulacak dosyalar:** `static/i18n/en.json`, `js/{calendar.js,clock.js,financial-charts.js}`, testler

**Kapsam dışı:** Nedensellik sayfası (G-160e), G-160d.

## [x] G-160e: Nedensellik sayfasının çevirisi

**Hedef:** Strateji atölyesi → Nedensellik İngilizcede Türkçe yazı göstermesin: zincir kurucu, sonuç kartları ve tabloları, önce/sonra, ters vakalar, ortak neden, arama, sert hareketler, kayıt ve karne; bu sayfaya `vela.causal` ve `web/causal_api.py`'den gelen notlar ve hatalar. Gemini'nin yazdığı metinler (mekanizma, not) veridir; İngilizcede Gemini'den İngilizce cevap istenmesi ayrı karar.

**Bitme şartı (test):** `tests/tarayici/test_dil.py`: sahte tabloyla zincir testi, önce/sonra, ters vakalar, ortak neden, sert hareketler ve kayıt sekmesi İngilizcede açılınca Türkçe harfli yazı kalmaz (Gemini metni ve kullanıcının yazdığı etiket hariç).

**Dokunulacak dosyalar:** `static/i18n/en.json`, gerekirse `js/causal.js`, testler

**Kapsam dışı:** G-160d; Gemini istem metinleri.

## [x] G-160d: Sunucu mesajları ve İngilizce sayı/tarih biçimi

**Hedef:** Sunucudan gelen hata ve uyarı mesajları (G-160b'de çevrilen strateji/atölye mesajları dışındakiler) çevrilsin; İngilizcede sayılar 1,234.50 ve %4.8 → 4.8%, tarihler ve grafik ekseni İngilizce ay adlarıyla.

**Bitme şartı (test):** `tests/test_ceviri.py`: sunucudaki kullanıcıya dönen mesajların sözlükte karşılığı; `tests/tarayici/test_dil.py`: İngilizcede fiyat ve yüzde biçimi, eksende İngilizce ay adı; Türkçede biçim değişmez.

**Dokunulacak dosyalar:** `static/i18n/en.json`, `js/format.js`, `Intl` kullanan `js/*.js`, testler

**Kapsam dışı:** Varsayılan strateji örneklerinin Python kod yorumları.

## [x] G-215: Gemini'nin yazdığı metinler seçili dilde (Yağız 11.12)

**Hedef:** Arayüz English seçiliyken Gemini'nin ürettiği metinler (nedensellik önerisi ve sorudan zincir, ortak neden gerekçesi, "Gemini ile anlat", sert hareket/ters vaka gerekçesi, araştırma kod yorumu) İngilizce gelsin; Türkçede istek değişmesin.

**Bitme şartı (test):** (`tests/test_gemini_dil.py`, `tests/tarayici/test_dil.py`)
- English'te Gemini isteğinde İngilizce sistem talimatı var, istemde "Türkçe" talimatı kalmıyor; Türkçede istek aynen
- Sayfa English'te her sunucu isteğine `X-Vela-Dil: en` ekler, Türkçede eklemez; sunucu dili isteğin süresince taşır, bilinmeyen dil Türkçe
- "Gemini ile anlat" sayı denetimi İngilizce yazımı ("15.9%", "16 percent", "2,000") kabul eder, uydurma sayıyı yine reddeder

**Dokunulacak dosyalar:** `src/vela/research/gemini.py`, `src/vela/web/answer_language.py` (yeni), `src/vela/web/app.py`, `src/vela/causal/explain.py`, `js/i18n.js`, testler

**Kapsam dışı:** Üçüncü dil; Gemini'nin önceden yazıp kaydedilmiş Türkçe metinlerinin çevirisi.

## [x] G-158: İngiltere şirket bildirimleri (FCA NSM) başlık kaynağı (`data/nsm.py`, Yağız 10.12)

**Hedef:** İzlenen LSE hisselerinin FCA NSM bildirimleri haber arşivine başlık ve zaman olarak girsin; az istek; FCA kullanım şartları gereği bağlantı sadece ana sayfa; sert hareket ve ters vaka açıklamasında sadece o şirketin kendi hareketine aday olsun.

**Bitme şartı (test):** (`tests/test_nsm.py`)
- Sayfalar 36 saate inince durur, sayfalar arası bekleme var; NAV atlanır; şirket adı sadeleştirilip sembole eşlenir, aynı ada düşen iki hisse alınmaz
- Bağlantı ana sayfa; arşivde satırlar NSM numarasıyla (`key`) ayrılır, ikinci çalışma tekrar eklemez
- Biçimi bozuk cevap hata verir; başlık sadece kendi hissesine aday

**Dokunulacak dosyalar:** `src/vela/data/{nsm.py,news.py}`, testler; vela-veri `sirket-bildirimleri.yml`

**Kapsam dışı:** Bildirim metni, büyük yatırımcıların başka şirket hakkındaki bildirimleri (Form 8.3: bildiren şirket adıyla gelir), uygulamanın kendi "Başlıkları güncelle" düğmesi.

## [x] G-157: KAP şirket bildirimleri başlık kaynağı (`data/kap.py`, Yağız 10.12)

**Hedef:** İzlenen BIST hisselerinin KAP bildirimleri haber arşivine başlık, bağlantı ve zaman olarak girsin; KAP sık sorguyu engellediği için çalışma başına tek istek; sert hareket ve ters vaka açıklamasında sadece o şirketin kendi hareketine aday olsun.

**Bitme şartı (test):** (`tests/test_kap.py`)
- Tek istek (son 2 gün), sadece izlenen semboller, başlık "SEMBOL Konu: özet" (kısaltılmış), bağlantı `/tr/Bildirim/<no>`, İstanbul saati → UTC
- Liste olmayan cevap hata verir
- `kap` kaynağı kayıtlı, tür `sirket`, varsayılan okumada yok
- KAP başlığı (".IS" olmadan) sadece kendi hissesine aday; endekse ve başka hisseye değil

**Dokunulacak dosyalar:** `src/vela/data/{kap.py,news.py}`, `src/vela/causal/sharp.py`, testler; vela-veri `sirket-bildirimleri.yml`

**Kapsam dışı:** Bildirim metni ve ekleri, fon bildirimleri, uygulamanın kendi "Başlıkları güncelle" düğmesinde KAP.

## [x] G-156: İlişkiye rağmen ters giden hareketin sebebini arama (`causal/sharp.py`, `causal/chain.py`, Yağız 10.12)

**Hedef:** Zincir olayı oldu ama yol bir adımda koptuysa (düğüm beklenen yönün tersine gittiyse), kopan adımın penceresinde ne olduğunu göster: bilinen nedenler (takvim, faiz, sürücüler), öteki serilerin sert hareketleri, o aralığın başlıkları (isteğe bağlı Gemini etiketi). Hakem motor: bir etken o adımda kopan vakalarda, yolun tuttuğu vakaların aynı adımındaki pencerelerden belirgin daha sık değilse "sebep olabilir" denmez.

**Bitme şartı (test):** (`tests/test_causal_contrary.py`, `tests/test_causal_api.py`, `tests/tarayici/test_nedensellik.py`)
- `chain.path_cases` olay sayısı, tutan ve ilk adımda kopan vaka sayısı `run_chain` hunisiyle aynı
- C'yi ters yöne iten Z sıçraması olan yapay veride Z, 2. adımda "belirgin" (tutan vakalardan 2 kattan sık); Z ilgisizken belirgin etken yok
- İlişki yoksa sonuç bunu söyler
- Vakanın başlıkları kopan pencereye göre; model sadece adaylardan seçebilir; model hatası hükmü değiştirmez
- `/api/causal/contrary` çalışır, başka siteden istek reddedilir; sayfada "Sebebini ara" kartı çıkar

**Dokunulacak dosyalar:** `src/vela/causal/{sharp.py,chain.py}`, `src/vela/web/causal_api.py`, `src/vela/web/static/{index.html,js/causal.js,js/api.js}`, testler

**Kapsam dışı:** Sosyal medya kaynağı, KAP (sonraki iş), etkenin gerçekten neden olduğunu kanıtlamak.

## [x] G-154: "İlişki değişti mi" testinde kümelenme düzeltmesi (`causal/sharp.py`, Yağız 10.12)

**Hedef:** Önce/sonra iki oran testi, olaylar kümelendiğinde ve düğümler kalıcı olduğunda sahte "değişti" demesin (G-147'nin bu teste uygulanması).

**Bitme şartı (test):** (`tests/test_causal_sharp.py`)
- Değişim olmayan yapay veride (kümelenen olay, kalıcı iki faiz düğümü) 30 denemede "değişti" oranı ≤ %10 (düzeltmeden önce ~%33)
- Her dönemin `design_effect`'i sonuçta döner; gerçek kırılma yine "değişti", sabit ilişki "değişmedi"

**Dokunulacak dosyalar:** `src/vela/causal/sharp.py`, `tests/test_causal_sharp.py`

**Kapsam dışı:** Ayrım tarihinin veriden seçilmesi (notta uyarı var), arayüz.

## [x] G-153: Nedensellik soru kutusu, zincir şeması ve güçlü model seçeneği (`causal/question.py`, Yağız 10.12, yapay zeka 1. paket)

**Hedef:** Kullanıcı Türkçe soru yazar ("Petrol düşerse THYAO?"); Gemini bunu tek bir zincir tarifine çevirip zincir kurucuyu doldurur, kullanıcı "Test et" ile ölçer; sonuç kartında zincir oklu şema olarak görünür. İsteğe bağlı "Güçlü model (ücretli)" seçeneği ücretli anahtarla Pro sınıfı modeli kullanır.

**Bitme şartı (test):**
- Soruda adı ya da kodu geçen hisse (ör. THYAO) istemde ve kabul edilen sütunlarda bulunur, geçmeyen hisse bulunmaz (`tests/test_causal_question.py`)
- Çeviri geçerli ilk zinciri döndürür ve deneme kaydına hiçbir şey yazmaz; geçerli zincir yoksa nedenleriyle hata verir
- Güçlü model: istek sadece ücretli anahtar ve güçlü modelle gider; ücretli anahtar yoksa açık hata (`tests/test_research_gemini.py`)
- `POST /api/causal/question` tarifi ve mekanizmayı döndürür, `strong=true` güçlü istemciyi ister; öneri de `strong` alır (`tests/test_causal_api.py`)
- Sayfada soru zincir kurucuyu doldurur; test sonucunda her düğüm ve okta olasılık/n yazan şema çizilir; güçlü model kutusu varsayılan kapalı ve seçim saklanır (`tests/tarayici/test_nedensellik.py`)

**Dokunulacak dosyalar:** `src/vela/causal/question.py`, `src/vela/research/gemini.py`, `src/vela/web/causal_api.py`, `src/vela/web/static/{index.html,css/app.css,js/causal.js,js/api.js}`, `tests/test_causal_question.py`, `tests/test_research_gemini.py`, `tests/test_causal_api.py`, `tests/tarayici/{test_nedensellik.py,sunucu.py}`

**Kapsam dışı:** Sonucun sade dil açıklaması (G-154), otomatik araştırma döngüsü (G-155), başka yapay zeka sağlayıcısı.

## [x] G-154: Nedensellik sonucunun kısa özeti ve sade dil açıklaması (`causal/explain.py`, Yağız 10.12, yapay zeka 2. paket)

**Hedef:** Her zincir sonucunun altında motorun sayılarından yazılmış 2–4 cümlelik Türkçe özet çıksın (ücretsiz, her testte); "Gemini ile anlat" düğmesi daha ayrıntılı açıklama ister ama sayıları değiştiremez.

**Bitme şartı (test):** (`tests/test_causal_explain.py`, `tests/test_causal_api.py`, `tests/tarayici/test_nedensellik.py`)
- Özet yol olasılığını, taban oranı, olay sayısını (iki dönem) ve hükmü yazar; şanstan ayrılmayan adım varsa "en zayıf halka" olarak adıyla söylenir
- Sayı denetimi: motor sonucundaki sayıların yuvarlanmış hâlleri kabul, sonuçta olmayan bir sayı (ör. %73) red
- Gemini açıklaması sayı denetiminden geçerse döner; geçmezse metin gösterilmez ve uyumsuz sayılar yazılır; açıklama deneme sayılmaz
- `POST /api/causal/chain` ve öneri sonuçları `summary` taşır; `POST /api/causal/explain` `strong` alır
- Sayfada kartın altında özet görünür; "Gemini ile anlat" açıklamayı kartın altına yazar

**Dokunulacak dosyalar:** `src/vela/causal/explain.py`, `src/vela/web/causal_api.py`, `src/vela/web/static/{js/causal.js,js/api.js,css/app.css}`, `tests/test_causal_explain.py`, `tests/test_causal_api.py`, `tests/tarayici/{test_nedensellik.py,sunucu.py}`

**Kapsam dışı:** Otomatik döngü (G-155), açıklamayı kaydetmek.

## [x] G-155: Nedensellik otomatik araştırma döngüsü (`causal/loop.py`, Yağız 10.12, yapay zeka 3. paket)

**Hedef:** Gemini öner → motor ölç → model sadece bulma dönemi sonuçlarını görüp yeniden önersin; tur tur, günlük tur sınırıyla; ücretsiz kota bitince ücretli anahtara geçiş varsayılan kapalı; isteğe bağlı hisse.

**Bitme şartı (test):** (`tests/test_causal_loop.py`, `tests/test_research_gemini.py`, `tests/test_causal_api.py`, `tests/tarayici/test_nedensellik.py`)
- Günlük tur sınırı (`VELA_DONGU_LIMIT`, varsayılan 10) aşılmaz; ertesi gün sıfırlanır; sınır dolunca tur çalışmaz ve model çağrılmaz
- İkinci turun isteminde birinci turun bulma p'si var; doğrulama p'si ve hüküm yok
- Her ölçülen öneri deneme kaydına (`gemini`) ve ileri kayda girer
- `GeminiProposer(paid_fallback=False)` ücretsiz kota bitince ücretli anahtara geçmez; uç nokta varsayılanı kapalı
- Hisse seçeneği kapalıyken istemde hisse yok, açıkken var
- Sayfada döngü seçilen tur sayısı kadar çalışır, her tur ayrı başlıkla yazılır, "Durdur" sonraki turu başlatmaz

**Dokunulacak dosyalar:** `src/vela/causal/loop.py`, `src/vela/research/gemini.py`, `src/vela/web/causal_api.py`, `src/vela/web/static/{index.html,css/app.css,js/causal.js,js/api.js}`, testler, `tests/tarayici/sunucu.py`

**Kapsam dışı:** Zamanlanmış (gece) çalışma, başka yapay zeka sağlayıcısı.

## [x] G-153: Veri tetikleyicisi: vela-veri işleri GitHub zamanlayıcısına bırakılmaz (`.github/kontrol/veri_tetik.py`, Yağız 10.12)

**Hedef:** Haber arşivi (saatlik), şirket bildirimleri (4 saatte bir) ve gece veri (hafta içi 22:37 UTC), GitHub'ın zamanlanmış çalışmaları atlamasına rağmen düzenli çalışsın; atlanan çalışma bir sonrakinde telafi edilsin.

**Bitme şartı (test):** (`.github/kontrol/test_veri_tetik.py`, `tests/test_is_akislari.py`)
- Aralıklı iş son başlangıçtan `every_minutes` sonra vadeli; günlük iş izinli günün son slotundan sonra başlamadıysa vadeli (gece kaçarsa sabah, cumartesi cuma slotuna bakar)
- Sadece vadeli işler varsayılan dalda başlatılır; bir işin API hatası diğerlerini durdurmaz; token yoksa uyarı, iş yeşil
- İş akışı sadece ana depoda çalışır

**Dokunulacak dosyalar:** `.github/kontrol/{veri_tetik,test_veri_tetik}.py`, `.github/workflows/veri-tetik.yml`

**Kapsam dışı:** vela-veri iş akışlarının içeriği, verinin kendisi.

## [x] G-152: ABD şirket bildirimleri (SEC EDGAR) başlık kaynağı (`data/sec_edgar.py`, Yağız 09.12)

**Hedef:** KAP'ın ABD karşılığı: izlenen ABD hisselerinin 8-K, 10-Q, 10-K, 6-K bildirimleri haber arşivine başlık, bağlantı ve zaman olarak girsin; sert hareket açıklamasında sadece o şirketin kendi hareketine aday olsun.

**Bitme şartı (test):** (`tests/test_sec_edgar.py`)
- Sembol dosyasındaki NYSE/NASDAQ hisseleri izlenir; SEC listesinde karşılığı olmayan sorulmaz; şirket listesi bir kez indirilir
- Sadece seçilen formlar ve son 30 gün; başlık maddelerden kurulur, bağlantı bildirime gider, metin yok; kabul zamanı New York saati sayılıp UTC'ye çevrilir
- Şirketlerin yarısı ya da fazlası okunamazsa hata; azı okunamazsa diğerleri gelir
- İletişim e-postası tanımlı değilse istek atılmaz (açık hata); istekler saniyede en çok 5
- Kaynak kayıtlı (`sirket`) ama varsayılan çalışmada yok (`--kaynak sec_edgar`); şirket bildirimi sadece kendi sütununun hareketinde aday

**Dokunulacak dosyalar:** `src/vela/data/{sec_edgar,news}.py`, `src/vela/causal/sharp.py`, `tests/test_sec_edgar.py`, `tests/{test_news,test_news_sources}.py` (varsayılan kaynak listesi); gizli `vela-veri`'de yeni iş akışı

**Kapsam dışı:** KAP, Avrupa kaynakları, bildirim metni, ekran.

## [x] G-151: Deneme ve ileri test kaydının sağlamlığı (`causal/trials.py`, Yağız 09.12, güçlendirme 5. parça)

**Hedef:** Deneme kaydı (`denemeler.jsonl`) ve ileri test kaydı (`ileri.jsonl`), yazarken kapanan program ya da aynı anda yazan işler yüzünden satır kaybetmesin, numara çakıştırmasın (FDR ailesi bu kayda dayanır).

**Bitme şartı (test):** (`tests/test_causal_register.py`)
- Son satırı yarım (satır sonu yok) kalmış dosyaya eklenen satır okunur; yarım satır `skipped` sayılır
- 8 iş parçacığı × 25 ekleme: 200 satır, numaralar 1–200 tekrarsız
- 3 süreç × 15 ekleme: numaralar 1–45 tekrarsız

**Dokunulacak dosyalar:** `src/vela/causal/trials.py`, `tests/test_causal_register.py`

**Kapsam dışı:** Kayıt biçimini değiştirmek, eski kayıtları onarmak, arayüz.

## [x] G-150: Nedensellik hesabını hızlandırma (`causal/step.py`, Yağız 09.12, güçlendirme 4. parça)

**Hedef:** Zincir testi ve sektör araması, sonuçları hiç değişmeden daha kısa sürsün.

**Bitme şartı (test):** (`tests/test_causal_step.py`)
- Hızlı kaydırma testi eski döngüyle 6 farklı yoğunluk/seyreltme durumunda birebir aynı sayıyı verir
- Olayların yarısının olay olduğu 7000 günde 1000 kaydırmalı `stats` < 0,3 sn (eskisi ~0,6 sn)
- Hızlı kümelenme katsayısı (FFT ile çift sayma) çiftler üzerinden doğrudan toplamla aynı

**Dokunulacak dosyalar:** `src/vela/causal/step.py`, `tests/test_causal_step.py`

**Kapsam dışı:** Paralel çalıştırma, önbellek, arayüz.
## [x] G-149: Haber kaynağı arayüzü (`data/news.py`, Yağız 09.12, güçlendirme 3. parça)

**Hedef:** KAP, sosyal medya gibi yeni bir başlık kaynağı tek bir `news.register(Source(...))` çağrısıyla eklenebilsin; arşiv, kaynak sağlığı ve sert hareket açıklaması onu kendiliğinden kullansın.

**Bitme şartı (test):** (`tests/test_news_sources.py`)
- Yerleşik kaynaklar `Source` (tür `resmi`, https RSS); kayıt aynı kodu, bilinmeyen türü, https olmayan adresi, adressiz ve okuyucusuz kaynağı reddeder
- Kendi okuyucusu olan kaynak (ör. JSON) arşive girer: başlık temizlenir, zaman UTC'ye çevrilir, fazla alan (gövde metni) ve http(s) olmayan bağlantı atılır; sağlık tablosunda görünür
- Okuyucusu hata veren kaynak diğerlerini durdurmaz
- Sert hareket adaylarında kaynak türü döner; sosyal medya kaynağı yoksa "veri yok", varsa not kalkar

**Dokunulacak dosyalar:** `src/vela/data/news.py`, `src/vela/causal/sharp.py`, `tests/test_news_sources.py`, `tests/test_news.py` (sözlük yerine alan erişimi)

**Kapsam dışı:** Gerçek KAP ya da sosyal medya okuyucusu (KAP sık sorguyu engelliyor; sosyal medya için lisans/erişim kararı Yağız'da), ekran.

## [x] G-148: Haber kaynağı sağlığı ve çalışma özeti (`data/news.py`, Yağız 09.12, güçlendirme 2. parça)

**Hedef:** Hata vermeden terk edilen ya da bozulan haber akışı (ör. TCMB PPK: son kayıt 2025-03) ve atlanan zamanlanmış çalışmalar görünür olsun.

**Bitme şartı (test):** (`tests/test_news.py`)
- Her kaynağın `max_quiet_days` sınırı var
- `source_health`: kaynak başına satır sayısı, en yeni başlık zamanı, sessiz gün sayısı, yayın zamanı olmayan pay, durum (`tamam` / `sessiz` / `kayıt yok`); arşivin ilk çalışmasında görülen zamansız satır eski akışı taze göstermez
- `--ozet` her çalışmada (yeni satır olmasa da) özeti ve kaynak sağlığını JSON'a yazar

**Dokunulacak dosyalar:** `src/vela/data/news.py`, `tests/test_news.py`; gizli `vela-veri` deposunda `haber-arsivi.yml` (saatlik, özet dosyası) ve `gece-veri.yml` (yedek zamanlama)

**Kapsam dışı:** Yeni haber kaynağı (3. parça: kaynak arayüzü), uygulama ekranı.
## [x] G-147: Nedensellik p-değerinde kümelenme düzeltmesi ve yanlış alarm testi (`causal/step.py`, Yağız 09.12, güçlendirme 1. parça)

**Hedef:** FDR'ye giren hızlı p-değeri (`p_analytic`), olaylar kümelendiğinde ve sonuç kalıcı olduğunda (faiz, enflasyon gibi dış seriler) sahte bağ bulmasın.

**Bitme şartı (test):** (`tests/test_causal_step.py`)
- Bağ olmayan yapay veride (15 günlük olay patlamaları, uzun artış/indirim dönemli faiz serisi) 60 denemede `p_analytic < 0,05` oranı ≤ %10 (düzeltmeden önce ~%35)
- `design_effect` her sonuçta döner; bağımsız sonuçta 1 ile 1,3 arası ve güçlü bağ yine p < 0,01 ile bulunur; kümelenmiş yapay veride > 2

**Dokunulacak dosyalar:** `src/vela/causal/step.py`, `src/vela/causal/trials.py` (sadece açıklama), `tests/test_causal_step.py`

**Kapsam dışı:** Kaydırma testinin hızı (4. parça), "ilişki değişti mi" iki oran testi, arayüz.

## [x] G-146: Strateji atölyesi → Nedensellik sekmesi (`web/causal_api.py`, `causal/workspace.py`, `js/causal.js`, Yağız 08.12, nedensellik 7. parça)

**Hedef:** Nedensellik motorunu uygulamadan kullanmak: veriyi bu bilgisayarda hazırlamak, zincir kurup test etmek, sektör araması, Gemini önerisi, sert hareketler ve deneme/ileri kayıt tablosu; varsayılan düzey sektör.

**Bitme şartı (test):** (`tests/test_causal_api.py`, `tests/tarayici/test_nedensellik.py`)
- Tablo yokken uç noktalar "Veriyi hazırla" der; kurulum bütün sembolleri önce indirir, okunamayanı atlayıp listeler, sektör serilerini ekler
- Sütun listesi varsayılan olarak hisse içermez; `stocks=true` ile içerir; kullanıcının zinciri hisse kullanabilir ve kayda "hipotez" olarak girer
- Arama sadece sektör adımı döndürür; Gemini istemi hisse içermez, öneri ileri kayda girer; sert hareketler en yeni üstte, sosyal medya "veri yok"; önce/sonra karşılaştırması
- Başka siteden gelen istek reddedilir
- Ekranda: tablo yoksa uyarı ve düğme kapalı; zincir testi kartı (bulma/doğrulama, şans düzeltmesi), Gemini önerisi, sert hareket tablosu, kayıt tabloları; sayfa grafiğin yerine açılır

**Dokunulacak dosyalar:** `src/vela/causal/{workspace,propose,sharp}.py`, `src/vela/web/{causal_api,app}.py`, `src/vela/web/static/{index.html,css/app.css,js/causal.js,js/api.js,js/pages.js,js/app.js}`, `tests/test_causal_api.py`, `tests/tarayici/{test_nedensellik.py,sunucu.py,sayfa.py,test_atolye.py}` (atölyenin dördüncü alt sayfası)

**Kapsam dışı:** Gizli depodan veri indirme (token); sosyal medya kaynağı.

## [x] G-145: Sert hareket açıklaması ve "ilişki değişti mi" kontrolü (`causal/sharp.py`, Yağız 08.12, nedensellik 6. parça)

**Hedef:** Bir endeks ya da sektörün kendi son bir yılındaki en uç %1–2'lik günlerini bulup her birini "bilinen neden (takvim, faiz, petrol, kur) / haber (başlık arşivinden, kaynak gösterilerek) / sosyal medya (veri yok) / açıklanamadı" diye etiketlemek; bir zincirin bir tarihten önce ve sonra değişip değişmediğini ölçmek.

**Bitme şartı (test):** (`tests/test_causal_sharp.py`)
- Sert hareket eşiği sadece geçmişten (son 252 gün); eklenen uç gün bulunur, sonraki veri önceki günlerin sonucunu değiştirmez
- Aynı gün takvim olayı, faiz değişikliği ya da petrol/kur sert hareketi (aynı gün ya da önceki gün) "bilinen neden" olarak, hangisi olduğuyla döner; serinin kendisi kendi nedeni sayılmaz
- Haber adayları önceki kapanıştan o günün kapanışına (borsanın saatine göre) yayımlanan başlıklardır; sonraki başlık aday değil
- Model etiketi sadece adaylar arasından başlık gösterebilir; listede olmayan numara atılır; başlık gösterilen hareket "haber" olur ve bağlantısı döner
- Arşiv başlamadan önceki hareketlerde "haber arşivi yok" notu; sosyal medya her zaman "veri yok"
- "İlişki değişti mi": bağı bir tarihte kopan zincirde "değişti", sabit zincirde "değişmedi", az örnekte "belirsiz"

**Dokunulacak dosyalar:** `src/vela/causal/sharp.py`, `tests/test_causal_sharp.py`

**Kapsam dışı:** Web sayfası (7. parça); sosyal medya kaynağı; haber metni (sadece başlık).

## [x] G-144: Gemini ile nedensellik zinciri önerisi ve ileri test kaydı (`causal/propose.py`, `causal/forward.py`, Yağız 08.12, nedensellik 5. parça)

**Hedef:** Gemini'nin (mevcut istemci, Claude API yok) mekanizmasıyla birlikte zincir önermesi; her önerinin istatistik motorunda ölçülüp deneme kaydına (FDR ailesine) girmesi; modelin geçmişi ezberlemiş olabileceği için önerilen zincirin ayrıca ileriye dönük kayda alınması ve sadece kayıttan sonraki olaylarla ölçülmesi.

**Bitme şartı (test):** (`tests/test_causal_propose.py`)
- İstemde sadece izinli sütunlar var (sektör, endeks/emtia/döviz/tahvil, dış seri, takvim olayı); hisse sütunu yok (açıkça istenmedikçe)
- İstemdeki geçmişte sadece bulma dönemi sonuçları var; doğrulama p-değeri ve hüküm modele gösterilmez
- Cevaptaki JSON zincirleri okunur; bilinmeyen sütun, hisse sütunu, 2–5 dışı adım, geçersiz gecikme/yön, mekanizması olmayan, aynı cevapta ya da kayıtta zaten denenmiş zincir nedeniyle reddedilir ve deneme sayılmaz
- Geçerli her öneri `gemini` kaynağıyla kayda girer (FDR ailesi büyür), sonuçta "model geçmişi görmüş olabilir" işareti ve mekanizma var
- Geçerli her öneri ileri test kaydına girer; başlangıç kayıttan sonraki iş günü; ileri ölçümde başlangıçtan önceki olaylar sayılmaz, az örnekte "bekliyor", gerçek bağda "tutuyor", bağsızda "tutmuyor"
- `GeminiProposer.ask` istemi gönderip metni döndürür (sahte bağlantıyla)

**Dokunulacak dosyalar:** `src/vela/causal/{propose,forward}.py`, `src/vela/research/gemini.py` (`ask`), `tests/test_causal_propose.py`

**Kapsam dışı:** Sert hareket etiketleme ve haber başlıkları (6. parça); "ilişki değişti mi" kontrolü (6. parça); web sayfası (7. parça); Claude API.

## [x] G-143: Sektör serileri ve sektör düzeyinde sınırlı zincir araması (`causal/sectors.py`, `causal/search.py`, Yağız 08.12, nedensellik 4. parça)

**Hedef:** Makro etkileri (petrol, faiz, kur) hisse yerine sektör düzeyinde ölçmek: aynı borsadaki aynı sektörün hisselerinden eşit ağırlıklı seri; verilen nedenden başlayıp en iyi sektör zincirlerini bulan dar bir arama; taranan her aday deneme sayılır.

**Bitme şartı (test):** (`tests/test_causal_sectors.py`, `tests/test_causal_step.py`)
- En az 2 üyesi olan sektörler listelenir; tek hisseli sektör yok
- Sektör serisi üyelerin eşit ağırlıklı günlük getirisinden kurulur; o gün fiyatı olmayan üye atlanır, hiçbir üye yoksa gün boş; hisse sütunları aynen kalır
- Sektör serisi tek adımda neden ve sonuç olabilir (`close:` gibi); kaydırmasız (normal yaklaşımı) p-değeri etkinin yönünü doğru verir ve her sonuçta `p_analytic` döner
- Arama yapay veride bağlı sektörü ilk sırada bulur, taranan aday sayısını doğru sayar, zincirleri ve tarama p-değerlerini kayda yazar; hisse sütunu hiç kullanmaz; sadece bulma döneminde tarar
- Taranan adayların p-değerleri FDR ailesine girer (300 taramanın yanında p=0,01 geçmez)

**Dokunulacak dosyalar:** `src/vela/causal/{sectors,search,step,trials}.py`, `tests/test_causal_sectors.py`, `tests/test_causal_step.py`, `tests/test_causal_trials.py`

**Kapsam dışı:** Gemini önerisi (5. parça); sert hareket kontrolü (6. parça); web sayfası (7. parça); tarihsel sektör üyeliği.

## [x] G-142: Nedensellik deneme kaydı, FDR düzeltmesi, bulma/doğrulama dönemi (`causal/trials.py`, Yağız 08.12, nedensellik 3. parça)

**Hedef:** Her denenen zinciri kaydetmek; bütün denemelerin p-değerlerini Benjamini-Hochberg ile birlikte düzeltmek; zinciri 2000–2017'de bulup 2018'den bugüne hiç değiştirmeden doğrulamak ve "destekleniyor / desteklenmiyor / belirsiz" hükmü vermek.

**Bitme şartı (test):** (`tests/test_causal_trials.py`)
- Benjamini-Hochberg bilinen örnekte doğru p-değerlerini geçirir, düzeltilmiş değerler 0–1 arasında ve sıra korunur; NaN sayılmaz
- Dönem veriyi değil olayları böler: 2018 verisi bulma dönemi sonucunu değiştirmez; eşik penceresi kesilmez
- Kayıt her denemeyi sayar ve dosyadan geri okunur (id, zaman, kaynak)
- Gerçek zincir "destekleniyor"; doğrulamada bağı kaybolan zincir "desteklenmiyor"; 40 bağsız deneme arasında p=0,03 olan zincir FDR'den geçemez; doğrulamada örnek azsa "belirsiz"
- Sonuç JSON'a uygun (NaN yok) ve "öngörü gücü nedensellik değildir" notu var

**Dokunulacak dosyalar:** `src/vela/causal/{chain,trials}.py`, `tests/test_causal_trials.py`

**Kapsam dışı:** Sektör serileri ve arama (4. parça); Gemini önerisi (5. parça); sert hareket kontrolü; web sayfası.

## [x] G-141: Nedensellik zinciri: 2–5 adım, üç okuma (`causal/chain.py`, Yağız 08.12, nedensellik 2. parça)

**Hedef:** "Petrol düştü → kur düştü → THY endeksten iyi gitti" gibi 2–5 adımlı bir zinciri hizalı tablodan üç okumayla ölçmek: adım adım, çarpım (Markov) ve doğrudan gözlenen yol; okumalar tutmuyorsa zinciri "şüpheli" işaretlemek.

**Bitme şartı (test):** (`tests/test_causal_chain.py`)
- Adım sayısı 2'den az ya da 5'ten çok ise hata
- Ara düğümün olayı önceki adımın sonucunun pencere sonuna taşınmış hâlidir ve geleceğe bakmaz (D'den sonraki veri değişince D'ye kadarki olaylar aynı)
- Gerçek (yöne bağlı) Markov zincirinde çarpım ile doğrudan okuma birbirine yakındır ve zincir şüpheli değildir; A'nın C'ye B'den geçmeyen ek yolu varsa doğrudan okuma çarpımdan yüksek çıkar ve zincir şüpheli olur
- Doğrudan okumada her aşamada yolda kalan olay sayısı azalarak gider; bağ yoksa p > 0,05; az örnekte okuma "yetersiz"
- Dış seri (faiz) düğüm olabilir (fark ölçülür); gecikmeler yol boyunca toplanır; sonuçta tarif ve "öngörü gücü nedensellik değildir" notu bulunur

**Dokunulacak dosyalar:** `src/vela/causal/{__init__,chain,step}.py`, `tests/test_causal_chain.py`

**Kapsam dışı:** Deneme sayacı ve FDR düzeltmesi, bulma/doğrulama dönemi (3. parça); sektör serileri ve arama (4. parça); yapay zeka önerisi; web sayfası.

## [x] G-140: Nedensellik tek adım motoru (`causal/step.py`, Yağız 08.12, nedensellik 1. parça)

**Hedef:** Hizalı tablodan "X olayı olduktan sonra a–b gün içinde Y ne yaptı" sorusunu olasılık, taban oran, örnek sayısı, güven aralığı ve şans p-değeriyle cevaplamak; 2–5 adımlı zincirlerin yapı taşı.

**Bitme şartı (test):** (`tests/test_causal_step.py`)
- Olay eşiği sadece geçmiş veriyle hesaplanır: D'den sonraki veri değişince D'ye kadarki olaylar aynı; ilk `window` gün boş
- Gecikme a < 1 reddedilir; sonuç D+a−1 → D+b getirisinin yönü; pencere sonu tatilse boş; `market` verilirse endeks getirisi çıkarılır
- Güçlü bağ (yapay veri) p < 0,01 ile bulunur; bağ yoksa p > 0,05; örtüşen pencereler iki kez sayılmaz; n < 30 "yetersiz"
- Wilson aralığı bilinen değerle aynı; kapanışlarda fiyat düzeyi olayı reddedilir

**Dokunulacak dosyalar:** `src/vela/causal/{__init__,step}.py`, `tests/test_causal_step.py`

**Kapsam dışı:** Zincir (2. parça), deneme sayacı ve FDR düzeltmesi, bulma/doğrulama dönemi (3. parça), otomatik arama, web sayfası.

## [x] G-139: Çoklu zaman dilimi: günlük grafikte ve stratejide haftalık/aylık değer (Yağız 08.12)

**Hedef:** Günlük grafikte haftalık (aylık) göstergeyi görmek; strateji kodunda ve kural kurucuda "haftalık trend yukarıyken" gibi koşul yazabilmek; gelecek verisi sızdırmadan.

**Bitme şartı (test):**
- Haftanın (ayın) değeri, dönem takvimde bittikten sonraki ilk günden itibaren görünür; kesilmiş veriyle hesap tam verideki aynı günlerle aynı (`tests/test_cok_zaman_dilimi.py`)
- `g.haftalik.sma(20)`, `g.aylik.rsi(14)`, `f.haftalik.close` çalışır ve geleceğe bakma denetimini geçer; kural kurucu `timeframe` alanıyla bunları yazar
- `GET /api/indicator?source_timeframe=1w` günlük mumlara haftalık değerleri yazar; grafikten büyük olmayan kaynak yok sayılır, bilinmeyen kaynak 400
- Gösterge ayarlarında "Zaman dilimi" seçimi (varsayılan "Grafikle aynı"), saklanır; kural kurucuda her seri için zaman dilimi (`tests/tarayici/test_gostergeler.py`, `test_strateji_kurma.py`)

**Dokunulacak dosyalar:** `src/vela/indicators/timeframe.py`, `src/vela/strategies/{python_strategy,rule_code}.py`, `src/vela/web/{app,builder_api}.py`, `src/vela/web/static/js/{api,indicators,indicator-panel,strategy-builder,strategy,timeframes}.js`, testler

**Kapsam dışı:** Kendi göstergesini grafikte başka zaman diliminde çizmek (kodunda `g.haftalik` yine kullanılabilir); formül dili; gelişen (bitmemiş) haftanın değeri.

## [x] G-137: Monte Carlo testi (`validation/monte_carlo.py`, Yağız 08.12, doğrulama aşaması)

**Hedef:** Tek testin sonucu işlemlerin şanslı bir sırasına mı dayanıyor görmek: işlem sırası karıştırılınca en büyük düşüşün dağılımı, işlemler yeniden örneklenince toplam getirinin dağılımı ve zarar olasılığı.

**Bitme şartı (test):**
- Sıra karıştırmada toplam getiri değişmez, gerçek düşüş `max_drawdown` ile aynı, yüzdelikler sıralı (`tests/test_monte_carlo.py`)
- Kazanç/kayıp sırayla dizilmişse "şanslı sıra" (≥%90 karıştırmada düşüş daha derin); kayıplar baştaysa değil
- Hepsi kazançsa zarar olasılığı 0, hepsi kayıpsa 1; aynı girdi aynı sonuç (sabit tohum); 10'dan az işlemde hesaplanmaz
- `/api/strategy/test` yanıtında `monte_carlo`, gerçek değerler metriklerle aynı; ekranda not ve Sonuç sekmesinde tablo (`tests/tarayici/test_strateji_paneli.py`)

**Dokunulacak dosyalar:** `src/vela/validation/monte_carlo.py`, `src/vela/metrics/trades.py` (işlem başlangıçları), `src/vela/web/app.py`, `src/vela/web/static/{index.html,js/strategy.js}`, testler

**Kapsam dışı:** Toplu test, portföy testi ve tarama (sonra eklenebilir); geçmişe yazmak; motoru değiştirmek.

## [x] G-138: Parametre sağlamlık haritası (`validation/robustness.py`, Yağız 08.12)

**Yapan:** Claude. Ajan bu görevi almaz.

**Hedef:** Parametre taramasında en iyi ayarın komşu değerlerde de çalışıp çalışmadığını (aşırı uyum) tek skorda ve ısı haritasında görmek.

**Bitme şartı (test):**
- Komşu: her parametrede ızgarada en çok bir adım uzak kombinasyon. Skor = komşuların en iyinin Sharpe'ını koruma oranının ortalaması (0–1'e kırpılır, hata veren komşu 0) × 100; ≥70 "sağlam", ≥40 "orta", altı "kırılgan"; en iyi Sharpe ≤ 0 ise 0; komşu yoksa skor yok (`tests/test_robustness.py`)
- Sağlam bölge: kendisi ve komşularının ortalama Sharpe'ı en yüksek kombinasyon; tek sivri tepe yerine plato seçilir
- Isı haritası: her parametre çifti için Sharpe tablosu, diğer parametreler en iyinin değerinde; tek parametrede tek satır; ızgarada olmayan ya da hata veren hücre boş
- `POST /api/strategy/sweep` yanıtında `robustness`; her kombinasyon yine bir deneme sayılır (`tests/test_robustness.py`)
- Tarama sekmesinde "Sağlamlık" kartı, ısı haritası (en iyi ve sağlam bölge işaretli) ve "Komşular" düğmesi (koddaki değerlerin ±%20 ve ±%40'ı) (`tests/js/sweep-grid.test.mjs`, `tests/tarayici/test_strateji_paneli.py`)

**Dokunulacak dosyalar:** `src/vela/validation/robustness.py`, `src/vela/web/sweep_api.py`, `src/vela/web/static/{index.html,css/app.css,js/strategy-sweep.js,js/sweep-grid.js}`, testler

**Kapsam dışı:** Hazır stratejilerin ızgaralı araştırması (`validation/sweep.py`), toplu testte sağlamlık, geçmiş kaydının alanları (`results/history.py`).

**Örnek girdi → çıktı:** `n=10,20,30` Sharpe 0,2 / 1,0 / 0,2 → en iyi n=20, skor 20 "kırılgan"; 0,9 / 1,0 / 0,9 → skor 90 "sağlam".

## Gece veri hazırlama (2026-12-08, Yağız onayı: "1. ve 2. adımları atalım"; GitHub'da, veri gizli)

Nedenselliğin (Faz 3–4) ön şartı: her iş günü gece veriler toplanır ve "o gün bilinen" değerlerle hizalanır.
İş akışı ve veri gizli `yagiz-demir1/vela-veri` deposunda; kod bu depoda. Her parça tek öneri, Claude yapar.
Kalan parçalar taslaktır (ajan bunları almaz); sırası gelince şablona çevrilir.

- [x] **1. Bütün sembollerin günlük fiyatı** (`data/nightly.py`): artımlı güncelleme, düzeltilmiş fiyat değişince
  baştan indirme, hata olursa eski satırlar kalır, `ozet.json`'da durum, eskilik ve kalite notları.
- [x] **2. Hizalanmış veri tablosu** (`data/panel.py`, `data/external.py` = G-135): her iş günü için kapanışlar
  (doldurmasız), politika faizi, yayımlanmış yıllık enflasyon, reel faiz, takvim olayları; gece işi `hizali.parquet` yazar.
- [x] **3. Haber başlığı arşivi** (`data/news.py`): TCMB, Fed, ECB, BoE, BoJ, EIA akışlarından başlık, bağlantı,
  yayın ve ilk görülme zamanı; üç saatte bir gizli deponun `kayit/haberler` dalına eklenir. Şirket duyuruları (KAP) yok:
  KAP programla sorgulamayı engelliyor.
- [ ] **4. Program hazır veriyi indirir:** gizli depodan okumak için salt okunur anahtar gerekir (Yağız'la kurulur).
  Başlık arşivi G-167 ile iner (`VELA_VERI_ANAHTARI`); fiyat tablosu henüz inmez.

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
- **Çekirdeği ekrana bağlama turu (06.12):** G-111 … G-118 (test varsayımları, parametre taraması, sonuç geçmişi, izleme listesinde fiyat, makro seriler, reel getiri). **Faiz ve reel getiri turu (06.12):** G-119 … G-123. Hepsi bitti, arşivde.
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

1. **Kart veri modeli ve saklama** (saf Python): `vela/causal/cards.py`.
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
- ~~Arayüze nakit getirisi, işlem zamanı ve para birimi seçenekleri~~ → G-111, G-122 ("⚙" test varsayımları).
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

## [x] G-241: Walk-forward testi: ayarlı pencereler, birleşik test eğrisi, verim oranı (Yağız 11.12)

**Yapan:** Claude.

**Hedef:** Parametre taramasındaki basit kayan pencere (3 yıl eğitim → 1 yıl test, sadece getiri listesi) tam bir walk-forward testine dönsün: süreler ve pencere türü seçilsin, test dilimleri birleşik eğri olarak görülsün, aşırı uydurma sayıyla ve olasılıkla ölçülsün.

**Bitme şartı (test):** (`tests/test_walk_forward_report.py`, `tests/tarayici/test_strateji_paneli.py`)
- `walk_forward_splits(..., step_years, anchored)`: 2/2/2 adımla pencereler çakışmaz; genişleyen pencerede eğitim hep ilk yıldan başlar
- Başı/sonu yarım yıl olan dilim atlanır (eğitim %75, test %50 altı); sermaye 0'a inince rapor bozulmaz
- Seçim sadece eğitim verisine bakar: son test yılının fiyatları değişince seçilen parametreler aynı kalır
- Birleşik test eğrisi ilk eğitimin son gününde 1'den başlar, sadece test günlerini içerir, sonu pencere getirilerinin çarpımı
- Verim oranı = testteki yıllık getiri / eğitimdeki yıllık getirilerin ortalaması (eğitim ortalaması yıllık %1'in altındaysa yok)
- Al-tut'u yenme olasılığı tek yönlü binom (5/5 → 1/32); Sharpe farkı p değeri 0–1 arası; hep içeride olan aday al-tut ile aynı
- Tarama yolu `train_years` (1–10), `test_years` (1–3), `anchored` alır; sınır dışı 422; veri kısaysa not süreleri yazar
- Ekranda Eğitim/Test/pencere türü seçilir, istekte gider, saklanır; sonuçta pencere tablosu, grafik, "Verim oranı" kartı ve olasılık notları

**Dokunulacak dosyalar:** `src/vela/validation/{walkforward.py,code_sweep.py}`, `src/vela/web/sweep_api.py`, `src/vela/web/static/{index.html,css/app.css,js/strategy-sweep.js,i18n/en.json}`, `tests/test_walk_forward_report.py`, `tests/tarayici/test_strateji_paneli.py`, `tests/kabul/test_kabul_g112.py` (anahtar listesine yeni alanlar)

**Kapsam dışı:** Ayrı bir walk-forward sekmesi; araştırma ajanının (`research/evaluate.py`) pencereleri; tek testteki (Sonuç) metrikler.
