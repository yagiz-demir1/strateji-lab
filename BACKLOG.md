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

## [x] G-108: Toplu test: Python stratejisini bir listenin bütün sembollerinde çalıştırma

**Yapan:** Claude (Yağız onayı, 05.12: "Evet, yap"). Ajan bu görevi almaz.

**Hedef:** Strateji panelindeki (ya da kayıtlı) Python stratejisi tek sembol yerine bir listenin (BIST30, kendi listem…) bütün sembollerinde test edilsin; sembol başına sonuç ve al-tut karşılaştırması tek tabloda görülsün.

**Bitme şartı (test):**
- API `POST /api/strategy/batch` `{code, universe, cost_bps}` (`src/stratlab/web/batch_api.py`, `tests/test_batch_api.py`):
  - Sadece kendi sayfamızdan (değilse 403). Bilinmeyen ya da boş liste 400; hatalı kod 400.
  - **Sadece geliştirme dönemi:** kod sabit final sınırından (G-045) sonraki veriyi görmez. Final testi tek sembolde kalır.
  - Cevap: `rows` (sembol, ad, getiri, Sharpe, en büyük düşüş, işlem sayısı, al-tut getirisi ve Sharpe'ı, `beat`: Sharpe al-tut'tan büyük mü), Sharpe'a göre büyükten küçüğe; `summary` (sembol sayısı, al-tut'u geçen sayısı, medyan Sharpe, eşit ağırlıklı portföy ve eşit ağırlıklı al-tut); `errors`, `failed` (veri yok), `lookahead` (geleceğe bakıyor mu), `cutoff`, `start`, `end`, `trials`.
  - Her sembol bir deneme sayılır (`log_trial`, kaynak "ekran", dönem "gelistirme").
  - Bir sembolde hata olursa diğerleri yine raporlanır.
- Ekran (`tests/tarayici/test_strateji_paneli.py`): alt panelde "Toplu test" sekmesi: liste seçimi, "Toplu test et", özet kartları, sonuç tablosu; satıra tıklayınca o sembolün grafiği açılır; hata mesajı Türkçe.

**Dokunulacak dosyalar:** `src/stratlab/web/batch_api.py` (yeni), `src/stratlab/web/app.py` (bağlama), `src/stratlab/web/static/js/strategy-batch.js` (yeni), `src/stratlab/web/static/js/strategy.js` (sekme), `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/js/app.js` (satır tıklaması için tek satır), `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, testler.

**Kapsam dışı:** Final döneminde toplu test, parametre taraması, sonuçların kaydedilip karşılaştırılması (karşılaştırma sayfası), birden fazla stratejiyi aynı anda çalıştırma.

**Örnek girdi → çıktı:** "Ortalama kesişimi" kodu + BIST30 → 30 satırlık tablo; üstte "18 / 30 sembolde al-tut'tan iyi" ve portföy özeti.

## [x] G-107: Eski Streamlit arayüzünü kaldırmak

**Yapan:** Claude (Yağız'ın kararı, 05.12: "Kaldır"). Ajan bu görevi almaz.

**Hedef:** Eski Streamlit ekranı ve sadece onun kullandığı kod, testler ve paketler depodan çıksın; tek arayüz web uygulaması olsun.

**Bitme şartı (test):**
- `src/stratlab/ui/app.py`, `ui/pages/`, `ui/charts.py`, `ui/tv_chart.py`, `ui/layers.py` yok; ortak mantık (`logic`, `params`, `compare`, `options`, `workshop`, `watchlists`, `drawings`, `saved_strategies`) yerinde (`tests/test_no_streamlit.py`).
- `src`, `tests`, `araclar` altında hiçbir dosya `streamlit` ya da `plotly` içe aktarmaz; ikisi de `requirements.txt`'de yok.
- `araclar/baslat.ps1` her zaman web uygulamasını açar (`-Web` anahtarı kabul edilir, etkisizdir); `-m streamlit` ve 8501 yok (`tests/test_launcher.py`).
- `araclar/kaldir.py` isteğe bağlı paket kaldırmada eski sürümün kurduğu `streamlit` ve `plotly`'yi de kaldırır (`tests/test_kaldir.py`).
- Streamlit ekranını çalıştıran testler (AppTest) silinir; aynı dosyalardaki mantık testleri kalır.

**Dokunulacak dosyalar:** yukarıdaki `ui/` dosyaları, `requirements.txt`, `araclar/baslat.ps1`, `araclar/kaldir.py`, `araclar/exe_olustur.py` (açıklama), `README.md`, `YOL_HARITASI.md`, `src/stratlab/ui/__init__.py` ve `ui/logic.py` (açıklama), Streamlit testlerini içeren test dosyaları (`tests/kabul/test_kabul_g071.py` dahil), `tests/test_no_streamlit.py`.

**Kapsam dışı:** `HEDEF.md` (Yağız'ın onayıyla ayrıca güncellenir). Streamlit'te olup web ekranında olmayanlar yeniden yazılmaz; liste `KARARLAR.md`'de.

**Örnek girdi → çıktı:** `baslat.bat` → web uygulaması (http://127.0.0.1:8000) açılır.

## [x] G-106: Web ekranı: tarayıcının geri/ileri tuşları

**Yapan:** Claude (Yağız onayı, 05.12: "ileri/geri tuşunda sayfa güncellenmiyor" hatası). Ajan bu görevi almaz.

**Hedef:** Tarayıcının geri ve ileri tuşları uygulamanın içinde gezinsin: önceki sembole, sekmeye (grafik/finansallar) ya da sayfaya (araştırma/tarayıcı) dönülsün; adres elle değişince ekran da değişsin.

**Bitme şartı (test):**
- Sembol seçimi, grafik/finansallar sekmesi ve sayfa açma/kapama geçmişe kayıt ekler (`pushState`); zaman dilimi değişikliği eklemez (adres güncellenir, `history.length` aynı kalır).
- Geri/ileri (`popstate`): adresteki sembol, sekme ve zaman dilimi uygulanır; değişen veri yeniden yüklenir; listede seçili satır güncellenir.
- Geçmişteki sayfa (`history.state.sayfa`) açılır; sayfanın açılış işi (ör. araştırma sayfasında anahtar ve oturum okuma) geri/ileri ile açılınca da çalışır.
- Adres elle değişince (`location.hash = "#AAPL/1d"`) grafik o sembole geçer.
- Tarayıcı testleri `tests/tarayici/test_gecmis.py`; konsol hatası yok.

**Dokunulacak dosyalar:** `src/stratlab/web/static/js/app.js`, `src/stratlab/web/static/js/pages.js`, `tests/tarayici/test_gecmis.py`.

**Kapsam dışı:** Araştırma oturumu ya da tarama koşulunun adrese yazılması, sayfa adlarının adreste görünmesi.

**Örnek girdi → çıktı:** THYAO → ASELS → KCHOL seçildikten sonra geri → ASELS grafiği; bir daha geri → THYAO.

## [x] G-105: Web ekranı: sağ panelde kendi listelerim (G-084'ün küçültülmüş hâli)

**Yapan:** Claude (Yağız onayı, 05.12). Ajan bu görevi almaz. G-084 taslağı kullanılmaz; sunucu tarafı (G-083 `/api/watchlists`) hazır.

**Hedef:** Sağ panelde hazır listelerin yanında kendi listeler oluşturulsun; grafikteki sembol eklensin, sembol çıkarılsın, liste silinsin; seçili liste sayfa yenilenince dursun.

**Bitme şartı (test):**
- `lists.js` (`tests/js/lists.test.mjs`):
  - `userLists(apiListeleri, semboller)`: sadece `builtin: false` listeler; anahtar `kullanici:<ad>`; sembol listesinde olmayan sembol atlanır.
  - `chooseList(listeler, seçili, sembol)`: seçili liste sembolü içeriyorsa ya da kullanıcı listesiyse değişmez; değilse sembolü içeren ilk hazır liste; o da yoksa seçili (yoksa varsayılan).
  - `listNameError(ad, listeler)`: boş, 40 karakterden uzun, "/" içeren ya da var olan ad → Türkçe hata; geçerliyse `null`.
- Tarayıcı (`tests/tarayici/test_listelerim.py`):
  - "+ Liste" (`#yeni-liste`) → ad alanı (`#yeni-liste-adi`); Enter kaydeder ve listeyi seçer, Esc kapatır, boş ad reddedilir (`#durum`). `prompt`/`alert`/`confirm` yok.
  - Kullanıcı listesinde `#listeye-ekle` grafikteki sembolü ekler (ikinci kez eklemez); satırdaki `button[data-cikar]` çıkarır; başka sembole geçince liste seçili kalır.
  - `#listeyi-sil` iki basışla siler; sonra varsayılan liste seçilir.
  - Hazır listede bu düğmeler yok.
  - Kayıt hatasında `#durum`'da mesaj, liste sunucudaki hâliyle kalır.
  - Sayfa yenilenince liste, içeriği ve seçim durur (`stratlab.secili_liste`).
