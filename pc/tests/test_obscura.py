"""Fact checking with the bundled Obscura browser (pc/freefall_pc/features/obscura.py,
pc/features/Obscura.cs). No network: the process runner is replaced in every test."""

import asyncio
import importlib
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from freefall_pc import hooks, request
from freefall_pc.features import obscura

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def public_dns(monkeypatch):
    monkeypatch.setattr(obscura, "_resolve", lambda host, timeout=3.0: ["93.184.216.34"])


def fresh_feature():
    hooks.load_features()
    from freefall_pc.features import obscura as feature

    fresh = hooks.Registry()
    old = hooks.use(fresh)
    importlib.reload(feature)
    return feature, fresh, old


# ------------------------------------------------------------------ registration
def test_obscura_registers_one_field_memory_start_and_two_queries():
    feature, fresh, old = fresh_feature()
    try:
        assert fresh.config == [] and fresh.client_messages == [] and fresh.brain_messages == []
        assert fresh.ops == {} and fresh.core == []
        assert set(fresh.fields) == {"obscura"}
        assert len(fresh.memory) == 1 and len(fresh.start) == 1
        assert set(fresh.queries) == {"obscura-status", "obscura-verify"}
    finally:
        hooks.use(old)


@pytest.mark.parametrize("good", [True, False])
def test_obscura_field_accepts_booleans(good):
    hooks.load_features()
    hooks.registry().validate_fields({"vendor": "openai", "obscura": good})


@pytest.mark.parametrize("bad", [None, 0, 1, "true", "yes", [], {}])
def test_obscura_field_refuses_other_values(bad):
    hooks.load_features()
    with pytest.raises(ValueError, match="fact checking"):
        hooks.registry().validate_fields({"vendor": "openai", "obscura": bad})


# ------------------------------------------------------------------ addresses
@pytest.mark.parametrize("url", [
    "https://example.com/path?q=1",
    "http://example.org",
    "https://en.wikipedia.org/wiki/Python_(programming_language)",
    "http://[64:ff9b::14cc:f4c0]/",
    "https://münich.example/path",
])
def test_public_http_addresses_are_accepted(url):
    assert obscura.validate_url(url) == url


@pytest.mark.parametrize("url", [
    "", "   ", "example.com", "ftp://example.com/file", "file:///C:/Windows/win.ini",
    "javascript:alert(1)", "http://localhost/", "http://localhost:8000/", "http://a.localhost/",
    "http://127.0.0.1/", "http://127.0.0.2:8000/", "http://[::1]/", "http://10.0.0.1/",
    "http://192.168.1.1/", "http://172.16.0.1/", "http://169.254.169.254/latest/meta-data/",
    "http://[fe80::1]/", "http://[::ffff:127.0.0.1]/", "http://0.0.0.0/",
    "http://[64:ff9b::7f00:1]/", "http://[64:ff9b::a00:1]/", "http://[64:ff9b:1::14cc:f4c0]/",
    "http://100.64.0.1/",
    "https://user:pass@example.com/", "https://user@example.com/", "https://printer.local/",
    "https://service.internal/", "https://router.home.arpa/", "https://example.com/a b",
    "https://example.com/\n", "https://example.com\\@127.0.0.1/", "https://[::1/",
    "http://example/", "http://exa_mple.com/", "http://-bad.example.com/",
    "http://127.0.0.1%25eth0/", "https://example.com:99999/", "http://127.1/",
    "http://0x7f.0.0.1/", "http://2130706433/",
])
def test_private_local_and_malformed_addresses_are_refused(url):
    with pytest.raises(ValueError, match="public http or https"):
        obscura.validate_url(url)


@pytest.mark.parametrize("addrs", [["10.1.2.3"], ["93.184.216.34", "10.0.0.7"],
                                   ["64:ff9b::a00:1"]])
def test_a_public_name_resolving_to_a_private_address_is_refused(monkeypatch, addrs):
    monkeypatch.setattr(obscura, "_resolve", lambda host, timeout=3.0: addrs)
    with pytest.raises(ValueError, match="public http or https"):
        obscura.validate_url("https://rebind.example.com/")


def test_nat64_result_with_a_public_ipv4_is_accepted(monkeypatch):
    monkeypatch.setattr(obscura, "_resolve", lambda host, timeout=3.0: ["64:ff9b::14cc:f4c0"])
    assert obscura.validate_url("https://example.com/") == "https://example.com/"


