"""Try-it demos, Find page, catalog.json, deals strip and agent files for the Tidy Byte Tools site.

Called from build.py (tryit.bind(build) first). Everything here is static output for GitHub Pages.
Python demos run the same free CLI code (MIT) in the visitor's browser with Pyodide, inside a Web Worker.
JS demos are small, plain ports. Nothing is uploaded.
"""
from __future__ import annotations

import html
import json
import shutil
import zipfile
from pathlib import Path

B = None  # the build module

PRODUCTS = Path("/workspace/products")
PYODIDE_VERSION = "0.29.5"
PYODIDE_URL = f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/"
JSON_REPAIR_WHEEL = "json_repair-0.64.10-py3-none-any.whl"
PDFMINER_WHEEL = "pdfminer_six-20260107-py3-none-any.whl"
PDFPLUMBER_WHEEL = "pdfplumber-0.11.11-py3-none-any.whl"
# Copied as-is from src/vendor into assets/py (code from our free MIT tools, plus two pure-Python wheels from PyPI).
VENDOR_COPY = ["pdf_table_pull_lite.py", "pdf_table_preview.py", "doc2md_lite.py", "sample-table.pdf", PDFMINER_WHEEL, PDFPLUMBER_WHEEL]
PDF_PACKAGES = ["pillow", "cryptography", "charset-normalizer"]

# Source files for the Python demos: (source path, name inside the browser's /tbt folder).
PY_SOURCES = {
    "n8n_lint.py": PRODUCTS / "gh-free-kits/n8n-lint/skills/n8n-lint/scripts/n8n_lint.py",
    "json_shaper_lite.py": PRODUCTS / "json-shaper-lite/json_shaper_lite.py",
    "md_chunk_lite.py": PRODUCTS / "md-chunk-lite/md_chunk_lite.py",
    "json_repair_lite.py": PRODUCTS / "json-repair-lite/json_repair_lite.py",
    "base64_lite.py": PRODUCTS / "base64-lite/base64_lite.py",
    "hash_lite.py": PRODUCTS / "hash-lite/hash_lite.py",
}
N8N_CATALOG = PRODUCTS / "gh-free-kits/n8n-lint/skills/n8n-lint/scripts/node_catalog.json"


def bind(build_module) -> None:
    global B
    B = build_module


def e(s) -> str:
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- samples

N8N_SAMPLE = json.dumps({
    "name": "New signup to Slack",
    "nodes": [
        {"id": "1", "name": "Signup Webhook", "type": "n8n-nodes-base.webhook", "typeVersion": 2,
         "position": [0, 0], "parameters": {"httpMethod": "POST", "path": "signup"}},
        {"id": "2", "name": "Get User", "type": "n8n-nodes-base.httpRequst", "typeVersion": 4.2,
         "position": [220, 0], "parameters": {"url": "=https://api.example.com/users/{{ $json.body.id }}"}},
        {"id": "3", "name": "Post to Slack", "type": "n8n-nodes-base.slack", "typeVersion": 2.3,
         "position": [440, 0], "parameters": {"text": "New user: {{ $('Get Usr').item.json.name }}"}},
    ],
    "connections": {
        "Signup Webhook": {"main": [[{"node": "Get User", "type": "main", "index": 0}]]},
        "Get User": {"main": [[{"node": "Post to Slack", "type": "main", "index": 0}]]},
    },
}, indent=2)

SHAPER_SAMPLE = """| Product | Price | In stock |
|---|---|---|
| Widget | 9.50 | true |
| Gadget | 24 | false |
| Gizmo |  | yes |
"""

MD_SAMPLE = """# Garden Guide

Welcome! This guide helps you start a small garden.

## Tools

You need a shovel, a rake and gloves.

## Planting

### Tomatoes

Plant tomatoes after the last frost. Give them sun.

```python
# This is not a heading
def water(plant):
    return plant + " is wet"
```

### Beans
Beans grow fast. Water them in the morning, and pick them when they are long and firm.
"""

REPAIR_SAMPLE = """Sure! Here is the JSON you asked for:
```json
{
  name: 'Ada Lovelace',
  "skills": ["math", "notes",],
  "born": 1815, // year
  "active": True,
  "bio": "First program
"""

LINK_SAMPLE = """# Docs

Read the [install guide](#install) first.
See the [setup steps](#set-up) and the [FAQ](https://example.com/faq).
Our old page is [here](http://example.com/old).
This link is empty: [click]().
This one has a typo: [home](htps://example.com).
Same link twice: [FAQ again](https://example.com/faq).
A reference link: [pricing][prices]

## Install

<a href="https://example.com/download">Download</a>
"""


def _mojibake(s: str) -> str:
    """Make the classic broken text (UTF-8 read as Windows-1252) for the sample."""
    out = []
    for b in s.encode("utf-8"):
        try:
            out.append(bytes([b]).decode("cp1252"))
        except UnicodeDecodeError:
            out.append(chr(b))
    return "".join(out)


CHARFIX_SAMPLE = "name,city,note\n" + _mojibake(
    "José García,São Paulo,it’s paid\nZoë Müller,Zürich,café order\nNiño Peña,Cancún,naïve résumé\n"
)

# ---------------------------------------------------------------- demos
# engine "py": run the free CLI's main(argv) in Pyodide. engine "js": built into tryit.js.
# Option types: select (flag + value), check (flag), number (flag + value), multi (flag + comma list).


EMAIL_SAMPLE = """ana@gmail.com
bob@gmial.com
info@example.org
test@mailinator.com
not-an-email
"""

