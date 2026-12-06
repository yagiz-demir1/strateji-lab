"""Hazır stratejiler (G-129): beş klasik strateji Python koduyla, editöre açılmak için.

Web ekranında strateji Python koduyla yazılır; eski çekirdekteki yerleşik stratejiler (G-014 … G-016, G-038) burada
aynı kuralları ve aynı varsayılan parametreleri (`stratlab.forward.journal.DEFAULT_PARAMS`) taşıyan kod şablonlarıdır.
Testler her şablonun yerleşik stratejiyle aynı pozisyonları verdiğini sınar (`tests/test_templates.py`).
Parametreler koddaki sözlükte durur: "Tarama" sekmesi onları ızgarada dener.
"""

TEMPLATES = [
    {
        "key": "ortalama-kesisimi",
        "title": "Ortalama kesişimi (50/200)",
        "description": "Kısa ortalama uzun ortalamanın üstündeyken içeride, altına inince nakitte.",
        "code": '''# Hazır strateji: ortalama kesişimi (altın kesişim / ölüm kesişimi).
# Kısa ortalama uzun ortalamanın üstündeyken içeride, altına inince nakitte.

@strateji(ad="Ortalama kesişimi", parametreler={"hizli": 50, "yavas": 200})
def ortalama_kesisimi(f, g, p):
    yukarida = g.sma(p.hizli) > g.sma(p.yavas)
    return yukarida, ~yukarida
''',
    },
    {
        "key": "rsi-donusu",
        "title": "RSI dönüşü (30/70)",
        "description": "RSI aşırı satımda (30 altı) al, aşırı alımda (70 üstü) sat.",
        "code": '''# Hazır strateji: RSI dönüşü (ortalamaya dönüş).
# RSI aşırı satım bölgesine inince al, aşırı alım bölgesine çıkınca sat; arada pozisyon korunur.

@strateji(ad="RSI dönüşü", parametreler={"pencere": 14, "alt": 30, "ust": 70})
def rsi_donusu(f, g, p):
    r = g.rsi(p.pencere)
    return r < p.alt, r > p.ust
''',
    },
    {
        "key": "momentum-12-1",
        "title": "Momentum 12-1",
        "description": "Son bir yılın getirisi (son ay hariç) pozitifse içeride, değilse nakitte.",
        "code": '''# Hazır strateji: momentum 12-1 (zaman serisi momentumu).
# Son 252 işlem gününün getirisi, son 21 gün hariç tutularak ölçülür; pozitifse içeride, değilse nakitte.

@strateji(ad="Momentum 12-1", parametreler={"geriye": 252, "atla": 21})
def momentum_12_1(f, g, p):
    getiri = f.close.shift(p.atla) / f.close.shift(p.geriye) - 1
    pozitif = getiri > 0
    return pozitif, ~pozitif
''',
    },
    {
        "key": "bollinger-kirilimi",
        "title": "Bollinger kırılımı (20, 2)",
        "description": "Fiyat üst bandı aşınca al, orta bandın altına inince sat.",
        "code": '''# Hazır strateji: Bollinger kırılımı (trend başlangıcı).
# Kapanış üst bandın üstüne çıkınca al, orta bandın (ortalama) altına inince sat; arada pozisyon korunur.

@strateji(ad="Bollinger kırılımı", parametreler={"pencere": 20, "k": 2.0})
def bollinger_kirilimi(f, g, p):
    bant = g.bollinger(p.pencere, p.k)
    return f.close > bant["upper"], f.close < bant["mid"]
''',
    },
    {
        "key": "macd",
        "title": "MACD (12, 26, 9)",
        "description": "MACD çizgisi sinyal çizgisinin üstündeyken içeride, altındayken nakitte.",
        "code": '''# Hazır strateji: MACD.
# MACD çizgisi sinyal çizgisinin üstündeyken içeride, altına inince nakitte.

@strateji(ad="MACD", parametreler={"hizli": 12, "yavas": 26, "sinyal": 9})
def macd(f, g, p):
    m = g.macd(p.hizli, p.yavas, p.sinyal)
    yukarida = m["macd"] > m["signal"]
    return yukarida, ~yukarida
''',
    },
]


def template_list() -> list[dict]:
    """API için: her şablonun anahtarı, başlığı, açıklaması ve kodu."""
    return [dict(item) for item in TEMPLATES]