def test_result_links_skip_resolution(monkeypatch):
    calls = []
    monkeypatch.setattr(obscura, "_resolve", lambda host, timeout=3.0: calls.append(host) or ["10.0.0.1"])
    assert obscura.validate_url("https://example.com/", resolve=False) == "https://example.com/"
    assert calls == []


# ------------------------------------------------------------------ binary discovery
def test_env_override_wins_and_missing_override_fails_closed(tmp_path, monkeypatch):
    fake = tmp_path / "obscura.exe"
    fake.write_bytes(b"x")
    monkeypatch.setenv("SKYFALL_OBSCURA_BIN", str(fake))
    assert obscura.binary_path() == fake
    monkeypatch.setenv("SKYFALL_OBSCURA_BIN", str(tmp_path / "missing.exe"))
    assert obscura.binary_path() is None


def test_binary_discovery_checks_packaged_runtime_then_checkout(tmp_path, monkeypatch):
    monkeypatch.delenv("SKYFALL_OBSCURA_BIN", raising=False)
    monkeypatch.setattr(obscura, "candidates", lambda: [tmp_path / "missing.exe", tmp_path / "found.exe"])
    monkeypatch.setattr(obscura.shutil, "which", lambda name: None)
    assert obscura.binary_path() is None
    (tmp_path / "found.exe").write_bytes(b"x")
    assert obscura.binary_path() == tmp_path / "found.exe"


def test_path_fallback_when_no_candidate_exists(tmp_path, monkeypatch):
    monkeypatch.delenv("SKYFALL_OBSCURA_BIN", raising=False)
    on_path = tmp_path / "obscura"
    on_path.write_bytes(b"x")
    monkeypatch.setattr(obscura, "candidates", lambda: [tmp_path / "missing"])
    monkeypatch.setattr(obscura.shutil, "which", lambda name: str(on_path))
    assert obscura.binary_path() == on_path


# ------------------------------------------------------------------ process runner
def test_runner_returns_output_and_timeout_is_reported():
    code, out, _err = obscura._run([sys.executable, "-c", "print('ok')"], 10)
    assert code == 0 and out.strip() == "ok"
    with pytest.raises(obscura.ObscuraError, match="timed out"):
        obscura._run([sys.executable, "-c", "import time; time.sleep(5)"], 0.3)


def test_runner_reports_a_program_that_cannot_start():
    with pytest.raises(obscura.ObscuraError, match="could not start"):
        obscura._run(["definitely-not-a-real-program-skyfall"], 5)
    with pytest.raises(obscura.ObscuraError, match="could not run"):
        obscura._run([], 5)


# ------------------------------------------------------------------ fetching
def fake_fetch_runner(monkeypatch, body, code=0, err="", calls=None):
    def run(args, timeout):
        if calls is not None:
            calls.append(([str(a) for a in args], timeout))
        if code == 0:
            out = Path(args[args.index("--output") + 1])
            out.write_text(body, encoding="utf-8")
        return code, "", err

    monkeypatch.setattr(obscura, "binary_path", lambda: Path("obscura.exe"))
    monkeypatch.setattr(obscura, "_run", run)


def test_fetch_runs_bounded_obscura_arguments_and_caps_output(monkeypatch):
    calls = []
    fake_fetch_runner(monkeypatch, "  Title  \r\n\r\n\r\n\r\nBody line   \r\n" + "x" * 500, calls=calls)
    text = obscura.fetch("https://example.com/page", max_chars=80)
    args, timeout = calls[0]
    assert args[0] == "obscura.exe"
    assert args[1:3] == ["fetch", "https://example.com/page"]
    assert "--dump" in args and args[args.index("--dump") + 1] == "markdown"
    assert "--quiet" in args and "--allow-private-network" not in args
    assert args[args.index("--timeout") + 1] == str(obscura.SEARCH_TIMEOUT)
    assert args[args.index("--output") + 1].endswith("page.out")
    assert timeout == obscura.SEARCH_TIMEOUT + 8
    assert text.startswith("Title\n\nBody line")
    assert len(text) <= 80 + len(obscura.TRUNCATED) and text.endswith(obscura.TRUNCATED)


def test_fetch_refuses_a_private_address_before_starting_obscura(monkeypatch):
    started = []
    monkeypatch.setattr(obscura, "_run", lambda args, timeout: started.append(args) or (0, "", ""))
    with pytest.raises(ValueError, match="public http or https"):
        obscura.fetch("http://127.0.0.1:8000/")
    assert started == []


