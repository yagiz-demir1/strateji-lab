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

**Dokunulacak dosyalar:** `src/stratlab/web/history_api.py`, `src/stratlab/web/portfolio_measure.py`, `src/stratlab/web/assumptions.py`, `src/stratlab/web/research_api.py`, `src/stratlab/research/gemini.py`, `src/stratlab/web/static/js/app.js`, `src/stratlab/web/static/js/history.js`, `src/stratlab/web/static/js/research.js`, testler.

**Kapsam dışı:** `src/stratlab/results/history.py` (G-113 kabul testi satır alanlarını sabitler; reel getiri API'de eklenir).

**Örnek girdi → çıktı:** Geçmiş sayfasında "Araştırma" açıkken F5 → "Araştırma" sayfası açık kalır.

## [x] G-128: Faiz dosyalarının kendiliğinden güncellenmesi (FRED, BIS)

**Yapan:** Claude. Ajan bu görevi almaz. Önce G-124 bitmeli.

**Hedef:** `veri/faiz/` elle güncellenmesin: yeni politika faizi kararları kaynaklardan gelsin ve öneri olarak eklensin.

**Bitme şartı (test):**
- `python -m stratlab.data.rates_fetch`: EUR (FRED `ECBDFR`), USD (FRED `DFEDTARU`/`DFEDTARL` orta noktası), TRY (BIS `WS_CBPOL` `D.TR`); kaynaklar 06.12.2026'da GitHub makinesinden denendi. Var olan satırlar ve biçimleri değişmez; sadece son tarihten sonraki kararlar eklenir; kaynak son dosya gününde farklı değer verirse uyarı; boş, 45 günden eski ya da akla yatkın olmayan kaynak yazılmaz; bir paranın hatası diğerlerini durdurmaz (`tests/test_rates_fetch.py`, ağ yok).
- `makro-veri.yml` faizleri de indirir (her pazartesi ve ayın 20'si), öneriye `veri/faiz` de girer.

**Dokunulacak dosyalar:** `src/stratlab/data/rates_fetch.py`, `.github/workflows/makro-veri.yml`, `veri/faiz/README.md`, `tests/test_rates_fetch.py`.

**Kapsam dışı:** GBP faizi, geçmiş satırların kaynaktan yeniden yazılması, TCMB sitesinden okuma.

**Örnek girdi → çıktı:** dosyanın son satırı `2026-10-23,36.00`, BIS'te 2026-12-12'den 34,5 → `2026-12-12,34.50` eklenir.

## [x] G-129: Hazır stratejiler ve kural kurucu (web)

**Yapan:** Claude. Ajan bu görevi almaz. Önce G-126 bitmeli.

**Hedef:** Kod yazmadan strateji başlatılabilsin: beş klasik strateji menüden editöre, kural kurucu kurallardan koda.

**Bitme şartı (test):**
- `src/stratlab/strategies/templates.py`: beş şablon; her biri yerleşik stratejiyle (`ui.params.build_strategy`, varsayılan parametreler) aynı pozisyonları verir, geleceğe bakmaz (`tests/test_templates.py`).
- `GET /api/strategy/templates`, `POST /api/strategy/rules-code` (`web/builder_api.py`; hatalı kural 400/422) (`tests/test_builder_api.py`).
- Kod sekmesinde "Hazır stratejiler ▾" menüsü ve "Kural kurucu…" penceresi; kod editöre tarayıcının metin ekleme komutuyla yazılır (Ctrl+Z eski kodu getirir) (`tests/tarayici/test_strateji_kurma.py`).

**Dokunulacak dosyalar:** `src/stratlab/strategies/templates.py`, `src/stratlab/web/builder_api.py`, `src/stratlab/web/app.py`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/js/strategy.js`, `src/stratlab/web/static/js/strategy-builder.js`, testler.

**Kapsam dışı:** Koddan kurallara geri çevirme; kural kurucuda NOT ve iç içe gruplar.

**Örnek girdi → çıktı:** "Hazır stratejiler ▾" → "RSI dönüşü (30/70)" → editörde `@strateji(ad="RSI dönüşü", …)`.

## [x] G-130: Stratejinin bugünkü durumu (web)

**Yapan:** Claude. Ajan bu görevi almaz. Önce G-125 bitmeli.

**Hedef:** Bir stratejinin (editördeki ya da kayıtlı) bir listenin her sembolünde şu an içeride mi, ne zamandan beri olduğu görülsün.

**Bitme şartı (test):**
- `POST /api/strategy/status` (`web/status_api.py`): bütün veri (final dönemi dahil) kullanılır; deneme sayılmaz, geçmişe yazılmaz; verisi olmayan sembol hata satırı olur (`tests/test_status_api.py`).
- Alt panelde "Durum" sekmesi: strateji ve liste seçimi, özet kartları, tablo (bugün değişenler üstte); satır grafiği açar (`tests/tarayici/test_strateji_kurma.py`).

**Dokunulacak dosyalar:** `src/stratlab/web/status_api.py`, `src/stratlab/web/app.py`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/js/strategy.js`, `src/stratlab/web/static/js/strategy-status.js`, testler.

**Kapsam dışı:** Getiri ölçümü, bildirim, zamanlanmış takip.

**Örnek girdi → çıktı:** "Ortalama kesişimi" + Emtia → her sembolde Uzun / Nakit, başlangıç günü, girişten beri değişim.

## [x] G-131: Strateji karşılaştırması: strateji × sembol tablosu (web)

**Yapan:** Claude. Ajan bu görevi almaz.

**Hedef:** Eski Streamlit karşılaştırma sayfasının karşılığı: birkaç strateji aynı listede yan yana, her sembolde Sharpe farkı ve "kaç sembolde al-tut'u geçti".

**Bitme şartı (test):**
- Toplu test sekmesinde "Karşılaştır…" penceresi (editördeki kod, hazır ve kayıtlı stratejiler); seçilen her strateji var olan toplu test yoluyla çalışır (her biri Geçmiş'e yazılır, her strateji × sembol bir deneme); sonuç strateji × sembol tablosu (`tests/tarayici/test_strateji_kurma.py`).

**Dokunulacak dosyalar:** `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/strategy.js`, `src/stratlab/web/static/js/strategy-batch.js`, `src/stratlab/web/static/js/strategy-compare.js`, testler.

**Kapsam dışı:** Final dönemi (tek sembolde yapılır), strateji başına deflated Sharpe (toplu kayıtta günlük istatistik yok).

**Örnek girdi → çıktı:** Editördeki kod + MACD, Emtia → 2 sütunlu tablo; başlıkta "al-tut'tan iyi 3/6".

## [x] G-124: Faiz kararları dosyası için değişim noktaları ve birleştirme (`data/rates_update.py`)

**Hedef:** Günlük politika faizi serisi (FRED, BIS) `veri/faiz/<PARA>.csv` biçimine (sadece faizin değiştiği günler) çevrilsin ve var olan dosyaya güvenle eklensin. İndirme ve kaynak ayrıştırma Claude'da; bu görev sadece hesap.

**Bitme şartı (test):**
- Yeni modül `src/stratlab/data/rates_update.py`, üç dışa açık fonksiyon:
  - `change_points(daily: pd.Series) -> pd.DataFrame`: girdi tarih indeksli yıllık faiz (yüzde), `NaN` olabilir, sırasız olabilir. Çıktı sütunları `date` (metin, `YYYY-AA-GG`), `annual_pct` (float); indeks 0'dan başlar. `NaN` atılır, değerler 4 ondalığa yuvarlanır; ilk geçerli gün ve değerin bir önceki geçerli değerden farklı olduğu her gün bir satır. Boş ya da hepsi `NaN` girdi → aynı sütunlarla boş tablo. Aynı tarih iki kez → `ValueError` (mesajda "tarih").
  - `midpoint(upper: pd.Series, lower: pd.Series) -> pd.Series`: hedef aralığın orta noktası (Fed); iki serinin ortak günleri, `NaN` olan günler düşer.
  - `merge_rates(existing: pd.DataFrame, update: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]`: ikisi de `date,annual_pct`. Dosyadaki satırlar aynen kalır; kaynaktan sadece dosyanın son tarihinden **sonraki** satırlar eklenir ve bir önceki satırla aynı değeri taşıyan satır eklenmez (değişim noktası kalır). Kaynağın dosyanın son tarihindeki değeri (o güne kadarki son satır) dosyadaki son değerden farklıysa bir not: `"Kaynağın {tarih} değeri ({kaynak}) dosyadakinden ({dosya}) farklı."` (sayılar `:g` biçiminde). Kaynakta o güne kadar satır yoksa not yok. Dosya boşsa sonuç kaynağın değişim noktalarıdır. Girdiler değişmez.
- Kendi testlerin `tests/test_rates_update.py`'de: her fonksiyon, her kenar durumu.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g124.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/stratlab/data/rates_update.py`, `tests/test_rates_update.py`

**Kapsam dışı:** İnternetten indirme ve kaynak biçimlerini (CSV) okumak, `src/stratlab/data/rates.py`, `veri/faiz/` altındaki dosyalar, iş akışları, `src/stratlab/web/` altındaki her şey.

**Örnek girdi → çıktı:** dosya `2026-06-17,2.25`; kaynak `2026-06-17,2.25`, `2026-09-16,2.5`, `2026-12-10,2.5` → `2026-06-17,2.25`, `2026-09-16,2.5`; not yok.

## [x] G-125: Stratejinin bugünkü durumu (`results/status.py`)

**Hedef:** Bir stratejinin pozisyon serisinden "şu an içeride mi, ne zamandan beri, girişten bu yana ne oldu" özeti çıksın; izleme listesindeki her sembol için ekranda gösterilecek (API ve ekran Claude'da).

**Bitme şartı (test):**
- Yeni modül `src/stratlab/results/status.py`, iki dışa açık fonksiyon:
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

**Dokunulacak dosyalar:** `src/stratlab/results/status.py`, `tests/test_status.py`

**Kapsam dışı:** Stratejiyi çalıştırmak (pozisyonlar dışarıdan gelir), `src/stratlab/forward/`, `src/stratlab/web/` altındaki her şey, işlem maliyeti, ertesi gün açılışı.

**Örnek girdi → çıktı:** pozisyonlar `[0, 0, 1, 1, 1, 1]`, kapanışlar `[100, 102, 101, 105, 110, 99]` → `state "uzun"`, `since` üçüncü gün, `bars 4`, `entry_price 101.0`, `change 99/101 − 1`.

## [ ] G-126: Kural kurucudan Python strateji kodu (`strategies/rule_code.py`)

**Hedef:** Ekrandaki kural kurucu ("SMA(20) SMA(50)'yi yukarı keser" gibi) kod yazmadan strateji kursun; kurulan kurallar editöre giden, test, toplu test ve taramada aynen çalışan Python koduna çevrilsin.

**Bitme şartı (test):**
- Yeni modül `src/stratlab/strategies/rule_code.py`, tek dışa açık fonksiyon:
  `rules_to_code(name, entry, exit, entry_join="ve", exit_join="veya", direction="uzun") -> str`
  - `entry`, `exit`: kural sözlüklerinin listesi; biçim `stratlab.strategies.rules.rule_to_dict` çıktısı: `{"left": {"name", "params", "column"}, "op": ">" | "<" | "crosses_above" | "crosses_below", "right": <aynı biçimde gösterge> | sayı}`. `name == "close"` kapanış fiyatıdır (`f.close`); diğerleri gösterge kaydındaki adlar (`g.<ad>(...)`). Çok çıktılı göstergede `column` verilmezse ilk çıktı kullanılır (`rules.indicator_series` gibi).
  - Koşullar `entry_join` / `exit_join` ile birleşir: `"ve"` → `&`, `"veya"` → `|`. Her koşul `rules.rule_signal` ile aynı sonucu verir (kesişimler bir önceki günle karşılaştırılır; `NaN` → `False`).
  - Çıktı tek `@strateji(ad=..., parametreler={...}, yon=...)` fonksiyonu içeren kod: `stratlab.strategies.sandbox.check_code` ile geçer, `stratlab.strategies.python_strategy.compile_strategy` ile derlenir; `ad` ve `yon` aynen korunur (ad tırnak ve satır sonu içerebilir: güvenli yazılmalı, `json.dumps` gibi).
  - Parametreler: kuralda verilen her gösterge parametresi strateji parametresidir, adı `{gösterge}_{parametre}` (ör. `sma_window`); aynı ad başka bir tanım için gerekirse `_2`, `_3`… Aynı gösterge tanımı (aynı ad ve parametreler) tekrar geçerse aynı parametre ve aynı hesap kullanılır. Sayı olan sağ taraflar sırayla `esik_1`, `esik_2`… (önce giriş, sonra çıkış kuralları). Kuralda verilmeyen gösterge parametresi göstergenin varsayılanıyla hesaplanır ve parametre olmaz. `strategy.positions(prices, sma_window=10)` gibi geçersiz kılma çalışır.
  - Aynı girdi aynı kodu üretir.
  - Hatalar (`ValueError`): boş giriş listesi (mesajda "giriş"), boş çıkış listesi ("çıkış"), bilinmeyen işlem (mesajda işlemin kendisi), bilinmeyen gösterge (mesajda adı), göstergede olmayan çıktı (mesajda çıktı adı), bağlaç `ve` / `veya` dışında (mesajda verilen), yön `uzun` / `kisa` dışında (mesajda verilen), boş ad ("ad").
- Kendi testlerin `tests/test_rule_code.py`'de.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g126.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/stratlab/strategies/rule_code.py`, `tests/test_rule_code.py`

**Kapsam dışı:** `src/stratlab/strategies/rules.py`, `src/stratlab/strategies/python_strategy.py` ve `src/stratlab/strategies/sandbox.py` (değişmez), koddan kurallara geri çevirme, `src/stratlab/web/` altındaki her şey.

**Örnek girdi → çıktı:** giriş `sma(window=20) crosses_above sma(window=50)`, çıkış `sma(window=20) crosses_below sma(window=50)` → derlenen stratejinin pozisyonları `rules.rule_positions` ile aynı; `parametreler == {"sma_window": 20, "sma_window_2": 50}`.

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
