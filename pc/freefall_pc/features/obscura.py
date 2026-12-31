"""Fact checking with the Obscura headless browser.

Obscura (https://github.com/h4ckf0r0day/obscura) is a small headless browser
that ships with Skyfall. Live voice gets one host tool, `obscura_verify`, when
the request field `obscura` is true and the browser binary is found: it looks a
fact up on the public web (Startpage results and Wikipedia) and returns short
evidence with source links, or reads one public http or https page the user
named. Typed model tasks get one memory line telling the model to stay honest
about uncertainty and never invent facts, links or citations.

Only public http and https addresses are accepted: loopback, private, link-local
and local names are refused here and by Obscura itself. The browser runs as a
fixed command line with no shell, bounded time and bounded output. Nothing from
the screen, the task or the request is sent with a lookup; the model writes the
query itself and is told never to put screen text or personal details in it.

Settings questions (`bridge.py --query`):
- `obscura-status` -> {"found": bool, "version": "0.3.0" or ""}
- `obscura-verify <fact>` -> {"text": "..."} (the manual check in Settings)
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import html
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import threading
from urllib.parse import quote, urlencode, urlsplit

from freefall.types import ToolSpec

from freefall_pc import hooks

BIN_NAME = "obscura.exe" if os.name == "nt" else "obscura"
ENV_VAR = "SKYFALL_OBSCURA_BIN"
SEARCH_TIMEOUT = 15
STATUS_TIMEOUT = 5
MAX_QUERY = 300
MAX_URL = 2048
MAX_PAGE_CHARS = 4000
SEARCH_PAGE_LIMIT = 600_000
RAW_LIMIT = 200_000
DEFAULT_RESULTS = 3
TRUNCATED = "\n[Text shortened]"

NOTE = "Search results can be incomplete or wrong. Compare the sources and say when they do not agree."
PAGE_NOTE = "Read from one public page. Check that it answers the question and say when it does not."
LIVE_LINE = (
    "Fact checking: when you state a date, number, name, version or quote you are not sure of, "
    "or when the user asks you to check something, call obscura_verify and compare its sources. "
    "Never put screen text or personal details in its query. If the sources do not settle it, say so."
)
TASK_LINE = (
    "Fact checking: before stating a date, number, name, version or quote you are not sure of, "
    "say you are unsure or check a reliable source. Do not invent facts, links or citations."
)

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
TAGS = re.compile(r"<[^>]+>")
HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
NUMERIC_LABEL = re.compile(r"(?:0x[0-9a-f]+|[0-9]+)", re.I)


class ObscuraError(RuntimeError):
    """A lookup failed for a reason safe to show a person or the model."""


# ---- the browser binary

def candidates() -> list[Path]:
    """Where Skyfall looks for the bundled browser: packaged runtime, then the checkout."""
    here = Path(__file__).resolve()
    runtime, root = here.parents[2], here.parents[3]
    return [
        runtime / "obscura" / BIN_NAME,
        root / "obscura" / BIN_NAME,
        root / ".tools" / "obscura" / BIN_NAME,
    ]


def binary_path() -> Path | None:
    """The Obscura binary to run, or None. An explicit SKYFALL_OBSCURA_BIN wins."""
    override = os.environ.get(ENV_VAR, "").strip()
    if override:
        path = Path(override)
        return path if path.is_file() else None
    for path in candidates():
        if path.is_file():
            return path
    found = shutil.which("obscura")
    return Path(found) if found else None


# ---- addresses

def _bad_ip(addr: str) -> bool:
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return True
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return _bad_ip(str(ip.ipv4_mapped))
        # A NAT64 address (RFC 6052) reaches the IPv4 address in its last four bytes.
        if ip in ipaddress.IPv6Network("64:ff9b::/96"):
            return _bad_ip(str(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)))
        if ip in ipaddress.IPv6Network("64:ff9b:1::/48"):
            return True
    return (not ip.is_global or ip.is_private or ip.is_loopback or ip.is_link_local
            or ip.is_multicast or ip.is_reserved or ip.is_unspecified)


def _resolve(host: str, timeout: float = 3.0) -> list[str]:
    """Addresses `host` resolves to, or [] when it does not resolve or takes too long."""
    found: dict[str, list[str]] = {}

    def work() -> None:
        try:
            infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
            found["addrs"] = [info[4][0] for info in infos]
        except OSError:
            found["addrs"] = []
        except Exception:  # noqa: BLE001 - a resolver failure is just no addresses
            found["addrs"] = []

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(timeout)
    return list(dict.fromkeys(found.get("addrs", [])))


def validate_url(url: str, resolve: bool = True) -> str:
    """The address as a string when it is a public http or https URL, else ValueError."""
    def refuse() -> None:
        raise ValueError("Use a public http or https address.")

    if not isinstance(url, str):
        refuse()
    if not url or len(url) > MAX_URL or "\\" in url or any(c.isspace() for c in url) or not url.isprintable():
        refuse()
    clean = url
    try:
        parts = urlsplit(clean)
        host = parts.hostname
        _ = parts.port
        user, password = parts.username, parts.password
    except ValueError:
        refuse()
    if parts.scheme.lower() not in ("http", "https") or not host or user or password:
        refuse()
    host = host.rstrip(".").lower()
    if (not host or "%" in host or host == "localhost"
            or host.endswith((".localhost", ".local", ".internal", ".home.arpa", ".lan", ".intranet"))):
        refuse()
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None:
        if _bad_ip(str(ip)):
            refuse()
    else:
        try:
            ascii_host = host.encode("idna").decode("ascii")
        except UnicodeError:
            refuse()
        labels = ascii_host.split(".")
        if (len(ascii_host) > 253 or len(labels) < 2
                or any(not HOST_LABEL.fullmatch(label) for label in labels)
                or all(NUMERIC_LABEL.fullmatch(label) for label in labels)):
            refuse()
        if resolve:
            for addr in _resolve(ascii_host):
                if _bad_ip(addr):
                    refuse()
    return clean


# ---- bounded process runner

def _flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _kill(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=5, check=False, creationflags=_flags())
        except (OSError, subprocess.SubprocessError):
            pass
    else:
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(timeout=3)
    except (OSError, subprocess.SubprocessError):
        pass


def _run(args, timeout: float) -> tuple[int, str, str]:
    """Run one program with no shell, killing its process tree on timeout."""
    if not args or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ObscuraError("The lookup could not run.")
    try:
        proc = subprocess.Popen([str(a) for a in args], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, encoding="utf-8", errors="replace", creationflags=_flags())
    except (OSError, ValueError) as exc:
        raise ObscuraError("The built-in browser could not start.") from exc
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        _kill(proc)
        try:
            proc.communicate(timeout=1)
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
        raise ObscuraError("The lookup timed out.") from exc
    return proc.returncode, out or "", err or ""


def _detail(text: str) -> str:
    clean = ANSI.sub("", text or "").replace("Error:", " ")
    return " ".join(clean.split())[:160].rstrip(" .")


def _plain(text) -> str:
    if not isinstance(text, str):
        return ""
    return " ".join(html.unescape(TAGS.sub(" ", text)).split())


def _tidy(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    out, blank = [], False
    for line in text.split("\n"):
        line = line.rstrip()
        if line:
            out.append(line)
            blank = False
        elif not blank:
            out.append("")
            blank = True
    return "\n".join(out).strip()


def fetch(url: str, dump: str = "markdown", timeout: float = SEARCH_TIMEOUT,
          max_chars: int = MAX_PAGE_CHARS) -> str:
    """Fetch one public page with Obscura as text, Markdown, HTML, links or the original body."""
    address = validate_url(url)
    if dump not in ("markdown", "text", "html", "links", "original"):
        raise ValueError("Choose a supported page format.")
    binary = binary_path()
    if binary is None:
        raise ObscuraError("The built-in browser is not installed.")
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        timeout = SEARCH_TIMEOUT
    if not isinstance(max_chars, int) or max_chars < 1:
        max_chars = MAX_PAGE_CHARS
    with tempfile.TemporaryDirectory(prefix="skyfall-obscura-") as folder:
        out = Path(folder) / "page.out"
        args = [binary, "fetch", address, "--dump", dump, "--quiet",
                "--timeout", str(max(1, int(round(timeout)))), "--output", out]
        code, stdout, stderr = _run(args, timeout + 8)
        if code != 0:
            detail = _detail(stderr or stdout)
            raise ObscuraError("The page could not be opened" + (f" ({detail})" if detail else "") + ".")
        try:
            with open(out, "r", encoding="utf-8", errors="replace") as handle:
                text = handle.read(max_chars + 1)
        except OSError:
            text = ""
        if not text and stdout:
            text = stdout[: max_chars + 1]
    truncated = len(text) > max_chars
    text = text[:max_chars]
    if dump != "original":
        text = _tidy(text)
    text = text.strip()
    if not text:
        return ""
    if len(text) > max_chars:
        text, truncated = text[:max_chars].rstrip(), True
    return text + TRUNCATED if truncated else text


# ---- search results

class _StartpageParser(HTMLParser):
    """Collect the title, address and snippet of each result on a Startpage page."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.current = None
        self.in_title = False
        self.in_snippet = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        classes = (values.get("class") or "").split()
        if tag == "a" and "result-title" in classes and "result-link" in classes:
            self.current = {"url": (values.get("href") or "").strip(), "title": "", "snippet": ""}
            self.rows.append(self.current)
            self.in_title = self.in_snippet = False
            self.parts = []
        elif self.current is not None:
            if tag == "h2" and not self.current["title"] and not self.in_title and not self.in_snippet:
                self.in_title = True
                self.parts = []
            elif tag == "p" and "description" in classes and not self.in_snippet and not self.in_title:
                self.in_snippet = True
                self.parts = []

    def handle_data(self, data):
        if self.in_title or self.in_snippet:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "h2" and self.in_title:
            self.in_title = False
            self.current["title"] = _plain("".join(self.parts))
        elif tag == "p" and self.in_snippet:
            self.in_snippet = False
            self.current["snippet"] = _plain("".join(self.parts))


