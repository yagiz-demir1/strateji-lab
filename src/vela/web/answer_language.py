"""Sayfanın dilini Gemini'ye taşıyan ara katman (G-215, Yağız 11.12).

Sayfa English seçiliyken her isteğe `X-Vela-Dil: en` başlığı ekler (`js/i18n.js`). Bu katman başlığı isteğin
süresince `ANSWER_LANGUAGE`'a yazar; o istekte kurulan `GeminiProposer` cevabı bu dilde ister. Başlık yoksa ya da
dil bilinmiyorsa Türkçe. Saf ASGI katmanı: değer, eşzamanlı uçların çalıştığı iş parçacığına da geçer.
"""

from vela.research.gemini import ANSWER_LANGUAGE, LANGUAGES

HEADER = b"x-vela-dil"


class AnswerLanguage:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        value = next((v for k, v in scope.get("headers", []) if k == HEADER), b"").decode("latin-1").strip().lower()
        token = ANSWER_LANGUAGE.set(value if value in LANGUAGES else "tr")
        try:
            await self.app(scope, receive, send)
        finally:
            ANSWER_LANGUAGE.reset(token)
