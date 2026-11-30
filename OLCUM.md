# Haftalık ölçüm

Her pazar akşamı `haftalik-olcum.yml` son 7 günün satırını otomatik hesaplar ve öneri olarak açar (elle yazılmış satırlara dokunmaz). Claude incelemede küçük/büyük düzeltme notunu ekler.

| Hafta | Açılan öneri | Testi geçen | Değiştirmeden birleşen | Düzeltmeyle birleşen (≤10 satırlık) | Reddedilen | Not |
| --- | --- | --- | --- | --- | --- | --- |
| 23–29.11.2026 (1. hafta) | 59 | 59 | 22 | 36 (≤10 satır: 4) | 1 | **Otomatik sayımla düzeltildi (29.11):** elle sayım 58/34/23 idi; `.github/ajan/olcum.py` her ajan önerisinin commit'lerini saydı (not dosyalarına dokunan commit'ler hariç). Düzeltilen satır: ≤10 satır 4, 11–50 satır 10, >50 satır 22 (medyan 76). Ajan çalışması: 84 (başarılı 62, başarısız 22). Eski not: Öneri sadece testler geçince açılıyor. "Düzeltmeyle" = Claude'un inceleme commit'i olanlar; eskilerde küçük/büyük ayrımı yapılmadı. 29.11'de incelenen 9 öneriden 6'sında mantık hatası düzeltildi (küçük değil: G-050, G-051, G-052, G-053, G-054, G-056); G-055 küçük temizlik; G-062 değiştirmeden. G-049'u (#50) Claude tamamladı. Reddedilen: #1 (G-001'in ilk denemesi). |
| 24–30.11.2026 (2. hafta) | 66 | 66 | 22 | 43 (≤10 satır: 4) | 1 | Otomatik ölçüm. düzeltilen satır: ≤10 satır 4, 11–50 satır 12, >50 satır 27 (medyan 89, en çok 612 #50); öneri başına istek medyanı 4; modeller: gemini-3-flash-preview 30, gemini-flash-lite-latest 22, gemini-flash-latest 11, gemini-3.6-flash 4, cursor:varsayılan 3, model kullanılmadı 2; birleşme süresi medyanı 0.0 saat; ajan çalışması: 95 (başarılı 69, başarısız 26). |

## Karar kapıları

**1. hafta sonucu (29.11):** 57/58 birleşti; ama son 9 incelemenin 6'sında mantık hatası vardı. Bu yüzden ölçüt "birleşti mi" değil "mantık hatası olmadan birleşti mi" olarak da izlenecek (2. hafta). Ajan çalışmaya devam ediyor; her öneri Claude incelemesinden geçiyor.


- **2. hafta sonu:** değiştirmeden ya da küçük düzeltmeyle birleşen öneriler, açılanların en az yarısı mı?
  - Evet: devam.
  - Hayır: görevleri küçült ya da ajanı değiştir.
- **4. hafta sonu:** oran hâlâ yarının altındaysa otomatik çalışmayı durdur ve etkileşimli oturumlara geç.
- **Birleşme oranı %50'yi geçtiyse:** ikinci günlük çalışma eklenebilir.

"Küçük düzeltme": 5 dakikadan kısa süren, mantığı değiştirmeyen düzeltme. Otomatik sayımda yaklaşık ölçü: ≤10 satırlık düzeltme (not dosyaları hariç).
