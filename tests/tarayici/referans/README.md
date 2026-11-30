# Onaylı taslak ekranlar (G-079)

Bu klasördeki görüntüler Yağız'ın onayladığı tasarım taslağından (29.11, siyah-gri tema) alındı:

| Dosya | Ekran |
|---|---|
| `grafik_ve_atolye.png` | Ana ekran: solda çizim araçları, ortada grafik ve alt panel, sağda izleme listesi |
| `yapay_zeka_arastirmasi.png` | Yapay zeka araştırması sayfası |
| `finansallar.png` | Finansallar sekmesi |

Ajan, arayüz görevlerinde (dosyalarından biri `src/stratlab/web/static/` ya da `tests/tarayici/` altında olan görev)
uygulamanın ana ekranının görüntüsünü `ekran_goruntusu.py` ile sahte veriyle alır ve bu görüntülerle birlikte modele
gösterir. Model sorun bulursa ajan bir düzeltme turu yapar; sonuç öneri açıklamasının "Görsel kontrol" bölümünde yazar.

- Değerler ve semboller örnektir; karşılaştırmada sadece yerleşim, renk ve okunurluk önemlidir.
- Taslak değişirse görüntüler de güncellenir (Claude yapar; ajan bu klasöre dokunmaz).
- Grafikte al/sat işareti ve al/sat düğmesi yoktur (HEDEF.md, kapsam dışı).
