# Makro seriler (dış veri katmanı)

Enflasyon gibi dış seriler **yayın tarihiyle** saklanır; kod "o gün bilinen değeri" sorar (`stratlab.data.macro.as_of`),
böylece testler geleceğe bakmaz. Reel getiri (enflasyondan arındırılmış sonuç) bu serilerle hesaplanır.

## Dosyalar

- `seriler.csv`: katalog. Sütunlar: `name,title,unit,frequency,source,provider,code,lag_days,currency`.
- `<ad>.csv`: seri. Sütunlar: `period,value,published` (dönem, değer, yayın günü).
  Bu dosyaları **iş akışı** üretir (`.github/workflows/makro-veri.yml` → `python -m stratlab.data.macro_update`);
  elle sayı yazılmaz.

## Kaynaklar (anahtar gerekmez)

| Seri | Para birimi | Kaynak | Kod |
|---|---|---|---|
| `cpi_us` ABD TÜFE | USD | FRED | `CPIAUCSL` |
| `tufe_tr` Türkiye TÜFE | TRY | OECD (COICOP 2018 akışı) | `TUR.M.N.CPI.IX._T.N._Z` |
| `cpi_de` Almanya TÜFE | EUR | OECD | `DEU.M.N.CPI.IX._T.N._Z` |
| `cpi_uk` Birleşik Krallık TÜFE | GBP | OECD | `GBR.M.N.CPI.IX._T.N._Z` |

- FRED: `https://fred.stlouisfed.org/graph/fredgraph.csv?id=<kod>`.
- OECD: `https://sdmx.oecd.org/public/rest/data/OECD.SDD.TPS,<veri akışı>,1.0/<anahtar>?format=csvfile`.
- Bütün adresler 06.12.2026'da GitHub makinesinden denendi; hepsi 2026-10 dönemine kadar veri veriyordu.

## Varsayımlar ve bilinen sınırlar

- **Yayın tarihi yaklaşık:** kaynaklar bu çıktılarda sadece dönemi verir, yayın gününü vermez.
  `published = dönem + lag_days`. Aylık TÜFE için 45 gün: Ocak verisi (dönem 1 Ocak) 15 Şubat'ta biliniyor sayılır.
  Gerçekte Türkiye izleyen ayın 3'ünde, ABD ve Almanya izleyen ayın ortasında açıklar; 45 gün hepsi için temkinli taraftadır.
- **Revizyonlar:** dosyada serinin bugünkü hâli durur; geçmişte açıklanan ilk değerler değil. Mevsimsellikten
  arındırılmış ABD serisi geriye dönük küçük değişiklikler görür. Reel getiri için etkisi küçüktür; nedensellik
  testlerinde (Faz 4) ilk açıklanan değerler gerekirse kaynak değiştirilmelidir.
- **Türkiye'de neden COICOP 2018 akışı:** OECD'nin eski akışında (COICOP 1999) ve FRED'deki `TURCPIALLMINMEI`
  serisinde Türkiye 2025'te bitiyor (TÜİK 2026'da yeni sınıflamaya geçti). Yeni akış aynı baz yılıyla (2015=100) sürüyor.
  Başka bir ülke de eski akışta güncellenmeyi bırakırsa serisi eskir; o zaman reel getiri hesaplanmaz, ekranda not
  düşülür ve katalogdaki kod yeni akışa çevrilir.
- **Birleşik Krallık serisi CPIH'dir:** OECD'deki `GBR.M.N.CPI.IX._T.N._Z` anahtarı ONS'un konut maliyetlerini
  (ev sahibinin kira eşdeğeri, belediye vergisi) içeren endeksi CPIH ile örtüşüyor, manşet CPI ile değil.
  Dosyadaki yıllık oranlar: 2022-12 %9,2, 2023-12 %4,2, 2024-12 %3,5 (CPIH; manşet CPI aynı aylarda %10,5, %4,0, %2,5).
  Reel getiri GBP varlıklarda bu endeksle hesaplanır; manşet CPI gerekirse katalogdaki kod değiştirilir.
- **EUR için Almanya:** euro bölgesi ortalaması yerine Almanya TÜFE'si kullanılır (evrendeki EUR varlıklar DAX
  hisseleri; kullanıcı Almanya'da yaşıyor).
- **Eksik veride hesap yok:** seri testin sonunu kapsamıyorsa son değer ileri taşınıp enflasyon sıfırmış gibi
  gösterilmez; reel getiri hesaplanmaz.
