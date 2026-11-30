# Strateji Laboratuvarı

Yatırım stratejilerini toplayan, kaydeden ve geçmiş veride test eden bir araştırma sistemi.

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
- **Arayüz:** Streamlit tabanlı kullanıcı arayüzü ve komut satırı desteği.

## Kurulum

Sistemi kurmak için:

```bash
bash setup.sh
```

## Windows programı (kurulum gerektirmez)

Yeni web arayüzünü Python kurmadan denemek için tek dosyalık program: `StratejiLab.exe`.

1. **İndirmek:** GitHub'da depoya giriş yapın → **Actions** → **Windows programı** → en son yeşil çalışma →
   sayfanın altındaki **Artifacts** bölümünden `StratejiLab-windows` (zip, ~200 MB). Zip'i açın.
2. **Açmak:** `StratejiLab.exe`'ye çift tıklayın. Windows uyarı verirse **Ek bilgi → Yine de çalıştır**
   (program imzalı değil). Açılış 10–30 saniye sürebilir; uygulama Chrome'da (yoksa Edge'de) açılır.
3. **Kapatmak:** siyah pencereyi kapatın.
4. **Veriler:** `%LOCALAPPDATA%\StratejiLab` klasöründe durur; programın yeni sürümünü indirince kaybolmaz.

Program her ana dal değişikliğinde GitHub'ın Windows makinesinde yeniden oluşturulur ve önce denenir
(`.github/workflows/windows-exe.yml`, `araclar/exe_olustur.py`); 30 gün saklanır. Kaynak koddan aynı başlatıcı:
`python -m stratlab.web.masaustu` (deneme: `--test`, gerçek veriyle: `--test --canli AAPL`).

## Windows'ta tek tıkla açma (Python ile, kaynak koddan)

Komut yazmadan açmak için:

1. **Bir kez:** `masaustu_kisayolu_olustur.bat` dosyasına çift tıklayın. Masaüstünde iki kısayol oluşur:
   - **Strateji Laboratuvarı:** arayüzü açar.
   - **Strateji Laboratuvarı - Sonuçları güncelle:** karşılaştırma sonuçlarını gerçek fiyatlarla yeniden hesaplar (birkaç dakika).
2. **Her seferinde:** "Strateji Laboratuvarı" kısayoluna çift tıklayın. Başlatıcı (`baslat.bat` → `araclar/baslat.ps1`):
   - çalışan bir Python bulur (önce 3.12 / 3.13),
   - depo Git ile indirildiyse kodu günceller (`git pull`),
   - paket listesi değiştiyse paketleri kurar (ilk çalışmada birkaç dakika),
   - sonuç veritabanı yoksa toplu çalıştırmayı yapar,
   - arayüzü Chrome'da (yoksa Edge'de) uygulama penceresi olarak açar.
3. **Kapatmak:** görev çubuğundaki "Strateji Laboratuvarı" komut penceresini kapatın.
   - **Yeni web arayüzü (yapım aşamasında):** `baslat_web.bat`'a çift tıklayın. Aynı başlatıcı paketleri kurar ve
     TradingView benzeri yeni ekranı `http://127.0.0.1:8000` adresinde açar (sadece bu bilgisayardan erişilir).
     Komut satırından: `python -m stratlab.web`.
4. **Kaldırmak:** `kaldir.bat` dosyasına çift tıklayın. Önce silinecekler listelenir; onaylamak için `SIL` yazmanız istenir.
   - Silinenler: masaüstü kısayolları, Python'daki `stratlab` paket kaydı ve **bu klasörün tamamı** (kod, indirilen fiyatlar,
     sonuç veritabanı, kaydettiğiniz stratejiler ve izleme listeleri). Saklamak istediklerinizi önce başka bir yere kopyalayın.
   - Kurulan Python paketlerinin (pandas, streamlit ...) de kaldırılması ayrıca sorulur. Varsayılan "hayır": başka
     programlar kullanıyorsa bozulabilir.
   - Python'un kendisi kaldırılmaz (Windows Ayarlar → Uygulamalar'dan kaldırılabilir).

## Testler

Bütün testleri çalıştırmak için:

