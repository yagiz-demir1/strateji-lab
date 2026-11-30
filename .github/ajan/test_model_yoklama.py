"""model_yoklama.py testleri (ağsız)."""

import model_yoklama


def test_results_are_classified_in_plain_words():
    assert model_yoklama.classify(200, "") == "cevap verdi"
    assert model_yoklama.classify(429, '{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}') == (
        "günlük kota doldu")
    assert model_yoklama.classify(429, '{"quotaId": "GenerateRequestsPerMinute"}') == "dakikalık sınır"
    assert model_yoklama.classify(503, "") == "meşgul (503)"
    assert model_yoklama.classify(404, "") == "model yok (404)"
    assert model_yoklama.classify(0, "timed out") == "bağlantı hatası"


def test_candidates_start_with_the_agent_chain_then_other_text_flash_models():
    listed = ["gemini-3.8-flash", "gemini-flash-latest", "gemini-3.8-flash-image", "gemini-2.5-flash-preview-tts",
              "gemini-3-flash-preview", "gemini-2.5-flash", "gemini-live-2.5-flash", "gemini-2.5-pro",
              "text-embedding-004"]
    chain = ["gemini-flash-latest", "gemini-3-flash-preview", "gemini-3.6-flash"]
    assert model_yoklama.candidates(listed, chain, limit=5) == [
        "gemini-flash-latest", "gemini-3-flash-preview", "gemini-3.6-flash", "gemini-3.8-flash", "gemini-2.5-flash"]


def test_list_models_keeps_text_generation_models(monkeypatch):
    page = {"models": [
        {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
    ]}
    monkeypatch.setattr(model_yoklama, "_get_json", lambda url, key: page)
    assert model_yoklama.list_models("anahtar") == ["gemini-3.8-flash"]


def test_chat_quota_words_are_recognized():
    assert model_yoklama.classify(429, '{"message": "Monthly token limit exceeded"}') == "aylık kota doldu"
    assert model_yoklama.classify(429, "Rate limit exceeded: free-models-per-day") == "günlük kota doldu"
    assert model_yoklama.classify(429, "Service tier capacity exceeded for this model.") == "dolu (kapasite)"


def test_mistral_candidates_prefer_coding_capable_models_that_exist():
    listed = ["mistral-small-latest", "devstral-small-latest", "mistral-medium-latest", "mistral-embed",
              "codestral-latest", "pixtral-large-latest"]
    assert model_yoklama.mistral_candidates(listed, limit=3) == [
        "mistral-medium-latest", "devstral-small-latest", "codestral-latest"]
    assert model_yoklama.mistral_candidates([], limit=2) == ["mistral-medium-latest", "devstral-medium-latest"]


def test_openrouter_candidates_are_the_router_and_free_coding_models():
    listed = ["qwen/qwen3-coder:free", "meta-llama/llama-4:free", "openai/gpt-5", "deepseek/deepseek-v4:free",
              "z-ai/glm-5-air:free"]
    assert model_yoklama.openrouter_candidates(listed, limit=3) == [
        "openrouter/free", "qwen/qwen3-coder:free", "deepseek/deepseek-v4:free"]