def test_fetch_needs_the_browser_and_reports_a_failed_page(monkeypatch):
    monkeypatch.setattr(obscura, "binary_path", lambda: None)
    with pytest.raises(obscura.ObscuraError, match="not installed"):
        obscura.fetch("https://example.com/")
    fake_fetch_runner(monkeypatch, "", code=1, err="Error: Failed to navigate: HTTP 403\n")
    with pytest.raises(obscura.ObscuraError, match="could not be opened.*HTTP 403"):
        obscura.fetch("https://example.com/")


def test_fetch_original_does_not_collapse_blank_lines(monkeypatch):
    body = '{"a":1,\n\n\n"b":2}\n'
    fake_fetch_runner(monkeypatch, body)
    assert obscura.fetch("https://example.com/api", dump="original", max_chars=1000) == body.strip()


# ------------------------------------------------------------------ search parsing
def startpage_result(url, title, snippet=""):
    return (f'<a class="result-title result-link css-x" href="{url}" target="_blank">'
            f'<h2 class="wgl-title">{title}</h2></a>'
            f'<p class="description css-y">{snippet}</p>')


def test_startpage_results_are_parsed_and_filtered():
    page = startpage_result("https://www.python.org/", "Python.org", "The <b>Python</b> &amp; community.") + \
        startpage_result("https://www.startpage.com/av/proxy?ep=secret", "Proxy") + \
        startpage_result("http://127.0.0.1/", "Local only", "No") + \
        startpage_result("https://www.python.org/", "Duplicate", "Again") + \
        startpage_result("https://example.org/page", "An <b>example</b> page", "Second &lt;b&gt; snippet")
    rows = obscura.parse_startpage(page, limit=5)
    assert len(rows) == 2
    assert rows[0] == {"source": "web", "title": "Python.org", "url": "https://www.python.org/",
                       "snippet": "The Python & community."}
    assert rows[1]["url"] == "https://example.org/page"
    assert rows[1]["snippet"] == "Second snippet"


def test_startpage_limit_empty_results_and_challenge_page():
    page = "".join(startpage_result(f"https://example.com/{i}", f"T{i}", "D") for i in range(5))
    assert [row["title"] for row in obscura.parse_startpage(page, limit=2)] == ["T0", "T1"]
    assert obscura.parse_startpage("<html><body>No results</body></html>") == []
    for challenge in ("<title>Anubis</title>", "<div>Verification required</div>",
                      "<script>challenge-platform</script>"):
        with pytest.raises(obscura.ObscuraError, match="web search answer"):
            obscura.parse_startpage(challenge)
    with pytest.raises(obscura.ObscuraError, match="web search answer"):
        obscura.parse_startpage("   ")


def test_wikipedia_pages_are_ordered_by_search_rank():
    payload = (
        '{"query":{"pages":{'
        '"2":{"index":2,"title":"Python (programming language)","extract":"A language.\\nMore."},'
        '"1":{"index":1,"title":"Pythonidae","extract":"A family of snakes."},'
        '"3":{"title":"No extract","extract":""}}}}'
    )
    rows = obscura.parse_wikipedia(payload, limit=3)
    assert [row["title"] for row in rows] == ["Pythonidae", "Python (programming language)"]
    assert rows[1]["url"] == "https://en.wikipedia.org/wiki/Python_(programming_language)"
    assert rows[1]["snippet"] == "A language. More."
    assert rows[0]["source"] == "wikipedia"


def test_wikipedia_missing_pages_and_malformed_answer():
    assert obscura.parse_wikipedia('{"query":{"pages":{}}}') == []
    assert obscura.parse_wikipedia('{}') == []
    with pytest.raises(obscura.ObscuraError, match="encyclopedia answer"):
        obscura.parse_wikipedia("not json")