DOC_SAMPLE = """<html><head><title>Garden guide</title></head><body>
<nav>Home | Shop | Contact</nav>
<h1>Start a small garden</h1>
<p>Welcome! You need <b>three things</b>: a shovel, a rake and <a href="https://example.com/gloves">gloves</a>.</p>
<h2>What to plant</h2>
<table><tr><th>Plant</th><th>When</th></tr><tr><td>Tomatoes</td><td>After the last frost</td></tr><tr><td>Lettuce</td><td>Early spring</td></tr></table>
<footer>Copyright</footer>
</body></html>
"""

DEMOS = {
    "n8n-lint-free": {
        "id": "n8n-lint", "engine": "py", "title": "Check an n8n workflow",
        "what": "Paste an n8n workflow (JSON). It finds typos in node names, broken connections, bad expressions, open webhooks and leaked keys.",
        "input_label": "n8n workflow JSON", "input_name": "workflow.json", "sample": N8N_SAMPLE,
        "module": "n8n_lint", "files": ["n8n_lint.py", "node_catalog.json"], "argv": ["workflow.json"],
        "options": [{"type": "check", "flag": "--strict", "label": "Strict (warnings count as failures)"}],
        "same_as": "python3 n8n_lint.py workflow.json",
        "cli": ["git clone https://github.com/tidybytetools/n8n-lint", "cd n8n-lint/skills/n8n-lint/scripts", "python3 n8n_lint.py workflow.json"],
        "limits": "Same 27 rules as the free linter. The node list is from n8n 2.49.6.",
        "out_name": "n8n-lint-report.txt",
    },
    "json-shaper": {
        "id": "json-shaper", "engine": "py", "title": "Turn a table or notes into JSON",
        "what": "Paste a Markdown table, CSV, or key: value notes. You get clean JSON with real numbers, true/false and null.",
        "input_label": "Table, CSV or notes", "input_name": "input.txt", "sample": SHAPER_SAMPLE,
        "module": "json_shaper_lite", "files": ["json_shaper_lite.py"], "argv": ["input.txt"],
        "options": [{"type": "select", "flag": "-f", "label": "Input type", "default": "auto",
                     "choices": [["auto", "Find it for me"], ["markdown", "Markdown table"], ["csv", "CSV or TSV"], ["kv", "key: value notes"]]}],
        "same_as": "json-shaper-lite input.txt",
        "cli": ["pipx install json-shaper-lite", "json-shaper-lite input.txt"],
        "limits": "This is the free lite tool. The paid version also reads app logs and splits US addresses.",
        "out_name": "output.json",
    },
    "markdown-chunker": {
        "id": "md-chunk", "engine": "py", "title": "Split Markdown into chunks",
        "what": "Paste Markdown. Each chunk keeps its heading path and line numbers, ready for AI search (RAG).",
        "input_label": "Markdown", "input_name": "guide.md", "sample": MD_SAMPLE,
        "module": "md_chunk_lite", "files": ["md_chunk_lite.py"], "argv": ["guide.md", "-o", "-"],
        "options": [
            {"type": "number", "flag": "--max-chars", "label": "Biggest chunk (characters)", "default": 400, "min": 50, "max": 20000},
            {"type": "check", "flag": "--prefix-path", "label": "Start each chunk with its heading path"},
        ],
        "same_as": "md-chunk-lite guide.md -o -",
        "cli": ["pipx install md-chunk-lite", "md-chunk-lite guide.md -o -"],
        "limits": "Free lite tool. The Apify version runs on many files and URLs in the cloud.",
        "out_name": "chunks.jsonl",
    },
    "json-repair-lite": {
        "id": "json-repair", "engine": "py", "title": "Repair broken JSON",
        "what": "Paste broken JSON, like a cut-off answer from an AI model. You get valid JSON back.",
        "input_label": "Broken JSON", "input_name": "broken.json", "sample": REPAIR_SAMPLE,
        "module": "json_repair_lite", "files": ["json_repair_lite.py", JSON_REPAIR_WHEEL], "argv": ["broken.json"],
        "options": [{"type": "check", "flag": "--json-lines", "label": "Each line is its own JSON document"}],
        "same_as": "json-repair-lite broken.json",
        "cli": ["pipx install json-repair-lite", "json-repair-lite broken.json"],
        "limits": "Free lite tool. It uses the open source json-repair library (MIT).",
        "out_name": "fixed.json",
    },
    "base64-lite": {
        "id": "base64", "engine": "py", "title": "Encode or decode Base64",
        "what": "Paste text or Base64, or open a file. Auto mode decodes Base64 and encodes anything else.",
        "input_label": "Text or Base64", "input_name": "input.txt", "sample": "Hello from Tidy Byte Tools!",
        "module": "base64_lite", "files": ["base64_lite.py"], "argv": ["input.txt", "-q"], "binary_ok": True,
        "options": [
            {"type": "select", "flag": "--action", "label": "Action", "default": "auto",
             "choices": [["auto", "Auto"], ["encode", "Encode"], ["decode", "Decode"]]},
            {"type": "check", "flag": "--url-safe", "label": "URL-safe letters (- and _)"},
            {"type": "check", "flag": "--data-uri", "label": "Make a data: URI"},
        ],
        "same_as": "base64-lite input.txt",
        "cli": ["pipx install base64-lite", "base64-lite input.txt"],
        "limits": "Files stay in your browser. If the decoded result is not text, the tool says so; on your computer, add --output to save it as a file.",
        "out_name": "output.txt",
    },
    "hash-lite": {
        "id": "hash", "engine": "py", "title": "Hash text or a file",
        "what": "Paste text or open a file. You get SHA-256, SHA-1 and MD5 (and SHA-512 if you want it), in hex and Base64.",
        "input_label": "Text to hash", "input_name": "input.bin", "sample": "hello world",
        "module": "hash_lite", "files": ["hash_lite.py"], "argv": ["input.bin", "-q"], "binary_ok": True,
        "options": [{"type": "multi", "flag": "--algorithms", "label": "Hashes", "default": ["sha256", "sha1", "md5"],
                     "choices": [["sha256", "SHA-256"], ["sha1", "SHA-1"], ["md5", "MD5"], ["sha512", "SHA-512"]]}],
        "same_as": "hash-lite input.bin",
        "cli": ["pipx install git+https://github.com/tidybytetools/hash-lite", "hash-lite input.bin"],
        "limits": "Text is hashed as UTF-8 bytes, exactly as typed. A trailing new line changes the hash.",
        "out_name": "hashes.json",
    },
    "link-check": {
        "id": "link-scan", "engine": "js", "title": "Find link problems in a page",
        "what": "Paste Markdown or HTML. It lists every link and flags the ones it can tell are wrong without visiting them.",
        "input_label": "Markdown or HTML", "input_name": "page.md", "sample": LINK_SAMPLE,
        "options": [],
        "same_as": "",
        "cli": ["pipx install link-check-lite", "link-check-lite links.txt"],
        "limits": "Your browser can't visit other websites for us, so this demo does not check for 404s or redirects. The free command line tool does: it visits each link and prints OK or FAIL with the status code.",
        "out_name": "link-report.txt",
    },
    "csv-char-fix": {
        "id": "char-fix", "engine": "js", "title": "Fix weird characters",
        "what": "Paste text with broken letters like JosÃ© or itâ€™s. You see it fixed right away.",
        "input_label": "Text or CSV with broken letters", "input_name": "contacts.csv", "sample": CHARFIX_SAMPLE,
        "options": [],
        "same_as": "",
        "cli": ["python fix_chars.py contacts.csv", "# writes contacts-fixed.csv, ready for Excel"],
        "limits": "This demo shows the first 200 lines on screen. The $1 tool fixes whole files of any size on your computer and saves them so Excel opens them right.",
        "max_lines": 200,
        "out_name": "fixed.csv",
    },
    "pdf-table-pull": {
        "id": "pdf-tables", "engine": "py", "title": "Preview the tables in a PDF",
        "what": "Open a PDF that has real text (not a scan). You see each table it finds in the first 3 pages as CSV, and a list of any scanned pages it skipped.",
        "input_label": "Your PDF (it stays in this tab)", "input_name": "input.pdf", "sample": "",
        "module": "pdf_table_preview",
        "files": ["pdf_table_pull_lite.py", "pdf_table_preview.py", PDFMINER_WHEEL, PDFPLUMBER_WHEEL],
        "packages": PDF_PACKAGES, "argv": ["input.pdf"], "binary_ok": True, "binary_only": True,
        "accept": ".pdf,application/pdf", "max_mb": 3, "sample_file": "sample-table.pdf",
        "rate": [8, 60], "download_note": "about 25 MB, once",
        "options": [
            {"type": "select", "flag": "--strategy", "label": "Table type", "default": "auto",
             "choices": [["auto", "Find it for me"], ["lines", "Tables with lines"], ["text", "Tables without lines"]]},
        ],
        "same_as": "pdf-table-pull-lite input.pdf",
        "cli": ["pipx install pdf-table-pull-lite", "pdf-table-pull-lite input.pdf"],
        "limits": "This preview reads the first 3 pages, shows up to 12 rows per table, and takes files up to 3 MB. The free command line tool reads every page and saves each table as a CSV file. It cannot read scanned pages; the paid version can.",
        "out_name": "tables-preview.csv",
    },
    "doc2md": {
        "id": "to-markdown", "engine": "py", "title": "Turn a web page or PDF into Markdown",
        "what": "Paste the HTML of a page, or open a saved .html file or a text PDF. You get clean Markdown with the tables kept. You can also try a link, but most sites do not let a browser read them (see the note below).",
        "input_label": "HTML to convert (or open a .html or .pdf file)", "input_name": "input.html", "sample": DOC_SAMPLE,
        "module": "doc2md_lite",
        "files": ["doc2md_lite.py", PDFMINER_WHEEL, PDFPLUMBER_WHEEL],
        "packages": PDF_PACKAGES + ["beautifulsoup4"], "argv": ["{input}", "-o", "-", "-q", "--ocr", "off"],
        "binary_ok": True, "pdf_input": True, "url_fetch": True, "accept": ".html,.htm,.txt,.pdf,text/html,application/pdf",
        "max_mb": 3, "rate": [8, 60], "download_note": "about 25 MB, once",
        "options": [],
        "same_as": "doc2md-lite input.html -o -",
        "cli": ["pipx install doc2md-lite", "doc2md-lite input.html -o -"],
        "limits": "A link only works here if that site allows browsers to read it, and most do not. If it fails, view the page source, copy it, and paste it above. The free command line tool does not download pages either, so save the page first. The paid actor on Apify takes page links directly.",
        "out_name": "page.md",
    },
    "email-verifier": {
        "id": "email-check", "engine": "js", "title": "Check an email address",
        "what": "Type one or a few addresses (up to 20, one per line). It checks the shape, asks DNS if the domain takes email, and flags throwaway inboxes, shared inboxes like info@ and typos like gmial.com.",
        "input_label": "Email addresses, one per line", "input_name": "list.txt", "sample": EMAIL_SAMPLE,
        "max_lines": 20, "rate": [10, 60],
        "options": [],
        "same_as": "",
        "cli": ["pipx install git+https://github.com/tidybytetools/email-check-lite", "email-check-lite --file list.txt --doh"],
        "limits": "To look up the mail server, your browser asks the public DNS services of Cloudflare, then Google, for the domain only (for example gmail.com), never the part before the @. This page never sees your addresses or stores them. It does not contact the mailbox, so it cannot prove a mailbox exists. The throwaway list is short (20 domains); the paid actor on Apify has over 10,000.",
        "out_name": "email-check.txt",
    },
}

