"""Araştırma ajanı (Faz 3, G-097): dil modelinin yazdığı aday stratejileri değerlendirir ve kaydeder.

- `evaluate`: bir adayın varlık evrenindeki sonucu (eşit ağırlıklı portföy, al-tut, kayan pencere, maliyet).
- `store`: araştırma oturumları ve adaylar (sonuç veritabanında).
- `session`: araştırma döngüsü, özet (deflated Sharpe ve karar) ve bir kez yapılan final testi.

Ajan araştırır; karar test edilmiş motorda kalır (HEDEF ilke 1). Adaylar sadece geliştirme döneminde denenir.
"""