def parse_startpage(text: str, limit: int = DEFAULT_RESULTS) -> list[dict]:
    """Read web results from a rendered Startpage search page."""
    if not isinstance(text, str) or not text.strip():
        raise ObscuraError("The web search answer could not be read.")
    parser = _StartpageParser()
    try:
        parser.feed(text)
        parser.close()
    except Exception as exc:  # noqa: BLE001 - malformed markup is a failed search
        raise ObscuraError("The web search answer could not be read.") from exc
    if not parser.rows:
        lower = text.lower()
        if any(mark in lower for mark in ("anubis", "captcha", "verification required",
                                           "challenge-platform", "are you a robot")):
            raise ObscuraError("The web search answer could not be read.")
        return []
    try:
        limit = max(1, int(limit))
    except (TypeError, ValueError):
        limit = DEFAULT_RESULTS
    rows, seen = [], set()
    for item in parser.rows:
        title = _plain(item["title"])
        raw = item["url"]
        try:
            host = (urlsplit(raw).hostname or "").lower()
            if host == "startpage.com" or host.endswith(".startpage.com"):
                continue
            address = validate_url(raw, resolve=False)
        except ValueError:
            continue
        if not title or address in seen:
            continue
        seen.add(address)
        rows.append({"source": "web", "title": title[:160], "url": address,
                     "snippet": _plain(item["snippet"])[:300]})
        if len(rows) >= limit:
            break
    return rows


