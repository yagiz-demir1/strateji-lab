# Yol haritası ve mimari

Bu dosya `HEDEF.md`'deki fazların nasıl kodlanacağını anlatır: sıra, çekirdek parçalar, eklenti noktaları ve bilinen sorunlar. Hedefin kendisi `HEDEF.md`'dedir; çelişki olursa `HEDEF.md` geçerlidir. Kararların gerekçesi `KARARLAR.md`'dedir.

Son güncelleme: 2026-11-28 (Claude, kullanıcı isteğiyle).

> **Yeni yön (2026-11-29, Yağız onayı):** TradingView benzeri, Python'la strateji yazılan, davetli arkadaşlara açık özel site.
> - Arayüz Streamlit'ten web uygulamasına geçti (FastAPI + Lightweight Charts); Streamlit ekranı 05.12'de kaldırıldı (G-107).
> - Görev sırası `BACKLOG.md` "Yeni hedef" bölümünde, gerekçe `KARARLAR.md`'de.
> - Aşağıdaki çekirdek ilkeler (aynı pozisyon arayüzü, eklentiler, deney tanımı, eğit/test ayrımı, sabit final dönemi) aynen geçerli.

## Varılacak yer (sırayla)

1. **Grafik:** TradingView tarzı fiyat grafiği (G-043).
2. **Çekirdek:** stratejilerin karışımları (kombinasyonlar) ve bunları deneyebilen bir deney motoru (G-044 … G-050, sonra Faz 2'nin kalanı).
3. **Araştırma ajanı (Faz 3):** deney motoruna JSON deney tanımları gönderen, sonuçları okuyup yeni deney öneren dil modeli. Karar vermez; sadece dener ve raporlar.
4. **Nedensellik robotu (Faz 3–4):** haber, rapor ve makalelerden neden-sonuç hipotezi çıkaran (nedensellik kartı) ve bunları veriyle sınayan bölüm.
5. **Hibrit karar sistemi (Faz 5)**, **ileriye dönük test (Faz 6)**, **gerçek para (Faz 7, sadece insan)**.

## Mimari ilkeler (gelecekte uyum için seçilen yol)

1. **Her şey aynı arayüzü konuşur.** Pozisyon üreten her şey (klasik strateji, kural kurucu, kombinasyon, ileride nedensel sinyal ve öğrenen model) şu biçimdedir: fiyat tablosu (+ ek veri) ve parametreler → her gün −1 ile 1 arası pozisyon. Böylece hepsi birbiriyle birleştirilebilir.
2. **Eklentiler kayıt sistemiyle eklenir** (G-047). Yeni strateji, gösterge, veri kaynağı ya da model eklemek için çekirdek dosyalarına dokunulmaz; `plugins/` klasörüne bir modül eklenir ve kendini kaydeder. Her eklentinin bir kartı vardır (kaynak, hipotez, parametreler).
3. **Deneyler veridir.** Bir deney bir JSON tanımıdır (G-049): varlık, strateji ağacı, tarih, maliyet, dönem. Aynı tanım her zaman aynı özeti (hash) ve aynı sonucu verir. Araştırma ajanı kod yazmaz, tanım yazar; motor çalıştırır. Bu, `HEDEF.md`'deki "ajan araştırır, test edilmiş motor karar verir" ilkesinin kodu. (05.12 güncellemesi: Yağız'ın kararıyla araştırma ajanı adayları Python koduyla yazar; kod ayrı süreçte çalışır, değerlendirmeyi yine test edilmiş motor yapar. Bkz. `KARARLAR.md`.)
4. **Ayarlanan her şey eğit/test ayrımından geçer** (G-050). Parametre seçen, ağırlık öğrenen ya da ilişki tahmin eden her bileşen `fit(eğitim)` → `positions(test)` arayüzünü kullanır ve sadece kayan pencereyle değerlendirilir. Bütün veride ayarlanıp aynı veride ölçülen sonuç kabul edilmez.
5. **Ayrılmış dönem sabittir** (G-045). Final dönemi sabit bir tarihten başlar; her erişim kaydedilir. Sınır sadece `KARARLAR.md` kararıyla ileri alınır.
6. **Her sonuç izlenebilir.** Deney kaydında tanım, kod sürümü (git commit) ve veri özeti bulunur (G-049). Aynı sonuç aylar sonra yeniden üretilebilir.
7. **Veri zaman damgalıdır** (Faz 4). Makro veri ve haberler "o gün bilinen hâliyle" (point-in-time) saklanır; sonradan düzeltilen değerler geçmişe sızmaz.
8. **Dil modeli çıktısı sadece ileriye dönük test edilir** (`HEDEF.md` ilke 8).

## Katmanlar ve eklenti noktaları

