# Nakit getirisi için faiz verisi

Her dosya: `date,annual_pct` — o tarihten itibaren geçerli yıllık faiz (yüzde). Backtest'te pozisyonun
kullanılmayan kısmı (nakit) bu faizi kazanır (G-051, G-052). Güncellenme: 2026-11-29 (Claude).

| Dosya | Seri | Kaynak |
|---|---|---|
| `TRY.csv` | TCMB bir hafta vadeli repo (politika faizi) | tcmb.gov.tr → Merkez Bankası Faiz Oranları → 1 Hafta Repo |
| `EUR.csv` | ECB mevduat imkânı faizi (deposit facility, "with effect from") | ecb.europa.eu → Key ECB interest rates |
| `USD.csv` | Fed politika faizi hedef aralığının orta noktası (üst sınır − 0,125); yürürlük tarihi toplantının ertesi günü | federalreserve.gov → FOMC açıklamaları ve uygulama notları |

## Bilinen sınırlar

- Bunlar politika faizleri; bir yatırımcının gerçekten alabileceği nakit getirisi (para piyasası fonu, mevduat) biraz farklıdır.
- **TRY, Kasım 2016 – Haziran 2018:** bu dönemde TCMB fonlamayı büyük ölçüde geç likidite penceresinden (bir hafta repodan yüksek) yaptı; tablo bir hafta repo faizini (%8) gösterdiği için TL nakit getirisi bu dönemde olduğundan düşük kalır.
- **TRY, 20 Mart – 17 Nisan 2025:** bir hafta repo ihalelerine ara verilip fonlama gecelik borç verme faizinden (%46) yapıldı; tablo bu dönemde %42,5 gösterir.
- EUR 2014–2022 arasında negatif: nakit bu dönemde para kaybeder (para piyasası fonlarında da böyleydi).
- Faiz değişikliğinden sonra yeni bir karar eklenmezse son değer geçerli kalır; dosyalar her faiz kararından sonra güncellenmeli.
