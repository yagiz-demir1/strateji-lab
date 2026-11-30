# Kaydedilmiş örnek sayfalar (G-080 testleri)

`test_endeks_guncelle.py` internete çıkmadan bu sayfalarla çalışır. Hepsi 30.11.2026'da GitHub'ın sunucusundan
indirilen gerçek sayfaların kısaltılmış hâlidir; sadece okunan kısım bırakıldı (resimler, gereksiz alanlar silindi).

| Dosya | Kaynak | Bırakılan kısım |
|---|---|---|
| `kap_endeksler.html` | https://www.kap.org.tr/tr/Endeksler | BIST 50 ve BIST 30 kayıtları (+ içeriksiz BIST 30 kaydı) |
| `kap_sektorler.html` | https://www.kap.org.tr/tr/Sektorler | BIST 30 payları, CCOLA ve OYAKC kayıtları |
| `mynet_bist30.html` | https://finans.mynet.com/borsa/endeks/xu030-bist-30/endekshisseleri/ | BIST 30 tablosu |
| `onvista_dax.html` | https://www.onvista.de/index/einzelwerte/DAX-Index-20735 | `__NEXT_DATA__` içindeki bileşen listesi (sembol, ad, ISIN) |
| `wikipedia_dax.html` | https://de.wikipedia.org/wiki/DAX (CC BY-SA 4.0) | bileşen tablosu |
| `nasdaq_ndx.json` | https://api.nasdaq.com/api/quote/list-type/nasdaq100 | satırlarda sembol, sektör, ad |
| `stockanalysis_ndx.html` | https://stockanalysis.com/list/nasdaq-100-stocks/ | NASDAQ-100 tablosu |
| `nasdaq_ozet_hona.json` | https://api.nasdaq.com/api/quote/HONA/summary?assetclass=stocks | tamamı |

Bir kaynağın sayfa biçimi değişirse haftalık iş akışı kırmızı olur. O zaman yeni sayfa buraya aynı şekilde
kısaltılarak konur ve okuyucu (`endeks_guncelle.py`) güncellenir.