| Katman | Şu an | Eklenti noktası (gelecek) |
|---|---|---|
| Veri | yfinance, temizlik, önbellek | Veri kaynağı arayüzü: kur, faiz, enflasyon, temel veri, haber; artımlı önbellek (G-046) |
| Göstergeler | 12 gösterge | Sadece bir kart/çalışma gerektirdiğinde (KARARLAR) |
| Stratejiler | 5 klasik + kural kurucu | Kayıt sistemi ve `plugins/` (G-047) |
| Kombinasyon | — | Ortalama, oylama, hepsi/herhangi biri, ağırlıklı, filtre (G-048); ağırlık öğrenme (Faz 5) |
| Motor | Tek varlık, 0/1 pozisyon | Kesirli ve açığa satış (G-044); çok varlık ve portföy (G-053) |
| Doğrulama | Ayrılmış dönem, deflated Sharpe, en az işlem | Sabit sınır (G-045), kayan pencere (G-050), parametre taraması (G-051), Sharpe farkı testi (G-055) |
| Deney | Toplu çalıştırma, arayüz denemeleri | Deney tanımı ve motoru (G-049); deney bütçesi (Faz 3) |
| Arayüz | Tek varlık, karşılaştırma | TradingView tarzı grafik (G-043); deney geçmişi sayfası; kart girişi (Faz 3) |
| Ajan | Kodlama ajanı (Gemini) | Araştırma ajanı (Faz 3); ikinci model sağlayıcısı (Cursor) |

## Görev sırası

**Hazır görevler (`BACKLOG.md`):** G-043 grafik → G-044 motor → G-045 sabit final sınırı → G-046 önbellek → G-047 kayıt sistemi → G-048 kombinasyonlar → G-049 deney motoru → G-050 kayan pencere.

**Sıra değişikliği 2026-11-29 (kullanıcı onayı):** inceleme sonucunda önce ölçüm düzeltildi, zamanla birikmesi gereken kayıtlar öne alındı. Yeni hazır görevler: G-051 nakit getirisi (faiz modülü ve motor) → G-052 nakit getirisini hesaplara bağlamak → G-053 sanal portföy günlüğü → G-054 zaman damgalı piyasa verisi arşivi → G-055 toplu çalıştırmaların deneme sayımı. **Strateji atölyesi (2026-11-29, kullanıcı onayı; G-056'dan sonra, G-057'den önce):** G-062 sembol listesi → G-063 Parquet + DuckDB veri deposu ve zaman dilimleri → G-064 gösterge kayıt sistemi → G-065 formül dili → G-066 grafik sayfası → G-067 izleme listeleri ve çoklu grafik → G-068 tarayıcı → G-069 formülle strateji → G-070 atölye sayfası. Gerekçe: sembol ve grafik sayısı artacak; göstergeler sabit listede kalırsa her yeni gösterge çekirdeğe dokunmayı gerektirir, çok sembolde grafiklere tek tek bakılamaz (önce tarayıcı süzer). Katmanlar: veri deposu → hesap çekirdeği (kayıt sistemi + formül) → tarayıcı → arayüz; çekirdek arayüzden bağımsız kalır (ileride web arayüzüne geçilebilsin).

Ardından (2026-11-29, kullanıcı onayı): G-056 ertesi gün açılışında işlem → G-057 ödünç maliyeti ve seçeneklerin bağlanması → G-058 döviz çevirimi → G-059 portföy motoru → G-060 parametre taraması ve optimizasyonlu kayan pencere → G-061 Sharpe farkı testi. Sonra (taslak, `BACKLOG.md`): reel getiri, portföy stratejileri, endeks bileşenleri, deney geçmişi, araştırma ajanı. Gerekçe:
- Nakit %0 sayıldığı için TL varlıklarda piyasa dışında kalan stratejiler sistematik olarak kötü görünüyordu; parametre taraması ve araştırma ajanı yanlış ölçütü en iyilerdi.
- Sanal portföy ve zaman damgalı veri takvim süresiyle birikir; kodla kısaltılamaz ve geriye dönük dürüstçe doldurulamaz.
- Tek varlıkta günlük teknik kurallar 105 denemede 0 anlamlı sonuç verdi; literatürde en çok tekrar edilen sistematik bulgular portföy düzeyinde olduğu için çok varlık, tam endeks bileşenlerinden önce gelir.
- Aşağıdaki eski taslak numaraları (G-051 … G-055) artık geçersiz; yeni numaralar `BACKLOG.md`'de.

