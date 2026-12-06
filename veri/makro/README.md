# Makro seriler (dış veri katmanı)

Enflasyon gibi dış seriler **yayın tarihiyle** saklanır; kod "o gün bilinen değeri" sorar (`stratlab.data.macro.as_of`),
böylece testler geleceğe bakmaz. Reel getiri (enflasyondan arındırılmış sonuç) bu serilerle hesaplanır.

## Dosyalar

- `seriler.csv`: katalog. Sütunlar: `name,title,unit,frequency,source,fred_id,lag_days,currency`.
- `<ad>.csv`: seri. Sütunlar: `period,value,published` (dönem, değer, yayın günü).
  Bu dosyaları **iş akışı** üretir (`.github/workflows/makro-veri.yml` → `python -m stratlab.data.macro_update`);
  elle sayı yazılmaz.

## Kaynak ve varsayımlar

- Kaynak: FRED (Federal Reserve Bank of St. Louis), `https://fred.stlouisfed.org/graph/fredgraph.csv?id=<fred_id>`.
  Anahtar gerekmez.
- **Yayın tarihi yaklaşık:** FRED bu çıktıda sadece dönemi verir, yayın gününü vermez. `published = dönem + lag_days`.
  Aylık TÜFE için 45 gün: Ocak verisi (dönem 1 Ocak) 15 Şubat'ta biliniyor sayılır. ABD TÜFE'si gerçekte izleyen ayın
  ortasında, Türkiye TÜFE'si izleyen ayın 3'ünde açıklanır; 45 gün ikisi için de temkinli taraftadır.
- **Revizyonlar:** dosyada serinin bugünkü hâli durur; geçmişte açıklanan ilk değerler değil. Mevsimsellikten
  arındırılmış ABD serisi geriye dönük küçük değişiklikler görür. Reel getiri için etkisi küçüktür; nedensellik
  testlerinde (Faz 4) ilk açıklanan değerler gerekirse kaynak değiştirilmelidir.
- **Türkiye serisi eski kalabilir:** `TURCPIALLMINMEI` (OECD) FRED'de 2025 baharından beri güncellenmiyor görünüyor
  (06.12.2026'da FRED sayfasında "Next Release Date: Not Available"). Seri bittiği yerden sonra reel getiri
  hesaplanmaz ve ekranda not düşülür; son değer ileri taşınıp enflasyon sıfırmış gibi gösterilmez.
  Güncel TÜFE için TCMB EVDS anahtar ister; ayrı karar.
- Euro bölgesi serisi henüz yok (kod doğrulanmadı).
