# Sembol listesinin kaynakları

`semboller.csv`'deki endeks bileşenleri bu kaynaklardan alındı. Endeksler her çeyrek yeniden düzenlenir; liste elle güncellenir (Claude) ve `tests/test_symbol_universe.py`'deki sayılar onunla birlikte değişir.

Bugünkü bileşenleri geçmişe uygulamak hayatta kalma yanlılığı yaratır (`HEDEF.md`, bilinen sınırlar).

## BIST 30 — 30 pay (1 Ekim–31 Aralık 2026 dönemi)

- Borsa İstanbul, "BIST Pay Endeksleri Dönemsel Değişiklikleri" (21.09.2026, duyuru 15598): bu dönemde DSTKF çıktı, TRMET girdi.
- Önceki dönemin 30 payı: haberkenti.com, "BIST 30 hisseleri hangileri? 2026 güncel BIST 30 listesi" (9 Eylül 2026 itibarıyla).
- Bir sonraki değişiklik 1 Ocak 2027'de (Borsa İstanbul aralık ortasında duyurur).

## DAX 40 — 40 pay (27.11.2026)

- boerse-express.com, "Alle 40 DAX-Werte" (kapanış 27.11.2026).
- Son değişiklikler (STOXX / Deutsche Börse):
  - 22.06.2026: Hochtief girdi, Porsche SE çıktı.
  - 22.09.2025: GEA ve Scout24 girdi, Sartorius ve Porsche AG çıktı.
  - Aralık 2025, Mart 2026 ve Eylül 2026'da DAX değişmedi.
- Bir sonraki inceleme 3 Aralık 2026 (geçerlilik 21 Aralık 2026).

## NASDAQ-100 — 101 menkul kıymet, 100 şirket (29.11.2026)

- stockanalysis.com, "NASDAQ 100 Index Stocks List" (29.11.2026'da okundu). Alphabet'in iki hisse sınıfı (GOOGL, GOOG) ayrı sayılır.
- Nasdaq duyurularıyla karşılaştırıldı:
  - Yıllık yenileme (22.12.2025): ALNY, FER, INSM, MPWR, STX, WDC girdi.
  - 20.01.2026: WMT, AZN yerine girdi.
  - 20.04.2026: SNDK, TEAM yerine girdi.
  - 18.05.2026: LITE, CSGP yerine girdi.
  - 22.06.2026 çeyrek değişikliği: ALAB, CRWV, NBIS, RKLB, TER girdi; CHTR, CTSH, INSM, VRSK, ZS çıktı.
  - Temmuz 2026: SpaceX (SPCX) "hızlı giriş" kuralıyla girdi.
  - Honeywell Aerospace (HONA) bölünmeyle girdi.
  - Eylül 2026 çeyrek değişikliğinde giren ya da çıkan olmadı.
  - 09.10.2026: MRNA, WBD yerine girdi.
- 2026'dan beri her çeyrek (mart, haziran, eylül) ve aralıkta değişebilir.

## Endeksler, emtialar, dövizler

Yahoo Finance kodları:
- Endeksler: `XU100.IS`, `XU030.IS`, `^GDAXI`, `^NDX`, `^GSPC`.
- Vadeli emtialar: `GC=F`, `SI=F`, `PL=F`, `CL=F`, `BZ=F`, `NG=F`, `HG=F`, `ZW=F`, `ZC=F`.
- Dövizler: `USDTRY=X`, `EURTRY=X`, `GBPTRY=X`, `EURUSD=X`, `GBPUSD=X`.

Vadeli kontratlarda kontrat devirlerinde fiyat sıçrayabilir (`HEDEF.md`).
