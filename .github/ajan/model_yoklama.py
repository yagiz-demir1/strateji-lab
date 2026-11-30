"""Model yoklama: hangi Gemini modeli şu an cevap veriyor? (30.11)

GEMINI_API_KEY'in görebildiği modelleri listeler (kotadan düşmez) ve ajanın model zincirindeki modellere, sonra
listedeki diğer metin Flash modellerine 1 küçük istek atar. Sonuç: cevap verdi / günlük kota doldu / meşgul (503) /
model yok. Cevap veren her model için o modelin günlük kotasından 1 istek harcanır.
Çalışma özetine tablo yazar; ajan cevap veren bir modelle elle başlatılabilir (ajan.yml, `model` girdisi).

Kullanım: GEMINI_API_KEY=... python3 model_yoklama.py [model1,model2,...] [en çok kaç model]
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta"
AGENT_CHAIN = ["gemini-flash-latest", "gemini-3-flash-preview", "gemini-flash-lite-latest", "gemini-3.6-flash"]
SKIP_WORDS = ("image", "tts", "live", "audio", "embedding", "native")


def classify(code: int, body: str) -> str:
    if code == 200:
        return "cevap verdi"
    if code == 429:
        return "günlük kota doldu" if "PerDay" in body else "dakikalık sınır"
    if 500 <= code < 600:
        return f"meşgul ({code})"
    if code == 404:
        return "model yok (404)"
    if code == 0:
        return "bağlantı hatası"
    return f"HTTP {code}"


def candidates(listed: list[str], chain: list[str], limit: int) -> list[str]:
    """Önce ajanın zinciri, sonra listedeki diğer metin Flash modelleri (resim, ses, canlı hariç)."""
    extra = [m for m in listed if "flash" in m and not any(word in m for word in SKIP_WORDS)]
    return list(dict.fromkeys(chain + extra))[:limit]


def _get_json(url: str, key: str) -> dict:
    request = urllib.request.Request(url, headers={"x-goog-api-key": key})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read())


def list_models(key: str) -> list[str]:
    data = _get_json(f"{BASE}/models?pageSize=1000", key)
    return [m["name"].removeprefix("models/") for m in data.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])]


def probe(key: str, model: str) -> tuple[int, str, float]:
    body = json.dumps({"contents": [{"parts": [{"text": "Sadece 'tamam' yaz."}]}],
                       "generationConfig": {"maxOutputTokens": 16}}).encode()
    request = urllib.request.Request(f"{BASE}/models/{model}:generateContent", data=body, method="POST",
                                     headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    start = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            response.read()
            return 200, "", time.monotonic() - start
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", "replace"), time.monotonic() - start
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        return 0, str(err), time.monotonic() - start


def main(argv: list[str]) -> int:
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        print("GEMINI_API_KEY yok.")
        return 1
    chain = [m.strip() for m in argv[0].split(",") if m.strip()] if argv and argv[0] else AGENT_CHAIN
    limit = int(argv[1]) if len(argv) > 1 and argv[1] else 8
    try:
        listed = list_models(key)
    except Exception as err:  # liste alınamazsa sadece zincir denenir
        print(f"Model listesi alınamadı: {err}")
        listed = []
    lines = ["| Model | Sonuç | Süre | Not |", "|---|---|---|---|"]
    for model in candidates(listed, chain, limit):
        code, body, seconds = probe(key, model)
        note = "" if code == 200 else " ".join(body.split())[:120].replace("|", "/")
        lines.append(f"| `{model}` | {classify(code, body)} | {seconds:.0f} sn | {note} |")
    flash = [m for m in listed if "flash" in m]
    lines += ["", "Anahtarın gördüğü Flash modelleri: " + (", ".join(f"`{m}`" for m in flash) or "—")]
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