ENGINE_LABEL = {"py": "Runs the real Python tool in your browser", "js": "Runs instantly in your browser"}


# ---------------------------------------------------------------- helpers

def _versions(tool):
    return tool.get("versions") or []


def _is_free(price) -> bool:
    return str(price or "").strip().lower() in {"free", "$0", "0"}


def paid_twins(tool) -> list[dict]:
    out = []
    for v in _versions(tool):
        if v.get("url") and not _is_free(v.get("price")):
            out.append(v)
    return out


def free_links(tool) -> list[tuple[str, str]]:
    links = []
    for v in _versions(tool):
        if _is_free(v.get("price")) or "free" in (v.get("label") or "").lower():
            if v.get("url"):
                links.append((f'{v["label"]} ({v["place"]})', v["url"]))
            for label, url in v.get("urls") or []:
                links.append((f'{v["label"]}: {label}', url))
    seen, uniq = set(), []
    for label, url in links:
        if url not in seen:
            seen.add(url)
            uniq.append((label, url))
    return uniq


def _copy_icon() -> str:
    return ('<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/>'
            '<path d="M5 15V6a2 2 0 0 1 2-2h9"/></svg>')


def _options_html(demo) -> str:
    did = demo["id"]
    parts = []
    for i, opt in enumerate(demo.get("options") or []):
        oid = f"{did}-opt{i}"
        t = opt["type"]
        if t == "select":
            choices = "".join(
                f'<option value="{e(v)}"{" selected" if v == opt.get("default") else ""}>{e(lbl)}</option>'
                for v, lbl in opt["choices"])
            parts.append(f'<label class="opt" for="{oid}"><span>{e(opt["label"])}</span>'
                         f'<select id="{oid}" data-opt="select" data-flag="{e(opt["flag"])}">{choices}</select></label>')
        elif t == "check":
            parts.append(f'<label class="opt opt-check" for="{oid}"><input id="{oid}" type="checkbox" data-opt="check" '
                         f'data-flag="{e(opt["flag"])}"> <span>{e(opt["label"])}</span></label>')
        elif t == "number":
            parts.append(f'<label class="opt" for="{oid}"><span>{e(opt["label"])}</span><input id="{oid}" type="number" '
                         f'inputmode="numeric" data-opt="number" data-flag="{e(opt["flag"])}" value="{e(opt["default"])}" '
                         f'min="{e(opt.get("min", 1))}" max="{e(opt.get("max", 100000))}"></label>')
        elif t == "multi":
            boxes = "".join(
                f'<label class="opt-check"><input type="checkbox" value="{e(v)}"{" checked" if v in opt["default"] else ""}> {e(lbl)}</label>'
                for v, lbl in opt["choices"])
            parts.append(f'<fieldset class="opt opt-multi" data-opt="multi" data-flag="{e(opt["flag"])}">'
                         f'<legend>{e(opt["label"])}</legend>{boxes}</fieldset>')
    return f'<div class="tryit-opts">{"".join(parts)}</div>' if parts else ""


