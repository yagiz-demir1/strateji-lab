# Vela

![Vela logosu](src/vela/web/static/logo.svg)

## Kurzbeschreibung (Deutsch)

Vela ist ein Recherche- und Testsystem für Anlagestrategien. Es sammelt Strategien, testet sie an historischen
Kursdaten und vergleicht jedes Ergebnis mit Buy-and-Hold. Das Programm sendet keine echten Orders; es dient der
Beobachtung, dem Strategietest und dem Papierhandel.

- **Backtests mit Kosten:** Kommission und Spread sind in jedem Test enthalten.
- **Schutz vor Überanpassung:** Walk-Forward-Tests, ein zurückgehaltener Finalzeitraum und die Deflated Sharpe Ratio.
- **Märkte:** BIST, DAX und MDAX, NASDAQ 100, S&P 100, FTSE 100, Nikkei 225 sowie Rohstoffe, Währungen und Anleihen
  (verzögerte Kurse aus kostenlosen Quellen).
- **Oberfläche:** Web-App mit Chart, Indikatoren, Beobachtungslisten und einer Strategiewerkstatt, in der Strategien
  als Python-Code geschrieben und getestet werden. Die Oberfläche ist auf Türkisch.
- **Qualitätssicherung:** über 2.000 automatische Tests (Python, JavaScript und Browsertests), die bei jedem Pull
  Request laufen.
- **Entwicklung:** Ziele, Anforderungen und Abnahme liegen beim Projektinhaber. Den Code schreiben überwiegend
  KI-Coding-Agenten (Gemini, Claude) über Pull Requests.

![Hauptansicht von Vela mit Chart, Beobachtungsliste und Strategiewerkstatt (Beispieldaten)](docs/vela_ana_ekran.png)

*Hauptansicht mit Beispieldaten.*

## Türkçe

Eski adı Strateji Laboratuvarı (depo adı `vela`; eski `strateji-lab` adresi GitHub tarafından yönlendirilir). Yatırım stratejilerini toplayan, kaydeden ve geçmiş veride test eden bir araştırma sistemi.

## Özellikler (Faz 1)

- **Veri Katmanı:** yfinance entegrasyonu ve yerel CSV önbelleği.
- **Göstergeler:** SMA, EMA, RSI (Wilder), Bollinger Bantları, ATR, MACD.
- **Stratejiler:**
  - Hareketli Ortalama Kesişimi
  - RSI Ortalamaya Dönüş
  - 12-1 Momentum
  - Bollinger Bant Kırılımı
  - MACD Sinyal Kesişimi
- **Backtest Motoru:** İşlem maliyetleri (komisyon/spread) dahil, tek varlık simülasyonu.
- **Raporlama:** Al-tut (Buy & Hold) karşılaştırmalı Markdown raporu ve performans metrikleri (Sharpe, MDD vb.).
- **Arayüz:** TradingView benzeri web arayüzü ve komut satırı desteği.

## Kurulum

Windows'ta, bir kez:

1. **Python:** Bilgisayarda yoksa [python.org](https://www.python.org/downloads/)'dan Python 3.12'yi kurun; kurulumda
   **Add python.exe to PATH** işaretli olsun.
2. **Klasör:** GitHub'da **Code → Download ZIP** ile indirip açın. (`git clone` ile indirilirse her açılışta kendini günceller.)
3. **Kurmak:** klasördeki `kur.bat` dosyasına çift tıklayın. Paketleri kurar (birkaç dakika), uygulamayı bir kez dener ve
   masaüstüne **Vela** kısayolunu ekler.

Açmak için kısayola çift tıklayın: uygulama Chrome'da (yoksa Edge'de) açılır ve sadece bu bilgisayardan erişilir.
Kapatmak için görev çubuğundaki "Vela" komut penceresini kapatın.

## Kaldırma

`kaldir.bat` dosyasına çift tıklayın. Önce silinecekler listelenir; onaylamak için `SIL` yazmanız istenir.

- Silinenler: masaüstü kısayolu, Python'daki `vela` paket kaydı ve **bu klasörün tamamı** (kod, indirilen fiyatlar,
  sonuç veritabanı, kaydettiğiniz stratejiler ve izleme listeleri). Saklamak istediklerinizi önce başka bir yere kopyalayın.
- Kurulan Python paketlerinin (pandas, fastapi ...) de kaldırılması ayrıca sorulur. Varsayılan "hayır": başka
  programlar kullanıyorsa bozulabilir.
- Python'un kendisi kaldırılmaz (Windows Ayarlar → Uygulamalar'dan kaldırılabilir).

## Geliştirme ve testler

Geliştirme ortamı (Mac/Linux; ajan da bunu kullanır): `bash araclar/gelistirme_kurulum.sh`.

Bütün testleri çalıştırmak için:

```bash
python -m pytest                          # proje testleri (tarayıcı testleri dahil; Chrome yoksa atlanır)
python -m pytest .github/ajan .github/kontrol -q   # ajan ve kontrol betiklerinin testleri
```