```bash
python -m pytest                          # proje testleri (tarayıcı testleri dahil; Chrome yoksa atlanır)
python -m pytest .github/ajan .github/kontrol -q   # ajan ve kontrol betiklerinin testleri
```

- Tarayıcı testleri (`tests/tarayici/`) Playwright ile bilgisayardaki Chrome'u kullanır (`pip install -r requirements-test.txt`).
  GitHub'da ve ajanın çalışmasında atlanamaz (`STRATLAB_TARAYICI_ZORUNLU=1`).
- Kabul testleri (`tests/kabul/`) görevden önce yazılır; görevin kodu yokken kendini atlar.

## Otomatik işler (GitHub Actions)

Saatler UTC'dir (Berlin kışın +1, yazın +2). Hiçbiri ana dala doğrudan yazmaz; değişiklik önerisi açar ya da
`kayit/` veri dallarına yazar.

| İş akışı | Ne zaman | Ne yapar |
|---|---|---|
| Ajan | saatte bir (:41); ajanın önerisi birleşince; kota dolunca ertesi gün Berlin 09:00'a kadar beklemede; Google meşgulse (503) 1 saat sonra (en fazla 3 kez) | `BACKLOG.md`'deki sıradaki görevi yapar, testler geçerse öneri açar (en fazla 2 açık öneri). Ekran görevlerinde ekran görüntüsünü taslakla karşılaştırır. Dosya listesi eksik görevi ön kontrolde atlar (istek harcamaz). Model kotaları: [`kayit/kota` dalında KOTA.md](../../blob/kayit/kota/KOTA.md) |
| Kota tablosu | 4 saatte bir; ajan tabloyu güncelleyince | ajanın kota tablosunu Hugging Face'teki gizli `ajan-kota` veri deposuna yükler; Claude'daki kota sayfası oradan okur (anahtar: `HF_TOKEN`) |
| Testler | her öneride ve ana dala her eklemede | bütün testler (tarayıcı ve JavaScript testleri dahil) |
| Windows programı | kod ana dala eklenince; elle | `StratejiLab.exe`'yi oluşturur, Windows'ta dener (gerçek fiyatlar dahil), Artifacts'e koyar |
| Endeks listeleri (haftalık) | pazartesi 05:17 | BIST 30, DAX 40, NASDAQ-100 bileşenlerini kaynaklardan okur; fark varsa öneri açar (kendiliğinden birleşmez) |
| Sembol kontrolü (gerçek veri) | salı 06:23; sembol listesi ya da web arka ucu değişince | her sembol gerçek veriyle açılıyor mu; bilinen sorunlar `.github/kontrol/bilinen_sorunlar.csv`'de |
| Veri arşivi | iş günleri 22:37 | kur, faiz ve emtia serilerinin o gün bilinen hâlini `kayit/arsiv` dalına ekler |
| İleri günlük | iş günleri 22:17 | sabit stratejilerin o günkü sinyalini `kayit/ileri` dalına ekler (sanal portföy) |
| Haftalık ölçüm | pazar 20:43 | ajanın o takvim haftasındaki önerilerini sayar, `OLCUM.md` için öneri açar |
| Yedek | her eklemede ve pazar 04:23 | ana dalı ve `kayit/` dallarını gizli yedek deposuna kopyalar |
| Gerçek veri kontrolü, model ölçümü, Cursor/OpenRouter testi | elle | ayrı denemeler |

## Kullanım

### Komut Satırı (CLI)

Bir stratejiyi belirli bir varlık için test etmek:

```bash
python -m stratlab.run --ticker THYAO.IS --strategy ma_crossover --start 2024-01-01
```

### Arayüz (web)

Yeni web arayüzü (grafik, izleme listesi; TradingView benzeri):

```bash
python -m stratlab.web          # http://127.0.0.1:8000 açılır; sadece bu bilgisayardan erişilir
```

Windows'ta `baslat_web.bat` aynı işi yapar. Eski Streamlit arayüzü (`streamlit run src/stratlab/ui/app.py`) web
arayüzü aynı işleri yapınca kaldırılacak; ona yeni özellik eklenmiyor.

---

Daha fazla bilgi için `HEDEF.md` dosyasını inceleyebilirsiniz.