def cli_html(demo) -> str:
    code = "\n".join(demo["cli"])
    return f'''
      <div class="tryit-cli">
        <div class="tryit-cli-head"><h3>Run it on your computer</h3>
          <button type="button" class="btn btn-sm btn-secondary" data-copy="cli">{_copy_icon()}<span>Copy</span></button></div>
        <pre><code>{e(code)}</code></pre>
      </div>'''


def upgrade_html(tool) -> str:
    twins = paid_twins(tool)
    frees = free_links(tool)
    rows = []
    for v in twins:
        rows.append(f'<a class="btn btn-primary" href="{e(v["url"])}">{e(v["label"])} · {e(v["place"])} · {e(v["price"])}</a>')
    free_html = ""
    if frees:
        free_html = '<p class="tryit-free">Free downloads: ' + ", ".join(
            f'<a href="{e(u)}">{e(lbl)}</a>' for lbl, u in frees) + ".</p>"
    if not rows and not free_html:
        return ""
    head = "Want the full version?" if rows else "Get it free"
    return f'''
      <div class="tryit-upgrade">
        <h3>{head}</h3>
        <div class="btn-row">{"".join(rows)}</div>
        {free_html}
      </div>'''


def try_section_html(tool) -> str:
    demo = DEMOS.get(tool["slug"])
    if not demo:
        return ""
    did = demo["id"]
    cfg = {
        "id": did, "engine": demo["engine"], "module": demo.get("module"),
        "files": [B.P("/assets/py/" + f) for f in demo.get("files", [])],
        "argv": demo.get("argv", []), "inputName": demo["input_name"], "binaryOk": bool(demo.get("binary_ok")),
        "maxLines": demo.get("max_lines"), "outName": demo.get("out_name", "output.txt"),
        "worker": B.P("/assets/js/py-worker.js"),
        "packages": demo.get("packages", []), "binaryOnly": bool(demo.get("binary_only")), "pdfInput": bool(demo.get("pdf_input")),
        "maxMB": demo.get("max_mb", 5), "rate": demo.get("rate"), "urlFetch": bool(demo.get("url_fetch")),
        "sampleFile": B.P("/assets/py/" + demo["sample_file"]) if demo.get("sample_file") else None,
    }
    same = (f'<p class="tryit-same">Same as running <code>{e(demo["same_as"])}</code></p>' if demo.get("same_as") else "")
    accept = f' accept="{e(demo["accept"])}"' if demo.get("accept") else ""
    file_btn = (f'<label class="btn btn-sm btn-secondary tryit-file">{"Open a PDF" if demo.get("binary_only") else "Open a file"}<input type="file" data-file{accept} class="sr-only"></label>')
    url_row = ('<div class="tryit-url"><label class="tryit-label" for="' + did + '-url">Or try a page link (works only for sites that allow it)</label>'
               '<div class="btn-row"><input id="' + did + '-url" type="url" inputmode="url" data-url placeholder="https://example.com/page" autocomplete="off" spellcheck="false">'
               '<button type="button" class="btn btn-sm btn-secondary" data-fetch>Get page</button></div></div>') if demo.get("url_fetch") else ""
    readonly = ' readonly placeholder="Press Open a PDF, or Use the example."' if demo.get("binary_only") else ""
    rows = 4 if demo.get("binary_only") else 12
    first_note = (f'<p class="tryit-note">The first run downloads Python for your browser ({e(demo.get("download_note", "about 7 MB, once"))}). '
                  'After that it is fast. Your text never leaves this page.</p>' if demo["engine"] == "py" else
                  '<p class="tryit-note">Your text never leaves this page.</p>')
    return f'''
    <section class="tryit" id="try" aria-labelledby="try-{did}-h" data-tryit>
      <script type="application/json" data-config>{json.dumps(cfg)}</script>
      <div class="tryit-head">
        <p class="tryit-kicker"><span class="dot" aria-hidden="true"></span>{e(ENGINE_LABEL[demo["engine"]])}</p>
        <h2 id="try-{did}-h">Try it here: {e(demo["title"].lower()[:1] + demo["title"][1:])}</h2>
        <p>{e(demo["what"])}</p>
      </div>
      <div class="tryit-grid">
        <div class="tryit-in">
          <label class="tryit-label" for="{did}-input">{e(demo["input_label"])}</label>
          <textarea id="{did}-input" data-input spellcheck="false" autocomplete="off" autocapitalize="off" rows="{rows}"{readonly}>{e(demo["sample"])}</textarea>
          {url_row}
          <textarea hidden data-sample>{e(demo["sample"])}</textarea>
          {_options_html(demo)}
          <div class="btn-row">
            <button type="button" class="btn btn-primary" data-run>Run</button>
            <button type="button" class="btn btn-sm btn-secondary" data-reset>Use the example</button>
            <button type="button" class="btn btn-sm btn-secondary" data-clear>Clear</button>
            {file_btn}
          </div>
          {first_note}
        </div>
        <div class="tryit-out">
          <div class="tryit-out-head">
            <p class="tryit-label" id="{did}-out-label">Result</p>
            <div class="btn-row">
              <button type="button" class="btn btn-sm btn-secondary" data-copy="out" disabled>{_copy_icon()}<span>Copy</span></button>
              <button type="button" class="btn btn-sm btn-secondary" data-download disabled>Save</button>
            </div>
          </div>
          <p class="tryit-status" data-status role="status" aria-live="polite">Press Run (or Ctrl + Enter).</p>
          <pre class="tryit-pre" tabindex="0" aria-labelledby="{did}-out-label"><code data-output></code></pre>
          {same}
        </div>
      </div>
      <p class="tryit-limits">{e(demo["limits"])}</p>
      {cli_html(demo)}
      {upgrade_html(tool)}
    </section>'''