- Tarayıcı testleri (`tests/tarayici/`) Playwright ile bilgisayardaki Chrome'u kullanır (`pip install -r requirements-test.txt`).
  GitHub'da ve ajanın çalışmasında atlanamaz (`VELA_TARAYICI_ZORUNLU=1`).
- Kabul testleri (`tests/kabul/`) görevden önce yazılır; görevin kodu yokken kendini atlar.

## Otomatik işler (GitHub Actions)

Saatler UTC'dir (Berlin kışın +1, yazın +2). Hiçbiri ana dala doğrudan yazmaz; değişiklik önerisi açar ya da
`kayit/` veri dallarına yazar.

| İş akışı | Ne zaman | Ne yapar |
|---|---|---|
| Ajan | saatte bir (:41); ajanın önerisi birleşince; kota dolunca ertesi gün Berlin 09:00'a kadar beklemede; Google meşgulse (503) 1 saat sonra (en fazla 3 kez) | `BACKLOG.md`'deki sıradaki görevi yapar, testler geçerse öneri açar (en fazla 2 açık öneri). Ekran görevlerinde ekran görüntüsünü taslakla karşılaştırır. Dosya listesi eksik görevi ön kontrolde atlar (istek harcamaz). Model kotaları: [`kayit/kota` dalında KOTA.md](../../blob/kayit/kota/KOTA.md) |
| Testler | her öneride ve ana dala her eklemede | bütün testler (tarayıcı ve JavaScript testleri dahil) |
| Windows programı | kod ana dala eklenince; elle | `Vela.exe`'yi oluşturur, Windows'ta dener (gerçek fiyatlar dahil), Artifacts'e koyar |
| Windows kurulumu | `kur.bat` ya da başlatıcı değişince; elle | `kur.bat`'ı Windows'ta dener: paketler, uygulama denemesi, masaüstünde tek kısayol |
| Endeks listeleri (haftalık) | pazartesi 05:17 | BIST 30, DAX 40, NASDAQ-100 bileşenlerini kaynaklardan okur; fark varsa öneri açar (kendiliğinden birleşmez) |
| Sembol kontrolü (gerçek veri) | salı 06:23; sembol listesi ya da web arka ucu değişince | her sembol gerçek veriyle açılıyor mu; bilinen sorunlar `.github/kontrol/bilinen_sorunlar.csv`'de |
| Veri arşivi | iş günleri 22:37 | kur, faiz ve emtia serilerinin o gün bilinen hâlini `kayit/arsiv` dalına ekler |
| İleri günlük | iş günleri 22:17 | sabit stratejilerin o günkü sinyalini `kayit/ileri` dalına ekler (sanal portföy) |
| Haftalık ölçüm | pazar 20:43 | ajanın o takvim haftasındaki önerilerini sayar, `OLCUM.md` için öneri açar |
| Yedek | her eklemede ve pazar 04:23 | ana dalı ve `kayit/` dallarını gizli yedek deposuna kopyalar |
| Gerçek veri kontrolü, model ölçümü | elle | ayrı denemeler |
| Model yoklama | elle | hangi model (Gemini, Mistral, OpenRouter, Cursor) şu an cevap veriyor |

## Kullanım

### Komut Satırı (CLI)

Bir stratejiyi belirli bir varlık için test etmek:

```bash
python -m vela.run --ticker THYAO.IS --strategy ma_crossover --start 2024-01-01
```

### Arayüz (web)

Yeni web arayüzü (grafik, izleme listesi; TradingView benzeri):

```bash
python -m vela.web          # http://127.0.0.1:8000 açılır; sadece bu bilgisayardan erişilir
```

Windows'ta masaüstündeki kısayol aynı işi yapar.

### Yapay zeka araştırması

Üstteki "Yapay zeka araştırması" düğmesi araştırma sayfasını açar. İsteği yazarsın (ör. "BIST30'da trendi takip eden
stratejiler bul"); Gemini aday stratejiler yazar. Her aday sadece geliştirme döneminde test edilir. Final dönemi
her aday için bir kez açılır.

Gemini anahtarını sen eklersin; anahtar sadece bilgisayarında kalır ve depoya girmez:

1. `anahtarlar.env` adlı bir metin dosyası oluştur. Yeri: kaynak koddan çalışırken `strateji-lab` klasörü; paketlenmiş
   programda `%LOCALAPPDATA%\Vela`. Anahtar yokken araştırma sayfası dosyanın tam yolunu gösterir.
2. İçine şu satırı yaz: `GEMINI_API_KEY=...` (Google AI Studio'daki ücretsiz anahtarın).
3. İsteğe bağlı: ücretsiz kota dolunca ücretli anahtara geçilsin diye `GEMINI_UCRETLI_API_KEY=...` satırını da ekle.
4. Uygulamayı yeniden başlat.

---

Daha fazla bilgi için `HEDEF.md` dosyasını inceleyebilirsiniz.
