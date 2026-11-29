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

## Windows'ta tek tıkla açma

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
python -m pytest
```

## Kullanım

### Komut Satırı (CLI)

Bir stratejiyi belirli bir varlık için test etmek:

```bash
python -m stratlab.run --ticker THYAO.IS --strategy ma_crossover --start 2024-01-01
```

### Arayüz (UI)

Web arayüzünü başlatmak için:

```bash
streamlit run src/stratlab/ui/app.py
```

---

Daha fazla bilgi için `HEDEF.md` dosyasını inceleyebilirsiniz.
