# Haftalık ölçüm

Her hafta sonu bir satır eklenir.

| Hafta | Açılan öneri | Testi geçen | Değiştirmeden birleşen | Küçük düzeltmeyle birleşen | Reddedilen | Not |
| --- | --- | --- | --- | --- | --- | --- |
| 23–29.11.2026 (1. hafta) | 58 | 58 | 34 | 23 | 1 | Öneri sadece testler geçince açılıyor. "Düzeltmeyle" = Claude'un inceleme commit'i olanlar; eskilerde küçük/büyük ayrımı yapılmadı. 29.11'de incelenen 9 öneriden 6'sında mantık hatası düzeltildi (küçük değil: G-050, G-051, G-052, G-053, G-054, G-056); G-055 küçük temizlik; G-062 değiştirmeden. G-049'u (#50) Claude tamamladı. Reddedilen: #1 (G-001'in ilk denemesi). |

## Karar kapıları

**1. hafta sonucu (29.11):** 57/58 birleşti; ama son 9 incelemenin 6'sında mantık hatası vardı. Bu yüzden ölçüt "birleşti mi" değil "mantık hatası olmadan birleşti mi" olarak da izlenecek (2. hafta). Ajan çalışmaya devam ediyor; her öneri Claude incelemesinden geçiyor.


- **2. hafta sonu:** değiştirmeden ya da küçük düzeltmeyle birleşen öneriler, açılanların en az yarısı mı?
  - Evet: devam.
  - Hayır: görevleri küçült ya da ajanı değiştir.
- **4. hafta sonu:** oran hâlâ yarının altındaysa otomatik çalışmayı durdur ve etkileşimli oturumlara geç.
- **Birleşme oranı %50'yi geçtiyse:** ikinci günlük çalışma eklenebilir.

"Küçük düzeltme": 5 dakikadan kısa süren, mantığı değiştirmeyen düzeltme.
