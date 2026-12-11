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

07.12.2026'da eklenen listelerin sayfaları. Bunlar dosya olarak indirilmedi: GitHub'ın sunucusunda okunan sayfaların
içeriği (kodlar, adlar, sektörler) ve işaretleme örneği iş akışı günlüğüne yazdırıldı, örnek sayfa oradan aynı
işaretlemeyle yeniden kuruldu. İçerik o günkü gerçek listedir; okunmayan sütunlar yoktur.

| Dosya | Kaynak | Bırakılan kısım |
|---|---|---|
| `kap_endeksler.html` (ek) | https://www.kap.org.tr/tr/Endeksler | BIST 100 kaydı (pay kodu ve unvan) |
| `mynet_bist100.html` | https://finans.mynet.com/borsa/endeks/xu100-bist-100/endekshisseleri/ | tablonun ad sütunu |
| `wikipedia_sp100.html` | https://en.wikipedia.org/wiki/S%26P_100 (CC BY-SA 4.0) | bileşen tablosu |
| `onvista_mdax.html` | https://www.onvista.de/index/einzelwerte/MDAX-Index-323547 | bileşen listesi (sembol, ad, ISIN) |
| `wikipedia_mdax.html` | https://de.wikipedia.org/wiki/MDAX (CC BY-SA 4.0) | bileşen tablosunun ilk dört sütunu |
| `wikipedia_ftse100.html` | https://en.wikipedia.org/wiki/FTSE_100_Index (CC BY-SA 4.0) | bileşen tablosu |
| `hl_ftse100.html` | https://www.hl.co.uk/shares/stock-market-summary/ftse-100 | tablonun kod ve ad sütunları |
| `nikkei_n225.html` | https://indexes.nikkei.co.jp/en/nkave/index/component?idx=nk225 | sektör başlıkları ve tabloları |
| `nikkei_n225.csv` | https://indexes.nikkei.co.jp/nkave/archives/file/nikkei_stock_average_weight_en.csv | kod, ad, sınıf (ağırlıklar ve telif notu bırakılmadı) |

Bir kaynağın sayfa biçimi değişirse haftalık iş akışı kırmızı olur. O zaman yeni sayfa buraya aynı şekilde
kısaltılarak konur ve okuyucu (`endeks_guncelle.py`) güncellenir.

11.12.2026 (G-361): `wikipedia_sp500.html`, https://en.wikipedia.org/wiki/List_of_S%26P_500_companies (CC BY-SA 4.0).
GitHub'ın sunucusunda indirilen sayfadan (vela-veri `olcum/uyelik/sp500.html`) okunan kod, ad ve GICS sektörüyle
aynı işaretlemede yeniden kuruldu; diğer sütunlar yok.
