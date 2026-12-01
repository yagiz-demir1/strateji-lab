"""ajan.py testleri. Çalıştırma: python -m pytest .github/ajan -q"""

import json
import textwrap

import ajan

BACKLOG = textwrap.dedent("""\
    # Görev listesi

    ## Faz 1 – Çekirdek

    ## [x] G-000: Yapılmış görev

    **Dokunulacak dosyalar:** `src/eski.py`

    ## [ ] G-001: Toplama fonksiyonu

    **Hedef:** İki sayıyı toplamak.

    **Bitme şartı (test):**
    - `add(2, 3)` → `5`

    **Dokunulacak dosyalar:** `src/pkg/add.py`, `tests/test_add.py`, `../disari.py`, `HEDEF.md`, `.github/workflows/x.yml`

    **Kapsam dışı:** Diğer işlemler.

    ## [ ] G-002: Sonraki görev

    **Dokunulacak dosyalar:** `src/pkg/sub.py`, `tests/test_sub.py`
    """)

TEST_FILE = "from pkg.add import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n"
GOOD_CODE = '"""Toplama."""\n\n\ndef add(a, b):\n    return a + b\n'
BAD_CODE = '"""Toplama."""\n\n\ndef add(a, b):\n    return a - b\n'


def make_repo(tmp_path):
    (tmp_path / "BACKLOG.md").write_text(BACKLOG, encoding="utf-8")
    (tmp_path / "ILERLEME.md").write_text("# İlerleme\n\n- 2026-11-27 · Kurulum · tamam\n", encoding="utf-8")
    (tmp_path / "KARARLAR.md").write_text("# Kararlar\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text("# Ajan talimatları\n", encoding="utf-8")
    (tmp_path / "HEDEF.md").write_text("# Hedef\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\npythonpath = ["src"]\ntestpaths = ["tests"]\n', encoding="utf-8")
    (tmp_path / "src" / "pkg").mkdir(parents=True)
    (tmp_path / "src" / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    return tmp_path


class FakeModel:
    """Sırayla hazır yanıtlar döndürür ve gelen istekleri saklar."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []
        self.usage = ajan.Usage()

    def __call__(self, prompt):
        self.prompts.append(prompt)
        self.usage.requests += 1
        return self.responses.pop(0)


def run_agent(root, model, draft=None):
    usage = getattr(model, "usage", ajan.Usage())
    return ajan.run(root, model, "test-model", "2026-11-28", usage, draft_loader=lambda _task_id: draft)


def files(*pairs):
    return [{"path": path, "content": content} for path, content in pairs]


# --- Görev ve yollar ---------------------------------------------------------


def test_find_task_returns_first_unchecked_task_section():
    task = ajan.find_task(BACKLOG)
    assert task.task_id == "G-001"
    assert task.title == "Toplama fonksiyonu"
    assert task.body.startswith("## [ ] G-001")
    assert "G-002" not in task.body
    assert "Kapsam dışı" in task.body


def test_find_task_returns_none_when_all_done():
    assert ajan.find_task("## [x] G-001: Bitti\n") is None


def test_allowed_files_drops_unsafe_and_protected_paths():
    task = ajan.find_task(BACKLOG)
    assert ajan.allowed_files(task.body) == ["src/pkg/add.py", "tests/test_add.py"]


def test_normalize_rejects_paths_outside_repo():
    assert ajan.normalize("./src/a.py") == "src/a.py"
    assert ajan.normalize("../a.py") is None
    assert ajan.normalize("/etc/passwd") is None
    assert ajan.normalize("src\\a.py") is None
    assert ajan.normalize("") is None


def test_mark_done_changes_only_given_task():
    result = ajan.mark_done(BACKLOG, "G-001")
    assert "## [x] G-001:" in result
    assert "## [ ] G-002:" in result


def test_is_test_file():
    assert ajan.is_test_file("tests/test_add.py")
    assert not ajan.is_test_file("tests/helpers.py")
    assert not ajan.is_test_file("tests/fixtures/test.csv")
    # 01.12 (G-089): JavaScript birim testleri de test dosyası; ekran kodu değil.
    assert ajan.is_test_file("tests/js/financials.test.mjs")
    assert not ajan.is_test_file("src/stratlab/web/static/js/financials.js")


def test_js_tests_run_through_their_python_runner():
    """pytest .mjs dosyasını çalıştıramaz; tests/js/*.test.mjs'yi tests/test_web_frontend.py çalıştırır."""
    assert ajan.pytest_targets(["tests/js/a.test.mjs", "tests/test_x.py", "tests/js/b.test.mjs"]) == [
        "tests/test_web_frontend.py", "tests/test_x.py"]
    assert ajan.pytest_targets([]) == []


# --- Model yanıtları ---------------------------------------------------------


def quota_body(quota_id, delay="55s"):
    return json.dumps({"error": {"code": 429, "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [{"quotaId": quota_id}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay},
    ]}})


def test_classify_quota_error_daily():
    daily, _ = ajan.classify_quota_error(quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier"))
    assert daily


def test_classify_quota_error_per_minute_with_delay():
    daily, delay = ajan.classify_quota_error(quota_body("GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "1.5s"))
    assert not daily
    assert delay == 1.5


def test_classify_quota_error_unreadable_body():
    assert ajan.classify_quota_error("<html>") == (False, 60.0)


def test_extract_text_skips_thoughts():
    data = {"candidates": [{"content": {"parts": [{"text": "düşünce", "thought": True}, {"text": "{\"a\": 1}"}]}}]}
    assert ajan.extract_text(data) == '{"a": 1}'


# --- Dosya yazma -------------------------------------------------------------


def test_file_writer_rejects_unlisted_paths_and_restores(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "var.py").write_text("eski\n", encoding="utf-8")
    writer = ajan.FileWriter(tmp_path, ["src/var.py", "src/yeni.py"])
    changed = writer.apply([
        {"path": "src/var.py", "content": "yeni"},
        {"path": "src/yeni.py", "content": "x"},
        {"path": "HEDEF.md", "content": "silindi"},
        {"path": "../disari.py", "content": "x"},
    ])
    assert changed == ["src/var.py", "src/yeni.py"]
    assert writer.rejected == ["HEDEF.md", "../disari.py"]
    assert not (tmp_path / "HEDEF.md").exists()
    writer.restore()
    assert (tmp_path / "src" / "var.py").read_text(encoding="utf-8") == "eski\n"
    assert not (tmp_path / "src" / "yeni.py").exists()


# --- Uçtan uca (sahte model, gerçek pytest) ------------------------------------


def test_run_success_updates_backlog_progress_and_writes_pr_files(tmp_path):
    root = make_repo(tmp_path)
    model = FakeModel([
        {"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""},
        {"files": files(("src/pkg/add.py", GOOD_CODE), ("HEDEF.md", "bozuldu")), "notes": "",
         "summary": "Toplama eklendi.", "progress_note": "Toplama eklendi", "decision": ""},
    ])
    result = run_agent(root, model)

    assert result.ok, result.message
    assert len(model.prompts) == 2
    assert "## [x] G-001:" in (root / "BACKLOG.md").read_text(encoding="utf-8")
    assert "## [ ] G-002:" in (root / "BACKLOG.md").read_text(encoding="utf-8")
    assert "2026-11-28 · G-001: Toplama fonksiyonu · Öneri açıldı" in (root / "ILERLEME.md").read_text(encoding="utf-8")
    assert (root / ".ajan" / "pr_baslik.txt").read_text(encoding="utf-8").strip() == "G-001: Toplama fonksiyonu"
    description = (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")
    assert "Toplama eklendi." in description
    assert "`HEDEF.md`" in description  # reddedilen yol açıklamada uyarı olarak görünür
    assert (root / "HEDEF.md").read_text(encoding="utf-8") == "# Hedef\n"
    assert (root / "tests" / "test_add.py").is_file()


def test_run_writes_tests_and_code_in_one_request(tmp_path):
    """Testler ve kod tek istekte gelir: önce sadece testler uygulanıp kodsuz başarısız oldukları görülür,
    sonra kod uygulanır (istek tasarrufu, 29.11)."""
    root = make_repo(tmp_path)
    model = FakeModel([
        {"files": files(("tests/test_add.py", TEST_FILE), ("src/pkg/add.py", GOOD_CODE)), "notes": "",
         "summary": "Toplama eklendi.", "progress_note": "Toplama eklendi"},
    ])
    result = run_agent(root, model)
    assert result.ok, result.message
    assert len(model.prompts) == 1
    assert "Bu adım: testler ve kod" in model.prompts[0]
    # Testler kod uygulanmadan önce çalıştırıldı ve başarısız oldu; yoksa bu uyarı olurdu.
    assert "Testler kod yazılmadan önce de geçti" not in " ".join(result.details)
    assert "src/pkg/add.py" not in " ".join(d for d in result.details if "yazılmayan" in d)


def test_run_one_request_warns_when_tests_pass_without_code(tmp_path):
    """Kod zaten varsa testler kodsuz da geçer; ajan bunu uyarı olarak yazar."""
    root = make_repo(tmp_path)
    (root / "src" / "pkg" / "add.py").write_text(GOOD_CODE, encoding="utf-8")
    model = FakeModel([{"files": files(("tests/test_add.py", TEST_FILE), ("src/pkg/add.py", GOOD_CODE)),
                        "notes": "", "summary": "ok"}])
    result = run_agent(root, model)
    assert result.ok
    assert "Testler kod yazılmadan önce de geçti" in " ".join(result.details)


def test_run_fixes_code_after_failure(tmp_path):
    root = make_repo(tmp_path)
    model = FakeModel([
        {"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""},
        {"files": files(("src/pkg/add.py", BAD_CODE)), "notes": "", "summary": "ilk"},
        {"files": files(("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "düzeltildi"},
    ])
    result = run_agent(root, model)
    assert result.ok
    assert len(model.prompts) == 3
    assert "Test çıktısı (başarısız)" in model.prompts[2]
    assert "düzeltildi" in (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")


def test_run_failure_saves_draft_and_writes_no_pr(tmp_path):
    root = make_repo(tmp_path)
    responses = [{"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""}]
    responses += [{"files": files(("src/pkg/add.py", BAD_CODE)), "notes": ""}] * (1 + ajan.MAX_FIXES)
    model = FakeModel(responses)
    result = run_agent(root, model)

    assert not result.ok
    assert "geçmedi" in result.message
    assert "Yarım kalan iş kaydedildi (1/3)" in result.message
    state = json.loads((root / ajan.DRAFT_STATE).read_text(encoding="utf-8"))
    assert state["task_id"] == "G-001"
    assert state["phase"] == "code"
    assert state["failed_runs"] == 1
    assert state["files"] == ["src/pkg/add.py", "tests/test_add.py"]
    assert not (root / ".ajan" / "pr_baslik.txt").exists()
    assert "## [ ] G-001:" in (root / "BACKLOG.md").read_text(encoding="utf-8")


def test_run_quota_exhausted_saves_draft_without_counting_failure(tmp_path):
    root = make_repo(tmp_path)

    def model(prompt):
        if "Bu adım: kod" in prompt:
            raise ajan.QuotaExhausted("Günlük istek kotası doldu.")
        return {"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""}

    result = run_agent(root, model)
    assert not result.ok
    assert "09:00" in result.message
    assert "kaldığı yerden devam" in result.message
    state = json.loads((root / ajan.DRAFT_STATE).read_text(encoding="utf-8"))
    assert state["phase"] == "tests"
    assert state["failed_runs"] == 0
    assert (root / "tests" / "test_add.py").is_file()


def test_quota_on_first_request_saves_nothing(tmp_path):
    root = make_repo(tmp_path)

    def model(prompt):
        raise ajan.QuotaExhausted("Günlük istek kotası doldu.")

    result = run_agent(root, model)
    assert not result.ok
    assert not (root / ajan.DRAFT_STATE).exists()


def draft_state(phase, failed_runs, file_map):
    return {"state": {"task_id": "G-001", "phase": phase, "failed_runs": failed_runs,
                      "files": sorted(file_map), "info": {"summary": "Toplama eklendi."}, "warnings": []},
            "files": file_map}


def test_resume_from_code_phase_goes_straight_to_fix(tmp_path):
    root = make_repo(tmp_path)
    draft = draft_state("code", 1, {"tests/test_add.py": TEST_FILE, "src/pkg/add.py": BAD_CODE})
    model = FakeModel([{"files": files(("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "İşaret düzeltildi."}])
    result = run_agent(root, model, draft)

    assert result.ok, result.message
    assert len(model.prompts) == 1
    assert "Bu adım: düzeltme" in model.prompts[0]
    description = (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")
    assert description.startswith("Toplama eklendi.")
    assert "taslak/G-001" in description


def test_resume_from_tests_phase_skips_test_step(tmp_path):
    root = make_repo(tmp_path)
    draft = draft_state("tests", 0, {"tests/test_add.py": TEST_FILE})
    model = FakeModel([{"files": files(("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "ok"}])
    result = run_agent(root, model, draft)

    assert result.ok, result.message
    assert len(model.prompts) == 1
    assert "Bu adım: kod" in model.prompts[0]
    assert "ModuleNotFoundError" in model.prompts[0] or "No module named" in model.prompts[0]


def test_stops_after_max_failed_runs_without_requests(tmp_path):
    root = make_repo(tmp_path)
    draft = draft_state("code", ajan.MAX_FAILED_RUNS, {"tests/test_add.py": TEST_FILE, "src/pkg/add.py": BAD_CODE})
    model = FakeModel([])
    result = run_agent(root, model, draft)

    assert not result.ok
    assert model.prompts == []
    assert "taslak/G-001" in result.message
    assert not (root / "src" / "pkg" / "add.py").exists()


def test_load_draft_reads_branch_from_origin(tmp_path):
    import subprocess

    def git(cwd, *args):
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", "-q", str(origin))
    work = tmp_path / "work"
    git(tmp_path, "clone", "-q", str(origin), str(work))
    git(work, "config", "user.email", "t@example.com")
    git(work, "config", "user.name", "t")
    (work / "README.md").write_text("x\n", encoding="utf-8")
    git(work, "add", "README.md")
    git(work, "commit", "-q", "-m", "ilk")
    git(work, "push", "-q", "origin", "HEAD:refs/heads/main")
    git(work, "checkout", "-q", "-b", "taslak/G-001")
    (work / "tests").mkdir()
    (work / "tests" / "test_add.py").write_text(TEST_FILE, encoding="utf-8")
    state = {"task_id": "G-001", "phase": "tests", "failed_runs": 0, "files": ["tests/test_add.py"]}
    (work / ajan.DRAFT_STATE).write_text(json.dumps(state), encoding="utf-8")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "taslak")
    git(work, "push", "-q", "origin", "taslak/G-001")

    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", "--branch", "main", str(origin), str(clone))
    draft = ajan.load_draft(clone, "G-001")
    assert draft["state"]["phase"] == "tests"
    assert draft["files"] == {"tests/test_add.py": TEST_FILE}
    assert ajan.load_draft(clone, "G-002") is None


def test_run_rejects_task_without_test_file(tmp_path):
    root = make_repo(tmp_path)
    (root / "BACKLOG.md").write_text("## [ ] G-009: Testsiz\n\n**Dokunulacak dosyalar:** `src/a.py`\n", encoding="utf-8")
    result = run_agent(root, FakeModel([]))
    assert not result.ok
    assert "test dosyası yok" in result.message


def test_run_records_decision(tmp_path):
    root = make_repo(tmp_path)
    model = FakeModel([
        {"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""},
        {"files": files(("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "ok",
         "decision": "Toplama için yerleşik + kullanıldı\n- **Neden:** basit."},
    ])
    assert run_agent(root, model).ok
    decisions = (root / "KARARLAR.md").read_text(encoding="utf-8")
    assert "## 2026-11-28 · Toplama için yerleşik + kullanıldı" in decisions
    assert "- **Neden:** basit." in decisions


def test_fix_step_does_not_overwrite_code_summary(tmp_path):
    root = make_repo(tmp_path)
    model = FakeModel([
        {"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""},
        {"files": files(("src/pkg/add.py", BAD_CODE)), "notes": "", "summary": "Toplama eklendi.",
         "progress_note": "Toplama eklendi"},
        {"files": files(("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "İşaret düzeltildi.",
         "progress_note": "İşaret düzeltildi"},
    ])
    assert run_agent(root, model).ok
    description = (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")
    assert description.startswith("Toplama eklendi.")
    assert "- Düzeltme 1: İşaret düzeltildi." in description
    assert "Toplama eklendi" in (root / "ILERLEME.md").read_text(encoding="utf-8")


def test_decision_without_reason_is_not_recorded(tmp_path):
    root = make_repo(tmp_path)
    model = FakeModel([
        {"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""},
        {"files": files(("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "ok",
         "decision": "Birlik sağlandı, testler yeşil dönecek."},
    ])
    result = run_agent(root, model)
    assert result.ok
    assert (root / "KARARLAR.md").read_text(encoding="utf-8") == "# Kararlar\n"
    assert "gerekçesiz" in " ".join(result.details)


def test_context_includes_rules_but_not_task_files_or_backlog(tmp_path):
    root = make_repo(tmp_path)
    (root / "src" / "pkg" / "add.py").write_text("ESKI_ICERIK\n", encoding="utf-8")
    context = ajan.build_context(root, exclude=["src/pkg/add.py"])
    assert "<<<DOSYA: AGENTS.md>>>" in context
    assert "<<<DOSYA: src/pkg/__init__.py>>>" in context
    assert "ESKI_ICERIK" not in context
    assert "<<<DOSYA: BACKLOG.md>>>" not in context


# --- Model istemcisi (sahte ağ) ------------------------------------------------


import io
import urllib.error


def ok_response(payload):
    body = {"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5}}
    return io.BytesIO(json.dumps(body).encode("utf-8"))


def http_error(code, body=""):
    return urllib.error.HTTPError("https://example.test", code, "hata", {}, io.BytesIO(body.encode("utf-8")))


def fake_network(monkeypatch, outcomes):
    """Her istekte sıradaki sonucu döndürür; istenen modelleri kaydeder."""
    seen = []

    def urlopen(request, timeout):
        seen.append(request.full_url.split("/models/")[1].split(":")[0])
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(ajan.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(ajan.time, "sleep", lambda seconds: None)
    return seen


def test_client_switches_to_fallback_after_two_server_errors(monkeypatch):
    seen = fake_network(monkeypatch, [http_error(503), TimeoutError("zaman aşımı"), ok_response({"files": [], "notes": "ok"})])
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0, fallback_model="yedek")
    assert client("istek") == {"files": [], "notes": "ok"}
    assert seen == ["ana", "ana", "yedek"]
    assert client.usage.models == ["yedek"]
    assert client.usage.model_label("ana") == "yedek"


def test_client_switches_to_fallback_when_daily_quota_is_exhausted(monkeypatch):
    daily = quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    seen = fake_network(monkeypatch, [http_error(429, daily), ok_response({"files": [], "notes": ""})])
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0, fallback_model="yedek")
    client("istek")
    assert seen == ["ana", "yedek"]


def test_client_raises_quota_exhausted_when_fallback_also_exhausted(monkeypatch):
    daily = quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    fake_network(monkeypatch, [http_error(429, daily), http_error(429, daily)])
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0, fallback_model="yedek")
    try:
        client("istek")
    except ajan.QuotaExhausted:
        pass
    else:
        raise AssertionError("QuotaExhausted bekleniyordu")


def test_client_raises_service_unavailable_after_repeated_server_errors(monkeypatch):
    fake_network(monkeypatch, [http_error(503)] * 6)
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0)
    try:
        client("istek")
    except ajan.ServiceUnavailable as err:
        assert "503" in str(err)
    else:
        raise AssertionError("ServiceUnavailable bekleniyordu")


def test_client_does_not_retry_client_errors(monkeypatch):
    seen = fake_network(monkeypatch, [http_error(400, "kötü istek")])
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0, fallback_model="yedek")
    try:
        client("istek")
    except ajan.ModelError as err:
        assert "HTTP 400" in str(err)
    assert seen == ["ana"]


def test_run_service_unavailable_does_not_count_as_failed_run(tmp_path):
    root = make_repo(tmp_path)

    def model(prompt):
        if "Bu adım: kod" in prompt:
            raise ajan.ServiceUnavailable("Google'ın sunucuları cevap vermedi. Sunucu hatası 503.")
        return {"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""}

    result = run_agent(root, model)
    assert not result.ok
    assert "kaldığı yerden devam" in result.message
    state = json.loads((root / ajan.DRAFT_STATE).read_text(encoding="utf-8"))
    assert state["failed_runs"] == 0
    assert state["phase"] == "tests"


def test_progress_line_names_the_model_that_answered(tmp_path):
    root = make_repo(tmp_path)
    model = FakeModel([
        {"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""},
        {"files": files(("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "ok"},
    ])
    model.usage.models = ["yedek-model"]
    assert run_agent(root, model).ok
    assert "(ajan: yedek-model, 2 istek)" in (root / "ILERLEME.md").read_text(encoding="utf-8")


def test_progress_note_repeating_the_line_is_dropped(tmp_path):
    root = make_repo(tmp_path)
    model = FakeModel([
        {"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""},
        {"files": files(("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "ok",
         "progress_note": "G-001: Toplama fonksiyonu · Öneri açıldı"},
    ])
    assert run_agent(root, model).ok
    last = (root / "ILERLEME.md").read_text(encoding="utf-8").splitlines()[-1]
    assert last.count("Toplama fonksiyonu") == 1


def test_client_walks_fallback_chain_in_order(monkeypatch):
    daily = quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    seen = fake_network(monkeypatch, [http_error(429, daily), http_error(404, "yok"), ok_response({"files": [], "notes": ""})])
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0, fallback_model="ikinci, ucuncu")
    client("istek")
    assert seen == ["ana", "ikinci", "ucuncu"]
    assert client.usage.models == ["ucuncu"]


def test_client_raises_when_model_not_found_and_no_fallback(monkeypatch):
    fake_network(monkeypatch, [http_error(404, "yok")])
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0)
    try:
        client("istek")
    except ajan.ModelError as err:
        assert "HTTP 404" in str(err)
    else:
        raise AssertionError("ModelError bekleniyordu")


# --- Açıklama tırnağı onarımı ------------------------------------------------

BROKEN = (
    '""12-1 momentum stratejisi (G-014).""\n'
    "\n"
    "def f(x):\n"
    '    ""Tek satır açıklama.""\n'
    "    return x\n"
    "\n"
    "def g():\n"
    '    ""Çok satırlı açıklama.\n'
    "\n"
    "    İkinci satır.\n"
    '    ""\n'
    "    return 1\n"
)


def test_repair_docstring_quotes_fixes_single_and_multiline():
    assert not ajan.compiles(BROKEN)
    fixed = ajan.repair_docstring_quotes(BROKEN)
    assert ajan.compiles(fixed)
    assert fixed.startswith('"""12-1 momentum stratejisi (G-014)."""')
    assert '    """Tek satır açıklama."""' in fixed
    assert '    """Çok satırlı açıklama.' in fixed


def test_repair_leaves_valid_code_untouched_by_writer(tmp_path):
    writer = ajan.FileWriter(tmp_path, ["a.py", "b.py"])
    valid = 'x = ""\nassert x == ""\n'
    writer.apply([{"path": "a.py", "content": valid}, {"path": "b.py", "content": BROKEN}])
    assert (tmp_path / "a.py").read_text(encoding="utf-8") == valid
    assert ajan.compiles((tmp_path / "b.py").read_text(encoding="utf-8"))
    assert writer.repaired == ["b.py"]


MIXED = (
    '""Bollinger kırılım stratejisi (G-015).\n'
    "\n"
    "Açıklamanın devamı.\n"
    '"""\n'
    "\n"
    "def f():\n"
    '    ""Tek satır, kapanışı doğru."""\n'
    "    return 1\n"
    "\n"
    "def g():\n"
    '    """Doğru açıklama.\n'
    "\n"
    '    ""İçerideki satır dokunulmaz.\n'
    '    """\n'
    "    return 2\n"
)


def test_repair_handles_mixed_two_and_three_quotes():
    assert not ajan.compiles(MIXED)
    fixed = ajan.repair_docstring_quotes(MIXED)
    assert ajan.compiles(fixed)
    assert fixed.startswith('"""Bollinger kırılım stratejisi (G-015).')
    assert '    """Tek satır, kapanışı doğru."""' in fixed
    assert '    ""İçerideki satır dokunulmaz.' in fixed


def test_context_shows_reports_package_but_not_root_reports(tmp_path):
    root = make_repo(tmp_path)
    (root / "src" / "pkg" / "reports").mkdir()
    (root / "src" / "pkg" / "reports" / "markdown.py").write_text("RAPOR_PAKETI = 1\n", encoding="utf-8")
    (root / "reports").mkdir()
    (root / "reports" / "THYAO.md").write_text("# çıktı\n", encoding="utf-8")
    files = ajan.list_repo_files(root)
    assert "src/pkg/reports/markdown.py" in files
    assert "reports/THYAO.md" not in files


def test_decision_title_drops_repeated_date(tmp_path):
    root = make_repo(tmp_path)
    model = FakeModel([
        {"files": files(("tests/test_add.py", TEST_FILE)), "notes": ""},
        {"files": files(("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "ok",
         "decision": "## 2026-11-28 · Toplama yöntemi\n- **Neden:** basit."},
    ])
    assert run_agent(root, model).ok
    decisions = (root / "KARARLAR.md").read_text(encoding="utf-8")
    assert "## 2026-11-28 · Toplama yöntemi" in decisions
    assert "2026-11-28 · 2026-11-28" not in decisions


def test_model_label_without_requests():
    """Taslaktan 0 istekle bitirilen işte varsayılan model adı yazılmaz."""
    usage = ajan.Usage()
    assert usage.model_label("gemini-flash-latest") == "model kullanılmadı"


def test_lost_turkish_chars_detects_ascii_conversion():
    """Türkçe karakterleri ASCII'ye çevrilmiş dosya yakalanır; küçük değişiklik ve yeni dosya yakalanmaz."""
    original = 'st.title("Strateji Laboratuvarı")\n# Varlık seçimi, işlem sayısı, çalıştır, göster\n'
    ascii_version = 'st.title("Strateji Laboratuvari")\n# Varlik secimi, islem sayisi, calistir, goster\n'
    assert ajan.lost_turkish_chars(original, ascii_version) is True
    assert ajan.lost_turkish_chars(original, original + "x = 1\n") is False
    assert ajan.lost_turkish_chars(None, ascii_version) is False


# ---------------------------------------------------------------------------
# Cursor yedeği ve satır sonu onarımı (2026-11-29)
# ---------------------------------------------------------------------------

import subprocess

import pytest


def fake_cursor(stdout="", returncode=0, stderr="", calls=None):
    """Cursor komut satırının yerine geçen sahte çalıştırıcı; çağrıları ve talimat dosyasını kaydeder."""

    def runner(cmd, cwd, env, capture_output, text, timeout):
        if calls is not None:
            calls.append({
                "cmd": cmd, "cwd": cwd, "env": env,
                "prompt": (ajan.Path(cwd) / ajan.CURSOR_PROMPT_FILE).read_text(encoding="utf-8"),
            })
        out = stdout(len(calls or [])) if callable(stdout) else stdout
        return subprocess.CompletedProcess(cmd, returncode, stdout=out, stderr=stderr)

    return runner


def cursor_envelope(result_text):
    return json.dumps({"type": "result", "is_error": False, "result": result_text}) + "\n"


def test_cursor_client_runs_read_only_in_empty_temp_dir_without_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "gizli-github")
    monkeypatch.setenv("GEMINI_API_KEY", "gizli-gemini")
    monkeypatch.chdir(tmp_path)
    calls = []
    reply = json.dumps({"files": [{"path": "src/pkg/add.py", "content": GOOD_CODE}], "notes": ""})
    usage = ajan.Usage()
    client = ajan.CursorClient("/bin/agent", "cursor-anahtar", usage, runner=fake_cursor(cursor_envelope(reply), calls=calls))
    parsed = client("GÖREV METNİ")
    assert parsed["files"][0]["path"] == "src/pkg/add.py"
    call = calls[0]
    assert call["cmd"][:2] == ["/bin/agent", "-p"]
    assert call["cmd"][call["cmd"].index("--mode") + 1] == "ask"
    assert call["cmd"][call["cmd"].index("--workspace") + 1] == call["cwd"]
    assert call["cmd"][call["cmd"].index("--output-format") + 1] == "json"
    assert "--trust" in call["cmd"]  # CI'da klasör güveni sorusu sorulamaz
    assert not ajan.Path(call["cwd"]).resolve().is_relative_to(tmp_path.resolve())
    assert "GH_TOKEN" not in call["env"] and "GEMINI_API_KEY" not in call["env"]
    assert call["env"]["CURSOR_API_KEY"] == "cursor-anahtar"
    assert "GÖREV METNİ" in call["prompt"] and "Yanıt biçimi" in call["prompt"]
    assert not ajan.Path(call["cwd"]).exists()  # geçici klasör silindi
    assert usage.requests == 1 and usage.model_label("x") == "cursor:varsayılan"


def test_cursor_client_passes_model_and_extra_args():
    calls = []
    reply = cursor_envelope(json.dumps({"files": [], "notes": ""}))
    client = ajan.CursorClient("agent", "k", ajan.Usage(), model="composer-2.5", extra_args="--trust --ek",
                               runner=fake_cursor(reply, calls=calls))
    client("x")
    cmd = calls[0]["cmd"]
    assert cmd[cmd.index("--model") + 1] == "composer-2.5"
    assert cmd.count("--trust") == 1  # CURSOR_EKSTRA'da da yazılmışsa iki kez gönderilmez
    assert cmd[-1] == "--ek"


def test_parse_json_reply_accepts_fenced_or_surrounded_json():
    assert ajan.parse_json_reply('```json\n{"files": [], "notes": "a"}\n```')["notes"] == "a"
    assert ajan.parse_json_reply('İşte yanıt: {"files": [], "notes": "b"} bitti')["notes"] == "b"
    with pytest.raises(ajan.ModelError):
        ajan.parse_json_reply("JSON yok")


def test_cursor_client_retries_once_on_invalid_json_then_fails():
    calls = []
    client = ajan.CursorClient("agent", "k", ajan.Usage(), runner=fake_cursor(cursor_envelope("düz metin"), calls=calls))
    with pytest.raises(ajan.ModelError):
        client("x")
    assert len(calls) == 2


def test_cursor_usage_limit_is_quota_exhausted():
    client = ajan.CursorClient("agent", "k", ajan.Usage(),
                               runner=fake_cursor(returncode=1, stderr="Error: You've hit your usage limit"))
    with pytest.raises(ajan.QuotaExhausted):
        client("x")


def test_cursor_other_error_is_model_error():
    client = ajan.CursorClient("agent", "k", ajan.Usage(), runner=fake_cursor(returncode=1, stderr="Invalid API key"))
    with pytest.raises(ajan.ModelError) as info:
        client("x")
    assert not isinstance(info.value, ajan.QuotaExhausted)


def test_cursor_timeout_is_service_unavailable():
    def runner(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, 1)

    with pytest.raises(ajan.ServiceUnavailable):
        ajan.CursorClient("agent", "k", ajan.Usage(), runner=runner)("x")


def test_model_chain_switches_to_cursor_after_gemini_quota():
    seen = []

    def gemini(prompt):
        seen.append("gemini")
        raise ajan.QuotaExhausted("Günlük istek kotası doldu.")

    def cursor(prompt):
        seen.append("cursor")
        return {"files": [], "notes": ""}

    chain = ajan.ModelChain(gemini, cursor, "cursor:varsayılan")
    chain("1")
    chain("2")
    assert seen == ["gemini", "cursor", "cursor"]


def test_model_chain_keeps_gemini_when_it_answers():
    chain = ajan.ModelChain(lambda p: {"from": "gemini"}, lambda p: {"from": "cursor"}, "cursor")
    assert chain("x") == {"from": "gemini"}


def test_find_cursor_cli_uses_known_names(tmp_path):
    binary = tmp_path / "cursor-agent"
    binary.write_text("#!/bin/sh\n", encoding="utf-8")
    binary.chmod(0o755)
    assert ajan.find_cursor_cli(path=str(tmp_path)) == str(binary)
    assert ajan.find_cursor_cli(path=str(tmp_path / "yok")) is None


def test_file_writer_repairs_escaped_newlines(tmp_path):
    broken = '"""Deney modülü."""\\n\\nfrom os import path\\n\\n__all__ = ["path"]\\n'
    writer = ajan.FileWriter(tmp_path, ["src/pkg/mod.py"])
    writer.apply([{"path": "src/pkg/mod.py", "content": broken}])
    written = (tmp_path / "src/pkg/mod.py").read_text(encoding="utf-8")
    assert ajan.compiles(written)
    assert written.startswith('"""Deney modülü."""\n\nfrom os import path')
    assert writer.repaired == ["src/pkg/mod.py"]


def test_escaped_newline_repair_leaves_normal_files_alone():
    normal = 'x = "a\\nb"\nprint(x)\nprint(1)\n'
    assert ajan.repair_escaped_newlines(normal) == normal


# ---------------------------------------------------------------------------
# Görev odaklı bağlam ve zayıf model kuralı (2026-11-29)
# ---------------------------------------------------------------------------


def make_context_repo(tmp_path):
    """Küçük bir stratlab benzeri depo: içe aktarma zinciri ve yeniden dışa aktaran bir paket."""
    files_ = {
        "AGENTS.md": "# Ajan\n",
        "HEDEF.md": "# Hedef\n",
        "DERSLER.md": "# Dersler\n",
        "KARARLAR.md": "# Kararlar\n\n" + "".join(f"## Karar {i}\n\n- metin {i}\n\n" for i in range(1, 16)),
        "ILERLEME.md": "# İlerleme\n",
        "src/stratlab/__init__.py": "",
        "src/stratlab/engine/__init__.py": "",
        "src/stratlab/engine/backtest.py": '"""Motor."""\n\n\ndef run_backtest(close, positions, cost_bps=0.0):\n    """Backtest yapar."""\n    return close\n',
        "src/stratlab/metrics/__init__.py": '"""Metrikler."""\n\nfrom stratlab.metrics.basic import sharpe\n',
        "src/stratlab/metrics/basic.py": '"""Temel metrikler."""\n\nTRADING_DAYS = 252\n\n\ndef sharpe(equity):\n    """Sharpe oranı."""\n    return 0.0\n',
        "src/stratlab/ui/__init__.py": "",
        "src/stratlab/ui/logic.py": '"""Arayüz mantığı."""\n\n\ndef run_selected(ticker, strategy):\n    """Seçileni çalıştırır."""\n    return {}\n',
        "src/stratlab/big.py": '"""Büyük modül."""\n\n' + "# uzun açıklama\n" * 400 + '\nclass Engine:\n    """Motor sınıfı."""\n\n    def run(self, x: int) -> int:\n        return x\n',
        "src/stratlab/new.py": "from stratlab.engine.backtest import run_backtest\nfrom stratlab.metrics import sharpe\n",
        "tests/conftest.py": "# ortak test ayarları\n",
        "tests/helpers.py": "# yardımcılar\n",
        "tests/test_new.py": "from stratlab.new import run_backtest\n",
    }
    for rel, text in files_.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


def test_recent_decisions_keeps_last_full_and_older_titles():
    text = "# Kararlar\n\n" + "".join(f"## Karar {i}\n\n- metin {i}\n\n" for i in range(1, 16))
    short = ajan.recent_decisions(text, keep=3)
    assert "- metin 15" in short and "- metin 13" in short
    assert "- metin 12" not in short
    assert "## Karar 1\n" in short  # eski kararın başlığı kalır


def test_imported_files_resolves_modules_and_packages(tmp_path):
    root = make_context_repo(tmp_path)
    files_ = set(ajan.list_repo_files(root))
    found = ajan.imported_files((root / "src/stratlab/new.py").read_text(encoding="utf-8"), files_)
    assert found == ["src/stratlab/engine/backtest.py", "src/stratlab/metrics/__init__.py"]


def test_module_summary_lists_signatures_docs_and_constants():
    text = '"""Temel metrikler."""\n\nTRADING_DAYS = 252\n\n\ndef sharpe(equity, risk_free: float = 0.0) -> float:\n    """Sharpe oranı."""\n'
    summary, names = ajan.module_summary("src/m.py", text)
    assert "src/m.py:  # Temel metrikler." in summary
    assert "def sharpe(equity, risk_free: float=0.0) -> float  # Sharpe oranı." in summary
    assert "TRADING_DAYS = 252" in summary
    assert names == ["TRADING_DAYS", "sharpe"]


def test_related_files_follow_mentions_imports_and_reexports(tmp_path):
    root = make_context_repo(tmp_path)
    all_files = ajan.list_repo_files(root)
    symbols = {"run_selected": ["src/stratlab/ui/logic.py"]}
    body = "`run_selected` kullanılır; ayrıca `stratlab.big` modülüne bak."
    related = ajan.related_files(root, body, ["src/stratlab/new.py", "tests/test_new.py"], all_files, symbols)
    assert "src/stratlab/ui/logic.py" in related  # fonksiyon adıyla
    assert "src/stratlab/big.py" in related  # modül adıyla
    assert "src/stratlab/engine/backtest.py" in related  # görev dosyasının içe aktardığı
    assert "src/stratlab/metrics/basic.py" in related  # paket __init__'inin yeniden dışa aktardığı
    assert "tests/conftest.py" in related and "tests/helpers.py" in related
    assert "src/stratlab/new.py" not in related  # görev dosyaları ayrıca gönderilir


def test_context_puts_related_files_first_and_maps_the_rest(tmp_path, monkeypatch):
    root = make_context_repo(tmp_path)
    monkeypatch.setattr(ajan, "CONTEXT_LIMIT", 4000)  # ilgili dosyalar ve harita sığar, büyük modül sığmaz
    context = ajan.build_context(root, exclude=["src/stratlab/new.py", "tests/test_new.py"], task_body="")
    related_part = context.split("## Depo haritası")[0]
    assert "<<<DOSYA: src/stratlab/engine/backtest.py>>>" in related_part
    assert "## Depo haritası" in context
    assert "class Engine  # Motor sınıfı." in context and "def run(self, x: int) -> int" in context
    assert "<<<DOSYA: src/stratlab/big.py>>>" not in context  # yer yok; imzası haritada
    assert "- metin 15" in context and "- metin 1\n" not in context  # KARARLAR kısaltıldı


def test_strong_fallbacks_drop_weak_models_unless_allowed():
    chain = "gemini-3-flash-preview,gemini-flash-lite-latest"
    assert ajan.strong_fallbacks(chain, allow_weak=False) == "gemini-3-flash-preview"
    assert ajan.strong_fallbacks(chain, allow_weak=True) == chain


# --- Testler depoya iz bırakmamalı (Claude, 29.11; 01.12'den beri tek çalıştırma + iz denetimi) ---


def test_run_full_tests_catches_test_that_leaves_files_in_the_repo(tmp_path):
    """Depoya iz bırakan test (ikinci çalışmada bozulacak olan) yakalanır ve neden açıklanır."""
    (tmp_path / "test_iz.py").write_text(
        "from pathlib import Path\n"
        "def test_iz():\n"
        "    iz = Path(__file__).parent / 'iz.txt'\n"
        "    assert not iz.exists()\n"
        "    iz.write_text('x')\n",
        encoding="utf-8",
    )
    passed, output = ajan.run_full_tests(tmp_path)
    assert not passed
    assert "iz.txt" in output and "tmp_path" in output


def test_run_full_tests_catches_changed_and_deleted_repo_files(tmp_path):
    (tmp_path / "veri.txt").write_text("eski", encoding="utf-8")
    (tmp_path / "sil.txt").write_text("x", encoding="utf-8")
    (tmp_path / "test_degistir.py").write_text(
        "from pathlib import Path\n"
        "def test_degistir():\n"
        "    kok = Path(__file__).parent\n"
        "    (kok / 'veri.txt').write_text('yeni uzun metin')\n"
        "    (kok / 'sil.txt').unlink()\n",
        encoding="utf-8",
    )
    passed, output = ajan.run_full_tests(tmp_path)
    assert not passed and "veri.txt" in output and "sil.txt" in output


def test_run_full_tests_passes_clean_tests_with_a_single_run(tmp_path, monkeypatch):
    (tmp_path / "test_temiz.py").write_text("def test_temiz(tmp_path):\n    (tmp_path / 'a').write_text('x')\n",
                                            encoding="utf-8")
    calls = []
    real = ajan.run_pytest
    monkeypatch.setattr(ajan, "run_pytest", lambda root, paths=None: calls.append(root) or real(root, paths))
    passed, _ = ajan.run_full_tests(tmp_path)
    assert passed
    assert len(calls) == 1  # testler bir kez çalışır (önceden iki kez)


def test_repo_state_skips_caches(tmp_path):
    for rel in ("a.py", "__pycache__/a.pyc", ".pytest_cache/v", ".git/HEAD", ".ajan/x.json", "alt/b.txt"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x", encoding="utf-8")
    assert set(ajan.repo_state(tmp_path)) == {"a.py", "alt/b.txt"}


# --- OpenRouter yedeği (Claude, 29.11) ---


def openrouter_response(content, model="nvidia/nemotron:free"):
    body = {"model": model, "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20}}
    return io.BytesIO(json.dumps(body).encode("utf-8"))


def fake_openrouter(monkeypatch, outcomes):
    seen = []

    def urlopen(request, timeout):
        seen.append({"url": request.full_url, "headers": dict(request.header_items()),
                     "body": json.loads(request.data.decode("utf-8"))})
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(ajan.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(ajan.time, "sleep", lambda seconds: None)
    return seen


def test_openrouter_client_parses_fenced_json_and_counts_usage(monkeypatch):
    reply = '```json\n{"files": [], "notes": "tamam"}\n```'
    seen = fake_openrouter(monkeypatch, [openrouter_response(reply)])
    usage = ajan.Usage()
    client = ajan.OpenRouterClient("or-anahtar", usage)
    assert client("GÖREV") == {"files": [], "notes": "tamam"}
    assert seen[0]["url"] == ajan.OPENROUTER_URL
    assert seen[0]["headers"]["Authorization"] == "Bearer or-anahtar"
    assert seen[0]["body"]["model"] == "openrouter/free"
    assert "GÖREV" in seen[0]["body"]["messages"][1]["content"]
    assert "Yanıt biçimi" in seen[0]["body"]["messages"][1]["content"]
    assert usage.requests == 1 and usage.prompt_tokens == 100 and usage.output_tokens == 20
    assert usage.models == ["openrouter:nvidia/nemotron:free"]  # yönlendiricinin seçtiği model


def test_openrouter_daily_limit_and_no_credit_are_quota(monkeypatch):
    fake_openrouter(monkeypatch, [http_error(429, '{"error": {"message": "Rate limit exceeded: free-models-per-day"}}')])
    with pytest.raises(ajan.QuotaExhausted):
        ajan.OpenRouterClient("k", ajan.Usage())("x")
    fake_openrouter(monkeypatch, [http_error(402, '{"error": {"message": "Insufficient credits"}}')])
    with pytest.raises(ajan.QuotaExhausted):
        ajan.OpenRouterClient("k", ajan.Usage())("x")


def test_openrouter_waits_on_minute_limit_and_retries_bad_json(monkeypatch):
    outcomes = [http_error(429, '{"error": {"message": "Rate limit exceeded: free-models-per-min"}}'),
                openrouter_response("bu JSON değil"),
                openrouter_response('{"files": [], "notes": "ok"}')]
    seen = fake_openrouter(monkeypatch, outcomes)
    assert ajan.OpenRouterClient("k", ajan.Usage())("x")["notes"] == "ok"
    assert len(seen) == 3


def test_openrouter_server_errors_raise_service_unavailable(monkeypatch):
    fake_openrouter(monkeypatch, [http_error(502), http_error(503), TimeoutError("zaman aşımı")])
    with pytest.raises(ajan.ServiceUnavailable):
        ajan.OpenRouterClient("k", ajan.Usage())("x")


def test_openrouter_bad_key_is_model_error(monkeypatch):
    fake_openrouter(monkeypatch, [http_error(401, '{"error": {"message": "No auth credentials found"}}')])
    with pytest.raises(ajan.ModelError) as info:
        ajan.OpenRouterClient("k", ajan.Usage())("x")
    assert not isinstance(info.value, (ajan.QuotaExhausted, ajan.ServiceUnavailable))


def test_chain_goes_gemini_then_cursor_then_openrouter():
    def gemini(prompt):
        raise ajan.QuotaExhausted("gemini bitti")

    def cursor(prompt):
        raise ajan.QuotaExhausted("cursor bitti")

    chain = ajan.ModelChain(ajan.ModelChain(gemini, cursor, "cursor"), lambda p: {"from": "openrouter"}, "openrouter")
    assert chain("x") == {"from": "openrouter"}
    assert chain("y") == {"from": "openrouter"}


@pytest.mark.parametrize(
    ("model", "yedek", "expected"),
    [("openrouter", "", "OpenRouterClient"), ("", "evet", "ModelChain"), ("", "", "GeminiClient")],
)
def test_main_wires_openrouter(monkeypatch, model, yedek, expected):
    monkeypatch.setenv("AJAN_SON_YEDEK", "yok")  # son yedek Gemini modeli bu testte kapalı
    captured = {}

    def fake_run(root, model_call, model_name, today, usage, **kwargs):
        captured["call"] = model_call
        return ajan.Result(True, "tamam")

    monkeypatch.setattr(ajan, "run", fake_run)
    monkeypatch.setattr(ajan, "report", lambda *a, **k: None)
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.delenv("CURSOR_API_KEY", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "o")
    monkeypatch.setenv("GEMINI_MODEL", model)
    monkeypatch.setenv("AJAN_OPENROUTER_YEDEK", yedek)
    assert ajan.main() == 0
    assert type(captured["call"]).__name__ == expected



# --- Verimlilik: otomatik kontroller ve son yedek (Claude, 29.11) ---


def test_repair_dotless_i_fixes_only_words_known_with_i():
    vocab = {"değişiklik", "değil", "kısa", "çalıştır"}
    text = "Bu değışıklık değıl; kısa ve çalıştır aynı kalır, yeni kelime kıyı da."
    fixed_text, fixed = ajan.repair_dotless_i(text, vocab)
    assert fixed_text == "Bu değişiklik değil; kısa ve çalıştır aynı kalır, yeni kelime kıyı da."
    assert fixed == ["değışıklık → değişiklik", "değıl → değil"]
    # ASCII hâli bir değişken adı olabilir: gerçek Türkçe kelime ASCII'ye çevrilmez.
    assert ajan.repair_dotless_i("kayıtlı satır", {"kayitli"}) == ("kayıtlı satır", [])


def test_repair_split_words_fixes_g069_corruptions():
    """01.12 (G-069): model kelimeleri "ğ"/"ş"den sonra böldü, "ü" yerine "ñ" ve "&#252;" yazdı."""
    vocab = {"başarısız", "çalışamayan", "kapanışına", "çalıştığını", "giriş", "ve", "çıkış", "il"}
    text = ("Formñlle değ il; doğ rular, baş arısız, çalış amayan, kapanış ına, çalış tığ ını. "
            "Geleceğ e bakma. Form&#252;l &amp; giriş ve çıkış aynı kalır.")
    fixed_text, fixed = ajan.repair_split_words(text, vocab)
    assert fixed_text == ("Formülle değil; doğrular, başarısız, çalışamayan, kapanışına, çalıştığını. "
                          "Geleceğe bakma. Formül &amp; giriş ve çıkış aynı kalır.")
    assert "değ il → değil" in fixed and "Formñlle → Formülle" in fixed


def test_repair_split_words_keeps_real_words_and_existing_enye():
    vocab = {"dağ", "yolu", "iş", "planı"}
    text = "dağ yolu ve iş planı; giriş in sonu"
    assert ajan.repair_split_words(text, vocab) == (text, [])
    # Depoda "ñ" geçiyorsa (ör. İspanyolca bir ad) dokunulmaz.
    assert ajan.repair_split_words("España", {"España"}) == ("España", [])


def test_run_repairs_corrupted_turkish_and_reports_it(tmp_path):
    root = make_repo(tmp_path)
    (root / "README.md").write_text("Dosyanın adı değiştirilir.\n", encoding="utf-8")
    corrupted = ('"""Toplama; dosyanın adı değıştirilir, değ il, form&#252;l."""\n\n\n'
                 'def add(a, b):\n    return a + b\n')
    model = FakeModel([{"files": files(("tests/test_add.py", TEST_FILE), ("src/pkg/add.py", corrupted)),
                        "notes": "", "summary": "ok"}])
    result = run_agent(root, model)
    assert result.ok, result.message
    text = (root / "src" / "pkg" / "add.py").read_text(encoding="utf-8")
    assert "değiştirilir, değil, formül" in text
    assert "otomatik düzeltildi" in " ".join(result.details)


def test_removed_comments_detects_deleted_comment_lines():
    original = "# açıklama bir\nx = 1  # satır içi\n# açıklama iki\n# açıklama üç\ny = 2\n"
    assert ajan.removed_comments(original, "x = 1\ny = 2\n") == ["# açıklama bir", "# açıklama iki", "# açıklama üç"]
    assert ajan.removed_comments(None, "x = 1\n") == []


def test_run_warns_when_many_comments_are_removed(tmp_path):
    root = make_repo(tmp_path)
    original = ('"""Toplama."""\n\n# Bu fonksiyon iki sayıyı toplar.\n# Negatif sayılar da olur.\n'
                '# Ondalıklı sayılar da olur.\n\n\ndef add(a, b):\n    return a - b\n')
    (root / "src" / "pkg" / "add.py").write_text(original, encoding="utf-8")
    model = FakeModel([{"files": files(("tests/test_add.py", TEST_FILE), ("src/pkg/add.py", GOOD_CODE)),
                        "notes": "", "summary": "ok"}])
    result = run_agent(root, model)
    assert result.ok, result.message
    # 01.12'den beri silinen açıklamalar yerine konur (restore_deleted_comments); uyarı bunu söyler.
    text = (root / "src" / "pkg" / "add.py").read_text(encoding="utf-8")
    assert "# Negatif sayılar da olur." in text and "return a + b" in text
    assert "Silinen açıklama ve boş satırlar yerine kondu: `src/pkg/add.py`" in " ".join(result.details)


def test_ruff_findings_uses_runner_and_filters_lines(tmp_path):
    (tmp_path / "a.py").write_text("import os\n", encoding="utf-8")

    def runner(cmd, cwd, capture_output, text, timeout):
        assert cmd[:2] == ["ruff", "check"] and "a.py" in cmd
        return subprocess.CompletedProcess(cmd, 1, stdout="a.py:1:8: F401 `os` imported but unused\nFound 1 error.\n")

    assert ajan.ruff_findings(tmp_path, ["a.py", "README.md"], runner=runner) == ["a.py:1:8: F401 `os` imported but unused"]
    assert ajan.ruff_findings(tmp_path, ["README.md"], runner=runner) == []


def test_main_adds_last_resort_gemini_model_by_default(monkeypatch):
    captured = {}

    def fake_run(root, model_call, model_name, today, usage, **kwargs):
        captured["call"] = model_call
        return ajan.Result(True, "tamam")

    monkeypatch.setattr(ajan, "run", fake_run)
    monkeypatch.setattr(ajan, "report", lambda *a, **k: None)
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.delenv("CURSOR_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("AJAN_SON_YEDEK", raising=False)
    monkeypatch.setenv("GEMINI_MODEL", "")
    assert ajan.main() == 0
    chain = captured["call"]
    assert type(chain).__name__ == "ModelChain"
    assert chain.fallback.model == "gemini-3.6-flash"
    assert chain.fallback.usage is chain.primary.usage  # istekler tek sayaçta toplanır


# --- İki açık öneri: bağımsız görev seçimi (Claude, 29.11) ---

PARALLEL_BACKLOG = textwrap.dedent("""\
    ## [x] G-010: Bitmiş

    **Dokunulacak dosyalar:** `src/pkg/old.py`, `tests/test_old.py`

    ## [ ] G-011: Açık önerisi olan

    **Dokunulacak dosyalar:** `src/pkg/a.py`, `tests/test_a.py`

    ## [ ] G-012: G-011'e bağlı

    Önce G-010 ve G-011 bitmeli.

    **Dokunulacak dosyalar:** `src/pkg/b.py`, `tests/test_b.py`

    ## [ ] G-013: Aynı dosyaya dokunan

    **Dokunulacak dosyalar:** `src/pkg/a.py`, `tests/test_c.py`

    ## [ ] G-014: Bağımsız

    Önce G-010 bitmeli.

    **Dokunulacak dosyalar:** `src/pkg/d.py`, `tests/test_d.py`, `ILERLEME.md`
    """)


def test_task_dependencies_reads_comma_and_ve():
    assert ajan.task_dependencies("Önce G-063, G-064 ve G-065 bitmeli.") == ["G-063", "G-064", "G-065"]
    assert ajan.task_dependencies("Bağımlılık yok.") == []


def test_find_task_without_open_prs_takes_top_task():
    assert ajan.find_task(PARALLEL_BACKLOG).task_id == "G-011"


def test_find_task_skips_open_dependent_and_overlapping_tasks():
    # G-011 açık; G-012 ona bağlı; G-013 aynı kod dosyasına dokunuyor; G-014 bağımsız (ortak not dosyası engel değil).
    assert ajan.find_task(PARALLEL_BACKLOG, {"G-011"}).task_id == "G-014"
    assert ajan.find_task(PARALLEL_BACKLOG, {"G-011", "G-014"}) is None


CLAUDE_BACKLOG = """# Görevler

## [ ] G-021: Claude'un görevi

**Yapan:** Claude (güncel kaynaktan veri gerekiyor)

**Dokunulacak dosyalar:** `veri/semboller.csv`

## [ ] G-022: Ajanın görevi

**Dokunulacak dosyalar:** `src/pkg/b.py`
"""


def test_find_task_skips_tasks_done_by_claude():
    # "Yapan: Claude" görevleri Claude yapar (ör. güncel kaynaktan veri); ajan sıradakini alır.
    assert ajan.find_task(CLAUDE_BACKLOG).task_id == "G-022"
    assert ajan.find_task(CLAUDE_BACKLOG.replace("## [ ] G-022", "## [x] G-022")) is None


def test_run_reports_waiting_when_no_independent_task(tmp_path):
    root = make_repo(tmp_path)
    (root / "BACKLOG.md").write_text(PARALLEL_BACKLOG, encoding="utf-8")
    result = ajan.run(root, FakeModel([]), "test-model", "2026-11-29", ajan.Usage(), draft_loader=lambda _t: None,
                      busy={"G-011", "G-014"})
    assert not result.ok
    assert "birleştirme bekleniyor" in result.message


def test_select_only_prints_next_task(tmp_path, monkeypatch, capsys):
    (tmp_path / "BACKLOG.md").write_text(PARALLEL_BACKLOG, encoding="utf-8")
    monkeypatch.setenv("AJAN_ACIK_GOREVLER", "G-011")
    assert ajan.select_only(tmp_path) == 0
    assert capsys.readouterr().out.strip() == "G-014"
    monkeypatch.setenv("AJAN_ACIK_GOREVLER", "G-011, G-014")
    assert ajan.select_only(tmp_path) == 3


def test_acceptance_tests_are_never_writable():
    """tests/kabul/ altındaki kabul testlerini ajan değiştiremez (görev listesinde yazsa bile)."""
    body = "**Dokunulacak dosyalar:** `src/pkg/a.py`, `tests/test_a.py`, `tests/kabul/test_kabul_g001.py`"
    assert ajan.allowed_files(body) == ["src/pkg/a.py", "tests/test_a.py"]


def test_clean_model_text_cuts_repetition_loops_and_long_text():
    """G-064 (29.11): 3.6 Flash test_change_reason alanına binlerce kez "properly cleanly" yazdı."""
    normal = "Testte seri adı eklendi ve parametresiz göstergeler için pencere eklenmesi engellendi."
    assert ajan.clean_model_text(normal, 800) == normal
    looped = normal + " Test zayıflatılmadı. " + "properly cleanly " * 500
    cleaned = ajan.clean_model_text(looped, 800)
    assert cleaned.startswith(normal) and "tekrar ettiği için kesildi" in cleaned
    assert cleaned.count("properly") < 10
    assert ajan.clean_model_text("a" * 1000, 100).endswith("(kısaltıldı)")


def test_merge_info_cleans_fields():
    info = {}
    ajan.merge_info(info, {"summary": "Özet. " + "tamam güzel " * 300, "notes": "x" * 5000})
    assert "tekrar ettiği için kesildi" in info["summary"]
    assert len(info["notes"]) < 1600


# --- Silinen testler öneriyi durdurur (Claude, 29.11) ---

TWO_TESTS = ("from pkg.add import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n\n\n"
             "def test_add_zero():\n    assert add(0, 0) == 0\n    assert add(1, 0) == 1\n")


def test_removed_tests_finds_deleted_and_weakened_tests():
    weaker = "def test_add():\n    assert True\n\n\ndef test_add_zero():\n    assert add(0, 0) == 0\n"
    removed, weakened = ajan.removed_tests(TWO_TESTS, "def test_add():\n    assert add(2, 3) == 5\n")
    assert removed == ["test_add_zero"] and weakened == []
    removed, weakened = ajan.removed_tests(TWO_TESTS, weaker)
    assert removed == [] and weakened == ["test_add_zero (2 → 1 kontrol)"]
    assert ajan.removed_tests(None, "x") == ([], [])
    cls = "class TestA:\n    def test_x(self):\n        with pytest.raises(ValueError):\n            f()\n"
    assert ajan.removed_tests(cls, "class TestA:\n    pass\n")[0] == ["TestA.test_x"]


def test_run_sends_deleted_tests_back_to_fix_step(tmp_path):
    root = make_repo(tmp_path)
    (root / "tests" / "test_add.py").write_text(TWO_TESTS, encoding="utf-8")
    only_one = "from pkg.add import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n"
    model = FakeModel([
        {"files": files(("tests/test_add.py", only_one), ("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "ok"},
        {"files": files(("tests/test_add.py", TWO_TESTS)), "notes": "", "test_change_reason": "geri kondu"},
    ])
    result = run_agent(root, model)
    assert result.ok, result.message
    assert len(model.prompts) == 2
    assert "var olan testler silinmiş" in model.prompts[1] and "test_add_zero" in model.prompts[1]


def test_run_fails_when_deleted_tests_are_never_restored(tmp_path):
    root = make_repo(tmp_path)
    (root / "tests" / "test_add.py").write_text(TWO_TESTS, encoding="utf-8")
    only_one = "from pkg.add import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n"
    first = {"files": files(("tests/test_add.py", only_one), ("src/pkg/add.py", GOOD_CODE)), "notes": "", "summary": "ok"}
    again = {"files": files(("tests/test_add.py", only_one)), "notes": ""}
    model = FakeModel([first] + [again] * ajan.MAX_FIXES)
    result = run_agent(root, model)
    assert not result.ok
    assert "silinmiş" in result.message


def test_run_warns_when_a_test_loses_checks(tmp_path):
    root = make_repo(tmp_path)
    (root / "tests" / "test_add.py").write_text(TWO_TESTS, encoding="utf-8")
    weaker = ("from pkg.add import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n\n\n"
              "def test_add_zero():\n    assert add(0, 0) == 0\n")
    model = FakeModel([{"files": files(("tests/test_add.py", weaker), ("src/pkg/add.py", GOOD_CODE)),
                        "notes": "", "summary": "ok"}])
    result = run_agent(root, model)
    assert result.ok, result.message
    assert "kontrol sayısı azalan testler" in " ".join(result.details)



# --- G-079: arayüz görevlerinde ekran görüntüsü ve görsel kontrol --------------------------------------

UI_BACKLOG = textwrap.dedent("""\
    # Görevler

    ## [ ] G-010: Göstergeler menüsü

    **Hedef:** Göstergeler menüsü.

    **Dokunulacak dosyalar:** `src/stratlab/web/static/js/menu.js`, `tests/test_menu.py`
    """)
MENU_TEST = ('"""Menü testi."""\n\nfrom pathlib import Path\n\n\ndef test_menu():\n'
             '    path = Path(__file__).resolve().parents[1] / "src/stratlab/web/static/js/menu.js"\n'
             '    assert "export" in path.read_text(encoding="utf-8")\n')
MENU_JS = "export const MENU = ['RSI'];\n"
MENU_JS_FIXED = "export const MENU = ['RSI', 'SMA'];\n"
SCREENSHOT = b"\x89PNG ekran"
REFERENCE = b"\x89PNG taslak"


def make_ui_repo(tmp_path, monkeypatch, screenshot_ok=True):
    root = make_repo(tmp_path)
    (root / "BACKLOG.md").write_text(UI_BACKLOG, encoding="utf-8")
    (root / "tests" / "tarayici" / "referans").mkdir(parents=True)
    (root / "tests" / "tarayici" / "referans" / "grafik_ve_atolye.png").write_bytes(REFERENCE)
    shots = []

    def take_screenshot(repo_root):
        shots.append(repo_root)
        if not screenshot_ok:
            return None, "Chrome açılamadı"
        out = repo_root / ".ajan" / "ekran"
        out.mkdir(parents=True, exist_ok=True)
        (out / "ana.png").write_bytes(SCREENSHOT)
        return out / "ana.png", ""

    monkeypatch.setattr(ajan, "take_screenshot", take_screenshot)
    return root, shots


class FakeReviewer:
    def __init__(self, outcome):
        self.outcome = outcome
        self.calls = []

    def __call__(self, prompt, images):
        self.calls.append((prompt, images))
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def run_ui_agent(root, model, reviewer):
    return ajan.run(root, model, "test-model", "2026-11-30", model.usage, draft_loader=lambda _task_id: None,
                    visual_review=reviewer)


def first_ui_reply():
    return {"files": files(("tests/test_menu.py", MENU_TEST), ("src/stratlab/web/static/js/menu.js", MENU_JS)),
            "notes": "", "summary": "Menü eklendi."}


def test_ui_task_screenshot_is_reviewed_and_reported(tmp_path, monkeypatch):
    root, shots = make_ui_repo(tmp_path, monkeypatch)
    model = FakeModel([first_ui_reply()])
    reviewer = FakeReviewer({"ok": True, "problems": []})
    result = run_ui_agent(root, model, reviewer)

    assert result.ok, result.message
    assert len(shots) == 1 and len(reviewer.calls) == 1
    prompt, images = reviewer.calls[0]
    assert images == [SCREENSHOT, REFERENCE]  # önce yeni ekran, sonra onaylı taslak
    assert "G-010" in prompt and "Göstergeler menüsü" in prompt
    description = (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")
    assert "## Görsel kontrol" in description
    assert "sorun bulmadı" in description
    assert len(model.prompts) == 1  # sorun yoksa düzeltme isteği yok


def test_visual_problems_trigger_one_fix_round(tmp_path, monkeypatch):
    root, shots = make_ui_repo(tmp_path, monkeypatch)
    model = FakeModel([first_ui_reply(),
                       {"files": files(("src/stratlab/web/static/js/menu.js", MENU_JS_FIXED)),
                        "notes": "SMA eklendi."}])
    reviewer = FakeReviewer({"ok": False, "problems": ["Menüde SMA yok.", "  "]})
    result = run_ui_agent(root, model, reviewer)

    assert result.ok, result.message
    assert len(model.prompts) == 2 and "Menüde SMA yok." in model.prompts[1]
    assert (root / "src/stratlab/web/static/js/menu.js").read_text(encoding="utf-8") == MENU_JS_FIXED
    assert len(shots) == 2  # düzeltmeden sonra yeni ekran görüntüsü
    description = (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")
    assert "Menüde SMA yok." in description and "düzeltme turu" in description
    assert len(reviewer.calls) == 1  # ikinci kontrol yok (istek tasarrufu)


def test_visual_fix_that_breaks_tests_is_reverted(tmp_path, monkeypatch):
    root, _ = make_ui_repo(tmp_path, monkeypatch)
    model = FakeModel([first_ui_reply(),
                       {"files": files(("src/stratlab/web/static/js/menu.js", "const MENU = [];\n")), "notes": ""}])
    result = run_ui_agent(root, model, FakeReviewer({"ok": False, "problems": ["Menü boş görünüyor."]}))

    assert result.ok, result.message
    assert (root / "src/stratlab/web/static/js/menu.js").read_text(encoding="utf-8") == MENU_JS
    description = (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")
    assert "geri alındı" in description


def test_visual_review_is_skipped_when_quota_is_exhausted(tmp_path, monkeypatch):
    root, _ = make_ui_repo(tmp_path, monkeypatch)
    model = FakeModel([first_ui_reply()])
    result = run_ui_agent(root, model, FakeReviewer(ajan.QuotaExhausted("Günlük istek kotası doldu.")))

    assert result.ok, result.message
    assert len(model.prompts) == 1
    description = (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")
    assert "## Görsel kontrol" in description and "yapılamadı" in description


def test_screenshot_failure_is_reported_and_review_skipped(tmp_path, monkeypatch):
    root, _ = make_ui_repo(tmp_path, monkeypatch, screenshot_ok=False)
    reviewer = FakeReviewer({"ok": True, "problems": []})
    result = run_ui_agent(root, FakeModel([first_ui_reply()]), reviewer)

    assert result.ok, result.message
    assert reviewer.calls == []
    description = (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")
    assert "Chrome açılamadı" in description


def test_non_ui_task_is_not_reviewed(tmp_path, monkeypatch):
    root = make_repo(tmp_path)
    def no_screenshot(repo_root):
        raise AssertionError("çağrılmamalı")

    monkeypatch.setattr(ajan, "take_screenshot", no_screenshot)
    reviewer = FakeReviewer({"ok": True, "problems": []})
    model = FakeModel([{"files": files(("tests/test_add.py", TEST_FILE), ("src/pkg/add.py", GOOD_CODE)), "notes": ""}])
    result = ajan.run(root, model, "test-model", "2026-11-30", model.usage, draft_loader=lambda _task_id: None,
                      visual_review=reviewer)

    assert result.ok, result.message
    assert reviewer.calls == []
    assert "Görsel kontrol" not in (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")


def test_screenshot_link_points_to_record_branch(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "kisi/depo")
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    root, _ = make_ui_repo(tmp_path, monkeypatch)
    run_ui_agent(root, FakeModel([first_ui_reply()]), FakeReviewer({"ok": True, "problems": []}))
    description = (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")
    assert "![Ekran](https://raw.githubusercontent.com/kisi/depo/kayit/ekran/123/ana.png)" in description


def test_gemini_review_images_sends_png_and_review_schema(monkeypatch):
    import base64

    bodies = []

    def urlopen(request, timeout):
        bodies.append(json.loads(request.data.decode("utf-8")))
        return ok_response({"ok": False, "problems": ["Etiket taşıyor."]})

    monkeypatch.setattr(ajan.urllib.request, "urlopen", urlopen)
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0)
    assert client.review_images("Kontrol et", [SCREENSHOT, REFERENCE]) == {"ok": False, "problems": ["Etiket taşıyor."]}
    parts = bodies[0]["contents"][0]["parts"]
    assert parts[0] == {"text": "Kontrol et"}
    assert parts[1] == {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(SCREENSHOT).decode("ascii")}}
    assert len(parts) == 3
    assert bodies[0]["generationConfig"]["responseSchema"] == ajan.VISUAL_SCHEMA
    assert client.usage.requests == 1


def test_context_includes_browser_test_helpers_for_ui_tasks(tmp_path):
    root = make_repo(tmp_path)
    (root / "tests" / "tarayici").mkdir()
    (root / "tests" / "tarayici" / "conftest.py").write_text('"""Tarayıcı fixture\'ları."""\n', encoding="utf-8")
    (root / "src" / "pkg" / "app.js").write_text("export const x = 1;\n", encoding="utf-8")
    task = ajan.find_task(UI_BACKLOG)
    context = ajan.build_context(root, exclude=ajan.allowed_files(task.body), task_body=task.body)
    assert "tests/tarayici/conftest.py" in context and "Tarayıcı fixture'ları" in context
    assert "export const x = 1;" in context  # JavaScript dosyaları da bağlama girebilir


# --- Saatlik çalışma: kota dolunca başarılı çık ve işaret bırak (30.11) ------------------------------------------

def test_quota_result_is_marked_and_exit_code_is_zero(tmp_path):
    root = make_repo(tmp_path)

    def model(prompt):
        raise ajan.QuotaExhausted("Günlük istek kotası doldu.")

    model.usage = ajan.Usage()
    result = run_agent(root, model)
    assert not result.ok and result.quota
    assert ajan.exit_code(result, root) == 0  # saatlik çalışmalar her saat "başarısız" olmasın
    marker = root / ".ajan" / "kota_doldu"
    assert marker.is_file() and "kota" in marker.read_text(encoding="utf-8").lower()


def test_other_failures_are_not_quota_and_exit_one(tmp_path):
    root = make_repo(tmp_path)
    result = ajan.Result(False, "G-001: Testler geçmedi.")
    assert not result.quota
    assert ajan.exit_code(result, root) == 1
    assert not (root / ".ajan" / "kota_doldu").exists()
    assert ajan.exit_code(ajan.Result(True, "tamam"), root) == 0


def test_service_unavailable_is_not_marked_as_quota(tmp_path):
    root = make_repo(tmp_path)

    def model(prompt):
        raise ajan.ServiceUnavailable("Sunucu cevap vermedi.")

    model.usage = ajan.Usage()
    result = run_agent(root, model)
    assert not result.ok and not result.quota  # sunucu sorunu: sonraki saat yeniden denensin


def test_every_screen_in_the_screenshot_folder_is_reviewed_and_shown(tmp_path, monkeypatch):
    """Betik birden fazla ekran kaydederse (ör. finansallar.png) hepsi modele gider ve öneride görünür (30.11)."""
    monkeypatch.setenv("GITHUB_REPOSITORY", "kisi/depo")
    monkeypatch.setenv("GITHUB_RUN_ID", "7")
    root, _ = make_ui_repo(tmp_path, monkeypatch)
    original = ajan.take_screenshot

    def take_two(repo_root):
        image, detail = original(repo_root)
        (repo_root / ".ajan" / "ekran" / "finansallar.png").write_bytes(b"\x89PNG finansal")
        return image, detail

    monkeypatch.setattr(ajan, "take_screenshot", take_two)
    reviewer = FakeReviewer({"ok": True, "problems": []})
    run_ui_agent(root, FakeModel([first_ui_reply()]), reviewer)
    prompt, images = reviewer.calls[0]
    assert images == [SCREENSHOT, b"\x89PNG finansal", REFERENCE]  # önce ana ekran, sonra diğer ekranlar, sonra taslak
    assert "finansallar" in prompt
    description = (root / ".ajan" / "pr_aciklama.md").read_text(encoding="utf-8")
    assert "kayit/ekran/7/ana.png" in description and "kayit/ekran/7/finansallar.png" in description


# --- Görev ön kontrolü: dosya listesi eksik görevler istek harcamadan atlanır (30.11) ------------------------------

PRECHECK_BACKLOG = textwrap.dedent("""\
    # Görev listesi

    ## [ ] G-010: Ekran: göstergeler

    **Hedef:** Menü `/api/indicators` listesini gösterir; tıklanınca `/api/indicator` çizilir. Semboller `/api/symbols`.

    **Dokunulacak dosyalar:** `src/stratlab/web/static/js/app.js`, `tests/tarayici/test_menu.py`

    ## [ ] G-011: Depo: yeni okuma

    **Dokunulacak dosyalar:** `src/stratlab/data/yeni.py`, `tests/test_yeni.py`

    ## [ ] G-012: Yanlış yol

    **Dokunulacak dosyalar:** `src/stratlab/web/js/app.js`, `tests/test_yol.py`
""")


def make_precheck_repo(tmp_path):
    root = make_repo(tmp_path)
    (root / "BACKLOG.md").write_text(PRECHECK_BACKLOG, encoding="utf-8")
    js = root / "src" / "stratlab" / "web" / "static" / "js"
    js.mkdir(parents=True)
    (js / "app.js").write_text('import { fetchSymbols } from "./api.js";\n', encoding="utf-8")
    (js / "api.js").write_text('export async function fetchSymbols() { return fetch("/api/symbols"); }\n',
                               encoding="utf-8")
    (root / "src" / "stratlab" / "web" / "app.py").write_text(
        '@app.get("/api/symbols")\n@app.get("/api/indicators")\n@app.get("/api/indicator")\n', encoding="utf-8")
    data = root / "src" / "stratlab" / "data"
    data.mkdir(parents=True)
    (root / "src" / "stratlab" / "__init__.py").write_text("", encoding="utf-8")
    (data / "__init__.py").write_text("", encoding="utf-8")
    (data / "store.py").write_text("SABIT = 1\n\n\ndef save(df):\n    pass\n\n\nclass Depo:\n    pass\n",
                                   encoding="utf-8")
    (root / "tests" / "kabul").mkdir()
    return root


def precheck(root, task_id):
    task = next(t for t in ajan.pending_tasks((root / "BACKLOG.md").read_text(encoding="utf-8")) if t.task_id == task_id)
    return ajan.task_problems(root, task)


def test_precheck_flags_new_api_endpoint_when_api_js_is_not_listed(tmp_path):
    """G-081'in hatası: sayfa yeni bir API ucunu kullanıyor ama istekleri yapan api.js listede yok."""
    root = make_precheck_repo(tmp_path)
    problems = precheck(root, "G-010")
    assert len(problems) == 1
    assert "api.js" in problems[0] and "/api/indicators" in problems[0] and "/api/indicator`" in problems[0]
    assert "/api/symbols" not in problems[0]  # api.js bu ucu zaten biliyor
    backlog = PRECHECK_BACKLOG.replace("`src/stratlab/web/static/js/app.js`,",
                                       "`src/stratlab/web/static/js/app.js`, `src/stratlab/web/static/js/api.js`,")
    (root / "BACKLOG.md").write_text(backlog, encoding="utf-8")
    assert precheck(root, "G-010") == []


def test_precheck_flags_endpoint_missing_from_backend_when_app_py_is_not_listed(tmp_path):
    root = make_precheck_repo(tmp_path)
    backlog = PRECHECK_BACKLOG.replace("`/api/indicators` listesini", "`/api/hisseler` listesini").replace(
        "`src/stratlab/web/static/js/app.js`,",
        "`src/stratlab/web/static/js/app.js`, `src/stratlab/web/static/js/api.js`,")
    (root / "BACKLOG.md").write_text(backlog, encoding="utf-8")
    problems = precheck(root, "G-010")
    assert len(problems) == 1 and "/api/hisseler" in problems[0] and "app.py" in problems[0]


def test_precheck_flags_acceptance_test_names_missing_from_unlisted_modules(tmp_path):
    root = make_precheck_repo(tmp_path)
    kabul = root / "tests" / "kabul" / "test_kabul_g011.py"
    kabul.write_text("from stratlab.data.store import SABIT, save, Depo\nfrom stratlab.data.yeni import oku\n",
                     encoding="utf-8")
    assert precheck(root, "G-011") == []  # var olan adlar ve listedeki yeni modül sorun değil
    kabul.write_text("from stratlab.data.store import save, sil\nfrom stratlab.data.eksik import x\n"
                     "import stratlab.data.yok\n", encoding="utf-8")
    problems = precheck(root, "G-011")
    assert any("stratlab.data.store" in p and "`sil`" in p and "store.py" in p for p in problems), problems
    assert any("stratlab.data.eksik" in p for p in problems), problems
    assert any("stratlab.data.yok" in p for p in problems), problems
    assert not any("`save`" in p for p in problems)


def test_precheck_flags_listed_path_when_the_file_exists_elsewhere(tmp_path):
    root = make_precheck_repo(tmp_path)
    problems = precheck(root, "G-012")
    assert len(problems) == 1
    assert "src/stratlab/web/js/app.js" in problems[0] and "src/stratlab/web/static/js/app.js" in problems[0]
    assert precheck(root, "G-011") == []  # yeni dosyalar (başka yerde aynı adı olmayan) sorun değil


def test_find_task_skips_tasks_with_precheck_problems_and_reports_them(tmp_path):
    root = make_precheck_repo(tmp_path)
    skipped = []
    task = ajan.find_task(PRECHECK_BACKLOG, set(), check=lambda t: ajan.task_problems(root, t), skipped=skipped)
    assert task.task_id == "G-011"
    assert [task_id for task_id, _ in skipped] == ["G-010"]
    assert ajan.find_task(PRECHECK_BACKLOG).task_id == "G-010"  # kontrol verilmezse eski davranış


def test_run_skips_task_with_precheck_problem_without_any_request(tmp_path):
    root = make_precheck_repo(tmp_path)
    backlog = "# Görev listesi\n\n" + PRECHECK_BACKLOG.split("## [ ] G-011")[0].split("# Görev listesi\n\n")[1]
    (root / "BACKLOG.md").write_text(backlog, encoding="utf-8")
    model = FakeModel([])
    result = run_agent(root, model)
    assert not result.ok and model.prompts == []
    assert "G-010" in result.message and "ön kontrol" in result.message.lower()
    assert ajan.exit_code(result, root) == 0  # ajanın hatası değil; görev metni düzeltilmeli


def test_select_only_writes_precheck_findings_for_the_quota_page(tmp_path, monkeypatch, capsys):
    root = make_precheck_repo(tmp_path)
    monkeypatch.chdir(root)
    monkeypatch.delenv("AJAN_ACIK_GOREVLER", raising=False)
    assert ajan.select_only(root) == 0
    assert capsys.readouterr().out.strip() == "G-011"
    saved = json.loads((root / ".ajan" / "kullanim.json").read_text(encoding="utf-8"))
    assert [item["gorev"] for item in saved["on_kontrol"]] == ["G-010"]
    assert "api.js" in saved["on_kontrol"][0]["sorunlar"][0]


def test_current_backlog_passes_the_precheck():
    """Claude'un yazdığı görevler ön kontrolden geçmeli; geçmeyen görevi ajan almaz (görev metnini düzelt)."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    tasks = ajan.pending_tasks((root / "BACKLOG.md").read_text(encoding="utf-8"))
    pending = {task.task_id for task in tasks}
    found = {task.task_id: ajan.task_problems(root, task, waiting=any(dep in pending
                                                                       for dep in ajan.task_dependencies(task.body)))
             for task in tasks}
    assert {task_id: problems for task_id, problems in found.items() if problems} == {}


# --- Google meşgulken: istek hakkı yanmaz, çalışma başarısız sayılmaz, 1 saat sonra yeniden denenir (30.11) ---------

def test_server_errors_do_not_use_up_the_request_budget(monkeypatch):
    fake_network(monkeypatch, [http_error(503), TimeoutError("zaman aşımı"), ok_response({"files": [], "notes": ""})])
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0, max_requests=1)
    assert client("istek") == {"files": [], "notes": ""}
    assert client.usage.requests == 3  # raporda bütün denemeler görünür
    assert client.usage.stats["ana"] == {"ok": 1, "busy": 2, "full": False, "last": "ok"}


def test_budget_reached_while_google_is_busy_is_service_unavailable(monkeypatch):
    """30.11 12:50: istek sınırı 503'lerle doldu, çalışma başarısız sayıldı (1/3). Artık meşgul sayılır."""
    fake_network(monkeypatch, [ok_response({"files": [], "notes": ""})] + [http_error(503)] * 6)
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0, max_requests=2)
    client("istek")
    try:
        client("ikinci istek")
    except ajan.ServiceUnavailable as err:
        assert "503" in str(err)
    else:
        raise AssertionError("ServiceUnavailable bekleniyordu")


def test_usage_records_daily_quota_per_model(monkeypatch):
    daily = quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    fake_network(monkeypatch, [http_error(429, daily), ok_response({"files": [], "notes": ""})])
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0, fallback_model="yedek")
    client("istek")
    assert client.usage.stats["ana"]["full"] is True and client.usage.stats["ana"]["last"] == "full"
    assert client.usage.stats["yedek"]["ok"] == 1


def test_cursor_limit_and_answer_are_recorded(monkeypatch):
    usage = ajan.Usage()
    usage.record("cursor", "full")
    usage.record("cursor", "ok")
    assert usage.stats["cursor"] == {"ok": 1, "busy": 0, "full": True, "last": "ok"}


def test_run_is_busy_not_quota_when_a_model_was_only_busy(tmp_path):
    root = make_repo(tmp_path)

    def model(prompt):
        model.usage.record("gemini-3-flash-preview", "full")
        model.usage.record("gemini-flash-latest", "busy")
        raise ajan.QuotaExhausted("Günlük istek kotası doldu.")

    model.usage = ajan.Usage()
    result = run_agent(root, model)
    assert not result.ok and result.busy and not result.quota
    assert ajan.exit_code(result, root) == 0
    assert (root / ".ajan" / "mesgul").is_file()
    assert not (root / ".ajan" / "kota_doldu").exists()  # kota işareti saatlik çalışmaları gün boyu durdururdu


def test_service_unavailable_is_busy_and_exits_zero(tmp_path):
    root = make_repo(tmp_path)

    def model(prompt):
        raise ajan.ServiceUnavailable("Google'ın sunucuları cevap vermedi. Sunucu hatası 503.")

    model.usage = ajan.Usage()
    result = run_agent(root, model)
    assert result.busy and not result.quota
    assert ajan.exit_code(result, root) == 0
    assert "1 saat" in (root / ".ajan" / "mesgul").read_text(encoding="utf-8")


def test_usage_file_holds_model_stats_and_precheck(tmp_path):
    usage = ajan.Usage()
    usage.record("gemini-flash-latest", "ok")
    ajan.write_usage_file(tmp_path, usage, [("G-010", ["api.js listede yok"])])
    saved = json.loads((tmp_path / ".ajan" / "kullanim.json").read_text(encoding="utf-8"))
    assert saved["modeller"]["gemini-flash-latest"]["ok"] == 1
    assert saved["on_kontrol"] == [{"gorev": "G-010", "sorunlar": ["api.js listede yok"]}]


def test_precheck_of_waiting_task_only_checks_paths(tmp_path):
    root = make_precheck_repo(tmp_path)
    task = next(t for t in ajan.pending_tasks(PRECHECK_BACKLOG) if t.task_id == "G-010")
    assert ajan.task_problems(root, task, waiting=True) == []  # uçları bağımlı olduğu görev ekleyebilir
    wrong = next(t for t in ajan.pending_tasks(PRECHECK_BACKLOG) if t.task_id == "G-012")
    assert len(ajan.task_problems(root, wrong, waiting=True)) == 1


def test_workflow_treats_busy_like_quota_and_retries_at_most_three_times():
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "workflows" / "ajan.yml").read_text(encoding="utf-8")
    assert "hashFiles('.ajan/kota_doldu') == ''" not in text  # meşgulken de test/öneri adımları atlanmalı
    # Korunan dosyalar, ekran görüntüleri, öneri (iş akışındaki ikinci test çalışması 01.12'de kaldırıldı).
    assert text.count("hashFiles('.ajan/kota_doldu', '.ajan/mesgul') == ''") == 3
    assert "mesgul_tekrar:" in text and "fromJSON(inputs.mesgul_denemesi || '0') < 3" in text
    assert "sleep 3600" in text and "kota.py" in text and "kayit/kota" in text



def test_workflow_restarts_after_a_failed_attempt_until_the_third():
    """01.12: G-091'in ilk denemesi 04:02'de başarısız oldu, ajan 5,5 saat hiç çalışmadı (zamanlanmış çalışma gelmedi).
    Başarısız denemeden sonra (kota ya da meşgul değilse, taslakta 3'ten az başarısızlık varsa) kendini yeniden başlatır.
    3. başarısızlıktan sonra durur: o zaman ajan taslak yazmaz, tekrar çıktısı oluşmaz."""
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "workflows" / "ajan.yml").read_text(encoding="utf-8")
    assert "tekrar: ${{ steps.taslak.outputs.tekrar }}" in text
    assert '"${{ job.status }}" = "failure"' in text and '"$basarisiz" -lt 3' in text
    assert "basarisiz_tekrar:" in text and "needs.ajan.outputs.tekrar == 'true'" in text

# --- Model zinciri ve günlük kota türü (30.11 akşam yoklaması) -----------------------------------------------------

def test_default_chain_starts_with_the_newest_flash_and_has_more_daily_quota():
    """Her modelin kendi günlük kotası var: zincirdeki her güçlü model günlük kapasiteyi artırır."""
    assert ajan.DEFAULT_MODEL == "gemini-3.8-flash"
    strong = ajan.strong_fallbacks(ajan.DEFAULT_FALLBACK_MODEL, allow_weak=False).split(",")
    assert strong == ["gemini-3-flash-preview", "gemini-3.7-flash", "gemini-3.5-flash"]
    assert "gemini-flash-latest" not in strong  # 3.8 Flash'ın takma adı: aynı kota, ayrıca denemek boşa


def test_daily_quota_message_names_which_quota_ran_out(monkeypatch, capsys):
    """İstek mi token mı doldu? Küçük bir yoklama cevap alırken büyük istek 'günlük kota' hatası aldı (30.11)."""
    daily = quota_body("GenerateContentInputTokensPerModelPerDay-FreeTier")
    fake_network(monkeypatch, [http_error(429, daily), ok_response({"files": [], "notes": ""})])
    client = ajan.GeminiClient("ana", "anahtar", min_gap=0, fallback_model="yedek")
    client("istek")
    assert "GenerateContentInputTokensPerModelPerDay-FreeTier" in capsys.readouterr().out


# --- Yeni yedekler: Mistral, OpenRouter otomatik, ücretli Gemini (30.11) -------------------------------------------

def test_mistral_client_asks_for_json_and_records_usage(monkeypatch):
    seen = fake_openrouter(monkeypatch, [openrouter_response('{"files": [], "notes": "m"}', model="mistral-medium-x")])
    usage = ajan.Usage()
    client = ajan.MistralClient("m-anahtar", usage)
    assert client("istek")["notes"] == "m"
    assert seen[0]["url"] == ajan.MISTRAL_URL
    assert seen[0]["body"]["model"] == ajan.MISTRAL_DEFAULT_MODEL
    assert seen[0]["body"]["response_format"] == {"type": "json_object"}
    assert seen[0]["headers"]["Authorization"] == "Bearer m-anahtar"
    assert usage.stats["mistral"]["ok"] == 1 and usage.models == ["mistral:mistral-medium-x"]


def test_mistral_monthly_limit_is_quota_capacity_is_busy_and_rate_limit_waits(monkeypatch):
    fake_openrouter(monkeypatch, [http_error(429, '{"message": "Monthly token limit exceeded"}')])
    with pytest.raises(ajan.QuotaExhausted):
        ajan.MistralClient("k", ajan.Usage())("x")
    capacity = '{"message": "Service tier capacity exceeded for this model."}'
    fake_openrouter(monkeypatch, [http_error(429, capacity) for _ in range(3)])  # her hata ayrı nesne (gövde bir kez okunur)
    usage = ajan.Usage()
    with pytest.raises(ajan.ServiceUnavailable):
        ajan.MistralClient("k", usage)("x")
    assert usage.stats["mistral"]["last"] == "busy" and usage.budget_used() == 0
    seen = fake_openrouter(monkeypatch, [http_error(429, '{"message": "Requests rate limit exceeded"}'),
                                         openrouter_response('{"files": [], "notes": "tamam"}')])
    assert ajan.MistralClient("k", ajan.Usage())("x")["notes"] == "tamam" and len(seen) == 2


def test_openrouter_server_errors_are_recorded_as_busy(monkeypatch):
    fake_openrouter(monkeypatch, [http_error(502), http_error(503), TimeoutError("zaman aşımı")])
    usage = ajan.Usage()
    with pytest.raises(ajan.ServiceUnavailable):
        ajan.OpenRouterClient("k", usage)("x")
    assert usage.stats["openrouter"]["busy"] == 3 and usage.budget_used() == 0


def test_paid_gemini_is_recorded_separately_and_empty_credit_is_quota(monkeypatch):
    fake_network(monkeypatch, [ok_response({"files": [], "notes": ""})])
    paid = ajan.GeminiClient("gemini-3.8-flash", "u", min_gap=0, stat_suffix=" (ücretli)")
    paid("istek")
    assert paid.usage.stats["gemini-3.8-flash (ücretli)"]["ok"] == 1
    assert paid.usage.models == ["gemini-3.8-flash (ücretli)"]
    no_credit = '{"error": {"code": 403, "message": "Your prepayment credits are depleted. Please go to AI Studio."}}'
    fake_network(monkeypatch, [http_error(403, no_credit)])
    paid = ajan.GeminiClient("gemini-3.8-flash", "u", min_gap=0, stat_suffix=" (ücretli)")
    with pytest.raises(ajan.QuotaExhausted):
        paid("istek")
    assert paid.usage.stats["gemini-3.8-flash (ücretli)"]["full"] is True


def wire(monkeypatch, env):
    """main()'in kurduğu model zincirini döndürür (run çağrılmaz)."""
    captured = {}

    def fake_run(root, model_call, model_name, today, usage, **kwargs):
        captured["call"] = model_call
        return ajan.Result(True, "tamam")

    monkeypatch.setattr(ajan, "run", fake_run)
    monkeypatch.setattr(ajan, "report", lambda *a, **k: None)
    monkeypatch.setattr(ajan, "write_usage_file", lambda *a, **k: None)
    for name in ("CURSOR_API_KEY", "OPENROUTER_API_KEY", "MISTRAL_API_KEY", "GEMINI_UCRETLI_API_KEY",
                 "AJAN_OPENROUTER_YEDEK", "AJAN_MISTRAL_YEDEK", "GEMINI_MODEL", "AJAN_SON_YEDEK"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    assert ajan.main() == 0
    return captured["call"]


def chain_links(call):
    """İç içe ModelChain'i sırayla açar: [ana, yedek1, yedek2, ...]."""
    links = []
    while isinstance(call, ajan.ModelChain):
        links.insert(0, call.fallback)
        call = call.primary
    return [call] + links


def test_chain_order_is_free_gemini_then_mistral_then_openrouter_then_paid_gemini(monkeypatch):
    call = wire(monkeypatch, {"MISTRAL_API_KEY": "m", "AJAN_MISTRAL_YEDEK": "evet", "OPENROUTER_API_KEY": "o",
                              "AJAN_OPENROUTER_YEDEK": "evet", "GEMINI_UCRETLI_API_KEY": "u"})
    links = chain_links(call)
    names = [type(link).__name__ for link in links]
    assert names == ["GeminiClient", "GeminiClient", "MistralClient", "OpenRouterClient", "GeminiClient"]
    assert links[1].model == ajan.DEFAULT_LAST_RESORT_MODEL  # ücretsiz son Gemini
    assert links[-1].stat_suffix == " (ücretli)" and links[-1].api_key == "u"  # en son: para harcayan
    assert len({id(link.usage) for link in links}) == 1  # hepsi aynı sayaçta (istek sınırı, kota tablosu)


def test_mistral_and_openrouter_need_their_switch_but_paid_gemini_does_not(monkeypatch):
    call = wire(monkeypatch, {"MISTRAL_API_KEY": "m", "OPENROUTER_API_KEY": "o", "GEMINI_UCRETLI_API_KEY": "u"})
    names = [type(link).__name__ for link in chain_links(call)]
    assert names == ["GeminiClient", "GeminiClient", "GeminiClient"]  # ölçülmeden kendiliğinden yedek olmazlar


def test_model_mistral_runs_only_mistral(monkeypatch):
    call = wire(monkeypatch, {"MISTRAL_API_KEY": "m", "GEMINI_MODEL": "mistral", "GEMINI_UCRETLI_API_KEY": "u"})
    assert type(call).__name__ == "MistralClient"


def test_decision_and_progress_files_stay_small():
    """30.11: bir düzenleme betiği boş metni değiştirdi ve KARARLAR.md 25 MB'a çıktı; ajanın istekleri dev boyuta ulaştı."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    for name in ("KARARLAR.md", "ILERLEME.md", "BACKLOG.md", "DERSLER.md", "HEDEF.md"):
        size = (root / name).stat().st_size
        assert size < 400_000, f"{name} {size} bayt: beklenmedik büyüme"


def test_js_syntax_errors_name_the_file_and_line(tmp_path):
    """01.12 (G-090): app.js'te sözdizimi hatası vardı; tarayıcı sadece "Unexpected token '}'" dedi, model yerini
    bulamadı. Değişen .js dosyaları node ile denetlenir; hata dosya adı ve satırıyla bildirilir."""
    js = tmp_path / "src" / "static" / "js"
    js.mkdir(parents=True)
    (js / "iyi.js").write_text("import { a } from './a.js';\nexport function f() { return a; }\n", encoding="utf-8")
    (js / "bozuk.js").write_text("export function f() {\n  return 1;\n}}\n", encoding="utf-8")
    (tmp_path / "notlar.md").write_text("}}", encoding="utf-8")
    errors = ajan.js_syntax_errors(tmp_path, ["src/static/js/iyi.js", "src/static/js/bozuk.js", "notlar.md", "yok.js"])
    assert len(errors) == 1
    assert "src/static/js/bozuk.js:3" in errors[0]
    assert "Unexpected token" in errors[0]


def test_deleted_comment_and_blank_lines_are_put_back():
    """01.12 (G-090…G-092, G-072): ajan var olan dosyalarda görevle ilgisiz açıklama ve boş satırları siliyordu.
    Sadece açıklama/boş satırdan oluşan silinmiş bloklar yerine konur; kod değişiklikleri olduğu gibi kalır."""
    original = ("def f(x):\n"
                "    # Neden: önbellek eski kalmasın.\n"
                "    y = x + 1\n"
                "\n"
                "    return y  # sonuç\n"
                "\n"
                "\n"
                "def g():\n"
                "    return 2\n")
    new = ("def f(x):\n"
           "    y = x + 2\n"
           "    return y\n"
           "\n"
           "\n"
           "def g():\n"
           "    return 2\n")
    text, restored = ajan.restore_deleted_comments(original, new, "#")
    assert text == ("def f(x):\n"
                    "    # Neden: önbellek eski kalmasın.\n"
                    "    y = x + 2\n"
                    "\n"
                    "    return y\n"
                    "\n"
                    "\n"
                    "def g():\n"
                    "    return 2\n")
    assert restored == 2


def test_deleted_code_with_comments_stays_deleted_and_js_comments_return():
    original = "a = 1\n# eski yol\nb = eski()\nc = 3\n"
    new = "a = 1\nc = 3\n"
    assert ajan.restore_deleted_comments(original, new, "#") == (new, 0)
    js_original = "const a = 1;\n// Neden: × düğmesi tıklanamaz olur.\nconst b = 2;\n"
    js_new = "const a = 1;\nconst b = 3;\n"
    assert ajan.restore_deleted_comments(js_original, js_new, "//") == (
        "const a = 1;\n// Neden: × düğmesi tıklanamaz olur.\nconst b = 3;\n", 1)


def test_repair_mojibake_fixes_g067_corruption():
    """01.12 (G-067): model "ş" yerine "Ř", "ğ" yerine "đ", "Ö" yerine "Ġ" ve ç/ö/ü yerine görünmez \\x81 yazdı."""
    vocab = {"yönetimi", "modülü", "geçerli", "güncelleme", "değiştirilemez", "yerleşik", "örnek"}
    text = "İzleme listeleri y\x81netimi mod\x81l\x81. Ġrnek: ge\x81erli, g\x81ncelleme; yerleŘik deđiŘtirilemez."
    fixed_text, fixed = ajan.repair_mojibake(text, vocab)
    assert fixed_text == "İzleme listeleri yönetimi modülü. Örnek: geçerli, güncelleme; yerleşik değiştirilemez."
    assert fixed
    # Sözlükte olmayan \\x81'li kelimeye tahminle dokunulmaz; bozuk harf haritası her zaman uygulanır.
    assert ajan.repair_mojibake("abc\x81d ŘŘ", set()) == ("abc\x81d şş", ["ŘŘ → şş"])
    assert ajan.repair_mojibake("Düz metin", vocab) == ("Düz metin", [])