def try_ld(tool, page_url: str) -> list[dict]:
    """WebApplication (the browser demo) and HowTo (run it on your computer) nodes."""
    demo = DEMOS.get(tool["slug"])
    if not demo:
        return []
    app = {
        "@type": "WebApplication",
        "name": f'{tool["name"]}: {demo["title"]} (in your browser)',
        "url": page_url + "#try",
        "description": demo["what"],
        "applicationCategory": "DeveloperApplication",
        "operatingSystem": "Any (runs in a web browser)",
        "browserRequirements": "Requires JavaScript" + (" and WebAssembly" if demo["engine"] == "py" else ""),
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "publisher": B.org_ref(),
    }
    steps = [{"@type": "HowToStep", "position": 1, "name": "Try it in your browser",
              "text": f'Open {page_url}#try, paste your input, and press Run. Nothing is uploaded.', "url": page_url + "#try"}]
    for i, line in enumerate([x for x in demo["cli"] if not x.startswith("#")], start=2):
        steps.append({"@type": "HowToStep", "position": i, "name": f"Step {i}", "text": f"Run: {line}"})
    howto = {
        "@type": "HowTo",
        "name": f'How to {demo["title"].lower()} with {tool["name"]}',
        "description": demo["what"],
        "tool": [{"@type": "HowToTool", "name": tool["name"]}],
        "step": steps,
    }
    return [app, howto]


# ---------------------------------------------------------------- assets