def parse_wikipedia(text: str, limit: int = DEFAULT_RESULTS) -> list[dict]:
    try:
        data = json.loads(text)
    except (ValueError, TypeError) as exc:
        raise ObscuraError("The encyclopedia answer could not be read.") from exc
    pages = ((data or {}).get("query") or {}).get("pages") if isinstance(data, dict) else None
    if not isinstance(pages, dict):
        return []
    found = []
    for page in pages.values():
        if not isinstance(page, dict):
            continue
        title = _plain(page.get("title"))
        snippet = _plain(page.get("extract"))
        if not title or not snippet:
            continue
        index = page.get("index")
        found.append((index if isinstance(index, int) else 10**6, title, snippet))
    found.sort(key=lambda row: row[0])
    rows = []
    for _index, title, snippet in found[:limit]:
        address = "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"), safe="()_-")
        rows.append({"source": "wikipedia", "title": title[:160], "url": address, "snippet": snippet[:500]})
    return rows


def _web_url(query: str) -> str:
    return "https://www.startpage.com/sp/search?" + urlencode({"query": query, "language": "english"})


def _wiki_url(query: str, limit: int) -> str:
    return "https://en.wikipedia.org/w/api.php?" + urlencode({
        "action": "query", "generator": "search", "gsrsearch": query, "gsrlimit": str(limit),
        "prop": "extracts", "exintro": "1", "explaintext": "1", "format": "json", "utf8": "1",
    })