# ------------------------------------------------------------------ verify and lookup
def verify_runner(monkeypatch, web_code=0, wiki_code=0, calls=None, web_body=None):
    web = web_body if web_body is not None else (
        startpage_result("https://www.python.org/", "Python", "Python is a language.") +
        startpage_result("https://en.wikipedia.org/wiki/Python_(programming_language)",
                         "Python (programming language)", "From the web search."))
    wiki = ('{"query":{"pages":{"1":{"index":1,"title":"Python (programming language)",'
            '"extract":"Python is a high-level language."}}}}')

    def run(args, timeout):
        url = str(args[2])
        if calls is not None:
            calls.append(url)
        if "startpage.com" in url:
            if web_code:
                return web_code, "", "Error: timed out"
            body = web
        else:
            if wiki_code:
                return wiki_code, "", "Error: HTTP 503"
            body = wiki
        out = Path(args[args.index("--output") + 1])
        out.write_text(body, encoding="utf-8")
        return 0, "", ""

    monkeypatch.setattr(obscura, "binary_path", lambda: Path("obscura.exe"))
    monkeypatch.setattr(obscura, "_run", run)


def test_query_validation():
    assert obscura.clean_query("  who   created\tPython? ") == "who created Python?"
    for bad in (None, "", "   ", 42, "x" * 301, "bad\x00query"):
        with pytest.raises(ValueError):
            obscura.clean_query(bad)


def test_verify_combines_web_and_reference_sources(monkeypatch):
    calls = []
    verify_runner(monkeypatch, calls=calls)
    result = obscura.verify("who created Python?")
    assert result["ok"] is True and result["query"] == "who created Python?"
    assert [row["url"] for row in result["web"]] == ["https://www.python.org/"]
    assert result["reference"][0]["title"] == "Python (programming language)"
    assert result["note"] == obscura.NOTE
    assert "missing" not in result
    assert len(calls) == 2
    web_call = next(url for url in calls if "startpage.com/sp/search?" in url)
    wiki_call = next(url for url in calls if "en.wikipedia.org/w/api.php?" in url)
    assert "query=who+created+Python%3F" in web_call and "language=english" in web_call
    assert "gsrsearch=who+created+Python%3F" in wiki_call


def test_verify_keeps_working_when_one_source_fails(monkeypatch):
    verify_runner(monkeypatch, web_code=1)
    result = obscura.verify("capital of Australia")
    assert result["ok"] is True and result["web"] == [] and result["reference"]
    assert result["missing"] == ["web search"]


def test_verify_keeps_working_when_the_web_page_is_a_challenge(monkeypatch):
    verify_runner(monkeypatch, web_body="<title>Anubis</title>")
    result = obscura.verify("capital of Australia")
    assert result["ok"] is True and result["web"] == [] and result["reference"]
    assert result["missing"] == ["web search"]


def test_verify_keeps_working_when_one_search_host_resolves_to_a_private_address(monkeypatch):
    def resolve(host, timeout=3.0):
        return ["10.0.0.1"] if "startpage" in host else ["93.184.216.34"]

    monkeypatch.setattr(obscura, "_resolve", resolve)
    verify_runner(monkeypatch)
    result = obscura.verify("capital of Australia")
    assert result["ok"] is True and result["web"] == [] and result["reference"]
    assert result["missing"] == ["web search"]


def test_verify_fails_when_both_sources_fail(monkeypatch):
    verify_runner(monkeypatch, web_code=1, wiki_code=1)
    with pytest.raises(obscura.ObscuraError, match="lookup failed"):
        obscura.verify("capital of Australia")


def test_verify_says_when_nothing_matched(monkeypatch):
    monkeypatch.setattr(obscura, "binary_path", lambda: Path("obscura.exe"))

    def run(args, timeout):
        out = Path(args[args.index("--output") + 1])
        out.write_text("<html><body>No results</body></html>" if "startpage.com" in str(args[2]) else "{}",
                       encoding="utf-8")
        return 0, "", ""

    monkeypatch.setattr(obscura, "_run", run)
    result = obscura.verify("asdfghjkl")
    assert result["ok"] is True and result["web"] == [] and result["reference"] == []
    assert "could not verify" in result["note"]


def test_lookup_reads_a_named_page_and_refuses_local_addresses(monkeypatch):
    fake_fetch_runner(monkeypatch, "# Page\n\nUseful fact.")
    result = obscura.lookup("is this true?", "https://example.com/fact")
    assert result["ok"] is True and result["url"] == "https://example.com/fact"
    assert result["text"] == "# Page\n\nUseful fact." and result["note"] == obscura.PAGE_NOTE
    with pytest.raises(ValueError, match="public http or https"):
        obscura.lookup("is this true?", "http://192.168.0.1/admin")


def test_lookup_reads_empty_page_as_an_error(monkeypatch):
    fake_fetch_runner(monkeypatch, "   \n")
    with pytest.raises(obscura.ObscuraError, match="no readable text"):
        obscura.lookup("is this true?", "https://example.com/empty")