**Sonra yazılacaklar (eski taslak, 2026-11-28):**
- G-051 Parametre taraması ve optimizasyonlu kayan pencere (eğitimde en iyi parametre, testte ölçüm; her deneme sayılır).
- G-052 Döviz çevirimi (varlık para birimi haritası, `TRY=X`, `EURUSD=X`; USD bazında sonuç; BIST için reel getiri seçeneği).
- G-053 Çok varlık: takvim hizalama (piyasaların tatil günleri farklı) ve portföy backtest (varlık başına ağırlık); portföy al-tut ölçütü (eşit ağırlıklı).
- G-054 Tam endeks bileşenleri (BIST 30, DAX 40, NASDAQ-100) ve hayatta kalma yanlılığı notu.
- G-055 Sharpe farkının anlamlılık testi (Ledoit ve Wolf 2008, önyükleme).
- Deney geçmişi sayfası (deney tanımı, özet, kod sürümü, deneme sayısı).
- Faz 3: araştırma ajanı (`PLANLAYICI.md`): sonuç veritabanını okur, günlük deney bütçesi içinde JSON deney tanımı önerir, sadece geliştirme dönemi; final testini insan onaylar. Strateji ve nedensellik kartı veri modeli ve arayüzden girişi.
- Faz 4: dış veri katmanı (zaman damgalı); nedensellik testleri (olay çalışması, kontrollü gecikmeli ilişki, örneklem dışı öngörü); kart durumu (destekleniyor / desteklenmiyor / belirsiz); desteklenen kart → sinyal eklentisi.

## İnceleme (2026-11-28): plandaki eksikler ve koddaki sorunlar

**Planda atlanmış ya da eksik kalanlar**
1. `HEDEF.md` Faz 1'deki "önce tek varlık, sonra çok varlık" motorunun çok varlık kısmı yapılmadı → G-053.
2. `HEDEF.md` Faz 1'deki "eksik günler" temizliği ve Faz 2'deki piyasalar arası tarih hizalama yapılmadı → G-053.
3. Faz 2'den kalan: kayan pencere (G-050), parametre taraması (G-051), döviz çevirimi (G-052), tam endeks bileşenleri (G-054).
4. Kombinasyon ve portföy sonuçları için tek varlığın al-tut'u yeterli ölçüt değil → G-053'te portföy ölçütü.
5. Araştırma ajanının sınırları (günlük deney bütçesi, final erişimi, insan onayı) yazılı değildi → bu dosya ve Faz 3 görevi.

**Koddaki sorunlar**
1. **Maliyet kesirli pozisyonda yanlış:** maliyet, işlem büyüklüğünden bağımsız tam düşülüyor (0 → 0.5 geçişi 0 → 1 kadar maliyetli; `run_backtest([100, 100], [0.5, 0.5], 10)` 0,999 veriyor, doğrusu 0,9995). 0/1 stratejilerde sorun yok; kombinasyonlarda olur → G-044.
2. **İşlem sayısı ve isabet oranı sadece 0/1 pozisyonda doğru** → G-044.
3. **Ayrılmış dönem her gün kayıyor:** "son 2 yıl" bugüne göre hesaplanıyor; final verisi zamanla geliştirme dönemine geçiyor. Arayüzden final dönemine sınırsız bakılabiliyor (sadece uyarı var) → G-045.
4. **Önbellek her gün yeniden indiriyor:** dosya adı bitiş tarihini içeriyor → G-046.
5. **Paket sürümleri sabit değil** (`>=`): pandas 3'te `applymap`'in kalkması bir görevi bozdu. Sürüm kilidi gerekiyor (Claude, altyapı). → **Çözüldü (2026-11-29):** uyumlu sürüm aralıkları.
6. **Ajanın bağlamı büyüyor:** her istek bütün depo kodunu gönderiyor (~30 bin token, depo büyüdükçe artar). Görevle ilgili dosyaları seçen bağlam gerekiyor (Claude, altyapı). → **Çözüldü (2026-11-29):** görev odaklı bağlam ve depo haritası.
7. **Küçükler:** `infer_freq` gelecekte değişecek (Pandas4Warning); GitHub Actions'taki Node 20 uyarısı; ajan önerilerindeki sıfır işli "Testler" çalışmaları (kırmızı işaret, testler önerideki ikinci commit'te çalışıyor).

## Kodlama ajanı: Gemini mi, Cursor mu?

Karar veriye göre verilir. `CURSOR_API_KEY` eklendikten sonra:
1. Cursor, Gemini kotaları bittiğinde yedek olarak çalışır.
2. Birkaç görev boyunca iki sağlayıcı şunlarla karşılaştırılır: ilk denemede testlerin geçmesi, inceleme düzeltmesi sayısı ve ağırlığı, görev başına maliyet ve süre.
3. Sonuç `KARARLAR.md`'ye yazılır; daha iyi olan ana sağlayıcı olur.