# ---- lookup and evidence

def clean_query(value) -> str:
    if not isinstance(value, str):
        raise ValueError("Enter a fact or question to check.")
    text = " ".join(value.split())
    if not text:
        raise ValueError("Enter a fact or question to check.")
    if len(text) > MAX_QUERY:
        raise ValueError("Enter a shorter fact to check.")
    if not text.isprintable():
        raise ValueError("Enter a fact or question to check.")
    return text


def _web_lookup(text: str, count: int) -> tuple[list[dict], str]:
    try:
        page = fetch(_web_url(text), dump="html", timeout=SEARCH_TIMEOUT, max_chars=SEARCH_PAGE_LIMIT)
        return parse_startpage(page, count), ""
    except (ObscuraError, ValueError) as exc:
        return [], str(exc)


def _reference_lookup(text: str, count: int) -> tuple[list[dict], str]:
    try:
        raw = fetch(_wiki_url(text, count), dump="original", timeout=SEARCH_TIMEOUT, max_chars=RAW_LIMIT)
        return parse_wikipedia(raw, count), ""
    except (ObscuraError, ValueError) as exc:
        return [], str(exc)


def verify(query, limit: int = DEFAULT_RESULTS) -> dict:
    """Short evidence for a claim from public web results and Wikipedia."""
    text = clean_query(query)
    try:
        count = max(1, min(int(limit), 5))
    except (TypeError, ValueError):
        count = DEFAULT_RESULTS
    with ThreadPoolExecutor(max_workers=2) as pool:
        web_job = pool.submit(_web_lookup, text, count)
        reference_job = pool.submit(_reference_lookup, text, count)
        web, web_error = web_job.result()
        reference, reference_error = reference_job.result()
    if web_error and reference_error:
        raise ObscuraError("The lookup failed. Check that this PC is online, then try again.")
    # Wikipedia is usually in both; show it once, as the fuller reference extract.
    known = {row["url"].rstrip("/") for row in reference}
    web = [row for row in web if row["url"].rstrip("/") not in known]
    result = {"ok": True, "query": text, "web": web, "reference": reference}
    missing = []
    if web_error:
        missing.append("web search")
    if reference_error:
        missing.append("encyclopedia")
    if missing:
        result["missing"] = missing
    if not web and not reference:
        result["note"] = "No matching results were found. Say you could not verify it."
    else:
        result["note"] = NOTE
    return result


def lookup(query, url=None) -> dict:
    """Check a fact, or read one public page when the user named an address."""
    text = clean_query(query)
    if url is not None:
        address = validate_url(url)
        page = fetch(address, dump="markdown", timeout=SEARCH_TIMEOUT, max_chars=MAX_PAGE_CHARS)
        if not page:
            raise ObscuraError("That page had no readable text.")
        return {"ok": True, "query": text, "url": address, "text": page, "note": PAGE_NOTE}
    return verify(text)