def test_summary_text_lists_sources_and_the_note():
    result = {"query": "Python", "web": [{"title": "Python.org", "url": "https://www.python.org/",
                                           "snippet": "Python is a language."}],
              "reference": [], "note": obscura.NOTE}
    text = obscura.summary_text(result)
    assert text.startswith("Sources for: Python")
    assert "Python.org - https://www.python.org/" in text and "Python is a language." in text
    assert obscura.NOTE in text
    partial = obscura.summary_text({"query": "Python", "web": result["web"], "reference": [],
                                    "note": obscura.NOTE, "missing": ["encyclopedia"]})
    assert partial.endswith("A source did not answer.")


# ------------------------------------------------------------------ settings queries and status
def test_status_reports_found_and_version_without_a_path(monkeypatch):
    monkeypatch.setattr(obscura, "binary_path", lambda: None)
    assert obscura.status() == {"found": False, "version": ""}
    monkeypatch.setattr(obscura, "binary_path", lambda: Path("C:/secret/obscura.exe"))
    monkeypatch.setattr(obscura, "_run", lambda args, timeout: (0, "obscura 0.3.0\n", ""))
    answer = obscura.status()
    assert answer == {"found": True, "version": "0.3.0"}
    assert "secret" not in str(answer)
    monkeypatch.setattr(obscura, "_run", lambda args, timeout: (_ for _ in ()).throw(
        obscura.ObscuraError("timed out")))
    assert obscura.status() == {"found": True, "version": ""}


def test_status_query_takes_no_details(monkeypatch):
    monkeypatch.setattr(obscura, "status", lambda: {"found": True, "version": "0.3.0"})
    assert obscura.obscura_status([]) == {"found": True, "version": "0.3.0"}
    with pytest.raises(ValueError, match="takes no details"):
        obscura.obscura_status(["extra"])


def test_verify_query_returns_readable_text(monkeypatch):
    monkeypatch.setattr(obscura, "verify", lambda query: {
        "ok": True, "query": query,
        "web": [{"title": "Python.org", "url": "https://www.python.org/", "snippet": "Python is a language."}],
        "reference": [], "note": obscura.NOTE})
    answer = obscura.obscura_verify(["who created Python"])
    assert answer["query"] == "who created Python"
    assert "Python.org - https://www.python.org/" in answer["text"]
    with pytest.raises(ValueError, match="one fact or question"):
        obscura.obscura_verify([])
    with pytest.raises(ValueError, match="one fact or question"):
        obscura.obscura_verify(["a", "b"])
    monkeypatch.setattr(obscura, "verify", lambda query: (_ for _ in ()).throw(
        obscura.ObscuraError("The lookup failed. Check that this PC is online, then try again.")))
    with pytest.raises(ValueError, match="Check that this PC is online"):
        obscura.obscura_verify(["who created Python"])


# ------------------------------------------------------------------ memory and Live tool
def test_memory_guidance_for_model_tasks_only_when_enabled(monkeypatch):
    monkeypatch.setattr(obscura, "binary_path", lambda: Path("obscura.exe"))
    task_ctx = SimpleNamespace(request={"vendor": "openai", "obscura": True}, config=SimpleNamespace())
    lines = obscura.memory(task_ctx)
    assert len(lines) == 1 and "Do not invent facts" in lines[0]
    live_ctx = SimpleNamespace(request={"vendor": "openai", "obscura": True, "live": {"provider": "openai-realtime"}},
                               config=SimpleNamespace())
    assert "obscura_verify" in obscura.memory(live_ctx)[0]
    for req in ({"vendor": "openai", "obscura": False}, {"vendor": "openai"},
                {"vendor": "controls", "obscura": True}, {"vendor": "fake", "obscura": True}):
        assert obscura.memory(SimpleNamespace(request=req, config=SimpleNamespace())) == []
    no_config = SimpleNamespace(request={"vendor": "openai", "obscura": True})
    assert obscura.memory(no_config) == []
    monkeypatch.setattr(obscura, "binary_path", lambda: None)
    assert obscura.memory(task_ctx) == []


def test_enabled_request_passes_configure_without_changing_guarded_settings():
    hooks.load_features()
    req = {"vendor": "openai", "model": "gpt-4.1-mini", "key": "sk-test", "task": "hello",
           "context": "", "instructions": "", "desktop": True, "mode": "guide", "app": "",
           "identity": "", "approved": True, "obscura": True}
    cfg = request.configure(req)
    assert cfg.confirmations is True and cfg.dry_run is True