def write_assets(out: Path, src: Path) -> None:
    py = out / "assets" / "py"
    py.mkdir(parents=True, exist_ok=True)
    for name, path in PY_SOURCES.items():
        shutil.copyfile(path, py / name)
    cat = json.loads(N8N_CATALOG.read_text())
    slim = {k: {"v": v.get("v", []), "t": bool(v.get("t"))} for k, v in cat.items()}
    (py / "node_catalog.json").write_text(json.dumps(slim, separators=(",", ":"), sort_keys=True))
    wheel = src / "vendor" / JSON_REPAIR_WHEEL
    shutil.copyfile(wheel, py / JSON_REPAIR_WHEEL)
    with zipfile.ZipFile(wheel) as z:  # the wheel must be importable as a zip
        assert any(n.startswith("json_repair/") for n in z.namelist())
    for name in VENDOR_COPY:
        shutil.copyfile(src / "vendor" / name, py / name)
    (py / "README.txt").write_text(
        "These are copies of the free Tidy Byte Tools command line tools (MIT), used by the in-browser demos.\n"
        "json_repair wheel: https://pypi.org/project/json-repair/ (MIT).\n"
        "pdfplumber and pdfminer.six wheels (MIT), unchanged: https://pypi.org/project/pdfplumber/ and https://pypi.org/project/pdfminer.six/\n"
        "Sources: https://github.com/tidybytetools\n")
    js = out / "assets" / "js"
    js.mkdir(parents=True, exist_ok=True)
    for name in ("tryit.js", "find.js"):
        (js / name).write_text((src / name).read_text())
    worker = (src / "py-worker.js").read_text().replace("__PYODIDE_URL__", PYODIDE_URL)
    (js / "py-worker.js").write_text(worker)


# ---------------------------------------------------------------- catalog + find

PAYHIP_SLUGS = {"simple-budget-free", "paycheck-budget-planner", "simple-invoice-free", "freelancer-money-kit",
                "ats-resume-free", "job-search-kit"}
PAYHIP_SHOP = "https://payhip.com/TidyByteTools"


def _places(tool) -> list[str]:
    out = []
    for v in _versions(tool):
        place = (v.get("place") or "").lower()
        if "gumroad" in place:
            out.append("gumroad")
        if "apify" in place:
            out.append("apify")
        if "github" in place:
            out.append("github")
        if "pypi" in place:
            out.append("pypi")
    if tool.get("repos"):
        out.append("github")
    if tool["slug"] in PAYHIP_SLUGS:
        out.append("payhip")
    order = ["gumroad", "payhip", "apify", "github", "pypi"]
    return [p for p in order if p in set(out)]


PLACE_LABEL = {"gumroad": "Gumroad", "payhip": "Payhip", "apify": "Apify", "github": "GitHub", "pypi": "PyPI"}


def catalog(tools: list[dict]) -> dict:
    cats = dict(B.CATEGORIES)
    items = []
    for t in tools:
        prices = [v.get("price") for v in _versions(t) if v.get("price")]
        free = any(_is_free(p) for p in prices) or any("free" in (v.get("label") or "").lower() for v in _versions(t))
        paid = any(not _is_free(p) for p in prices)
        tr = B.I18N.tool_translations_obj(t["slug"])
        kws = sorted({k for pack in tr.values() for k in (pack.get("keywords") or [])})
        demo = DEMOS.get(t["slug"])
        items.append({
            "slug": t["slug"],
            "name": t["name"],
            "what": t["tagline"],
            "category": t["category"],
            "category_label": cats.get(t["category"], t["category"]),
            "url": f"{B.BASE}/tools/{t['slug']}/",
            "path": B.P(f"/tools/{t['slug']}/"),
            "free": free,
            "paid": paid,
            "prices": [{"place": v.get("place"), "label": v.get("label"), "price": v.get("price"),
                        "url": v.get("url") or ((v.get("urls") or [[None, None]])[0][1])} for v in _versions(t)],
            "places": _places(t),
            "try_in_browser": (f"{B.BASE}/tools/{t['slug']}/#try" if demo else None),
            "cli": (demo["cli"] if demo and demo["engine"] == "py" or (demo and t["slug"] == "link-check") else None),
            "keywords": kws,
        })
    return {
        "name": "Tidy Byte Tools catalog",
        "url": f"{B.BASE}/catalog.json",
        "updated": B.BUILD_DATE,
        "count": len(items),
        "note": "Every live product, free and paid, from our product folders. Prices are the real list prices. No ratings or counts are included because we do not show any.",
        "items": items,
    }