- `tests/conftest.py`: her test geçici izleme dosyası kullanır (`STRATLAB_IZLEME_DOSYASI`).

**Dokunulacak dosyalar:** `src/stratlab/web/static/js/lists.js`, `src/stratlab/web/static/js/app.js` (sadece liste paneli), `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/js/strategy.js` (iki basışlı onay işlevi paylaşılır), `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `tests/js/lists.test.mjs`, `tests/conftest.py`, `tests/tarayici/test_listelerim.py`.

**Kapsam dışı:** Sunucu tarafı, sürükleyerek sıralama, liste adını değiştirme, son fiyat ve günlük değişim sütunları.

**Örnek girdi → çıktı:** "+ Liste" → "Bankalar" + Enter → panelde "Bankalar" seçili ve boş; GARAN grafikteyken "+ Grafikteki sembol" → listede GARAN.

## [x] G-104: Web ekranı: gösterge ayarları penceresi (parametre, renk, kalınlık)

**Yapan:** Claude (Yağız onayı, 05.12). Ajan bu görevi almaz.

**Hedef:** Grafikteki bir göstergenin parametreleri (ör. SMA uzunluğu 20 → 50), çizgi renkleri ve kalınlıkları bir pencereden değiştirilebilsin; ayarlar sayfa yenilenince korunsun.

**Bitme şartı (test):**
- `indicators.js` (saf mantık, `tests/js/indicators.test.mjs`):
  - `defaultParams(def)`: tanımdaki varsayılanlar.
  - `validateParams(def, değerler)` → `{params, errors}`: sayı olmayan, tam sayı beklenirken ondalık ve min–max dışı değer hata verir; hata yoksa sayıya çevrilmiş parametreler.
  - `outputStyle(def, stil, çıktı, sıra)` → `{color, lineWidth}`: stil yoksa ya da geçersizse (ör. `"red"`, kalınlık 9) varsayılan renk ve 1,5 kalınlık; histogram gri.
  - `paramLabel(anahtar)`: `window` → "Uzunluk" gibi Türkçe adlar; bilinmeyen anahtar aynen.
- Tarayıcı (`tests/tarayici/test_gostergeler.py`):
  - Gösterge satırındaki ⚙ düğmesi pencereyi açar; başlıkta göstergenin adı, alanlarda mevcut değerler.
  - Geçersiz değer (SMA uzunluğu 0) hata gösterir, pencere açık kalır, gösterge değişmez.
  - Uzunluk 50 ve renk `#ff0000` → etiket "(50)", değer yeni parametreyle hesaplanır, değer rengi kırmızı; yenileyince ayarlar durur.
  - "Varsayılanlar" alanları varsayılana döndürür; "İptal" ve Esc değişiklik yapmadan kapatır.
  - Aynı göstergenin aynı parametrelerle ikinci kopyası yapılamaz (hata).

**Dokunulacak dosyalar:** `src/stratlab/web/static/js/indicators.js`, `src/stratlab/web/static/js/app.js`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `tests/js/indicators.test.mjs`, `tests/tarayici/test_gostergeler.py`.

