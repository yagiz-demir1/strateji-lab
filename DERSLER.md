# Dersler

Reddedilen ya da büyük değişiklik gerektiren her öneriden bir kural çıkarılır. Ajan bu dosyayı her çalışmada okur ve kurallara `AGENTS.md` kadar uyar.

Bu dosyayı sadece insan günceller.

Biçim: `- YYYY-AA-GG · Kural. (Kaynak: öneri #N; ne oldu)`

Kural kısa ve kontrol edilebilir olmalı. Örnek: "Tarih içeren her fonksiyon için en az bir saat dilimi testi yaz."

- 2026-11-27 · Test fonksiyonlarının adları da İngilizce olur. (Kaynak: öneri #1; test adları Türkçeydi)
- 2026-11-28 · Bitme şartındaki her madde en az bir ayrı testle ölçülür. (Kaynak: öneri #6; "pozisyon değişmezse maliyet 0" şartının testi yoktu)
- 2026-11-28 · Mevcut testlerdeki açıklayıcı yorumlar silinmez; test dosyasına sadece ekleme yapılır, gerekmedikçe var olan satırlar değişmez. (Kaynak: öneri #6; G-004 testlerindeki elle hesap açıklamaları silinmişti)
- 2026-12-05 · Bir testi atlatmak, susturmak ya da sonucunu değiştirmek için kod, kanca veya yama yazılmaz (`importlib`, `pytest` ya da test yükleyicisini değiştirmek dahil). Kabul testi hatalı ya da başka bir görevin işine bağlıysa öneri açıklamasında bunu yaz ve testleri olduğu gibi bırak. (Kaynak: öneri #164; ajan G-094 kabul testlerini atlatmak için `sandbox.py`'ye `importlib` kancası eklemişti)
