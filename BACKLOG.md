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

Program gerçek işlem yapmaz (Yağız, 06.12): sadece takip, izleme ve strateji testi. Sıra: G-111 test varsayımları → G-112 parametre taraması → G-113 sonuçları saklama ve karşılaştırma → G-114 izleme listesinde son fiyat ve günlük değişim → G-115 dış veri katmanı (faiz, enflasyon, kur). Hepsini Claude yapar; G-115'in saf Python kısmı ajana verilebilir.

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