def test_start_registers_the_live_tool_only_when_enabled_and_available(monkeypatch):
    feature, fresh, old = fresh_feature()
    try:
        monkeypatch.setattr(feature, "binary_path", lambda: Path("obscura.exe"))
        ctx = SimpleNamespace(request={"vendor": "openai", "obscura": True, "live": {"provider": "openai-realtime"}},
                              state={}, stopping=False)
        feature.start(ctx)
        tools = ctx.state.get("live_tools", ())
        assert len(tools) == 1
        spec, call = tools[0]
        assert spec.name == "obscura_verify" and callable(call)
        assert spec.parameters["required"] == ["query"]
        assert "url" in spec.parameters["properties"]

        off = SimpleNamespace(request={"vendor": "openai", "obscura": False}, state={}, stopping=False)
        feature.start(off)
        assert "live_tools" not in off.state

        typed = SimpleNamespace(request={"vendor": "openai", "obscura": True}, state={}, stopping=False)
        feature.start(typed)
        assert "live_tools" not in typed.state

        monkeypatch.setattr(feature, "binary_path", lambda: None)
        missing = SimpleNamespace(request={"vendor": "openai", "obscura": True,
                                           "live": {"provider": "openai-realtime"}}, state={}, stopping=False)
        feature.start(missing)
        assert "live_tools" not in missing.state
    finally:
        hooks.use(old)


def test_live_tool_callback_validates_arguments_and_returns_evidence(monkeypatch):
    ctx = SimpleNamespace(state={}, stopping=False)
    _spec, call = obscura.live_tool(ctx)
    seen = []

    def fake_lookup(query, url=None):
        seen.append((query, url))
        return {"ok": True, "query": query, "web": [], "reference": [], "note": "Checked."}

    monkeypatch.setattr(obscura, "lookup", fake_lookup)
    answer = asyncio.run(call(None, {"query": "who created Python"}))
    assert answer["ok"] is True and answer["query"] == "who created Python"
    assert seen == [("who created Python", None)]
    page = asyncio.run(call(None, {"query": "is this true", "url": "https://example.com/"}))
    assert page["ok"] is True and seen[-1] == ("is this true", "https://example.com/")

    for bad_args in (None, [], "text", {}, {"query": 5}, {"query": "x", "extra": 1}):
        answer = asyncio.run(call(None, bad_args))
        assert answer["ok"] is False and answer["error"]

    def bad_url(query, url=None):
        raise ValueError("Use a public http or https address.")

    monkeypatch.setattr(obscura, "lookup", bad_url)
    answer = asyncio.run(call(None, {"query": "x", "url": "http://localhost/"}))
    assert answer == {"ok": False, "error": "Use a public http or https address."}

    monkeypatch.setattr(obscura, "lookup", lambda query, url=None: (_ for _ in ()).throw(RuntimeError("boom")))
    answer = asyncio.run(call(None, {"query": "x"}))
    assert answer == {"ok": False, "error": "The lookup could not run."}

    ctx.stopping = True
    answer = asyncio.run(call(None, {"query": "x"}))
    assert answer == {"ok": False, "error": "The lookup stopped with the task."}


def test_live_tool_runs_lookup_in_a_thread(monkeypatch):
    ctx = SimpleNamespace(state={}, stopping=False)
    _spec, call = obscura.live_tool(ctx)
    thread_names = []

    def fake_lookup(query, url=None):
        import threading
        thread_names.append(threading.current_thread().name)
        return {"ok": True, "query": query, "web": [], "reference": []}

    monkeypatch.setattr(obscura, "lookup", fake_lookup)
    asyncio.run(call(None, {"query": "x"}))
    assert thread_names and thread_names[0] != "MainThread"


# ------------------------------------------------------------------ bundled browser
BUNDLED = REPO / ".tools" / "obscura" / ("obscura.exe" if os.name == "nt" else "obscura")


@pytest.mark.skipif(not BUNDLED.is_file(), reason="bundled Obscura binary is not present")
def test_bundled_obscura_answers_its_version(monkeypatch):
    monkeypatch.delenv("SKYFALL_OBSCURA_BIN", raising=False)
    answer = obscura.status()
    assert answer["found"] is True and answer["version"], answer