def write_catalog(out: Path, tools: list[dict]) -> dict:
    data = catalog(tools)
    (out / "catalog.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    return data


def _price_text(item) -> str:
    seen = []
    for p in item["prices"]:
        if p["price"] and p["price"] not in seen:
            seen.append(p["price"])
    return " · ".join(seen[:3])


def find_page(tools: list[dict], data: dict) -> str:
    cats = [(k, l) for k, l in B.CATEGORIES if any(t["category"] == k for t in tools)]
    cat_opts = "".join(f'<option value="{e(k)}">{e(l)}</option>' for k, l in cats)
    rows = []
    for it in data["items"]:
        search = " ".join([it["name"], it["slug"], it["what"], it["category_label"], " ".join(it["keywords"]),
                           " ".join(PLACE_LABEL[p] for p in it["places"])]).lower()
        badges = []
        if it["free"]:
            badges.append('<span class="tag tag-free">Free</span>')
        if it["paid"]:
            badges.append('<span class="tag">Paid</span>')
        if it["try_in_browser"]:
            badges.append('<span class="tag tag-try">Try in browser</span>')
        places = " ".join(f'<span class="tag tag-place">{e(PLACE_LABEL[p])}</span>' for p in it["places"])
        try_link = (f' <a class="find-try" href="{e(it["path"])}#try">Try it now</a>' if it["try_in_browser"] else "")
        rows.append(f'''
<li class="find-item" data-find data-slug="{e(it["slug"])}" data-cat="{e(it["category"])}" data-free="{int(it["free"])}" data-paid="{int(it["paid"])}" data-try="{int(bool(it["try_in_browser"]))}" data-places="{e(" ".join(it["places"]))}" data-name="{e(it["name"].lower())}" data-what="{e(it["what"].lower())}" data-search="{e(search)}">
  <div class="find-main">
    <h2 class="find-name"><a href="{e(it["path"])}">{e(it["name"])}</a></h2>
    <p class="find-what">{e(it["what"])}</p>
    <p class="find-meta"><span class="find-cat">{e(it["category_label"])}</span> · <span class="find-price">{e(_price_text(it))}</span>{try_link}</p>
  </div>
  <div class="find-tags">{"".join(badges)} {places}</div>
</li>''')
    place_opts = "".join(f'<option value="{k}">{v}</option>' for k, v in PLACE_LABEL.items())
    body = f'''
    <section class="page-hero find-hero">
      <div class="wrap">
        <p class="crumb"><a href="{B.P("/")}">Home</a> / Find a tool</p>
        <h1>Find the right tool</h1>
        <p class="lede">Type what you need to do, like “fix broken JSON” or “budget”. Every free and paid item from all our shops is here.</p>
        <form class="find-form" role="search" action="{B.P("/find/")}" method="get" data-find-form>
          <div class="search find-search">
            <label class="sr-only" for="find-q">What do you need to do?</label>
            <input id="find-q" name="q" type="search" placeholder="Try: csv, n8n, budget, pdf tables" autocomplete="off" enterkeyhint="search">
            <kbd class="find-kbd" aria-hidden="true">/</kbd>
          </div>
          <div class="find-filters">
            <label><span>Price</span><select name="price" id="find-price"><option value="">Free and paid</option><option value="free">Free</option><option value="paid">Paid</option></select></label>
            <label><span>Type</span><select name="cat" id="find-cat"><option value="">All types</option>{cat_opts}</select></label>
            <label><span>Where</span><select name="where" id="find-where"><option value="">All shops</option>{place_opts}</select></label>
            <label class="opt-check find-trybox"><input type="checkbox" name="try" value="1" id="find-try"> <span>Try in my browser</span></label>
          </div>
        </form>
        <p class="find-count" id="find-count" role="status" aria-live="polite">{len(data["items"])} items</p>
      </div>
    </section>
    <section class="find-results-wrap">
      <div class="wrap">
        <ol class="find-list" id="find-list">{"".join(rows)}</ol>
        <p class="filter-empty" id="find-empty" hidden>Nothing matches yet. Try a shorter word, or <a href="{B.P("/tools/")}">see all tools</a>.</p>
        <p class="agent-index">For scripts and AI agents: the same list is in <a href="{B.P("/catalog.json")}">catalog.json</a> and <a href="{B.P("/tools.json")}">tools.json</a>.</p>
      </div>
    </section>
    '''
    ld = B.ld_script({"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "name": "Find a tool", "url": f"{B.BASE}/find/",
         "description": "Search every Tidy Byte Tools product, free and paid.", "publisher": B.org_ref()},
        B.breadcrumb_ld([("Home", B.BASE + "/"), ("Find a tool", B.BASE + "/find/")]),
    ]})
    html_text = B.page_shell(
        "Find a tool: search every free and paid tool and template · Tidy Byte Tools",
        "Search every Tidy Byte Tools product, free and paid, on Gumroad, Payhip, Apify, GitHub and PyPI. Filter by price, type and shop.",
        "/find/", body, "find", tools,
        extra_head=ld + f'\n  <script src="{B.P("/assets/js/find.js")}" defer></script>',
    )
    B.write_page("find/index.html", html_text)
    return "/find/"


def try_hub_page(tools: list[dict]) -> str:
    by_slug = {t["slug"]: t for t in tools}
    cards = []
    for slug, d in DEMOS.items():
        t = by_slug.get(slug)
        if not t:
            continue
        cards.append(f'''
<article class="card try-card">
  <p class="tryit-kicker"><span class="dot" aria-hidden="true"></span>{e(ENGINE_LABEL[d["engine"]])}</p>
  <h2><a href="{B.P(f"/tools/{slug}/")}#try">{e(d["title"])}</a></h2>
  <p class="tagline">{e(d["what"])}</p>
  <p class="price-line">Tool: {e(t["name"])}</p>
  <p><a class="btn btn-primary btn-sm" href="{B.P(f"/tools/{slug}/")}#try">Try it now</a></p>
</article>''')
    body = f'''
    <section class="page-hero">
      <div class="wrap">
        <p class="crumb"><a href="{B.P("/")}">Home</a> / Try in your browser</p>
        <h1>Try before you download</h1>
        <p class="lede">These tools run right here in your browser. No install, no sign-up, and nothing is uploaded. If one helps, get the free download or the paid version.</p>
        <p>The Python tools run the same free code you would install, using Pyodide (Python for the browser). The first run downloads it once, about 7 MB.</p>
      </div>
    </section>
    <section>
      <div class="wrap"><div class="grid">{"".join(cards)}</div></div>
    </section>
    '''
    items = [{"@type": "ListItem", "position": i + 1, "url": f"{B.BASE}/tools/{s}/#try", "name": d["title"]}
             for i, (s, d) in enumerate((s, d) for s, d in DEMOS.items() if s in by_slug)]
    ld = B.ld_script({"@context": "https://schema.org", "@graph": [
        {"@type": "ItemList", "name": "Tools you can try in your browser", "itemListElement": items},
        B.breadcrumb_ld([("Home", B.BASE + "/"), ("Try in your browser", B.BASE + "/try/")]),
    ]})
    html_text = B.page_shell(
        "Try our tools in your browser, free, no install · Tidy Byte Tools",
        "Run free tools in your browser: n8n workflow linter, JSON repair, Markdown chunker, table to JSON, Base64, hashes, link problems and broken characters. Nothing is uploaded.",
        "/try/", body, "try", tools, extra_head=ld,
    )
    B.write_page("try/index.html", html_text)
    return "/try/"


