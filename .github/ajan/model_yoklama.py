"""Model yoklama: hangi model şu an cevap veriyor? Gemini, Mistral, OpenRouter (30.11)

GEMINI_API_KEY'in görebildiği modelleri listeler (kotadan düşmez) ve ajanın model zincirindeki modellere, sonra
listedeki diğer metin Flash modellerine 1 küçük istek atar. Sonuç: cevap verdi / günlük kota doldu / meşgul (503) /
model yok. Cevap veren her model için o modelin günlük kotasından 1 istek harcanır.
Çalışma özetine tablo yazar; ajan cevap veren bir modelle elle başlatılabilir (ajan.yml, `model` girdisi).

MISTRAL_API_KEY ve OPENROUTER_API_KEY varsa onların modelleri de (Mistral: kodlamaya uygun olanlar; OpenRouter:
yönlendirici ve ücretsiz kodlama modelleri) birer istekle denenir.

GEMINI_UCRETLI_API_KEY varsa ücretli Gemini'ye de tek, küçük bir istek gönderilir.

Kullanım: GEMINI_API_KEY=... [GEMINI_UCRETLI_API_KEY=...] [MISTRAL_API_KEY=...] [OPENROUTER_API_KEY=...]
          python3 model_yoklama.py [modeller] [sınır]
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta"
MISTRAL = "https://api.mistral.ai/v1"
OPENROUTER = "https://openrouter.ai/api/v1"
# Kodlamaya uygun Mistral modelleri, tercih sırasıyla (hangisinin ücretsiz planda açık olduğu yoklamayla görülür).
MISTRAL_PREFERRED = ["mistral-medium-latest", "devstral-medium-latest", "devstral-small-latest", "codestral-latest",
                     "magistral-medium-latest", "mistral-large-latest", "mistral-small-latest"]
# Kasım 2026 ücretsiz listesinde kodlamaya uygun olanlar da (nemotron-3-ultra, particle-1, flint, gemma-4-31b);
# aynı ailenin gömme/sıralama modelleri ("embed", "rerank") hariç.
CODING_WORDS = ("coder", "deepseek", "qwen", "glm", "devstral", "kimi", "gpt-oss", "nemotron-3-ultra", "particle-1",
                "flint", "gemma-4-31b")
AGENT_CHAIN = ["gemini-flash-latest", "gemini-3-flash-preview", "gemini-flash-lite-latest", "gemini-3.6-flash"]
SKIP_WORDS = ("image", "tts", "live", "audio", "embedding", "native")


def classify(code: int, body: str) -> str:
    if code == 200:
        return "cevap verdi"
    if code == 429:
        text = body.lower()
        if "month" in text:
            return "aylık kota doldu"
        if "perday" in text or "per-day" in text or "per day" in text:
            return "günlük kota doldu"
        if "capacity" in text:
            return "dolu (kapasite)"
        return "dakikalık sınır"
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


def mistral_candidates(listed: list[str], limit: int) -> list[str]:
    return [m for m in MISTRAL_PREFERRED if not listed or m in listed][:limit]


def openrouter_candidates(listed: list[str], limit: int) -> list[str]:
    free = [m for m in listed if m.endswith(":free") and any(word in m for word in CODING_WORDS)]
    return (["openrouter/free"] + free)[:limit]


def _get_json(url: str, key: str, bearer: bool = False) -> dict:
    headers = {"Authorization": f"Bearer {key}"} if bearer else {"x-goog-api-key": key}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read())


def list_models(key: str) -> list[str]:
    data = _get_json(f"{BASE}/models?pageSize=1000", key)
    return [m["name"].removeprefix("models/") for m in data.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])]


def probe_chat(url: str, key: str, model: str) -> tuple[int, str, float]:
    """OpenAI uyumlu sohbet arayüzüne (Mistral, OpenRouter) küçük bir istek."""
    body = json.dumps({"model": model, "max_tokens": 16,
                       "messages": [{"role": "user", "content": "Sadece 'tamam' yaz."}]}).encode()
    request = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    return _send(request)


def _send(request: urllib.request.Request) -> tuple[int, str, float]:
    start = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            response.read()
            return 200, "", time.monotonic() - start
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", "replace"), time.monotonic() - start
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        return 0, str(err), time.monotonic() - start


def table(rows: list[tuple[str, int, str, float]]) -> list[str]:
    lines = ["| Model | Sonuç | Süre | Not |", "|---|---|---|---|"]
    for model, code, body, seconds in rows:
        note = "" if code == 200 else " ".join(body.split())[:120].replace("|", "/")
        lines.append(f"| `{model}` | {classify(code, body)} | {seconds:.0f} sn | {note} |")
    return lines


def probe(key: str, model: str) -> tuple[int, str, float]:
    body = json.dumps({"contents": [{"parts": [{"text": "Sadece 'tamam' yaz."}]}],
                       "generationConfig": {"maxOutputTokens": 16}}).encode()
    request = urllib.request.Request(f"{BASE}/models/{model}:generateContent", data=body, method="POST",
                                     headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    return _send(request)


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
    lines = ["### Gemini (ücretsiz)", ""]
    lines += table([(m, *probe(key, m)) for m in candidates(listed, chain, limit)])
    flash = [m for m in listed if "flash" in m]
    lines += ["", "Anahtarın gördüğü Flash modelleri: " + (", ".join(f"`{m}`" for m in flash) or "—")]
    paid_key = os.environ.get("GEMINI_UCRETLI_API_KEY", "")
    if paid_key:  # ücretli anahtar: ajanın ücretli modeline tek, küçük istek (maliyeti bir kuruştan az)
        paid_model = os.environ.get("AJAN_UCRETLI_MODEL", "").strip() or "gemini-3.8-flash"
        lines += ["", "### Gemini (ücretli)", ""]
        lines += table([(paid_model, *probe(paid_key, paid_model))])
    mistral_key = os.environ.get("MISTRAL_API_KEY", "")
    if mistral_key:
        try:
            mistral_models = [m["id"] for m in _get_json(f"{MISTRAL}/models", mistral_key, bearer=True).get("data", [])]
        except Exception as err:
            mistral_models = []
            lines += ["", f"Mistral model listesi alınamadı: {err}"]
        lines += ["", "### Mistral", ""]
        lines += table([(m, *probe_chat(f"{MISTRAL}/chat/completions", mistral_key, m))
                        for m in mistral_candidates(mistral_models, 4)])
        if mistral_models:
            lines += ["", "Mistral modelleri: " + ", ".join(f"`{m}`" for m in sorted(mistral_models))]
    router_key = os.environ.get("OPENROUTER_API_KEY", "")
    if router_key:
        try:
            router_models = [m["id"] for m in _get_json(f"{OPENROUTER}/models", router_key, bearer=True).get("data", [])]
        except Exception:
            router_models = []
        lines += ["", "### OpenRouter (ücretsiz)", ""]
        lines += table([(m, *probe_chat(f"{OPENROUTER}/chat/completions", router_key, m))
                        for m in openrouter_candidates(router_models, 4)])
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