def summary_text(result: dict) -> str:
    lines = ["Sources for: " + str(result.get("query", ""))]
    for group in ("web", "reference"):
        for row in (result.get(group) or [])[:DEFAULT_RESULTS]:
            lines.append("")
            title = str(row.get("title", ""))
            address = str(row.get("url", ""))
            lines.append(title + (" - " + address if address else ""))
            if row.get("snippet"):
                lines.append(str(row["snippet"]))
    if not any(result.get(group) for group in ("web", "reference")):
        lines.append(result.get("note") or "No matching results were found.")
    elif result.get("note"):
        lines.append("")
        lines.append(str(result["note"]))
    missing = result.get("missing") or []
    if missing:
        lines.append("")
        lines.append("A source did not answer." if len(missing) == 1 else "Some sources did not answer.")
    return "\n".join(lines)[:4000]


def status() -> dict:
    """Whether the browser is installed and its version, without any path."""
    binary = binary_path()
    if binary is None:
        return {"found": False, "version": ""}
    try:
        code, out, err = _run([binary, "--version"], STATUS_TIMEOUT + 2)
    except ObscuraError:
        return {"found": True, "version": ""}
    if code != 0:
        return {"found": True, "version": ""}
    match = re.search(r"\b(\d+\.\d+(?:\.\d+)?)\b", out + " " + err)
    return {"found": True, "version": match.group(1) if match else ""}


# ---- request field, memory and the Live tool

def check(value, req):
    if not isinstance(value, bool):
        raise ValueError("The fact checking setting could not be read.")


hooks.request_field("obscura", validate=check)


def enabled(req) -> bool:
    return req.get("obscura") is True


@hooks.memory_lines
def memory(ctx):
    req = ctx.request
    if not enabled(req) or req.get("vendor") in ("controls", "fake") or not hasattr(ctx, "config"):
        return []
    if binary_path() is None:
        return []
    return [LIVE_LINE if isinstance(req.get("live"), dict) else TASK_LINE]


LIVE_TOOL = ToolSpec(
    "obscura_verify",
    "Look up a fact on the public web with Skyfall's own browser and return short evidence with source "
    "links. Use it before stating a date, number, name, version or quote you are not sure of, or when the "
    "user asks you to check something. Never put screen text or personal details in the query. Give a "
    "public http or https url only when the user named one to read. Results can be wrong or incomplete: "
    "compare the sources and say when they do not agree.",
    {"type": "object", "required": ["query"], "properties": {
        "query": {"type": "string", "description": "A short fact, question or claim to check, up to 300 characters."},
        "url": {"type": "string", "description": "Optional public http or https page to read instead of searching."},
    }},
)


def live_tool(ctx):
    """The Live host tool `obscura_verify` for this session."""
    spec = LIVE_TOOL

    async def call(agent, args):
        if getattr(ctx, "stopping", False):
            return {"ok": False, "error": "The lookup stopped with the task."}
        if not isinstance(args, dict):
            return {"ok": False, "error": "Give a fact or question to check."}
        if set(args) - {"query", "url"}:
            return {"ok": False, "error": "Give a fact or question to check."}
        query, url = args.get("query"), args.get("url")
        if not isinstance(query, str) or not query.strip():
            return {"ok": False, "error": "Give a fact or question to check."}
        if url is not None and not isinstance(url, str):
            return {"ok": False, "error": "Use a public http or https address."}
        try:
            result = await asyncio.to_thread(lookup, query, url)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        except ObscuraError as exc:
            return {"ok": False, "error": str(exc)}
        except Exception:  # noqa: BLE001 - never show a traceback to the model
            return {"ok": False, "error": "The lookup could not run."}
        return result

    return spec, call


@hooks.on_start
def start(ctx):
    if not enabled(ctx.request) or not isinstance(ctx.request.get("live"), dict) or binary_path() is None:
        return
    ctx.state["live_tools"] = ctx.state.get("live_tools", ()) + (live_tool(ctx),)


@hooks.settings_query("obscura-status")
def obscura_status(args):
    if args:
        raise ValueError("This question takes no details.")
    return status()


@hooks.settings_query("obscura-verify")
def obscura_verify(args):
    if len(args) != 1:
        raise ValueError("Enter one fact or question to check.")
    try:
        result = verify(args[0])
    except ObscuraError as exc:
        raise ValueError(str(exc)) from exc
    return {"text": summary_text(result), "query": result["query"]}