**Kapsam dışı:** Sunucu tarafı (parametre sınırları zaten `/api/indicators`'tan geliyor ve `/api/indicator` doğruluyor), seviye çizgilerini (RSI 30/70) değiştirme, göstergeyi gizleme.

**Örnek girdi → çıktı:** `validateParams(smaTanımı, {window: "0"})` → `errors: ["Uzunluk 1 ile 500 arasında olmalı."]`

## [x] G-103: Web ekranı: kayıtlı stratejilerim (Python kodunu kaydetme ve açma)

**Yapan:** Claude (Yağız onayı, 05.12). Ajan bu görevi almaz.

**Hedef:** Strateji panelinde yazılan Python stratejisi bir adla kaydedilsin. Kaydedilenler "Kayıtlı stratejilerim" sekmesinde listelensin, açılsın ve silinsin. Kod kaydedilirken çalıştırılmaz: adı ve geçerliliği koddan ayrıştırılarak (AST) okunur.

**Bitme şartı (test):**
- `stratlab/ui/saved_strategies.py`:
  - Kod `veri/stratejiler/<dosya>.py` olarak kaydedilir (`STRATLAB_STRATEJI_DIR`; formül kartlarıyla aynı klasör).
  - `strategy_name(kod)`: `@strateji(ad=...)` ya da ilk argümandan okunur; yoksa `ValueError`.
  - `slugify(ad)`: Türkçe harfler sadeleştirilir ("Ortalama üstü" → `ortalama-ustu`).
  - `save_strategy(kod, overwrite)`:
    - `check_code` (G-093) geçmeli;
    - aynı dosya varsa ve `overwrite` yoksa `FileExistsError`;
    - kod en fazla 50 000 karakter.
  - `list_strategies()`: ad, dosya, son değişiklik; en yeni önce. `load_strategy(dosya)`, `delete_strategy(dosya)`: geçersiz ya da olmayan dosya → `KeyError` (klasör dışına çıkılamaz).
- API (`stratlab/web/strategies_api.py`):
  - `GET /api/strategies`, `GET /api/strategies/{dosya}`.
  - `POST /api/strategies` `{"code", "overwrite"}`: 409 aynı ad, 400 hatalı kod.
  - `DELETE /api/strategies/{dosya}`.
  - Yazan ve silen istekler sadece kendi sayfamızdan.
- Ekran:
  - "Kaydet" düğmesi. Aynı adlı strateji varsa ikinci basış üzerine yazar.
  - "Kayıtlı stratejilerim" sekmesinde tablo: Aç (kodu Python kodu sekmesine yükler) ve Sil (iki basış).
- Testler: `tests/test_saved_strategies.py`, `tests/tarayici/test_strateji_paneli.py`'ye ek.

**Dokunulacak dosyalar:** `src/stratlab/ui/saved_strategies.py` (yeni), `src/stratlab/web/strategies_api.py` (yeni), `src/stratlab/web/app.py`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/js/strategy.js`, `tests/conftest.py` (geçici strateji klasörü), `src/stratlab/strategies/sandbox.py` (hata düzeltmesi: `f.open` reddediliyordu), testler.

**Kapsam dışı:** Kayıtlı Python stratejilerini toplu çalıştırmada ve deneylerde kullanmak (sonraki görev; formül kartları G-072'de zaten kullanılıyor). Sürüm geçmişi.

**Örnek girdi → çıktı:** `@strateji(ad="Ortalama üstü")` kodu "Kaydet" → `veri/stratejiler/ortalama-ustu.py`; listede "Ortalama üstü".

## [x] G-102: Web ekranı: Finansallar grafikleri ve bilgi kutuları

**Yapan:** Claude (Yağız onayı, 05.12). Ajan bu görevi almaz.

**Hedef:** Onaylanan Finansallar taslağındaki iki grafik ve sağdaki iki bilgi kutusu eklensin:
- "Hasılat ve net kâr" grafiği: yıl ya da çeyrek başına iki çubuk.
- "Serbest nakit akışı" grafiği: değerleri yazılı çubuklar; eksi değer kırmızı ve sıfır çizgisinin altında.
- Bilgi kutuları: varlık türüne göre bu sekmede ne olduğu; verinin kaynağı.

**Bitme şartı (test):**
- `financial-charts.js` (saf, Node testleri):
  - `barChartSvg({categories, series, divisor, valueLabels, signColors})`: bir SVG metni döndürür.
    - Her eksik olmayan değer için bir çubuk (`rect.cubuk`, `data-seri`, `data-kategori`).
    - Eksi çubuk sıfır çizgisinin altında. Eksik değerde çubuk yok, `–` etiketi var.
    - Değer etiketleri tablonun biriminde.
  - `missingNote(kategoriler, değerler)`: "2020 verisi bulunamadı: çubuk yok, değer –".
- Ekran:
  - Grafikler özet kartlarının altında; birim tablonunkiyle aynı (ör. "milyar ₺"). Dönem (yıllık, çeyreklik) değişince grafikler de değişir.
  - Finansal tablosu olmayan varlıkta (emtia vb.) grafikler gizli, bilgi kutuları görünür.
- Testler: `tests/js/financial-charts.test.mjs`, `tests/tarayici/test_finansallar.py`'ye ek.

**Dokunulacak dosyalar:** `src/stratlab/web/static/js/financial-charts.js` (yeni), `src/stratlab/web/static/js/app.js`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, testler.

**Kapsam dışı:** Endeks bileşenleri ve döviz faizleri (taslaktaki bilgi kutusunda geçiyor; veri yok). Grafiğe tıklayıp ayrıntı.

**Örnek girdi → çıktı:** THYAO yıllık (2022–2024): hasılat ve net kâr için 6 çubuk; serbest nakit akışında "40", "65", "80" etiketli 3 çubuk; birim "milyar ₺".

## [x] G-101: Web ekranı: tarayıcı sayfası

**Yapan:** Claude (Yağız onayı, 05.12). Ajan bu görevi almaz.

**Hedef:** Üstteki "Tarayıcı" düğmesi bir sayfa açsın. Sayfada bir formül koşuluyla (G-065 formül dili) seçilen evrendeki bütün semboller taranır (G-068 çekirdeği); koşulu son mumda sağlayanlar tabloda listelenir. Satıra tıklayınca o sembolün grafiği açılır.

**Bitme şartı (test):**
- API (`stratlab/web/scan_api.py`): `GET /api/scan?condition=&universe=`.
  - Evrenin sembolleri önce güncellenir (grafikteki yenileme), sonra `scan` çalışır.
  - Döner: `results` (sembol, ad, tarih, kapanış, günlük değişim, RSI 14, SMA 200'e uzaklık; hesaplanamayan değer `null`), `errors` (sembol: mesaj), `count`, `total`.
  - Formül hatası ya da mantıksal olmayan koşul → 400 ve Türkçe mesaj. Bilinmeyen evren → 400.
- Sayfa geçişi (`pages.js`): grafik, araştırma ve tarayıcı sayfalarından aynı anda biri açıktır. Araştırma sayfası da bu modülü kullanır.
- Sayfa (`scanner.js`):
  - Koşul alanı, evren seçimi, "Tara" (Enter da çalışır).
  - Örnek koşul düğmeleri; kısa formül yardımı.
  - Durum: "Emtia: koşulu son mumda sağlayan 4 / 9 sembol". Hatalı semboller sayılır.
  - Sonuç tablosu; satıra tıklayınca o sembolün grafiği açılır. Hatalı formülde mesaj görünür.
- Testler: `tests/test_scan_api.py`, `tests/tarayici/test_tarayici.py`.

**Dokunulacak dosyalar:** `src/stratlab/web/scan_api.py` (yeni), `src/stratlab/web/app.py`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/app.js`, `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/js/pages.js` (yeni), `src/stratlab/web/static/js/scanner.js` (yeni), `src/stratlab/web/static/js/research.js` (sayfa geçişi), testler.

**Kapsam dışı:** Taramayı kaydetme ve zamanlama. Kendi sütunlarını ekleme. Saatlik veride tarama.

**Örnek girdi → çıktı:** Koşul `close > sma(close, 200) and rsi(close, 14) < 40`, evren BIST30 → bu iki şartı son mumda sağlayan hisseler; THYAO satırına tıklayınca THYAO grafiği.

## [x] G-100: Web ekranı: çizim araçları 2 (Fibonacci, ölçüm, dikdörtgen, metin, paralel kanal, mıknatıs)

**Yapan:** Claude (Yağız onayı, 05.12). Ajan bu görevi almaz.

**Hedef:** G-096'daki çizim araçlarına onaylanan taslaktaki diğer araçlar eklensin. Yeni araçlar da aynı şekilde seçilir, taşınır, silinir, kilitlenir, gizlenir ve sembol başına kaydedilir.

**Bitme şartı (test):**
- Veri biçimi (`stratlab/ui/drawings.py`): yeni türler ve nokta sayıları:
  - `fib` 2, `olcum` 2, `dikdortgen` 2, `kanal` 3, `metin` 1.
  - `metin` 1–200 karakterlik `text` ister; diğer türlerde `text` olamaz.
- Saf fonksiyonlar (`drawing-geometry.js`, Node testleri):
  - `fibLevels(fiyat0, fiyat1)`: oranlar 0, 0,236, 0,382, 0,5, 0,618, 0,786, 1. Oran 0 ikinci noktanın, 1 ilk noktanın fiyatıdır.
  - `measure(nokta0, nokta1, mum farkı)`: fiyat farkı, yüzde, mum sayısı.
  - `channelLines`: üçüncü noktadan geçen paralel çizgi.
  - `snapToBar`: mıknatıs; fiyat, mumun açılış, yüksek, düşük ve kapanışından en yakınına oturur.
  - `hitTest`: yeni türler için (Fibonacci seviyeleri, dikdörtgen ve ölçüm içi, metin kutusu, kanalın iki çizgisi).
- Ekran:
  - **Araç çubuğu:** Paralel kanal (3 tıklama), Fibonacci, Ölçüm, Dikdörtgen (2 tıklama), Metin (tıkla, yaz, Enter; Esc iptal; çift tıklayınca düzenlenir), Mıknatıs düğmesi.
  - **Fibonacci:** seviyeler fiyatlarıyla yazılır.
  - **Ölçüm:** "+3,87 (+%1,30) · 14 mum" biçiminde etiket.
- Testler: `tests/test_drawings.py`, `tests/js/drawings.test.mjs`, `tests/tarayici/test_cizim_araclari.py`.

**Dokunulacak dosyalar:** `src/stratlab/ui/drawings.py`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/drawings.js`, `src/stratlab/web/static/js/drawing-geometry.js`, testler.

**Kapsam dışı:** Renk ve kalınlık seçimi. Geri al. Dokunmatik ekran. Göstergelerin alt bölmelerine çizim.

**Örnek girdi → çıktı:** Ölçüm aracı, 100 ile 103,87 arası, 14 mum → etiket "+3,87 (+%3,87) · 14 mum".

## [x] G-099: Yapay zeka araştırma sayfası ve API'si

**Yapan:** Claude (Yağız onayı, 05.12). Ajan bu görevi almaz.

**Hedef:** Onaylanan taslaktaki "Yapay zeka araştırması" sayfası çalışsın. Akış:
- İstek yazılır; evren, bütçe ve maliyet seçilir; araştırma başlatılır.
- Adaylar geldikçe tabloda görünür (Sharpe, al-tut'a fark, kayan pencere, deflated Sharpe, karar).
- Seçilen adayın kodu, sermaye eğrisi ve denetimleri sağda görünür.
- Final testi aday başına bir kez yapılır. Aday "Atölyede aç" ile strateji paneline taşınır.

**Bitme şartı (test):**
- API (`stratlab/web/research_api.py`, `create_app`'e bağlı):
  - `GET /api/research/keys`: `{"free", "paid", "required"}` anahtar var mı (değerler asla dönmez).
  - `GET /api/research/universes`: izleme listeleri ve sembol sayıları.
  - `POST /api/research/start`: `{"request", "universe", "budget" 1–100, "cost_bps"}`, sadece kendi sayfamızdan.
    - Veri ve döngü arka planda çalışır. Aynı anda tek araştırma olur, ikincisi 409.
    - Bilinmeyen evren 400; anahtar yoksa 400 ("anahtar").
    - Final sınırı: sabit sınır, yoksa evrenin son tarihinden 2 yıl önce. Döngü sadece geliştirme verisini görür.
  - `GET /api/research/sessions`: oturumlar, en yeni önce. `GET /api/research/{id}`: özet (G-097), dönem bilgisi, model ve kullanım; bilinmeyen oturum 404.
  - `POST /api/research/{id}/stop` ve `POST /api/research/candidates/{id}/final`: sadece kendi sayfamızdan. Final ikinci kez → 400.
- Sayfa (`research.js`): üstteki "Yapay zeka araştırması" düğmesi sayfayı açar, "Grafik" geri döner.
  - Anahtar yoksa nasıl ekleneceği yazılır.
  - Çalışırken durum "çalışıyor · n / bütçe deneme" olarak görünür ve birkaç saniyede bir yenilenir. "Durdur" vardır.
  - Aday tablosundan seçilen aday sağda görünür: kod, sermaye eğrisi (strateji ve al-tut), denetim listesi (geleceğe bakma, kayan pencere, deflated Sharpe ve deneme sayısı, iki kat maliyet, final).
  - "Final dönemde bir kez test et" iki basış ister; sonuç adayda görünür.
  - "Atölyede aç" kodu strateji paneline koyar ve grafiğe döner.
- Testler: `tests/test_research_api.py` (sahte model, aynı süreçte çalıştırma), `tests/tarayici/test_arastirma.py` (sahte model).

**Dokunulacak dosyalar:** `src/stratlab/web/research_api.py` (yeni), `src/stratlab/web/app.py`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/app.js` (başlatma), `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/js/research.js` (yeni), `tests/tarayici/sunucu.py` (sahte model), testler.

**Kapsam dışı:** Nedensellik kartları (Faz 3–4). Oturum geçmişini silme. Birden fazla eşzamanlı araştırma.

**Örnek girdi → çıktı:** "BIST30'da trendi takip eden, düşüşte nakde geçen stratejiler bul", evren BIST30, bütçe 40 → durum "çalışıyor · 23 / 40 deneme"; tabloda adaylar; seçili aday "Final testine hazır" ise final düğmesi açık.

## [x] G-098: Araştırma ajanı: Gemini ile aday önerme

**Yapan:** Claude (Yağız onayı, 05.12). Ajan bu görevi almaz.

**Hedef:** Araştırma döngüsünün (G-097) `Proposer`'ı Gemini olsun. Önce ücretsiz anahtarla model sırası denenir; günlük kotalar dolunca ücretli anahtara geçilir (Yağız, 05.12). Ücretli kredi bitince araştırma durur. Anahtarlar Yağız'ın bilgisayarındaki dosyadan ya da ortam değişkeninden okunur; koda, depoya ve mesajlara yazılmaz.

**Bitme şartı (test):**
- `research.keys.load_keys()`:
  - Önce `GEMINI_API_KEY` ve `GEMINI_UCRETLI_API_KEY` ortam değişkenleri okunur. Yoksa `anahtarlar.env` dosyası (`STRATLAB_ANAHTAR_DOSYASI` ile değişir) `AD=değer` satırlarıyla okunur; `#` yorum satırıdır.
  - Ücretsiz anahtar yoksa ücretli de olmaz.
  - Dosya `.gitignore`'da.
- `research.gemini.GeminiProposer(keys, ...)`:
  - **Model sırası:** ücretsiz anahtarla model sırası denenir; günlük kota (429, `PerDay`) ya da 404 olunca sıradaki modele geçilir. Dakikalık kotada beklenir; 5xx ve bağlantı hatasında tekrar denenir.
  - **Ücretli anahtar:** ücretsiz modeller bitince ücretli anahtara geçilir. Kredi bitti cevabında ya da ücretli anahtar yoksa `QuotaExhausted` Türkçe mesajla oluşur. Hiçbir mesajda anahtar görünmez.
  - **İstem:** isteği, kod biçimini, kayıtlı göstergelerin listesini (kayıttan, parametre ve çıktılarıyla), yasakları ve geçmişi (ad, Sharpe, getiri ve al-tut, pencereler, hata) içerir.
  - **Cevap:** içindeki ```python bloklarından `@strateji` içerenler döner.
  - `usage`: model başına istek sayısı ve ücretli istek sayısı.
- Testler: `tests/test_research_gemini.py` (sahte HTTP; ağa çıkılmaz).

**Dokunulacak dosyalar:** `src/stratlab/research/keys.py`, `src/stratlab/research/gemini.py` (yeni), `.gitignore`, `tests/test_research_gemini.py`, `tests/conftest.py` (testlerde anahtar dosyası yok).

**Kapsam dışı:** Web API'si ve sayfa (G-099). Gemini dışında sağlayıcı.

**Örnek girdi → çıktı:** İstek "BIST30'da trendi takip eden stratejiler bul", 3 aday → Gemini'ye bir istek; cevaptaki üç ```python bloğu → üç kod metni.

## [x] G-097: Araştırma ajanı çekirdeği: aday değerlendirme ve araştırma döngüsü

**Yapan:** Claude (Yağız onayı, 05.12: araştırma bilgisayarda çalışır, adaylar Python kodudur). Ajan bu görevi almaz.

**Hedef:** Bir araştırma isteği için aday Python stratejileri sırayla değerlendirilsin ve kaydedilsin. Her aday bir varlık evreninde (ör. BIST 30) sadece geliştirme döneminde test edilir. Bakılanlar: geleceğe bakma, eşit ağırlıklı portföy olarak al-tut'a karşı sonuç, kayan pencere, iki kat maliyet ve deflated Sharpe (bütün araştırma denemeleri sayılır). Final dönemi her aday için bir kez açılır. Adayları yazan dil modeli bu görevde yok; arayüzü (`Proposer`) ve testler için sahte modeli var.

**Bitme şartı (test):**
- `sandbox.run_strategy_code_many(kod, {sembol: fiyatlar}, ...)`: kod tek alt süreçte bütün sembollerde çalışır. Döner: `name`, `params`, `direction`, `positions` (sembol başına), `errors` (çalışmayan semboller), `lookahead` (ilk birkaç sembolde geleceğe bakan günler). Derleme hatası ya da hiçbir sembolde çalışmama → `ValueError`.
- `research.evaluate.evaluate_candidate(frames, positions, cost_bps)`:
  - Strateji ağırlığı = pozisyon / o gün fiyatı olan varlık sayısı. Al-tut eşit ağırlıklıdır. Motor `run_portfolio`'dur. Her gün tam pozisyonda olan strateji al-tut ile aynı sonucu verir.
  - Döner:
    - `metrics`: beş sermaye metriği ve işlem sayısı; `benchmark`;
    - `stats`: al-tut'a göre fazla günlük getirinin Sharpe'ı, çarpıklığı, basıklığı ve gün sayısı;
    - `windows`: 3 yıl eğitim, 1 yıl test penceresi; her test yılında strateji ve al-tut getirisi, `beat`;
    - `cost`: iki kat maliyetle al-tut'a göre fark;
    - `curves`: haftalık örneklenmiş sermaye eğrileri.
- `research.store`: `research_sessions` ve `research_candidates` tabloları (sonuç veritabanında). Oturum oluşturma, durum güncelleme, aday ekleme; final sonucu aday başına bir kez yazılır (ikincisi `ValueError`).
- `research.session.run_session(db, oturum, proposer, frames, stop=None, runner=...)`:
  - `proposer.propose(istek, geçmiş, adet)` ile adaylar alınır.
  - Bütçe kadar aday değerlendirilir. Hatalı aday kaydedilir ama bütçeden ve deneme sayısından düşmez; deneme sınırı bütçenin 2 katıdır.
  - Her değerlendirilen aday `log_trial(..., source="arastirma", period="gelistirme")` ile sayılır.
  - Geçmiş, sonraki öneriye özetle verilir. `stop` olayı döngüyü durdurur. Durumlar: `calisiyor`, `bitti`, `durduruldu`, `hata`.
- `research.session.session_summary(db, oturum)`:
  - Adayların deflated Sharpe'ı, bütün araştırma oturumlarındaki değerlendirilmiş adaylarla hesaplanır (N ve Sharpe varyansı).
  - Karar: `hata`, `geleceğe bakıyor`, `final testine hazır` (deflated Sharpe ≥ 0,95 ve pencerelerin en az yarısında al-tut'tan iyi), `zayıf`.
- `research.session.final_test(db, aday, tüm_frames, cutoff, runner=...)`: kod bütün veride çalışır, pozisyonlar final günlerine kesilir, sonuç bir kez kaydedilir ve `period="final"` denemesi sayılır.
- Testler: `tests/test_research.py`.

**Dokunulacak dosyalar:** `src/stratlab/strategies/sandbox.py`, `src/stratlab/research/` (yeni: `__init__.py`, `evaluate.py`, `store.py`, `session.py`), `tests/test_research.py`.

**Kapsam dışı:** Gemini bağlantısı (G-098). Web API'si ve araştırma sayfası (G-099). Parametre optimizasyonu.

**Örnek girdi → çıktı:** Sahte model "her gün tam pozisyon" stratejisi önerir → aday kaydedilir, sonuç al-tut ile aynı, fazla getiri Sharpe'ı 0, karar `zayıf`; `trials` tablosunda 1 `arastirma` denemesi.

## [x] G-096: Web ekranı: çizim araçları 1 (trend çizgisi, yatay çizgi)

**Yapan:** Claude (Yağız onayı, 05.12). Ajan bu görevi almaz.

**Hedef:** Grafiğe trend çizgisi ve yatay çizgi çizilebilsin; çizimler seçilip taşınabilsin, silinebilsin; hepsi kilitlenip gizlenebilsin, hepsi silinebilsin. Çizimler sembol başına kaydedilir ve sayfa yeniden açılınca, başka zaman diliminde de yerinde durur.

**Bitme şartı (test):**
- Veri biçimi ve kayıt (`stratlab/ui/drawings.py`):
  - Çizim: `{"id", "type": "trend" | "yatay", "points": [{"time": UNIX saniyesi, "price"}], "color": "#rrggbb"}`; trend 2, yatay 1 nokta.
  - `load_drawings(sembol)` ve `save_drawings(sembol, çizimler)`: `veri/cizimler.json` (`STRATLAB_CIZIM_DOSYASI` ile değişir), sembol başına liste. Hatalı çizim → `ValueError`; en fazla 500 çizim; boş liste sembolü dosyadan siler.
- API: `GET /api/drawings?symbol=` → `{"symbol", "drawings"}`; `PUT /api/drawings?symbol=` gövde `{"drawings": [...]}`; bilinmeyen sembol 404, hatalı çizim 400; `PUT` sadece kendi sayfamızdan (`check_own_page`).
- Ekran (`drawings.js`, `drawing-geometry.js`):
  - Sol araç çubuğunda İmleç, Trend çizgisi, Yatay çizgi; altta Kilitle, Gizle, Hepsini sil (iki kez basınca).
  - Trend: iki tıklama (ilki başlangıç, ikincisi bitiş; arada önizleme). Yatay: tek tıklama. Çizimden sonra araç İmleç'e döner. Noktalar mumun zamanına oturur, fiyat serbest. Esc çizimi iptal eder.
  - İmleçle çizime tıklayınca seçilir (uçlarında tutamaçlar). Gövdesinden sürükleyince taşınır, ucundan sürükleyince o uç taşınır. Delete ya da Backspace seçili çizimi siler. Çizim sürüklerken grafik kaymaz; boş yerde grafik eskisi gibi kayar.
  - Kilitliyken çizimler taşınmaz ve silinmez; gizliyken görünmez ve seçilmez.
  - Yatay çizginin fiyatı fiyat ekseninde etiketle görünür.
  - Zaman ↔ grafik konumu dönüşümü saf fonksiyonlardır (`timeToLogical`, `logicalToTime`; verinin dışındaki zamanlar son adımla uzatılır) ve Node ile test edilir.
- Testler: `tests/test_drawings.py`, `tests/js/drawings.test.mjs`, `tests/tarayici/test_cizim_araclari.py`.

**Dokunulacak dosyalar:** `src/stratlab/ui/drawings.py` (yeni), `src/stratlab/web/app.py`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/app.js` (sadece başlatma ve veri yüklenince bildirme satırları), `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/js/drawings.js` (yeni), `src/stratlab/web/static/js/drawing-geometry.js` (yeni), `tests/conftest.py` (geçici çizim dosyası), testler.

**Kapsam dışı:** Çizim araçları 2 (Fibonacci, ölçüm, dikdörtgen, metin, paralel kanal, mıknatıs). Renk ve kalınlık seçimi. Göstergelerin alt bölmelerine çizim. Dokunmatik ekran. Geri al.

**Örnek girdi → çıktı:** Trend çizgisi aracı, 12.03.2024 mumunda 140 ve 18.06.2024 mumunda 150'ye tıklama → `PUT /api/drawings?symbol=THYAO.IS` `{"drawings": [{"type": "trend", "points": [{"time": 1710201600, "price": 140}, {"time": 1718668800, "price": 150}], ...}]}`; sayfa yeniden açılınca çizgi aynı yerde.

## [x] G-095: Web ekranı: strateji testi paneli

**Yapan:** Claude (Yağız onayı, 05.12). Ajan bu görevi almaz.

**Hedef:** Ekranın altındaki panelde Python stratejisi yazılıp seçili sembolde test edilsin: metrikler ve al-tut karşılaştırması, Sharpe farkı testi (G-061), deneme sayısı uyarısı, sermaye eğrileri ve işlem listesi. Test, sabit final sınırına (G-045) uyar: varsayılan geliştirme dönemi; final dönemi uyarıyla seçilir ve "final" denemesi sayılır.

**Bitme şartı (test):**
- API (`POST /api/strategy/test`, G-094'e ek):
  - Gövdede `period`: `"gelistirme"` (varsayılan) ya da `"final"`; başka değer → 400.
  - Dönem `split_holdout(fiyatlar, cutoff=holdout_start())` ile ayrılır. Geliştirmede kod sadece geliştirme verisinde çalışır. Finalde pozisyonlar bütün veriden hesaplanır (göstergelerin ısınması için), sonra final günlerine kesilir. Dönemde veri yoksa → 400.
  - Deneme `period` ile kaydedilir; `trials` o dönemin ekran denemesi sayısıdır.
  - Cevaba eklenenler: `period`, `cutoff` (final sınırı, YYYY-AA-GG), `sharpe_test` (strateji ve al-tut günlük getirileriyle `sharpe_diff_test`: `diff`, `p_value`; 30 günden kısa veride `null`).
- Ekran (`strategy.js`):
  - "Python kodu" sekmesi: kod alanı (örnek stratejiyle açılır, Tab dört boşluk ekler, kod tarayıcıda saklanır), dönem seçimi (finalde uyarı), maliyet (bps), "Test et".
  - "Strateji testi" sekmesi: metrik tablosu (strateji ve al-tut), Sharpe farkı ve p değeri, deneme sayısı uyarısı, geleceğe bakma uyarısı, sermaye eğrileri (strateji ve al-tut).
  - "İşlem listesi" sekmesi: işlemler tablosu. Grafikte al/sat işareti yok (Yağız, 29.11).
  - Hata (ör. sözdizimi) panelde Türkçe mesajla görünür; sayfa çökmez.
- Testler: `tests/test_web_api.py` (API maddeleri), `tests/tarayici/test_strateji_paneli.py` (ekran maddeleri).

**Dokunulacak dosyalar:** `src/stratlab/web/app.py`, `src/stratlab/web/static/index.html`, `src/stratlab/web/static/css/app.css`, `src/stratlab/web/static/js/app.js` (sadece paneli başlatan satırlar), `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/js/strategy.js` (yeni), `tests/test_web_api.py`, `tests/kabul/test_kabul_g094.py` (final sınırı ayarı), `tests/tarayici/sunucu.py` (geçici deneme veritabanı), `tests/tarayici/test_strateji_paneli.py` (yeni).

**Kapsam dışı:** Kodu dosya olarak kaydetme ("Kayıtlı stratejilerim"). Saatlik veride test. Parametre giriş kutuları. Grafikte işlem işaretleri.

**Örnek girdi → çıktı:** Örnek stratejiyle "Test et" → "Strateji testi" sekmesi açılır; tabloda Sharpe satırında strateji ve al-tut değerleri, altında "Al-tut'a göre Sharpe farkı … (p = 0,43)" ve "Bu dönemde ekrandan 3 deneme yapıldı" yazar.

## [ertelendi] G-084: Web ekranı: sağ panelde kendi listelerim

Yerine küçültülmüş G-105 yapıldı (2026-12-05). Ertelendi (2026-12-01, Claude; Yağız: önce gerekli işler): ajan taslakta (taslak/G-084) `app.js`'yi baştan yazıp var olan web ekranı özelliklerini bozdu (finansal tablolar ve gösterge menüsü tarayıcı testleri düştü). Yeniden açılırken görev küçültülmeli ve `app.js`'de sadece liste paneli değişmeli; taslak kullanılmamalı.

Önce G-083 bitmeli.

**Hedef:** Sağ panelde hazır listelerin yanında kendi listeler oluşturulsun; sembol eklenip çıkarılsın, liste silinsin.

**Bitme şartı (test):**
- `#liste-secimi`: hazır listelerden (G-075) sonra kullanıcının listeleri (`/api/watchlists`'te `builtin: false` olanlar) ve "+ Liste" düğmesi (`#yeni-liste`).
  - Tıklanınca ad alanı açılır (`input#yeni-liste-adi`, Enter ile kaydeder, Esc ile kapanır). Boş ad kabul edilmez.
  - `prompt()`, `alert()`, `confirm()` kullanılmaz (tarayıcı testlerini kilitler).
- Kullanıcı listesi seçiliyken:
  - `#listeye-ekle` ("Grafikteki sembolü ekle"): o an grafikteki sembolü ekler; zaten varsa bir şey olmaz.
  - Her satırda `button[data-cikar="<sembol>"]` (×): sembolü listeden çıkarır.
  - `#listeyi-sil`: iki adımlı onay (ilk tıklamada düğme metni "Emin misin?" olur, ikincisi siler).
- Hazır listelerde bu düğmeler yok.
- Her değişiklik hemen `PUT`/`DELETE` ile kaydedilir. Hata olursa `#durum`'da Türkçe mesaj ve liste eski hâline döner.
- Seçili liste `localStorage`'da (`stratlab.secili_liste`); sayfa yenilenince o liste açılır.
- `lists.js`: `mergeLists(builtinLists, userLists)` → hazır listeler + kullanıcı listeleri (ekran sırası); birim testleri `tests/js/lists.test.mjs`'e.
- `tests/tarayici/sunucu.py`: `RunningServer` geçici bir izleme dosyası kullanır (`STRATLAB_IZLEME_DOSYASI`; testten sonra eski değer geri konur).
- Tarayıcı testleri (`tests/tarayici/test_listelerim.py`): liste oluştur; grafikteki sembolü ekle; çıkar; sayfa yenilenince liste ve seçim duruyor; iki adımlı silme; boş ad reddi; hazır listede düğmeler yok; konsol hatası yok.

**Dokunulacak dosyalar:** `src/stratlab/web/static/index.html`, `src/stratlab/web/static/js/app.js`, `src/stratlab/web/static/js/lists.js`, `src/stratlab/web/static/js/api.js`, `src/stratlab/web/static/css/app.css`, `tests/js/lists.test.mjs`, `tests/tarayici/sunucu.py`, `tests/tarayici/test_listelerim.py`

**Kapsam dışı:** Sürükleyerek sıralama, bölüm başlıkları, son fiyat ve günlük değişim (sonraki görev).

**Örnek girdi → çıktı:** "+ Liste" → "Bankalar" yazılıp Enter → panelde "Bankalar" seçili ve boş; GARAN grafikteyken "Grafikteki sembolü ekle" → listede GARAN.

## [x] G-061: Sharpe farkının anlamlılık testi

Sıra (2026-12-01, Yağız: önce gerekli işler): çekirdek doğrulama olduğu için G-084'ten sonra, web ekranı görevlerinden (G-093, G-094) önce.

**Hedef:** Bir stratejinin Sharpe oranının al-tut'unkinden yüksek olmasının şans olup olmadığı ölçülsün. G-035'teki deflated Sharpe getiri farkını ölçüyor; riski yarıya indirip biraz az kazanan strateji o testte kaybediyor.

**Bitme şartı (test):**
- `src/stratlab/validation/sharpe_test.py`: `sharpe_diff_test(ret_a, ret_b, n_boot=2000, block=None, seed=0) -> dict`.
  - Girdi: aynı tarihli günlük getiri serileri.
  - Döner:
    - `diff`: yıllık Sharpe A − B (√252 ile).
    - `p_value`: iki yönlü.
    - `ci_low`, `ci_high`: %95 güven aralığı.
    - `block`: kullanılan blok uzunluğu.
  - Yöntem: eşleştirilmiş dairesel blok önyükleme (Ledoit ve Wolf 2008'deki gibi iki seriden aynı bloklar). Blok uzunluğu verilmezse `max(1, round(n ** (1/3)))`.
    - p değeri: merkezlenmiş önyükleme farklarının (Δ*_b − Δ̂) mutlak değeri |Δ̂|'ye eşit ya da büyük olanların oranı.
    - Güven aralığı: Δ*'ın %2,5 ve %97,5 yüzdelikleri.
  - Aynı `seed` aynı sonucu verir. Uzunluk ya da tarih farklıysa, 30 günden azsa ya da NaN varsa `ValueError`. Standart sapması 0 olan seri → `diff` NaN, `p_value` 1.0.
- Testler:
  - Aynı iki seri → `diff` 0, `p_value` 1.0.
  - A = B + sabit günlük %0,1 (aynı gürültü, 1000 gün) → `p_value` < 0,01 ve güven aralığı 0'ı içermez.
  - Aynı dağılımdan 20 bağımsız çift (sabit tohumlar) → `p_value` < 0,05 olan çift sayısı ≤ 3.
  - Aynı tohum → aynı sonuç.
  - Hata durumları.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g061.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/stratlab/validation/sharpe_test.py`, `tests/test_sharpe_test.py`

**Kapsam dışı:** Karşılaştırma sayfasına ve toplu çalıştırmaya eklemek (sonra ayrı görev); çoklu test düzeltmesi.

**Örnek girdi → çıktı:** `sharpe_diff_test(r, r)` → `{"diff": 0.0, "p_value": 1.0, ...}`

## [x] G-093: Python stratejisini ayrı süreçte, sınırlarla çalıştırma

**Hedef:** Ekranda yazılan Python stratejisi (G-085) sunucunun kendi sürecinde değil, ayrı bir süreçte; zaman ve bellek sınırıyla ve sadece izinli içe aktarmalarla çalışsın. Sonsuz döngü ya da hatalı kod sunucuyu kilitlemesin. Bu bir kaza önleyicidir, güvenlik değildir (KARARLAR 29.11: gerçek yalıtım sitenin açılış şartı, ayrı iş).

**Bitme şartı (test):**
- `src/stratlab/strategies/sandbox.py`:
  - `ALLOWED_IMPORTS = ("math", "statistics", "numpy", "pandas")`.
  - `check_code(code)`: kod çalıştırılmadan önce `ast` ile denetlenir:
    - Sözdizimi hatası → `ValueError`, mesajda "satır" ve satır numarası (G-085 ile aynı).
    - `import x` / `from x import y`: `x`'in ilk parçası izinli değilse → `ValueError("İzin verilmeyen içe aktarma: x (izinli: math, statistics, numpy, pandas)")`.
    - `__import__`, `eval`, `exec`, `open`, `compile`, `importlib` adı kodda geçerse → `ValueError("İzin verilmeyen ad: …")`.
  - `run_strategy_code(code, prices, params=None, timeout=10.0, memory_mb=1024) -> dict`:
    - Önce `check_code`. Sonra kod `multiprocessing`'in `spawn` bağlamıyla ayrı bir süreçte `compile_strategy` (G-085) ile derlenir ve çalışır; fiyat tablosu ve sonuç süreçler arasında `Pipe` ile gider.
    - Döner: `{"name", "params" (varsayılanlar + verilenler), "direction", "positions" (pd.Series), "lookahead" (lookahead_dates'in sonucu)}`.
    - `timeout` saniyede cevap yoksa süreç öldürülür → `ValueError("Strateji … saniyede bitmedi (zaman sınırı).")`.
    - Bellek: alt süreçte `resource.setrlimit(RLIMIT_AS, memory_mb MB)` (pandas ve numpy içe aktarıldıktan sonra). `resource` yoksa (Windows) bellek sınırı uygulanmaz, zaman sınırı uygulanır. Bellek aşılırsa → `ValueError`, mesajda "bellek". Not: `PythonStrategy.signals` hataları `ValueError`'a sarar; `MemoryError` hata zincirinde (`__context__`/`__cause__`) aranmalı.
    - Stratejinin kendi hataları (bilinmeyen gösterge vb.) aynı Türkçe mesajla `ValueError` olarak döner. Alt süreç beklenmedik kapanırsa `ValueError` (mesajda çıkış kodu).
    - Bir hatadan sonra sonraki çağrılar normal çalışır.
- `src/stratlab/web/masaustu.py`: Windows programı (PyInstaller) alt süreç başlatabilsin diye `run()`'ın başında `multiprocessing.freeze_support()`.
- Testler (`tests/test_sandbox.py`; ayrıca `tests/test_masaustu.py`'ye `freeze_support` çağrısının testi): her madde.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g093.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/stratlab/strategies/sandbox.py`, `src/stratlab/web/masaustu.py`, `tests/test_sandbox.py`, `tests/test_masaustu.py`

**Kapsam dışı:** Web API ve ekran (G-094 ve sonrası). Gerçek yalıtım (ağsız, salt okunur konteyner). `python_strategy.py`'yi değiştirmek.

**Örnek girdi → çıktı:** `run_strategy_code("import os\n…", fiyatlar)` → `ValueError: İzin verilmeyen içe aktarma: os (izinli: math, statistics, numpy, pandas)`; `while True: pass` içeren strateji, `timeout=3` → 3 saniye sonra `ValueError: … (zaman sınırı)`.

## [x] G-094: Web API: strateji testi

Önce G-093 bitmeli.

**Hedef:** Ekranda yazılan Python stratejisi seçili sembolde test edilsin: metrikler, al-tut karşılaştırması, sermaye eğrileri, işlem listesi ve geleceğe bakma uyarısı tek istekte gelsin; her test deneme olarak sayılsın (aşırı uyum koruması).

**Bitme şartı (test):**
- `create_app(..., results_db=None)`: deneme veritabanı; verilmezse `STRATLAB_SONUC_DB` ya da `results/sonuclar.sqlite`.
- `POST /api/strategy/test`, JSON gövde `{"code", "symbol", "timeframe": "1d", "params": {}, "cost_bps": 10.0}`:
  - Fiyatlar `/api/candles` ile aynı depodan ve aynı yenilemeyle (`read_or_download`). Bilinmeyen sembol → 404. Şimdilik sadece `1d`; başka zaman dilimi → 400, mesajda "günlük".
  - Strateji `run_strategy_code` (G-093) ile çalışır; `ValueError` → 400, `detail` = mesaj.
  - Backtest `run_backtest(kapanış, pozisyonlar, cost_bps)`; al-tut `run_buy_and_hold(kapanış, cost_bps=…)` (aynı maliyet). Nakit getirisi bu görevde yok.
  - Cevap:
    - `name`, `params`, `direction`, `warning` (veri yenilenemediyse, mum API'sindeki gibi).
    - `metrics`: `total_return`, `annual_return`, `annual_volatility`, `sharpe`, `max_drawdown`, `trades`, `hit_rate` (beş sermaye metriği `stratlab.metrics.equity_metrics(sermaye)` ile tek çağrıda; `trades`/`hit_rate`: `trade_count`, `hit_rate`). `benchmark`: `total_return`, `sharpe`, `max_drawdown` (`equity_metrics`'ten).
    - `equity` ve `benchmark_equity`: `[{time, value}]`, `time` mum API'sindeki gibi UNIX saniyesi.
    - `trades`: `workshop.trade_list` (G-070) satırları; tarihler `YYYY-AA-GG`, boş değerler `null`.
    - `lookahead`: geleceğe bakan günler `YYYY-AA-GG` listesi (boşsa geleceğe bakmıyor).
    - `trials`: bu test dahil, ekrandan yapılan deneme sayısı.
  - Her başarılı test `log_trial(..., source="ekran", period="gelistirme", strategy="python:<ad>")` ile kaydedilir.
- Güvenlik (KARARLAR 29.11, kod çalıştıran istek): istek sadece kendi sayfamızdan kabul edilir, yoksa 403 ve hiçbir şey çalışmaz:
  - `Host` başlığının adı `127.0.0.1` ya da `localhost` olmalı (DNS yeniden bağlama).
  - `Origin` varsa `http://127.0.0.1:<aynı port>` ya da `http://localhost:<aynı port>` olmalı; `null` ya da başka site → 403.
  - JSON olmayan gövde (form) → 400, 415 ya da 422.
- Testler (`tests/test_web_api.py`'ye; `TestClient(app, base_url="http://127.0.0.1:8000")`, sahte kaynak, geçici veritabanı): her madde.

**Kabul testi (Claude yazdı, değiştirilemez):** `tests/kabul/test_kabul_g094.py`. Senin testlerin ayrıca yazılır; kodun bu dosyadaki testleri de geçmeli.

**Dokunulacak dosyalar:** `src/stratlab/web/app.py`, `tests/test_web_api.py`

**Kapsam dışı:** Ekran (strateji testi paneli, sonraki görev). Saatlik veride test. Nakit getirisi, deflated Sharpe (panelde deneme sayısıyla uyarı). Kodu kaydetme.

**Örnek girdi → çıktı:** `POST /api/strategy/test` `{"code": "<ortalama üstü stratejisi>", "symbol": "THYAO.IS", "params": {"pencere": 10}}` (kendi sayfamızdan) → 200, `{"name": "Ortalama üstü", "metrics": {...}, "equity": [...], "trades": [...], "lookahead": [], "trials": 1, ...}`; aynı istek `Origin: https://kotu.example` ile → 403.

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

- Reel getiri: TÜİK TÜFE (ve ABD CPI) verisi `veri/enflasyon/` altında (Claude ekler); enflasyona göre reel sonuç seçeneği.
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