def hero_demo_html() -> str:
    """Small instant demo for the home page hero (JS character fixer)."""
    sample = _mojibake("José García, São Paulo: it’s a café")
    return f'''
      <div class="hero-demo" data-hero-demo aria-labelledby="hero-demo-h">
        <p class="tryit-kicker"><span class="dot" aria-hidden="true"></span>Try it now, right here</p>
        <h2 id="hero-demo-h">Fix broken letters as you type</h2>
        <label class="tryit-label" for="hero-in">Broken text</label>
        <textarea id="hero-in" rows="2" spellcheck="false" data-hero-in>{e(sample)}</textarea>
        <p class="tryit-label" id="hero-out-label">Fixed</p>
        <output class="hero-out" for="hero-in" data-hero-out aria-labelledby="hero-out-label" aria-live="polite">José García, São Paulo: it’s a café</output>
        <p class="hero-demo-foot"><a href="{B.P("/try/")}">8 tools you can try in your browser</a> · <a href="{B.P("/find/")}">Find a tool</a></p>
      </div>'''


# ---------------------------------------------------------------- deals (public codes only)

# Only public codes with real dates. LIST15 (email list) and THANKS20 (past buyers) never go here.
DEALS = [
    {
        "code": "NEWYEAR27",
        "start": "2027-01-01T00:00:00-06:00",
        "end": "2027-01-14T23:59:59-06:00",
        "text": "New Year sale: 20% off our money templates with code NEWYEAR27, Jan 1 to Jan 14, 2027.",
        "links": [
            ["Paycheck Budget Planner", "https://tidybyte.gumroad.com/l/paycheck-budget-planner"],
            ["Freelancer Money Kit", "https://tidybyte.gumroad.com/l/freelancer-money-kit"],
            ["Job Search Kit", "https://tidybyte.gumroad.com/l/job-search-kit"],
        ],
    },
]


def deals_strip_html() -> str:
    data = json.dumps([{k: d[k] for k in ("code", "start", "end", "text", "links")} for d in DEALS])
    return (f'<div class="deal-strip" data-deals hidden><div class="wrap"><p data-deal-text></p></div>'
            f'<script type="application/json" data-deals-json>{data}</script></div>')


def write_deals_json(out: Path) -> None:
    (out / "deals.json").write_text(json.dumps({
        "note": "Public discount codes with real start and end dates (America/Chicago). Empty or past means no sale right now. No fake was-prices or timers.",
        "deals": DEALS,
    }, indent=2) + "\n")


# ---------------------------------------------------------------- agent files

def write_api_catalog(out: Path) -> None:
    """RFC 9727 API catalog (linkset) at /.well-known/api-catalog."""
    base = B.BASE
    linkset = {"linkset": [
        {"anchor": f"{base}/openapi.json",
         "service-desc": [{"href": f"{base}/openapi.json", "type": "application/vnd.oai.openapi+json"}],
         "service-doc": [{"href": f"{base}/connect/", "type": "text/html"}]},
        {"anchor": f"{B.API_WORKER}/",
         "service-desc": [{"href": f"{B.API_WORKER}/openapi.json", "type": "application/vnd.oai.openapi+json"}],
         "service-doc": [{"href": f"{base}/api/", "type": "text/html"}],
         "status": [{"href": f"{B.API_WORKER}/v1/health", "type": "application/json"}, {"href": "https://status.tidybytetools.com/status.json", "type": "application/json"}]},
        {"anchor": f"{base}/",
         "item": [{"href": f"{base}/apis.json", "type": "application/json"},
                  {"href": f"{base}/tools.json", "type": "application/json"},
                  {"href": f"{base}/catalog.json", "type": "application/json"},
                  {"href": f"{base}/.well-known/mcp.json", "type": "application/json"},
                  {"href": f"{base}/llms.txt", "type": "text/plain"},
                  {"href": f"{base}/.well-known/ai-catalog.json", "type": "application/ai-catalog+json"},
                  {"href": f"{base}/checksums.txt", "type": "text/plain"}]},
    ]}
    wk = out / ".well-known"
    wk.mkdir(exist_ok=True)
    (wk / "api-catalog").write_text(json.dumps(linkset, indent=2) + "\n")


def llms_try_lines(tools: list[dict]) -> list[str]:
    by_slug = {t["slug"]: t for t in tools}
    lines = ["", "## Try in the browser (no install, nothing uploaded)",
             f"- [All browser demos]({B.BASE}/try/)",
             f"- [Find a tool]({B.BASE}/find/): search every product; the data is {B.BASE}/catalog.json"]
    for slug, d in DEMOS.items():
        if slug in by_slug:
            lines.append(f"- [{d['title']}]({B.BASE}/tools/{slug}/#try): {d['what']} CLI: `{d['cli'][-1] if not d['cli'][-1].startswith('#') else d['cli'][0]}`")
    return lines
