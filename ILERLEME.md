# İlerleme günlüğü

Her çalışmadan sonra bir satır eklenir; en yeni kayıt en altta.

Biçim: `- YYYY-AA-GG · Görev adı · Sonuç`

Sonuç örnekleri: "Öneri açıldı (#3)", "Testler geçmedi: veri dosyası bulunamadı", "Açık öneri 3, yeni görev alınmadı".

- 2026-11-27 · Kurulum (insan + Claude, ajan çalışması değil) · `HEDEF.md`, iskelet, otomatik test ve ilk 8 görev eklendi
- 2026-11-27 · Ajan motoru değişti (insan + Claude, ajan çalışması değil) · Gemini CLI yerine `.github/ajan/ajan.py`; yedek iş akışı düzeltildi ve ilk yedek alındı
- 2026-11-28 · G-001: Testler için örnek fiyat verisi · Öneri açıldı (ajan: gemini-flash-latest, 4 istek). G-001 tamamlandı: Örnek fiyat verisi fikstürleri ve yardımcı fonksiyon eklendi.
- 2026-11-28 · G-002: Basit ve üstel hareketli ortalama (SMA, EMA) · Öneri açıldı (ajan: gemini-flash-latest, gemini-flash-lite-latest, 4 istek). G-002: Basit ve üstel hareketli ortalama (SMA, EMA) · Öneri açıldı
- 2026-11-28 · G-003: RSI göstergesi · Öneri açıldı (ajan: gemini-flash-lite-latest, 4 istek)
- 2026-11-28 · G-004: Tek varlık backtest motoru (maliyetsiz) · Öneri açıldı (ajan: gemini-flash-latest, gemini-flash-lite-latest, 4 istek)
- 2026-11-28 · G-005: İşlem maliyetleri · Öneri açıldı (ajan: gemini-flash-lite-latest, 4 istek)
- 2026-11-28 · G-021: İşlem maliyeti düzeltmesi (öneri #6'dan kalan eksikler) · Öneri açıldı (ajan: gemini-3-flash-preview, 4 istek). G-021: Başlangıç pozisyonu için işlem maliyeti eklendi ve pozisyon değişimi testleri tamamlandı.
- 2026-11-28 · G-006: Temel performans metrikleri · Öneri açıldı (ajan: gemini-3-flash-preview, 4 istek)
- 2026-11-28 · G-007: Hareketli ortalama kesişimi stratejisi · Öneri açıldı (ajan: gemini-flash-latest, 3 istek). G-007 tamamlandı: Hareketli ortalama kesişimi (ma_crossover_positions) stratejisi uygulandı.
- 2026-11-28 · G-008: Al-tut karşılaştırmalı Markdown rapor · Öneri açıldı (ajan: gemini-3-flash-preview, 6 istek)
- 2026-11-28 · G-009: Çekirdek varlık evreni · Öneri açıldı (ajan: gemini-3-flash-preview, 3 istek)
- 2026-11-28 · G-010: Veri indirme ve yerel önbellek · Öneri açıldı (ajan: gemini-flash-latest, 2 istek)
- 2026-11-28 · G-011: Bollinger bantları ve ATR · Öneri açıldı (ajan: gemini-3-flash-preview, 4 istek). G-011 tamamlandı: Bollinger Bantları ve ATR göstergeleri Wilder yöntemine uygun şekilde eklendi.
- 2026-11-28 · G-012: MACD göstergesi · Öneri açıldı (ajan: gemini-3-flash-preview, 3 istek)
- 2026-11-28 · G-022: RSI'da Wilder başlatması ve bilinen örnek testi · Öneri açıldı (ajan: gemini-3-flash-preview, 4 istek). G-022 tamamlandı: RSI göstergesi Wilder yöntemiyle (SMA başlatmalı) hesaplanacak şekilde güncellendi ve klasik örnekle doğrulandı.
- 2026-11-28 · G-013: RSI ortalamaya dönüş stratejisi · Öneri açıldı (ajan: gemini-3-flash-preview, 3 istek)
- 2026-11-28 · G-014: 12-1 momentum stratejisi · Öneri açıldı (ajan: gemini-flash-latest, 0 istek)
- 2026-11-28 · G-015: Bollinger kırılım stratejisi · Öneri açıldı (ajan: gemini-flash-latest, 0 istek)
- 2026-11-28 · G-016: MACD stratejisi · Öneri açıldı (ajan: gemini-flash-latest, gemini-3-flash-preview, 4 istek). G-016 tamamlandı: MACD sinyal kesiőimine dayalı strateji (macd_positions) eklendi.
- 2026-11-28 · G-017: İşlem sayısı ve isabet oranı · Öneri açıldı (ajan: gemini-3-flash-preview, 4 istek)
- 2026-11-28 · G-018: Komut satırından backtest · Öneri açıldı (ajan: gemini-3-flash-preview, gemini-flash-lite-latest, 6 istek)
- 2026-11-28 · G-019: Streamlit arayüzü (tek sayfa) · Öneri açıldı (ajan: gemini-3-flash-preview, 3 istek)
- 2026-11-28 · G-020: Faz 1 kapanışı: uçtan uca test ve kullanım kılavuzu · Öneri açıldı (ajan: gemini-3-flash-preview, 5 istek). G-020: Faz 1 uçtan uca testleri eklendi ve README.md ile belgelendirildi.
- 2026-11-28 · Faz 1 tamamlandı (insan + Claude) · 22 görev, 130 test. Gerçek veri kontrolü: 5 strateji × 21 varlık, 2015–2026, 105/105 hatasız (https://github.com/yagiz-demir1/strateji-lab/actions/runs/46164735629). Bulgular: CL=F'de negatif fiyat (Nisan 2020) getirileri bozuyor; BIST sonuçları nominal TL.
- 2026-11-28 · Faz 2 görevleri yazıldı (Claude) · G-023 … G-031: veri temizliği, Türkçe sayı biçimi, yan yana karşılaştırma, SQLite sonuç kaydı, toplu çalıştırma, karşılaştırma sayfası, strateji kartları, ayrılmış dönem, deflated Sharpe.
- 2026-11-28 · G-023: Veri temizliği: boş ve pozitif olmayan fiyatlar · Öneri açıldı (ajan: gemini-3-flash-preview, 4 istek). G-023: Boş ve negatif fiyatların temizlenmesi ve raporlanması tamamlandı.
- 2026-11-28 · G-024: Türkçe sayı biçimi · Öneri açıldı (ajan: gemini-3-flash-preview, 3 istek). G-024: Raporlardaki sayılar Türkçe biçimine (virgül ondalık, nokta binlik ayırıcı) çevrildi.
- 2026-11-28 · G-025: Arayüzde strateji ve al-tut yan yana · Öneri açıldı (ajan: gemini-flash-lite-latest, 6 istek). G-025: Arayüzde ve raporlarda strateji ve al-tut yan yana karşılaştırma tablosu eklendi.
- 2026-11-28 · G-026: Sonuç veritabanı (SQLite) · Öneri açıldı (ajan: gemini-3-flash-preview, gemini-flash-lite-latest, 6 istek)
- 2026-11-28 · G-027: Toplu çalıştırma (bütün varlıklar × stratejiler) · Öneri açıldı (ajan: gemini-flash-lite-latest, 7 istek). G-027: Toplu çalıştırma testi eklendi.
- 2026-11-28 · G-028: Karşılaştırma (benchmark) sayfası · Öneri açıldı (ajan: gemini-flash-latest, 0 istek). G-028: Karşılaştırma sayfası ve tablo fonksiyonları tamamlandı.
- 2026-11-28 · G-029: Strateji kartları · Öneri açıldı (ajan: gemini-flash-lite-latest, 6 istek)
- 2026-11-28 · G-030: Ayrılmış dönem (son 2 yıl) · Öneri açıldı (ajan: gemini-flash-lite-latest, 6 istek). G-030 ayrılmış dönem testi eklendi.
- 2026-11-28 · G-031: Olasılıksal ve deflated Sharpe · Öneri açıldı (ajan: gemini-flash-lite-latest, 6 istek)
- 2026-11-28 · Faz 2'nin ilk 9 görevi bitti (G-023 … G-031); deflated Sharpe'ı sayfaya bağlayan ve dönem seçimi ekleyen G-032 … G-034 yazıldı (Claude).
- 2026-11-28 · G-032: Getiri istatistiklerinin veritabanına yazılması · Öneri açıldı (ajan: gemini-flash-lite-latest, 4 istek). G-032: Getiri istatistikleri testleri eklendi.
- 2026-11-28 · G-033: Karşılaştırma sayfasında deflated Sharpe · Öneri açıldı (ajan: gemini-flash-latest, gemini-3-flash-preview, gemini-flash-lite-latest, 5 istek). G-033: Karşılaştırma sayfasına Deflated Sharpe (DSR) metriği ve anlamlılık göstergesi eklendi.
- 2026-11-28 · G-034: Karşılaştırma sayfasında dönem seçimi · Öneri açıldı (ajan: gemini-flash-lite-latest, 4 istek). G-034: Dönem seçimi için otomatik testler eklendi.
- 2026-11-28 · Faz 2'nin ilk bölümü tamamlandı (G-023 … G-034, ajan + Claude incelemesi) · 188 test. HEDEF'teki Faz 2'den kalan: kayan pencere, parametre taraması, döviz çevirimi, tam endeks bileşenleri. Karşılaştırma sayfası: al-tut yan yana, işlem sayısı yeterliliği, deflated Sharpe, geliştirme/final dönem seçimi.
- 2026-11-28 · Başarısız ajan çalışmaları (geriye dönük kayıt, Claude). E-postadaki başlık, çalışmayı tetikleyen birleştirmenin adıdır; asıl hata bir sonraki görevdedir:
  - Ajan #26 ("G-013" başlıklı) → G-014 testleri geçmedi: model `"""` yerine `""` yazdı (SyntaxError). Çözüm: ajana açıklama tırnağı onarımı eklendi (KARARLAR 2026-11-28); G-014 taslaktan 0 istekle bitti.
  - Ajan #28 ("G-014" başlıklı) → G-015 testleri geçmedi: aynı neden; aynı çözümle taslaktan 0 istekle bitti.
  - Ajan #33 ("G-018" başlıklı) → G-019 testleri geçmedi: ajanın arayüz testi AppTest'te olmayan `.exists` özelliğini kullandı. Sonraki çalışmada ajan taslaktan kendisi düzeltti (3 istek).
  - Ajan #43 ("G-027" başlıklı) → G-028 testleri geçmedi: pandas 3'te kaldırılan `DataFrame.applymap` kullanıldı; 3 denemede çözülemedi. Claude taslakta `map` ile düzeltti; görev 0 istekle bitti.
- 2026-11-28 · Faz 2 inceleme düzeltmeleri (Claude; ayrıntılar öneri dallarındaki "İnceleme düzeltmesi" commit'lerinde):
  - #24 G-023: silinen `python -m stratlab.run` giriş bloğu geri eklendi; testler sahte veriyi depodaki önbelleğe yazıyordu.
  - #25 G-024: sonsuz değerde çökme; isabet oranı biçimi için rapor testi.
  - #26 G-025: düğmeye basan arayüz testi.
  - #27 G-026: np.int64 sayılar veritabanına bayt olarak yazılıyordu; olmayan klasör ve olmayan veritabanı.
  - #28 G-027: al-tut Sharpe ve düşüşü stratejinin değerleriyle yazılıyordu (Sharpe farkı hep 0 çıkardı).
  - #29 G-028: tekrar eden kayıtlarda pivot hatası; bozuk veritabanı hatası gizleniyordu.
  - #30 G-029: kart metinleri ve arayüz testi.
  - #31 G-030: kısa veride son 2 yıl geliştirme dönemine sızıyordu (ayrılmış dönem bozuluyordu).
  - #33–#35 G-032 … G-034: küçük temizlikler; G-034'te eksik sayfa testi ve Türkçe dönem etiketleri.
- 2026-11-28 · G-035: Al-tut'a göre deflated Sharpe (fazla getiri) · Öneri açıldı (ajan: model kullanılmadı, 0 istek). G-035: Al-tut'a göre Deflated Sharpe (fazla getiri) hesaplamaları ve veritabanı alanları eklendi.
- 2026-11-28 · G-036: Mum grafiği ve hacim (Plotly) · Öneri açıldı (ajan: gemini-flash-lite-latest, 4 istek)
- 2026-11-28 · Gerçek veri (G-035 sonrası, geliştirme dönemi): al-tut'u Sharpe'ta geçen 16 / 105; al-tut'u anlamlı geçen (fazla getiri, deflated Sharpe ≥ 0,95) 0 / 105. En yüksek fazla getiri DSR'si 0,02 (BZ=F rsi_reversion, 12 işlem).
- 2026-11-28 · G-037: Grafikte göstergeler ve al/sat işaretleri · Öneri açıldı (ajan: gemini-flash-lite-latest, 6 istek). G-037: Fiyat grafiği üstüne gösterge çizgileri (SMA, Bollinger vb.), alt paneller (RSI, MACD) ve al/sat üçgen işaretleri eklendi.
- 2026-11-28 · G-038: Arayüzde strateji parametreleri ve SMA/EMA seçimi · Öneri açıldı (ajan: gemini-flash-lite-latest, 7 istek)
- 2026-11-28 · G-039: Arayüz denemelerinin kaydı ve geliştirme dönemi · Ajan 3 denemede bitiremedi (taslak/G-039); Claude tamamladı ve öneriyi açtı. Neden: geliştirme dönemi varsayılan olunca var olan arayüz testlerinin 300 günlük sahte verisi boş kaldı; ajan dosya izin listesi dışındaki testleri değiştiremiyordu.
- 2026-11-28 · G-040: Yeni göstergeler: Stokastik, Williams %R, Donchian, OBV · Öneri açıldı (ajan: gemini-flash-lite-latest, 5 istek)
- 2026-11-28 · G-041: Yeni göstergeler: CCI, Keltner, ADX, Ichimoku · Öneri açıldı (ajan: model kullanılmadı, 0 istek)
- 2026-11-28 · G-042: Kural kurucu (özel strateji) · Ajan 3 denemede bitiremedi (taslak/G-042: dışa aktarılmamış göstergeleri paket kökünden içe aktardı, arayüzde sözdizimi hatası, özel strateji ayrılmış dönemi görüyordu); Claude yeniden yazdı ve öneriyi açtı. Arayüz/gösterge görevleri (G-036 … G-042) tamamlandı · 232 test.
- 2026-11-28 · Windows başlatıcısı (Claude, kullanıcı isteği) · `baslat.bat`, `sonuclari_guncelle.bat`, `masaustu_kisayolu_olustur.bat` ve `araclar/*.ps1`: masaüstü kısayoluyla komut yazmadan açılış (Python bulma, Git varsa güncelleme, gerekirse paket kurulumu, sonuç veritabanı, Chrome/Edge uygulama penceresi). PowerShell sözdizimi kullanıcının Windows'unda kontrol edildi (0 hata).
- 2026-11-28 · Yol haritası ve inceleme (Claude, kullanıcı isteği) · `YOL_HARITASI.md` yazıldı (varılacak yer, mimari ilkeler, eklenti noktaları, plandaki eksikler ve koddaki sorunlar); G-043 … G-050 göreve çevrildi: TradingView tarzı grafik, kesirli/açığa satış pozisyonları, sabit final sınırı, artımlı önbellek, strateji kayıt sistemi, kombinasyonlar, deney motoru, kayan pencere.
- 2026-11-28 · G-043: TradingView tarzı fiyat grafiği (Lightweight Charts) · Öneri açıldı (ajan: gemini-flash-lite-latest, 6 istek). G-043: TradingView tarzı fiyat grafiği (Lightweight Charts v4.2.3) eklendi.
- 2026-11-28 · G-044: Motorun genelleştirilmesi: kesirli ve açığa satış pozisyonları · Öneri açıldı (ajan: gemini-3-flash-preview, 3 istek). G-044 görevi için genelleştirilmiş motor testleri yazıldı.
- 2026-11-28 · G-045: Sabit ayrılmış dönem başlangıcı ve final erişim kaydı · Öneri açıldı (ajan: gemini-3-flash-preview, gemini-flash-lite-latest, 5 istek). tests/conftest.py sözdizimi hatası giderildi.
- 2026-11-29 · G-046: Varlık başına artımlı fiyat önbelleği · Ajan 3 denemede bitiremedi (taslak/G-046: test_run.py'yi bozdu; kapsamı işlem günlerinden çıkardığı için hafta sonu bitişinde her seferinde indirirdi); Claude yeniden yazdı ve öneriyi açtı. İstenen aralık {ticker}.json'da tutuluyor; dönen veri [start, end).
- 2026-11-29 · G-047: Strateji kayıt sistemi (eklentiler) · Ajan 3 denemede bitiremedi (taslak/G-047: döngüsel içe aktarma, STRATEGY_PARAMS'ı ma_type ile değiştiriyordu); Claude yeniden yazdı ve öneriyi açtı. registry.py (mekanizma), builtin.py (yerleşikler + 'kural', sözlükten kural), specs.py (parametre tanımları), plugins/.
- 2026-11-29 · G-048: Strateji kombinasyonları · Ajan 3 denemede bitiremedi (taslak/G-048: olmayan get_strategy fonksiyonunu kullandı, 'kombinasyon' hiç kayda girmiyordu, aynı adlı serilerde 'weighted' çöküyordu); Claude düzeltti ve öneriyi açtı. 'kombinasyon' iç içe kurulabilir; filtre (gate) bir üye tanımıdır.
