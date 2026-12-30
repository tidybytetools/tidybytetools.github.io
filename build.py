#!/usr/bin/env python3
"""Build the Tidy Byte Tools static website into this folder."""
#
# WARNING (Dec 24, 2026): do not run this build over the live site without checking the diff.
# Some live pages were finished by hand after the last build and are NOT yet wired into the
# sources under /workspace/products, so a plain rebuild overwrites or drops them:
#   - 14 hand-added /guides/ pages (the 2027 MCP/llms.txt/PDF benchmark and fix guides) and
#     their cards on /guides/, plus their sitemap, feed, llms.txt and llms-full.txt entries.
#   - Hugging Face cards and links on /, /try/ (the #huggingface section), /tools/ and 3 guides.
#   - The /tools/llms-txt/ and /tools/mcp-lint/ browser-tool cards on /tools/, and the Dec 23 README.
# Build into a separate DEST folder, compare with the live files, and keep every hand-added item.
from __future__ import annotations

import html
import re
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from PIL import Image

from guide_build import (
    load_guides,
    load_search_pages,
    md_to_html,
    rewrite_guide_links,
    faqs_from_html,
    prefix_root_hrefs,
)
from catalog import (
    TOOLS, OPTIONAL_APIFY, CATEGORIES, GALLERIES, ALIASES, HOME_FAQS,
    PRODUCTS_DIR as CATALOG_PRODUCTS, ACTOR_START_USD, MCP_QUICKSTART,
)
import i18n as I18N
import tryit
import trust

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
OUT = ROOT
BRAND = Path("/workspace/design/brand")
PRODUCTS_DIR = Path("/workspace/products")
GUIDES_DIR = PRODUCTS_DIR / "guides"
SEARCH_PAGES_DIR = PRODUCTS_DIR / "search-pages"
BUILD_DATE = "2026-12-02"
SEO_PAGE_LASTMOD = {
    "/": "2026-12-08",
    "/tools/link-check/": "2026-12-08",
    "/tools/dev-cheat-sheets/": "2026-12-08",
    "/tools/base64-lite/": "2026-12-08",
    "/guides/check-a-website-for-broken-links/": "2026-12-08",
}
import os
PATH_PREFIX = os.environ.get("PATH_PREFIX", "").rstrip("/")  # e.g. "/tidybytetools" for snowrsps.com
DEFAULT_BASE = "https://tidybytetools.com"  # custom domain; GitHub Pages serves it from CNAME
BASE = os.environ.get("SITE_BASE", DEFAULT_BASE).rstrip("/")
YEAR = "2026"

# Live Cloudflare Worker API (separate from this site's Apify OpenAPI).
API_WORKER = "https://api.tidybytetools.com"

# APP NAVI site-ownership verification (official site claim).
APPNAVI_SITE_VERIFY = "t3UDjH5QJeyBL81mSR58KVzHp3aUK3t1"

# Free demos and cross-posts (linked from the site so people can find them).
HF_FIX_BROKEN_JSON = "/tools/json-repair-lite/#try"  # our own in-browser demo (was an outside page)
JSON_REPAIR_SKILL = "https://github.com/tidybytetools/json-repair-skill"
AGENT_COST_SAVER_REPO = "https://github.com/tidybytetools/agent-cost-saver"
ANTI_SLOP_RULES_REPO = "https://github.com/tidybytetools/anti-slop-rules"
# Keys are site guide slugs. URLs are our published dev.to posts (canonical URL stays on this site).
DEVTO_GUIDES = {
    "extract-pdf-tables-to-excel-or-csv": {
        "url": "https://dev.to/tidybytetools/how-to-extract-tables-from-a-pdf-into-excel-or-csv-5ab9",
        "title": "How to extract tables from a PDF into Excel or CSV",
    },
    "turn-pdf-or-word-into-markdown-for-ai": {
        "url": "https://dev.to/tidybytetools/how-to-turn-a-pdf-or-word-file-into-markdown-for-ai-and-notes-5fp1",
        "title": "How to turn a PDF or Word file into Markdown for AI and notes",
    },
    "encode-or-decode-base64": {
        "url": "https://dev.to/tidybytetools/how-to-encode-or-decode-base64-the-easy-ways-i23",
        "title": "How to encode or decode Base64 (the easy ways)",
    },
    "flatten-nested-json-into-csv": {
        "url": "https://dev.to/tidybytetools/how-to-convert-nested-json-or-json-lines-into-a-flat-csv-508n",
        "title": "How to convert nested JSON or JSON Lines into a flat CSV",
    },
}


def json_repair_try_html() -> str:
    """Extra links on the JSON Repair tool page: browser demo and agent skill."""
    return (
        '<div class="prose">'
        "<h2>Use it as an agent skill</h2>"
        "<p>The same repair is also a free "
        f'<a href="{e(JSON_REPAIR_SKILL)}">agent skill</a> '
        "for Claude Code, Cursor, and Codex.</p>"
        "</div>\n"
    )


def devto_link_for(slug: str) -> str:
    item = DEVTO_GUIDES.get(slug)
    if not item:
        return ""
    return f'<p>This guide is also on <a href="{e(item["url"])}">dev.to</a>.</p>'


def devto_guides_index_html() -> str:
    items = "".join(
        f'<li><a href="{e(v["url"])}">{e(v["title"])}</a></li>'
        for v in DEVTO_GUIDES.values()
    )
    return (
        "<p>Four of these guides are also on "
        '<a href="https://dev.to/tidybytetools">our dev.to page</a>:</p>'
        f"<ul>{items}</ul>"
    )



def P(path: str) -> str:
    """Site-absolute path with optional hosting subpath prefix."""
    if not path.startswith("/"):
        path = "/" + path
    if PATH_PREFIX and not path.startswith(PATH_PREFIX + "/") and path != PATH_PREFIX:
        return PATH_PREFIX + path
    return path


def configure() -> None:
    """Set BASE, PATH_PREFIX, and OUT from the environment."""
    global PATH_PREFIX, BASE, OUT, ASSETS
    PATH_PREFIX = os.environ.get("PATH_PREFIX", "").rstrip("/")
    BASE = os.environ.get("SITE_BASE", DEFAULT_BASE).rstrip("/")
    dest = os.environ.get("DEST")
    OUT = Path(dest).resolve() if dest else ROOT
    ASSETS = OUT / "assets"
    OUT.mkdir(parents=True, exist_ok=True)


def lang_href(lang_code: str, path: str = "/") -> str:
    info = I18N.LANG_BY_CODE[lang_code]
    prefix = info["prefix"]
    if not path.startswith("/"):
        path = "/" + path
    if path == "/":
        return P(f"/{prefix}/") if prefix else P("/")
    return P(f"/{prefix}{path}") if prefix else P(path)


def about_price_line(tool: dict, lang: str = "en") -> str | None:
    ev = tool.get("event")
    if not ev or not ev.get("price_usd"):
        return None
    if not any(v.get("place") == "Apify" for v in tool.get("versions") or []):
        # The Apify page is not public yet (its version was hidden): never show a live price for it.
        if tool.get("apify_coming"):
            return "A pay-per-use version is coming to Apify." if lang == "en" else None
        return None
    usd = float(ev["price_usd"])
    if usd <= 0:
        return None
    n = int(round(1 / usd))
    unit_key = I18N.UNIT_KEY.get(ev.get("unit") or "", "")
    units = I18N.ui(lang, "units")
    unit = units.get(unit_key) if isinstance(units, dict) else ev.get("unit")
    unit = unit or ev.get("unit") or "uses"
    tmpl = I18N.ui(lang, "about_price")
    return tmpl.format(n=I18N.format_count(n, lang), unit=unit)


def minify_css(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r"\s+", " ", src)
    src = re.sub(r"\s*([{}:;,])\s*", r"\1", src)
    return src.strip()


def minify_js(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    lines = []
    for line in src.splitlines():
        cut = line.find("//")
        if cut >= 0:
            # keep URLs like https://
            if cut > 0 and line[cut-1] == ":":
                pass
            else:
                line = line[:cut]
        lines.append(line)
    src = "\n".join(lines)
    src = re.sub(r"[ \t]+", " ", src)
    src = re.sub(r"\n+", "\n", src)
    return src.strip()


ICONS = {
    "table": "M4 4h16v16H4zM4 9h16M9 4v16",
    "doc": "M7 3h7l6 6v12H7zM14 3v6h6",
    "sheet": "M4 5h16v14H4zM4 9h16M9 5v14M13 5v14",
    "json": "M8 5c-2 0-3 1.5-3 3.5S6 12 8 12M16 5c2 0 3 1.5 3 3.5S18 12 16 12M8 12c-2 0-3 1.5-3 3.5S6 19 8 19M16 12c2 0 3 1.5 3 3.5S18 19 16 19",
    "leads": "M16 7a3 3 0 11-6 0 3 3 0 016 0zM5 19a6 6 0 0112 0",
    "phone": "M7 3h4l1 5-2 1a12 12 0 006 6l1-2 5 1v4c0 1-1 2-2 2C10 20 4 14 4 5c0-1 1-2 3-2z",
    "bundle": "M4 8l8-4 8 4-8 4-8-4zM4 12l8 4 8-4M4 16l8 4 8-4",
    "link": "M10 13a5 5 0 007.07 0l1.41-1.41a5 5 0 00-7.07-7.07L10 5.93M14 11a5 5 0 00-7.07 0L5.5 12.41a5 5 0 007.07 7.07L14 18.07",
    "pulse": "M3 12h4l2-6 4 12 2-6h6",
    "chunk": "M5 5h14v4H5zM5 11h14v3H5zM5 16h9v3H5z",
    "gif": "M5 6h14v12H5zM9 10v4M9 12h2M13 10v4h2",
    "workflow": "M6 6h5v5H6zM13 13h5v5h-5zM8.5 11v2H13",
    "letters": "M5 17l4-10 4 10M7 13h4M15 7v10",
    "split": "M12 4v16M5 9l-2 3 2 3M19 9l2 3-2 3",
    "regex": "M6 16V8l4 4-4 4M12 8h6M12 12h6M12 16h6",
    "skills": "M12 3l2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z",
    "tokens": "M8 12h8M12 8v8M5 5h14v14H5z",
    "check": "M5 13l5 5L20 7",
    "preview": "M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6zM12 9a3 3 0 100 6 3 3 0 000-6z",
    "lang": "M4 6h10M9 6c0 8-4 12-4 12M9 6c0 8 4 12 4 12M6 14h6M14 8h6l-6 12h6",
    "date": "M6 4v2M18 4v2M4 8h16M5 6h14v14H5z",
    "base64": "M5 8c2-3 5-3 7 0s5 3 7 0M5 16c2 3 5 3 7 0s5-3 7 0",
    "hash": "M9 5l-2 14M17 5l-2 14M5 9h16M4 15h16",
}


def icon_svg(name: str, size: int = 24) -> str:
    d = ICONS.get(name) or ICONS["doc"]
    # Some icons use a path with multiple subpaths; use polyline/path mix via a single path if possible.
    # For line icons, stroke a path.
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f'<path d="{e(d)}"/></svg>'
    )


def highlight(text: str, lang: str) -> str:
    """Light syntax coloring for short before/after samples."""
    raw = text
    esc = e(text)
    if lang in {"json", "js"}:
        def repl_str(m):
            return f'<span class="token-str">{e(m.group(0))}</span>'
        tmp = re.sub(r'"(\\.|[^"\\])*"', lambda m: f"\x00S{m.group(0)}\x00", raw)
        tmp = re.sub(r"\b-?\d+(?:\.\d+)?\b", lambda m: f"\x00N{m.group(0)}\x00", tmp)
        tmp = e(tmp)
        tmp = re.sub(r"\x00S(.*?)\x00", lambda m: f'<span class="token-str">{m.group(1)}</span>', tmp)
        tmp = re.sub(r"\x00N(.*?)\x00", lambda m: f'<span class="token-num">{m.group(1)}</span>', tmp)
        return tmp
    if lang in {"csv", "html", "markdown", "text"}:
        return esc
    return esc


TOOL_PAGES_I18N = json.loads((ROOT / "i18n" / "tool_pages.json").read_text()) if (ROOT / "i18n" / "tool_pages.json").exists() else {"langs": [], "ui": {}, "tools": {}}
TOOL_PAGE_LANGS = list(TOOL_PAGES_I18N.get("langs") or [])


def translated_tool_slug(en_path: str) -> str | None:
    """Slug when en_path is a tool page that has translated copies, else None."""
    parts = [x for x in (en_path or "").split("/") if x]
    if len(parts) == 2 and parts[0] == "tools" and parts[1] in TOOL_PAGES_I18N.get("tools", {}):
        return parts[1]
    return None


def hreflang_tags(en_path: str, current_lang: str) -> str:
    """Alternate language tags. Only homepages are translated so far."""
    tags = []
    # en_path is "/" for homes; other pages only get self + x-default English.
    if en_path == "/":
        for lang in I18N.LANGS:
            href = BASE + (f"/{lang['prefix']}/" if lang["prefix"] else "/")
            tags.append(f'<link rel="alternate" hreflang="{e(lang["hreflang"])}" href="{e(href)}">')
        tags.append(f'<link rel="alternate" hreflang="x-default" href="{e(BASE + "/")}">')
    elif translated_tool_slug(en_path):
        for lang in I18N.LANGS:
            if lang["code"] == "en" or lang["code"] in TOOL_PAGE_LANGS:
                href = BASE + (f"/{lang['prefix']}{en_path}" if lang["prefix"] else en_path)
                tags.append(f'<link rel="alternate" hreflang="{e(lang["hreflang"])}" href="{e(href)}">')
        tags.append(f'<link rel="alternate" hreflang="x-default" href="{e(BASE + en_path)}">')
    return "\n  ".join(tags)


def lang_switcher(current_lang: str, en_path: str = "/") -> str:
    items = []
    for lang in I18N.LANGS:
        # Untranslated pages fall back to that language's home.
        if en_path == "/" or lang["code"] == "en":
            href = lang_href(lang["code"], en_path if lang["code"] == "en" or en_path == "/" else "/")
            if lang["code"] != "en" and en_path != "/":
                href = lang_href(lang["code"], "/")
        elif translated_tool_slug(en_path) and lang["code"] in TOOL_PAGE_LANGS:
            href = lang_href(lang["code"], en_path)
        else:
            href = lang_href(lang["code"], "/")
        cur = ' aria-current="true"' if lang["code"] == current_lang else ""
        items.append(
            f'<li><a href="{e(href)}" lang="{e(lang["hreflang"])}" hreflang="{e(lang["hreflang"])}"'
            f' title="{e(lang["name"])}"{cur}>{e(lang["short"])}</a></li>'
        )
    label = I18N.ui(current_lang, "lang_label")
    return f'<nav class="lang-switch" aria-label="{e(label)}"><ul class="lang-switch">{"".join(items)}</ul></nav>'



def e(text: str) -> str:
    return html.escape(text, quote=True)


_HTTP_OK_CACHE: dict[str, bool] = {}


def http_ok(url: str, timeout: int = 20) -> bool:
    if url in _HTTP_OK_CACHE:
        return _HTTP_OK_CACHE[url]
    ok = False
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "TidyByteToolsSiteBot/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as res:
            ok = 200 <= res.status < 400
    except Exception:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "TidyByteToolsSiteBot/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as res:
                ok = 200 <= res.status < 400
        except Exception:
            ok = False
    _HTTP_OK_CACHE[url] = ok
    return ok


def _sanitize_apify_versions(tool: dict) -> dict:
    """Drop store links that are not public yet, and keep an honest note."""
    tool = dict(tool)
    versions = []
    store = tool.get("apify_url")
    pending = tool.get("apify_pending")
    for ver in tool.get("versions") or []:
        ver = dict(ver)
        url = ver.get("url")
        if ver.get("place") == "Apify" and url and url.startswith("https://apify.com/") and not http_ok(url):
            # No placeholder text on the site: leave the Apify version out until its store page is live.
            print(f"hiding unpublished Apify version for {tool.get('slug')}")
            continue
        versions.append(ver)
    tool["versions"] = versions
    return tool


HIDDEN_SLUGS: set[str] = set()


def live_tools() -> list[dict]:
    tools = []
    for t in TOOLS:
        t = _sanitize_apify_versions(dict(t))
        if not t["versions"]:
            print(f"skipping {t['slug']} (no live link yet; it comes back when its store page is live)")
            HIDDEN_SLUGS.add(t["slug"])
            continue
        tools.append(t)
    for item in OPTIONAL_APIFY:
        item = dict(item)
        store = item["apify_url"]
        console = item.get("console_url")
        if http_ok(store):
            print(f"including optional {item['slug']} (store page live)")
            tools.append(item)
            continue
        # isPublic and Store search already list these actors, but the
        # apify.com/username/name HTML page still 404s. Link the working Console URL.
        if not console:
            print(f"skipping optional {item['slug']} (no store page, no console URL)")
            HIDDEN_SLUGS.add(item["slug"])
            continue
        print(f"including optional {item['slug']} via Console (store HTML still 404)")
        versions = []
        for ver in item["versions"]:
            ver = dict(ver)
            if ver.get("url") == store:
                ver["url"] = console
                ver["cta"] = "Open in Apify Console"
                extra = "This link opens the tool in Apify Console."
                ver["note"] = (ver.get("note") + " " if ver.get("note") else "") + extra
            versions.append(ver)
        item["versions"] = versions
        item["apify_url"] = console
        tools.append(item)
    return tools


def subset_fonts() -> None:
    from fontTools.subset import Subsetter, Options
    from fontTools.ttLib import TTFont

    outdir = ASSETS / "fonts"
    outdir.mkdir(parents=True, exist_ok=True)
    src_fonts = ROOT / "assets" / "fonts"
    if OUT.resolve() != ROOT.resolve() and (src_fonts / "geist-latin.woff2").exists():
        for name in ("OFL.txt", "geist-latin.woff2", "geist-mono-latin.woff2"):
            src = src_fonts / name
            if not src.exists() and name == "OFL.txt":
                src = BRAND / "fonts" / "OFL.txt"
            if src.exists():
                shutil.copyfile(src, outdir / name)
        print("copied fonts from existing site build")
        return
    shutil.copyfile(BRAND / "fonts" / "OFL.txt", outdir / "OFL.txt")

    # Basic Latin, Latin-1, Latin Extended-A, plus common punctuation and arrows.
    unicodes = set()
    for start, end in (
        (0x0009, 0x000D),
        (0x0020, 0x007E),
        (0x00A0, 0x00FF),
        (0x0100, 0x017F),
        (0x2010, 0x2027),
        (0x2030, 0x203A),
        (0x2044, 0x2044),
        (0x20AC, 0x20AC),  # euro
        (0x2190, 0x2193),
        (0x2212, 0x2212),
    ):
        unicodes.update(range(start, end + 1))

    sources = {
        "geist-latin.woff2": BRAND / "fonts" / "Geist-VariableFont_wght.ttf",
        "geist-mono-latin.woff2": BRAND / "fonts" / "GeistMono-VariableFont_wght.ttf",
    }
    for name, src in sources.items():
        dest = outdir / name
        font = TTFont(src)
        options = Options()
        options.layout_features = ["*"]
        options.hinting = False
        options.desubroutinize = True
        options.retain_gids = False
        subsetter = Subsetter(options=options)
        subsetter.populate(unicodes=unicodes)
        subsetter.subset(font)
        font.flavor = "woff2"
        font.save(dest)
        print(f"font {name} {dest.stat().st_size // 1024}KB")


def optimize_image(src: Path, dest_stem: Path, max_side: int, quality: int = 82) -> None:
    im = Image.open(src)
    if im.mode in ("P", "RGBA"):
        # Keep transparency only if needed; product thumbs are RGB.
        if im.mode == "P":
            im = im.convert("RGBA")
        if dest_stem.name.endswith("lockup") or "mark" in dest_stem.name:
            pass
        background = Image.new("RGB", im.size, (244, 247, 245))
        if im.mode == "RGBA":
            background.paste(im, mask=im.split()[-1])
            im = background
        else:
            im = im.convert("RGB")
    elif im.mode != "RGB":
        im = im.convert("RGB")
    im = im.copy()
    im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    dest_stem.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest_stem.with_suffix(".webp"), "WEBP", quality=quality, method=6)
    im.save(dest_stem.with_suffix(".png"), "PNG", optimize=True)


def generate_missing_art(tools: list[dict]) -> None:
    """Make on-brand thumbs for tools that have no existing cover art."""
    sys.path.insert(0, str(BRAND))
    from brand_kit import page  # type: ignore
    from importlib.machinery import SourceFileLoader

    render = SourceFileLoader("tb_render", "/workspace/design/render.py").load_module()
    shot = render.shot
    art_dir = ASSETS / "img" / "generated"
    art_dir.mkdir(parents=True, exist_ok=True)
    for tool in tools:
        root_art = ROOT / "assets" / "img" / "generated"
        if not tool.get("thumb") or not Path(tool.get("thumb") or "").exists():
            existing = root_art / f"{tool['slug']}-thumb.png"
            if existing.exists():
                tool["thumb"] = existing
        if not tool.get("cover") or not Path(tool.get("cover") or "").exists():
            existing = root_art / f"{tool['slug']}-cover.png"
            if existing.exists():
                tool["cover"] = existing
        if tool.get("thumb") and Path(tool["thumb"]).exists() and tool.get("cover") and Path(tool["cover"]).exists():
            continue
        info = tool.get("gen_art") or {"title": tool["slug"], "sub": tool["tagline"], "badge": None}
        kind = info.get("vis")
        if kind == "phone":
            vis = (
                '<div style="display:flex;flex-direction:column;gap:10px;align-items:center;font-family:Geist,sans-serif;color:#0D1512">'
                '<div style="background:#fff;border:1px solid #DCE4E0;border-radius:12px;padding:14px 18px;min-width:230px">'
                '<div style="font-size:13px;color:#56645E;margin-bottom:8px">+1 (555) 123-4567</div>'
                '<div style="font-size:13px;color:#0A7F4C;font-weight:650">→ +15551234567</div>'
                '<div style="font-size:13px;color:#0A7F4C;font-weight:650">→ +1 555 123 4567</div>'
                '<div style="margin-top:8px;font-size:11px;color:#56645E">US · mobile · valid</div>'
                '</div></div>'
            )
        elif kind == "chunk":
            vis = (
                '<div style="background:#fff;border:1px solid #DCE4E0;border-radius:12px;padding:14px 16px;min-width:250px;font-family:Geist,sans-serif;color:#0D1512">'
                '<div style="font-size:12px;padding:7px 0;border-bottom:1px solid #DCE4E0"><strong>Install</strong> <span style="color:#56645E;float:right">lines 1–20</span></div>'
                '<div style="font-size:12px;padding:7px 0;border-bottom:1px solid #DCE4E0"><strong>Install / Setup</strong> <span style="color:#56645E;float:right">21–54</span></div>'
                '<div style="font-size:12px;padding:7px 0"><strong>Install / Use it</strong> <span style="color:#56645E;float:right">55–102</span></div>'
                '</div>'
            )
        else:
            vis = (
                '<div style="width:100%;height:100%;display:flex;align-items:center;justify-content:center">'
                '<div style="width:72%;max-width:280px;border:1px solid #DCE4E0;border-radius:12px;'
                'background:#fff;padding:18px 16px;font-family:Geist,sans-serif">'
                f'<div style="font-size:22px;font-weight:700;letter-spacing:-0.03em;color:#0D1512">{html.escape(info["title"])}</div>'
                "</div></div>"
            )
        if not tool.get("thumb") or not Path(tool.get("thumb") or "").exists():
            html_thumb = page(
                600, 600,
                title=info["title"],
                sub=info["sub"],
                tag=None,
                vis=vis,
                mode="thumb",
                theme="light",
                badge=info.get("badge"),
            )
            dest = art_dir / f"{tool['slug']}-thumb.png"
            shot(html_thumb, str(dest), 600, 600)
            tool["thumb"] = dest
            print("generated thumb", dest)
        if not tool.get("cover") or not Path(tool.get("cover") or "").exists():
            html_cover = page(
                1280, 720,
                title=info["title"],
                sub=info["sub"],
                tag="pay per use · tidy byte tools" if info.get("badge") == "PAY PER USE" else "tidy byte tools",
                vis=vis,
                mode="cover",
                theme="light",
                badge=info.get("badge"),
            )
            dest = art_dir / f"{tool['slug']}-cover.png"
            shot(html_cover, str(dest), 1280, 720)
            tool["cover"] = dest
            print("generated cover", dest)




def copy_galleries(tools):
    dest_dir = ASSETS / "img" / "galleries"
    dest_dir.mkdir(parents=True, exist_ok=True)
    by_slug = {tool["slug"]: tool for tool in tools}
    for slug, info in GALLERIES.items():
        if slug not in by_slug:
            continue
        src = Path(info["src"])
        if not src.exists():
            print("missing gallery", src)
            continue
        optimize_image(src, dest_dir / slug, 1280, 80)
        by_slug[slug]["gallery_src"] = P("/assets/img/galleries/%s.webp" % slug)
        by_slug[slug]["gallery_png"] = P("/assets/img/galleries/%s.png" % slug)
        by_slug[slug]["gallery_alt"] = info["alt"]
        print("gallery", slug)


def write_aliases(tools):
    slugs = {tool["slug"] for tool in tools}
    for alias, target in ALIASES.items():
        if target not in slugs:
            continue
        dest = "/tools/%s/" % target
        html_text = (
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
            "  <meta charset=\"utf-8\">\n"
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "  <title>This page has moved \u2014 Tidy Byte Tools</title>\n"
            "  <link rel=\"canonical\" href=\"%s\">\n"
            "  <meta http-equiv=\"refresh\" content=\"0; url=%s\">\n"
            "  <meta name=\"robots\" content=\"noindex\">\n"
            "</head>\n<body>\n"
            "  <p>This page has moved to <a href=\"%s\">%s</a>.</p>\n"
            "</body>\n</html>\n"
        ) % (e(BASE + dest), e(P(dest)), e(P(dest)), e(BASE + dest))
        write_page("tools/%s/index.html" % alias, html_text)


def copy_brand_assets(tools: list[dict]) -> None:
    img = ASSETS / "img"
    img.mkdir(parents=True, exist_ok=True)
    # Icons
    shutil.copyfile(BRAND / "favicon.ico", OUT / "favicon.ico")
    shutil.copyfile(BRAND / "png" / "favicon-32.png", img / "favicon-32.png")
    shutil.copyfile(BRAND / "png" / "favicon-16.png", img / "favicon-16.png")
    shutil.copyfile(BRAND / "png" / "apple-touch-icon-180.png", OUT / "apple-touch-icon.png")
    shutil.copyfile(BRAND / "png" / "mark-512.png", img / "mark-512.png")
    shutil.copyfile(BRAND / "mark.svg", img / "mark.svg")
    shutil.copyfile(BRAND / "lockup-horizontal-light.svg", img / "lockup-horizontal-light.svg")
    shutil.copyfile(BRAND / "lockup-horizontal-dark.svg", img / "lockup-horizontal-dark.svg")
    shutil.copyfile(BRAND / "mark.svg", img / "favicon.svg")
    shutil.copyfile(BRAND / "png" / "apple-touch-icon-180.png", img / "apple-touch-icon.png")
    # OG: 1200x630 from the existing 1280x640 social preview.
    og_src = Image.open(BRAND / "png" / "github-social-preview-1280x640.png").convert("RGB")
    # Center-crop slightly then resize
    w, h = og_src.size
    target_ratio = 1200 / 630
    src_ratio = w / h
    if src_ratio > target_ratio:
        new_w = int(h * target_ratio)
        left = (w - new_w) // 2
        og_src = og_src.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / target_ratio)
        top = (h - new_h) // 2
        og_src = og_src.crop((0, top, w, top + new_h))
    og = og_src.resize((1200, 630), Image.Resampling.LANCZOS)
    og.save(img / "og.png", "PNG", optimize=True)
    og.save(img / "og.webp", "WEBP", quality=84, method=6)

    thumbs = img / "thumbs"
    covers = img / "covers"
    thumbs.mkdir(exist_ok=True)
    covers.mkdir(exist_ok=True)
    for tool in tools:
        thumb = Path(tool["thumb"])
        cover = Path(tool["cover"])
        optimize_image(thumb, thumbs / tool["slug"], 480, 82)
        optimize_image(cover, covers / tool["slug"], 1280, 80)
        tool["thumb_src"] = P(f"/assets/img/thumbs/{tool['slug']}.webp")
        tool["thumb_png"] = P(f"/assets/img/thumbs/{tool['slug']}.png")
        tool["cover_src"] = P(f"/assets/img/covers/{tool['slug']}.webp")
        tool["cover_png"] = P(f"/assets/img/covers/{tool['slug']}.png")


def write_css() -> None:
    css_src = (SRC / "site.css").read_text()
    font_url = P("/assets/fonts/geist-latin.woff2")
    mono_url = P("/assets/fonts/geist-mono-latin.woff2")
    font_css = f"""
@font-face {{
  font-family: "Geist";
  src: url("{font_url}") format("woff2");
  font-weight: 100 900;
  font-style: normal;
  font-display: swap;
}}
@font-face {{
  font-family: "Geist Mono";
  src: url("{mono_url}") format("woff2");
  font-weight: 100 900;
  font-style: normal;
  font-display: swap;
}}
"""
    dest = ASSETS / "css"
    dest.mkdir(parents=True, exist_ok=True)
    combined = font_css.strip() + "\n\n" + css_src
    (dest / "site.css").write_text(minify_css(combined) + "\n")
    js_src = SRC / "site.js"
    if js_src.exists():
        js_dest = ASSETS / "js"
        js_dest.mkdir(parents=True, exist_ok=True)
        (js_dest / "site.js").write_text(minify_js(js_src.read_text()) + "\n")


def version_links(ver: dict) -> str:
    items = []
    if ver.get("url"):
        label = ver.get("cta") or "Open"
        if ver.get("place") == "Apify":
            label = ver.get("cta") or I18N.ui("en", "try_apify")
        items.append((label, ver["url"], "primary" if ver.get("place") == "Apify" or (ver.get("price") or "").lower() == "free" and ver.get("cta") else "secondary"))
    for label, url in ver.get("urls") or []:
        kind = "primary" if label == "GitHub" and (ver.get("price") or "").lower() == "free" and not ver.get("url") else "secondary"
        if label == "GitHub" and (ver.get("price") or "").lower() == "free":
            items.append((I18N.ui("en", "free_download"), url, "primary" if not any(k=="primary" for _,_,k in items) else "secondary"))
        else:
            items.append((label, url, kind))
    if not items:
        return ""
    parts = []
    for label, url, kind in items:
        cls = "btn btn-primary btn-sm" if kind == "primary" else "btn btn-secondary btn-sm"
        parts.append(f'<a class="{cls}" href="{e(url)}">{e(label)}</a>')
    return '<div class="btn-row">' + "".join(parts) + "</div>"


def versions_list(tool: dict, compact: bool = True) -> str:
    rows = []
    for ver in tool["versions"]:
        price = ver["price"]
        shown = ver.get("card_price") or price
        if price.lower() == "free":
            price_html = '<span class="badge-free">FREE</span>'
        else:
            price_html = f'<span class="price">{e(shown if compact else price)}</span>'
        place = f'<div class="ver-place"><strong>{e(ver["label"])}</strong><span>{e(ver["place"])}</span></div>'
        note = f'<p class="note">{e(ver["note"])}</p>' if ver.get("note") and not compact else ""
        rows.append(
            f"<li>{place}{price_html}{version_links(ver)}</li>" + (f"<li style='border:0;padding-top:0;display:block'>{note}</li>" if note else "")
        )
    return '<ul class="versions">' + "".join(rows) + "</ul>"


def card_tool_href(tool: dict, lang: str) -> str:
    """On a translated home page, link a tool card to its translated page when one exists."""
    if lang in TOOL_PAGE_LANGS and tool["slug"] in (TOOL_PAGES_I18N.get("tools") or {}):
        prefix = I18N.LANG_BY_CODE[lang]["prefix"]
        return f"/{prefix}/tools/{tool['slug']}/"
    return f"/tools/{tool['slug']}/"


def card(tool: dict, lang: str = "en") -> str:
    price = about_price_line(tool, lang)
    price_html = f'<p class="price-line">{e(price)}</p>' if price else ""
    tagline = I18N.tool_description(tool, lang)
    cat = (I18N.ui(lang, "cats") or {}).get(tool["category"], dict(CATEGORIES)[tool["category"]])
    search = " ".join([
        tool["name"], tool["slug"], tool["tagline"], tool["summary"], tagline,
        " ".join(sum((tr.get("keywords") or [] for tr in I18N.tool_translations_obj(tool["slug"]).values()), [])),
    ]).lower()
    return f"""
<article class="card" id="tool-{e(tool["slug"])}" data-tool-card data-category="{e(tool["category"])}" data-search="{e(search)}">
  <div class="card-top">
    <div class="card-icon" aria-hidden="true">{icon_svg(tool.get("icon") or "doc")}</div>
    <div>
      <p class="cat-label">{e(cat)}</p>
      <h3><a href="{P(card_tool_href(tool, lang))}">{e(tool["name"])}</a></h3>
      <p class="tagline">{e(tagline)}</p>
      {price_html}
    </div>
  </div>
  {versions_list(tool, compact=True)}
</article>
"""


def logo_html(lang: str = "en") -> str:
    return f'''
    <a class="logo" href="{lang_href(lang, "/")}">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="{P("/assets/img/lockup-horizontal-dark.svg")}">
        <img src="{P("/assets/img/lockup-horizontal-light.svg")}" alt="Tidy Byte Tools" height="32" width="118">
      </picture>
    </a>
    '''


FREE_NAV_LABELS = {"en": "Free", "de": "Gratis", "es": "Gratis", "fr": "Gratuit", "ja": "無料", "pt": "Grátis", "zh": "免费"}
TRY_NAV_LABELS = {"en": "Try it", "de": "Testen", "es": "Probar", "fr": "Essayer", "ja": "試す", "pt": "Testar", "zh": "试用"}
ABOUT_NAV_LABELS = {"en": "About", "de": "Über uns", "es": "Nosotros", "fr": "À propos", "ja": "概要", "pt": "Sobre", "zh": "关于"}
FIND_NAV_LABELS = {"en": "Find a tool", "de": "Suchen", "es": "Buscar", "fr": "Chercher", "ja": "検索", "pt": "Buscar", "zh": "搜索"}


def nav_html(page: str, lang: str = "en") -> str:
    u = lambda k: I18N.ui(lang, k)
    home = lang_href(lang, "/")
    links = [
        (P("/tools/"), u("nav_tools"), "tools"),
        (P("/guides/"), u("nav_guides"), "guides"),
        (P("/try/"), TRY_NAV_LABELS.get(lang, "Try it"), "try"),
        (P("/free/"), I18N.ui(lang, "nav_free", FREE_NAV_LABELS.get(lang, "Free")), "free"),
        (P("/connect/"), u("nav_connect"), "connect"),
        (P("/api/"), u("nav_api"), "api"),
        ("https://github.com/tidybytetools", u("nav_github"), "github"),
        (P("/about/"), ABOUT_NAV_LABELS.get(lang, "About"), "about"),
    ]
    items = []
    for href, label, key in links:
        cur = ' aria-current="page"' if page == key else ""
        items.append(f'<li><a href="{e(href)}"{cur}>{e(label)}</a></li>')
    find_cur = ' aria-current="page"' if page == "find" else ""
    find_label = FIND_NAV_LABELS.get(lang, "Find a tool")
    items.append(
        f'<li><a class="nav-find" href="{P("/find/")}" data-find-link{find_cur} title="{e(find_label)} (press /)">'
        '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>'
        f'<span>{e(find_label)}</span></a></li>'
    )
    return "<nav aria-label=\"Primary\"><ul>" + "".join(items) + "</ul></nav>"


def featured_on_html(lang: str = "en") -> str:
    items = []  # badges go here when a directory lists us
    logos = "".join(items)
    if not logos:
        return ""  # no empty "featured on" box with placeholder text
    return f"""
  <section class="featured-on" aria-label="{e(I18N.ui(lang, "footer_featured"))}">
    <div class="wrap">
      <h2>{e(I18N.ui(lang, "footer_featured"))}</h2>
      <p>{e(I18N.ui(lang, "footer_featured_note"))}</p>
      <ul class="featured-logos">{logos}</ul>
    </div>
  </section>
"""


def footer_dir_badges_html(lang: str = "en") -> str:
    """Official directory badges in the quiet legal footer.

    Fazier markup stays the official Help Center embed (182x43). APP NAVI
    sits next to it, using the Japanese badge on Japanese pages.
    """
    # Fazier docs: https://falakdigital.notion.site/How-to-embed-Fazier-badge-1f54da94993180778128e74659aad04d
    # APP NAVI docs: https://appnavi.dev/en/for-developers/#badge
    fazier = (
        '<a href="https://fazier.com" target="_blank">'
        '<img src="https://fazier.com/api/v1/public/badges/launch_badges.svg?badge_type=featured&theme=light" '
        'alt="Fazier badge" width="182" height="43" />'
        "</a>"
    )
    if lang == "ja":
        appnavi_href = "https://appnavi.dev/ja/apps/tidy-byte-tools/"
        appnavi_src = "https://appnavi.dev/badge/ja-light.svg"
    else:
        appnavi_href = "https://appnavi.dev/en/apps/tidy-byte-tools/"
        appnavi_src = "https://appnavi.dev/badge/en-light.svg"
    appnavi = (
        f'<a href="{appnavi_href}">'
        f'<img src="{appnavi_src}" alt="APP NAVI" width="190" height="44" />'
        "</a>"
    )
    return f'<p class="footer-dir-badges">{fazier} {appnavi}</p>'


def fazier_badge_html() -> str:
    """Back-compat wrapper; prefer footer_dir_badges_html(lang)."""
    return footer_dir_badges_html("en")


def newsletter_html(form_id: str = "kit-email", show_free_link: bool = True) -> str:
    """Kit signup form (form 10272016). Plain, honest wording (see products/newsletter/)."""
    free_link = (
        f' <a href="{P("/free/")}">See every free download</a>.' if show_free_link else ""
    )
    return f"""
  <section class="newsletter" aria-label="Newsletter">
    <div class="wrap">
      <h2>Get new free templates and tools by email</h2>
      <p>About one short email a week with a new free file or a useful tip. No spam. Unsubscribe any time.{free_link}</p>
      <form action="https://app.kit.com/forms/10272016/subscriptions" method="post">
        <label for="{form_id}" class="sr-only">Email</label>
        <input id="{form_id}" type="email" name="email_address" placeholder="you@example.com" autocomplete="email" required>
        <button type="submit">Join free</button>
      </form>
    </div>
  </section>
"""


FREE_HUB_GROUPS = [
    ("money", "Money and career templates", "Budgets, invoices and resumes. Open them in Excel or Google Sheets, or Word and Google Docs."),
    ("school", "School printables", "Printable practice pages for young kids."),
    ("dev", "Developer and AI tools", "Small free tools and agent skills for Claude Code, Cursor and n8n."),
]


def _free_hub_items(tools: list[dict]) -> list[dict]:
    """Every tool whose own Gumroad listing is free, with its paid twin if there is one."""
    by_url = {}
    for t in tools:
        for v in t.get("versions", []):
            if v.get("url") and v is t.get("versions", [None])[0]:
                by_url.setdefault(v["url"], t)
    items = []
    for t in tools:
        vers = t.get("versions", [])
        free_v = next(
            (v for v in vers if v.get("place") == "Gumroad" and str(v.get("price", "")).lower() == "free"
             and v.get("url") and v["url"].rstrip("/").endswith("/" + t["slug"])),
            None,
        )
        if not free_v:
            continue
        paid_v = next((v for v in vers if v.get("url") and str(v.get("price", "")).lower() != "free"), None)
        paid_t = by_url.get(paid_v["url"]) if paid_v else None
        group = t["category"] if t["category"] in ("money", "school") else "dev"
        items.append({"tool": t, "free": free_v, "paid_v": paid_v, "paid_t": paid_t, "group": group})
    return items


def free_hub_page(tools: list[dict]) -> str:
    items = _free_hub_items(tools)
    sections = []
    for key, label, blurb in FREE_HUB_GROUPS:
        rows = [i for i in items if i["group"] == key]
        if not rows:
            continue
        lis = []
        for i in rows:
            t = i["tool"]
            paid = ""
            if i["paid_v"] and i["paid_t"]:
                pt = i["paid_t"]
                paid = (
                    f'<p class="price-line">Want more? The paid version is '
                    f'<a href="{P("/tools/")}{e(pt["slug"])}/">{e(pt["name"])}</a> ({e(i["paid_v"]["price"])}).</p>'
                )
            lis.append(f"""
<article class="card">
  <div class="card-top">
    <div class="card-icon" aria-hidden="true">{icon_svg(t.get("icon") or "doc")}</div>
    <div>
      <h3><a href="{P("/tools/")}{e(t["slug"])}/">{e(t["name"])}</a></h3>
      <p class="tagline">{e(t["tagline"])}</p>
      <p><a class="btn" href="{e(i["free"]["url"])}">Get it free</a></p>
      {paid}
    </div>
  </div>
</article>""")
        sections.append(f"""
    <section>
      <div class="wrap">
        <h2>{e(label)}</h2>
        <p class="lede">{e(blurb)}</p>
        <div class="grid">{"".join(lis)}</div>
      </div>
    </section>""")
    body = f"""
    <section class="page-hero">
      <div class="wrap">
        <p class="crumb"><a href="{P("/")}">Home</a> / Free downloads</p>
        <h1>Free downloads</h1>
        <p class="lede">Every paid item in our shop has a free version. Try the free one first. If it helps, the paid one does more. The free ones stay free.</p>
        <p>Free items download from our Gumroad shop. Gumroad asks for an email so it can send you the file. Type 0 in the price box if it shows one.</p>
      </div>
    </section>
    {newsletter_html(form_id="kit-email-free", show_free_link=False)}
    {"".join(sections)}
    """
    html_text = page_shell(
        "Free downloads: budget, invoice, resume templates and tools · Tidy Byte Tools",
        "Free budget, invoice and resume templates, school printables, and small developer tools. Each one has a paid version with more, if you want it.",
        "/free/",
        body,
        "free",
        tools,
    )
    write_page("free/index.html", html_text)
    return "/free/"


def footer_html(tools: list[dict], lang: str = "en") -> str:
    tool_links = "\n".join(
        f'<li><a href="{P("/tools/")}{e(t["slug"])}/">{e(t["name"])}</a></li>' for t in tools
    )
    u = lambda k: I18N.ui(lang, k)
    return f"""
<footer class="site-footer">
  {featured_on_html(lang)}
  <div class="wrap footer-grid">
    <div class="footer-brand">
      {logo_html(lang)}
      <p>{e(u("footer_tagline"))}</p>
    </div>
    <div>
      <h2>{e(u("footer_tools"))}</h2>
      <ul>{tool_links}</ul>
    </div>
    <div>
      <h2>{e(u("footer_shops"))}</h2>
      <ul>
        <li><a href="https://apify.com/tidybytetools">Apify</a></li>
        <li><a href="https://tidybyte.gumroad.com">Gumroad</a></li>
        <li><a href="https://payhip.com/TidyByteTools">Payhip</a></li>
        <li><a href="https://github.com/tidybytetools">GitHub</a></li>
        <li><a href="{P("/store/")}">All products</a></li>
      </ul>
    </div>
    <div>
      <h2>Trust</h2>
      <ul>
        <li><a href="{P("/about/")}">About us</a></li>
        <li><a href="{P("/contact/")}">Contact</a></li>
        <li><a href="{P("/editorial/")}">How we make and test tools</a></li>
        <li><a href="{P("/agents/")}">For AI agents: trust facts</a></li>
        <li><a href="{P("/security/")}">Security</a></li>
        <li><a href="{P("/refunds/")}">Refunds</a></li>
        <li><a href="{P("/changelog/")}">Changelog</a></li>
        <li><a href="{P("/privacy/")}">{e(u("nav_privacy"))}</a></li>
        <li><a href="{P("/terms/")}">{e(u("nav_terms"))}</a></li>
      </ul>
    </div>
    <div>
      <h2>{e(u("footer_site"))}</h2>
      <ul>
        <li><a href="{P("/guides/")}">{e(u("nav_guides"))}</a></li>
        <li><a href="https://huggingface.co/tidybytetools">Hugging Face (7 free tools &amp; dataset)</a></li>
        <li><a href="https://github.com/tidybytetools">GitHub</a></li>
        <li><a href="https://pypi.org/user/tidybytetools/">PyPI</a></li>
        <li><a href="https://dev.to/tidybytetools">Guides on dev.to</a></li>
        <li><a href="https://x.com/tidybytetool">X (@tidybytetool)</a></li>
        <li><a href="{HF_FIX_BROKEN_JSON}">Fix Broken JSON</a></li>
        <li><a href="{JSON_REPAIR_SKILL}">JSON repair skill</a></li>
        <li><a href="{P("/connect/")}">{e(u("nav_connect"))}</a></li>
        <li><a href="{P("/api/")}">{e(u("nav_api"))}</a></li>
        <li><a href="{P("/llms.txt")}">llms.txt (for AI agents)</a></li>
        <li><a href="{P("/tools.json")}">tools.json</a></li>
        <li><a href="{P("/.well-known/mcp.json")}">mcp.json</a></li>
        <li><a href="{P("/openapi.json")}">openapi.json</a></li>
        <li><a href="{P("/feeds/")}">RSS feeds</a></li>
        <li><a href="{P("/feed.xml")}">All updates (RSS)</a></li>
        <li><a href="{P("/checksums.txt")}">Checksums</a></li>
        <li><a href="https://status.tidybytetools.com/">Status</a></li>
        <li><a href="{P("/sitemap.xml")}">Sitemap</a></li>
      </ul>
    </div>
  </div>
  {newsletter_html()}
  <div class="wrap legal">
    <p>{e(u("footer_legal").format(year=YEAR))}</p>
    {footer_dir_badges_html(lang)}
  </div>
</footer>
"""


ORG_ID_SUFFIX = "/#organization"


def org_ref() -> dict:
    """Short pointer to the one Organization node on the site."""
    return {"@id": BASE + ORG_ID_SUFFIX}


def breadcrumb_ld(items: list[tuple[str, str]]) -> dict:
    """items = [(name, absolute_url), ...] from the home page down to this page."""
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": u}
            for i, (n, u) in enumerate(items)
        ],
    }


def search_console_meta(path: str) -> str:
    """Google and Bing site-verification meta tags (home page only). Set GSC_VERIFY / BING_VERIFY at build time."""
    if path != "/":
        return ""
    out = []
    g = os.environ.get("GSC_VERIFY", "").strip()
    b = os.environ.get("BING_VERIFY", "").strip()
    if g:
        out.append(f'<meta name="google-site-verification" content="{html.escape(g, quote=True)}">')
    if b:
        out.append(f'<meta name="msvalidate.01" content="{html.escape(b, quote=True)}">')
    return "\n  ".join(out)


def org_ld() -> dict:
    return {
        "@type": "Organization",
        "@id": BASE + ORG_ID_SUFFIX,
        "name": "Tidy Byte Tools",
        "url": BASE,
        "logo": BASE + "/assets/img/mark-512.png",
        "description": "MCP, AI agent, and data developer tools: mcp-tool-lint, 7 free Hugging Face browser tools, 2,059-server MCP audit, open-source PDF/RAG CLIs, remote MCP API, and Apify Actors.",
        "email": trust.SUPPORT_EMAIL,
        "foundingDate": trust.STARTED,
        "publishingPrinciples": BASE + "/editorial/",
        "contactPoint": {
            "@type": "ContactPoint",
            "contactType": "customer support",
            "email": trust.SUPPORT_EMAIL,
            "url": BASE + "/contact/",
            "availableLanguage": "en",
        },
        "sameAs": [
            "https://pypi.org/user/tidybytetools/",
            "https://github.com/tidybytetools",
            "https://huggingface.co/tidybytetools",
            "https://apify.com/tidybytetools",
            "https://tidybyte.gumroad.com",
            "https://payhip.com/TidyByteTools",
            "https://dev.to/tidybytetools",
            "https://x.com/tidybytetool",
            "https://www.youtube.com/@tidybytetools",
        ],
    }


def head_html(
    title: str,
    description: str,
    path: str,
    page_type: str = "website",
    extra: str = "",
    lang: str = "en",
    en_path: str | None = None,
    og_path: str | None = None,
) -> str:
    info = I18N.LANG_BY_CODE[lang]
    # Search results cut titles near 60-65 characters, so drop the brand suffix on long titles.
    doc_title = title
    for suffix in (" · Tidy Byte Tools", " \u2014 Tidy Byte Tools"):
        if len(title) > 65 and title.endswith(suffix):
            doc_title = title[: -len(suffix)]
    # Very short tool blurbs make weak search snippets; add one plain sentence.
    if lang == "en" and path.startswith("/tools/") and len(description) < 70:
        description = description.rstrip() + " See what it takes in, what it gives back, and what it costs."
    # English pages always canonicalize to themselves. Translated homes canonicalize to themselves too.
    if lang == "en":
        canon = BASE + path
    else:
        canon = BASE + path
    og_img = BASE + (og_path or "/assets/img/og.png")
    hreflang = hreflang_tags(en_path if en_path is not None else ("/" if path in {"/", f"/{info['prefix']}/"} else path), lang)
    font = P("/assets/fonts/geist-latin.woff2")
    appnavi_verify_meta = (
        f'<meta name="appnavi-verification" content="{APPNAVI_SITE_VERIFY}">'
        if path == "/"
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="{e(info["hreflang"])}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(doc_title)}</title>
  <meta name="description" content="{e(description)}">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta http-equiv="Content-Security-Policy" content="upgrade-insecure-requests; object-src 'none'; base-uri 'self'">
  {appnavi_verify_meta}
  {search_console_meta(path)}
  <link rel="canonical" href="{e(canon)}">
  <link rel="alternate" type="text/plain" title="LLM-readable tool catalog" href="{P('/llms.txt')}">
  {hreflang}
  <link rel="icon" href="{P("/favicon.ico")}" sizes="any">
  <link rel="icon" type="image/svg+xml" href="{P("/assets/img/favicon.svg")}">
  <link rel="icon" type="image/png" sizes="32x32" href="{P("/assets/img/favicon-32.png")}">
  <link rel="apple-touch-icon" href="{P("/apple-touch-icon.png")}">
  <link rel="preload" href="{font}" as="font" type="font/woff2" crossorigin>
  <meta name="theme-color" content="#F4F7F5" media="(prefers-color-scheme: light)">
  <meta name="theme-color" content="#0D1512" media="(prefers-color-scheme: dark)">
  <meta property="og:type" content="{e(page_type)}">
  <meta property="og:site_name" content="Tidy Byte Tools">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(description)}">
  <meta property="og:url" content="{e(canon)}">
  <meta property="og:image" content="{e(og_img)}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:locale" content="{e(info["hreflang"].replace("-", "_"))}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{e(title)}">
  <meta name="twitter:description" content="{e(description)}">
  <meta name="twitter:image" content="{e(og_img)}">
  <link rel="stylesheet" href="{P("/assets/css/site.css")}">
  {extra}
</head>
"""



def ld_script(data) -> str:
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=True) + "</script>"


def offer_from_version(ver: dict) -> dict | None:
    """Build a schema.org Offer, including a numeric price when we can read one."""
    url = ver.get("url")
    if not url:
        urls = ver.get("urls") or []
        url = urls[0][1] if urls else None
    if not url:
        return None
    offer = {
        "@type": "Offer",
        "url": url,
        "availability": "https://schema.org/InStock",
        "priceCurrency": "USD",
        "description": f"{ver['label']} on {ver['place']}: {ver['price']}",
    }
    price = str(ver.get("price") or "").strip()
    if price.lower() == "free":
        offer["price"] = "0"
    else:
        m = re.search(r"\$([0-9]+(?:\.[0-9]+)?)", price)
        if m:
            offer["price"] = m.group(1)
    return offer


# Countries we sell to (one worldwide price). Used for the digital-delivery shipping and return-policy data.
SELL_COUNTRIES = ["US", "CA", "GB", "AU", "NZ", "IE", "IN", "DE", "FR", "ES", "IT", "NL", "MX", "BR", "JP", "CN"]
REFUND_LINE = "If something you bought does not work, email us and we will help."


def with_digital_merchant_data(offer: dict) -> dict:
    """Add honest merchant-listing data for a digital download: no shipping (instant download, $0)
    and our real refund page. Never adds reviews or ratings."""
    offer = dict(offer)
    offer["shippingDetails"] = {
        "@type": "OfferShippingDetails",
        "description": "Digital download. Nothing is shipped.",
        "shippingRate": {"@type": "MonetaryAmount", "value": "0", "currency": "USD"},
        "shippingDestination": {"@type": "DefinedRegion", "addressCountry": SELL_COUNTRIES},
        "deliveryTime": {
            "@type": "ShippingDeliveryTime",
            "handlingTime": {"@type": "QuantitativeValue", "minValue": 0, "maxValue": 0, "unitCode": "DAY"},
            "transitTime": {"@type": "QuantitativeValue", "minValue": 0, "maxValue": 0, "unitCode": "DAY"},
        },
    }
    offer["hasMerchantReturnPolicy"] = {
        "@type": "MerchantReturnPolicy",
        "description": REFUND_LINE,
        # Gumroad purchases follow Gumroad's 30-day refund policy (see our FAQ and shop page).
        "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
        "merchantReturnDays": 30,
        "applicableCountry": SELL_COUNTRIES,
        "returnMethod": "https://schema.org/ReturnByMail",
        "returnFees": "https://schema.org/FreeReturn",
        "merchantReturnLink": BASE + "/refunds/",
    }
    return offer


def faq_page_ld(faqs: list[tuple[str, str]], page_url: str | None = None) -> dict:
    data = {
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in faqs
        ],
    }
    if page_url:
        data["url"] = page_url
    return data


def faq_html(faqs: list[tuple[str, str]]) -> str:
    if not faqs:
        return ""
    items = "".join(
        f'<div class="faq-item"><h3>{e(q)}</h3><p>{e(a)}</p></div>'
        for q, a in faqs
    )
    return f'<div class="faq" style="margin-top:36px"><h2>FAQ</h2>{items}</div>'


def tool_faqs(tool: dict) -> list[tuple[str, str]]:
    faqs = [
        ("What does this tool do?", tool["tagline"] + " " + tool["summary"]),
    ]
    cost_bits = []
    for ver in tool["versions"]:
        cost_bits.append(f"{ver['label']} on {ver['place']} costs {ver['price']}.")
        if ver.get("note"):
            cost_bits.append(ver["note"])
    faqs.append(("What does it cost?", " ".join(cost_bits)))
    faqs.append((
        "Will you see my files?",
        "The download tools run on your computer, so those files stay with you. "
        "The Apify tools run in your own Apify account. This website does not take uploads.",
    ))
    mentions_mcp = any("MCP" in x for x in tool.get("does", [])) or any(
        "MCP" in (ver.get("note") or "") for ver in tool["versions"]
    )
    if mentions_mcp:
        faqs.append((
            "Does the free tool work with AI apps?",
            "Yes. The free lite version includes a small MCP server. You can use it from "
            "Cursor, Claude Desktop, and other apps that support MCP. No API key is needed.",
        ))
    faqs.extend(tuple(x) for x in tool.get("extra_faqs") or [])
    return faqs


def tool_github_and_mcp(tool: dict) -> tuple[str | None, str | None]:
    """Best GitHub and MCP links we can honestly list for a tool."""
    github = None
    mcp = None
    for ver in tool["versions"]:
        for label, url in ver.get("urls") or []:
            if label == "GitHub":
                github = url
                if "MCP" in (ver.get("note") or ""):
                    mcp = url
        if ver.get("place", "").startswith("GitHub") and ver.get("url"):
            github = github or ver["url"]
    if not github:
        repos = tool.get("repos") or []
        if repos:
            github = f"https://github.com/tidybytetools/{repos[0]}"
    mentions_mcp = any("MCP" in x for x in tool.get("does", [])) or any(
        "MCP" in (ver.get("note") or "") for ver in tool["versions"]
    )
    if mentions_mcp and github and not mcp:
        mcp = github
    return github, mcp


def tools_catalog(tools: list[dict]) -> dict:
    entries = []
    for tool in tools:
        prices = []
        apify = None
        for ver in tool["versions"]:
            url = ver.get("url")
            if not url and ver.get("urls"):
                url = ver["urls"][0][1]
            prices.append({
                "place": ver["place"],
                "label": ver["label"],
                "price": ver["price"],
                "url": url,
            })
            if ver["place"] == "Apify" and ver.get("url"):
                apify = ver["url"]
        github, mcp = tool_github_and_mcp(tool)
        actor = tool.get("actor")
        apify_mcp = f"https://mcp.apify.com/?tools=tidybytetools/{actor}" if actor and apify else None
        entries.append({
            "name": tool["name"],
            "slug": tool["slug"],
            "url": f"{BASE}/tools/{tool['slug']}/",
            "what_it_does": tool["tagline"],
            "summary": tool["summary"],
            "category": tool["category"],
            "price": prices,
            "apify": apify,
            "apify_mcp": apify_mcp,
            "mcp": mcp or apify_mcp,
            "github": github,
            "input": tool.get("input"),
            "output": tool.get("output"),
            "try_in_browser": f"{BASE}/tools/{tool['slug']}/#try" if tool["slug"] in tryit.DEMOS else None,
            "cli": tryit.DEMOS[tool["slug"]]["cli"] if tool["slug"] in tryit.DEMOS and tool["slug"] != "csv-char-fix" else None,
            "translations": I18N.tool_translations_obj(tool["slug"]),
        })
    return {
        "name": "Tidy Byte Tools",
        "url": BASE + "/",
        "description": "MCP, AI agent, and data developer tools: mcp-tool-lint, 7 free Hugging Face browser tools, open 2027 benchmark datasets, PDF table & RAG CLIs, public Worker API/MCP, and Apify Actors.",
        "updated": f"{YEAR}-12-01",
        "api": {
            "name": "Tidy Byte Tools API",
            "url": API_WORKER + "/",
            "mcp": API_WORKER + "/mcp",
            "openapi": API_WORKER + "/openapi.json",
            "pricing": API_WORKER + "/pricing",
            "pricing_json": API_WORKER + "/pricing.json",
            "site_page": BASE + "/api/",
            "registry": "com.tidybytetools/api",
            "note": "Free public JSON API and remote MCP. 50 anonymous calls per IP per UTC day, or 200 with a free key from POST /keys. Paid billing is not live. The Worker OpenAPI is separate from this site's /openapi.json, which describes Apify actors.",
        },
        "catalog": BASE + "/catalog.json",
        "find": BASE + "/find/",
        "try_in_browser": BASE + "/try/",
        "tools": entries,
    }


def article_head_tags(info: dict | None) -> str:
    """Extra Open Graph tags for Pinterest article Rich Pins and social shares."""
    if not info:
        return ""
    bits = []
    if info.get("published"):
        bits.append(f'<meta property="article:published_time" content="{e(info["published"])}">')
    if info.get("modified"):
        bits.append(f'<meta property="article:modified_time" content="{e(info["modified"])}">')
    bits.append('<meta property="article:author" content="Tidy Byte Tools">')
    if info.get("section"):
        bits.append(f'<meta property="article:section" content="{e(info["section"])}">')
    return "\n  ".join(bits)


def feed_link_tags(family: str = "") -> str:
    tags = [
        f'<link rel="alternate" type="application/rss+xml" title="Tidy Byte Tools" href="{P("/feed.xml")}">'
    ]
    if family:
        tags.append(
            f'<link rel="alternate" type="application/rss+xml" title="Tidy Byte Tools — {e(family)}" href="{P(f"/feeds/{family}.xml")}">'
        )
    return "\n  ".join(tags)


def page_shell(title, description, path, body, nav_page, tools, extra_head="", lang="en", en_path=None, og_path=None, page_type="website", article=None, family=""):
    if en_path is None:
        en_path = path if lang == "en" else "/"
    js = ""
    if (SRC / "site.js").exists():
        js = f'<script src="{P("/assets/js/site.js")}" defer></script>'
    extra = "\n  ".join(x for x in [feed_link_tags(family), article_head_tags(article), extra_head, js] if x)
    return "\n".join([
        head_html(title, description, path, page_type=page_type, extra=extra, lang=lang, en_path=en_path, og_path=og_path),
        "<body>",
        f'<a class="skip" href="#main">{e(I18N.ui(lang, "skip"))}</a>',
        '<header class="site-header"><div class="header-inner">',
        logo_html(lang),
        '<div class="header-tools">',
        nav_html(nav_page, lang),
        lang_switcher(lang, en_path if en_path != path or lang=="en" else "/"),
        "</div></div></header>",
        tryit.deals_strip_html(),
        f'<main id="main">{body}</main>',
        footer_html(tools, lang),
        "</body></html>\n",
    ])



_UTM_HREF = re.compile(r'href="(https://(?:tidybyte\.gumroad\.com|apify\.com/tidybytetools)[^"#]*)(#[^"]*)?"')


def add_utm(rel: str, html_text: str) -> str:
    """Tag our own outbound Gumroad and Apify links so sales can be traced to a page.
    Only anchors in rendered HTML change. tools.json, JSON-LD, feeds and agent files stay clean."""
    camp = re.sub(r"(^|/)index\.html$", "", rel)
    camp = re.sub(r"[^a-z0-9]+", "-", camp.lower()).strip("-") or "home"

    def sub(m: re.Match) -> str:
        url, frag = m.group(1), m.group(2) or ""
        if "utm_" in url:
            return m.group(0)
        sep = "&amp;" if "?" in url else "?"
        return f'href="{url}{sep}utm_source=tidybytetools-site&amp;utm_medium=website&amp;utm_campaign={camp[:60]}{frag}"'

    return _UTM_HREF.sub(sub, html_text)


CF_BEACON = (
    '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
    'data-cf-beacon=\'{"token": "351fa89b4e5743baaabb23a02aa6e990"}\'></script>'
)


def add_beacon(html_text: str) -> str:
    """Disabled 2026-12-30: CF Insights CORS error on DNS-only Pages; site is 100% beacon-free."""
    return html_text
    if "tidybytetools.com" not in BASE or "cloudflareinsights" in html_text or "</body>" not in html_text:
        return html_text
    i = html_text.rfind("</body>")
    return html_text[:i] + CF_BEACON + "\n" + html_text[i:]


def write_page(rel: str, html_text: str) -> None:
    if rel.endswith(".html"):
        html_text = add_utm(rel, html_text)
        html_text = add_beacon(html_text)
    dest = OUT / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html_text)
    print("wrote", dest.relative_to(OUT))



APIFY_BLC = "https://apify.com/tidybytetools/broken-link-checker"
GH_LCL = "https://github.com/tidybytetools/link-check-lite"
GH_ACTION = "https://github.com/marketplace/actions/link-check-lite"
PYPI_LCL = "https://pypi.org/project/link-check-lite/"


def _code(text: str) -> str:
    return f"<pre><code>{e(text.strip(chr(10)))}</code></pre>"


def link_check_sections_html() -> str:
    """Search-intent sections for /tools/link-check/: quick starts by angle, npm comparison, CTA."""
    action_yml = """- uses: actions/checkout@v7
- uses: tidybytetools/link-check-lite@v1
  with:
    file: links.txt          # one link per line
    # fail-on-broken: "false"  # pass even if some links are broken"""
    py_cli = """pip install link-check-lite
link-check-lite links.txt"""
    py_lib = """from link_check_lite import check_links

for r in check_links(["https://example.com/", "https://example.com/nope"]):
    print(r["status"], r["url"], "->", r["final_url"])"""
    curl = """curl -X POST "https://api.apify.com/v2/acts/tidybytetools~broken-link-checker/run-sync-get-dataset-items" \\
  -H "Authorization: Bearer $APIFY_TOKEN" -H "Content-Type: application/json" \\
  -d '{"urls": [{"url": "https://example.com/"}]}'"""
    return f'''
        <div class="prose guide-body" id="quick-start">
          <h2>Quick start: GitHub, Python and the API</h2>
          <p>There are three ways to use this broken link checker. Pick the one that fits where you work.</p>

          <h3 id="github-action">Use it in GitHub Actions</h3>
          <p>The free lite tool is on GitHub, and it is also a <a href="{GH_ACTION}">GitHub Action</a>. Put your links in a text file in your repo, one per line. Then add this step to a workflow. The step fails if any link is broken, and it writes a short report to the run summary.</p>
          {_code(action_yml)}
          <p>Source code: <a href="{GH_LCL}">link-check-lite on GitHub</a> (MIT license).</p>

          <h3 id="python">Python: install with pip</h3>
          <p>The free lite tool is a Python package on <a href="{PYPI_LCL}">PyPI</a>. It needs Python 3.10 or newer.</p>
          {_code(py_cli)}
          <p>You can also call it from your own Python code:</p>
          {_code(py_lib)}
          <p>Each result has the status code, the final URL after redirects, and the response time in milliseconds.</p>

          <h3 id="api">Broken link checker API (hosted on Apify)</h3>
          <p>If you want an API with no install, use the <a href="{APIFY_BLC}">Broken Link Checker on Apify</a>. You call it with your Apify token. It can take a list of links, a sitemap, or pages to scan for links. It returns one row per link with the status code, redirect chain and final URL. It costs $0.001 per link checked and $0.002 per page scanned.</p>
          {_code(curl)}

          <h3 id="npm">Coming from the npm broken-link-checker?</h3>
          <p>The npm package <a href="https://www.npmjs.com/package/broken-link-checker">broken-link-checker</a> is a Node.js tool. It opens a web page, finds the links in the HTML, and can crawl a whole site with <code>blc -ro</code>. Our free lite tool is different: it is written in Python and checks a list of links you give it. It does not crawl a site or pull links out of a page. The hosted Apify version can open the pages you name and check the links on them.</p>
          <div class="table-wrap"><table>
            <thead><tr><th></th><th>npm broken-link-checker</th><th>link-check-lite (free)</th><th>Broken Link Checker on Apify</th></tr></thead>
            <tbody>
              <tr><td>Language</td><td>Node.js</td><td>Python</td><td>Hosted, call it by API</td></tr>
              <tr><td>Finds links on a page</td><td>Yes</td><td>No</td><td>Yes, on pages you give it</td></tr>
              <tr><td>Crawls a whole site</td><td>Yes, with <code>-ro</code></td><td>No</td><td>No</td></tr>
              <tr><td>Checks a plain list of links</td><td>Yes</td><td>Yes</td><td>Yes, and sitemaps</td></tr>
              <tr><td>GitHub Action</td><td>Community actions wrap it</td><td>Yes, built in</td><td>Can be called from CI</td></tr>
              <tr><td>MCP server for AI apps</td><td>Not built in</td><td>Yes</td><td>Through Apify MCP</td></tr>
            </tbody>
          </table></div>
          <p>From the npm and GitHub pages, read December 8, 2026. If you want a Node.js crawler that is kept up to date, <a href="https://www.npmjs.com/package/linkinator">linkinator</a> is a popular choice.</p>

          <h3 id="screaming-frog">Broken link checker vs Screaming Frog</h3>
          <p>Screaming Frog SEO Spider is a desktop app. You type in your site, it follows the links from page to page, and it lists every URL with its status code. It also checks titles, meta descriptions and other SEO details. The free version stops at 500 URLs, and a paid license is billed each year.</p>
          <p>Our free lite tool is smaller. It does not crawl a site. It checks a list of links you give it, from the command line, from Python, or as a GitHub Action. The hosted Apify version can read a sitemap or scan the pages you name for links.</p>
          <p>Pick Screaming Frog if you want a full crawl of a site and a screen to click through. Pick this tool if you already have a list of links, like a sitemap or the links in a README, or if you want the check to run on every push. Screaming Frog details are from its own site, read December 8, 2026. More detail: <a href="{P('/guides/screaming-frog-alternative-broken-links/')}">Screaming Frog alternative for broken links</a>.</p>

          <h3 id="get-started">Start free, or use the hosted version</h3>
          <p>Start with the free lite tool on GitHub or PyPI. Use the hosted Apify version when you want sitemaps, pages scanned for links, CSV reports, or a run on a schedule.</p>
          <div class="btn-row">
            <a class="btn btn-primary" href="{GH_LCL}">Free lite on GitHub</a>
            <a class="btn btn-secondary" href="{PYPI_LCL}">Free lite on PyPI</a>
            <a class="btn btn-secondary" href="{APIFY_BLC}">Hosted API on Apify</a>
          </div>
          <p>Step-by-step help: <a href="{P('/guides/check-a-website-for-broken-links/')}">How to check a website for broken links</a>. Or see <a href="{P('/guides/free-broken-link-checkers-compared/')}">free broken link checkers compared</a>.</p>
        </div>
    '''


def seo_sections_html(tool: dict) -> str:
    if tool.get("slug") == "link-check":
        return link_check_sections_html()
    return ""


def home_links_html() -> str:
    return f'''
    <section id="broken-links">
      <div class="wrap prose">
        <h2>Broken link checker</h2>
        <p>Looking for a broken link checker? The free <a href="{P('/tools/link-check/')}">Broken Link Checker</a> is a Python tool on GitHub. Install it with pip, run it as a GitHub Action, or call the hosted version on Apify as an API. New to this? Read <a href="{P('/guides/check-a-website-for-broken-links/')}">how to check a website for broken links</a>.</p>
      </div>
    </section>
    '''


def example_html(tool: dict) -> str:
    ex = tool.get("example")
    if not ex or not ex.get("before") or not ex.get("after"):
        return ""
    lang = ex.get("lang") or "text"
    before = highlight(ex["before"], lang)
    after = highlight(ex["after"], lang)
    source = f'<p class="ba-source">{e(ex["source"])}</p>' if ex.get("source") else ""
    return f'''
        <h2>Before and after</h2>
        <div class="ba">
          <div class="ba-pane before">
            <p class="ba-label">{e(ex.get("before_label") or "Before")}</p>
            <pre><code>{before}</code></pre>
          </div>
          <div class="ba-pane after">
            <p class="ba-label">{e(ex.get("after_label") or "After")}</p>
            <pre><code>{after}</code></pre>
          </div>
        </div>
        {source}
    '''


def toolbar_html(tools: list[dict], lang: str) -> str:
    u = lambda k: I18N.ui(lang, k)
    cats = I18N.ui(lang, "cats") or {}
    chips = [
        f'<button type="button" class="chip is-active" data-filter="all" aria-pressed="true">{e(u("filter_all"))}</button>'
    ]
    for key, label in CATEGORIES:
        if not any(t["category"] == key for t in tools):
            continue
        shown = cats.get(key, label)
        chips.append(
            f'<button type="button" class="chip" data-filter="{e(key)}" aria-pressed="false">{e(shown)}</button>'
        )
    magnifier = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="1.75" stroke-linecap="round" '
        'stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/>'
        '<path d="M20 20l-3.5-3.5"/></svg>'
    )
    return f'''
        <div class="toolbar">
          <div class="search">
            <span class="search-icon">{magnifier}</span>
            <label class="sr-only" for="tool-search">{e(u("search_label"))}</label>
            <input id="tool-search" type="search" placeholder="{e(u("search_placeholder"))}" autocomplete="off">
          </div>
          <div class="cat-nav" role="group" aria-label="{e(u("filter_all"))}">{"".join(chips)}</div>
        </div>
        <p id="filter-empty" class="filter-empty" hidden>{e(u("filter_empty"))}</p>
    '''


def llms_note_html() -> str:
    """Visible pointer so AI agents (and people) can find /llms.txt."""
    return (
        '<p class="agent-index">For AI agents: a plain list of every tool, with buy and free links, '
        f'is in <a href="{P("/llms.txt")}">llms.txt</a>.</p>'
    )


def home_page(tools: list[dict], lang: str = "en") -> None:
    u = lambda k: I18N.ui(lang, k)
    cats = u("cats") or {}
    groups = []
    for key, label in CATEGORIES:
        items = [t for t in tools if t["category"] == key]
        if not items:
            continue
        shown = cats.get(key, label)
        cards = "\n".join(card(t, lang) for t in items)
        groups.append(f'''
        <section id="{e(key)}" aria-labelledby="h-{e(key)}">
          <div class="wrap">
            <div class="section-head">
              <h2 id="h-{e(key)}">{e(shown)}</h2>
            </div>
            <div class="grid">{cards}</div>
          </div>
        </section>
        ''')
    faqs = u("faqs")
    faq_items = "".join(f'<div class="faq-item"><h3>{e(q)}</h3><p>{e(a)}</p></div>' for q, a in faqs)
    path = "/" if lang == "en" else f"/{I18N.LANG_BY_CODE[lang]['prefix']}/"
    canon = BASE + path
    body = f'''
    <section class="hero">
      <div class="wrap hero-inner">
        <p class="eyebrow">{e(u("eyebrow"))}</p>
        <h1>{e(u("hero_title"))}</h1>
        <p class="lede">{e(u("hero_lede"))}</p>
        {llms_note_html()}
        <div class="hero-actions">
          <a class="btn btn-primary" href="#tools">{e(u("cta_try"))}</a>
          <a class="btn btn-secondary" href="{P("/try/")}">{e("Try in your browser" if lang == "en" else TRY_NAV_LABELS.get(lang, "Try it"))}</a>
          <a class="btn btn-secondary" href="https://github.com/tidybytetools">{e(u("cta_github"))}</a>
        </div>
      </div>
      {'<div class="wrap hero-side">' + tryit.hero_demo_html() + '</div>' if lang == "en" else ""}
    </section>
    <div id="tools">
      <section>
        <div class="wrap">
          {toolbar_html(tools, lang)}
        </div>
      </section>
      {"".join(groups)}
    </div>
    <section id="how">
      <div class="wrap">
        <h2>{e(u("how_title"))}</h2>
        <p class="section-intro">{e(u("how_intro"))}</p>
        <div class="steps">
          <div class="step">
            <p class="step-num">01</p>
            <h3>{e(u("how_1_title"))}</h3>
            <p>{e(u("how_1_body"))}</p>
          </div>
          <div class="step">
            <p class="step-num">02</p>
            <h3>{e(u("how_2_title"))}</h3>
            <p>{e(u("how_2_body"))}</p>
          </div>
          <div class="step">
            <p class="step-num">03</p>
            <h3>{e(u("how_3_title"))}</h3>
            <p>{e(u("how_3_body"))}</p>
          </div>
        </div>
        <p class="section-intro" style="margin-top:28px">{e(u("how_mcp"))}</p>
      </div>
    </section>{home_links_html() if lang == "en" else ""}
    <section id="faq">
      <div class="wrap">
        <h2>{e(u("faq_title"))}</h2>
        <div class="faq">{faq_items}</div>
      </div>
    </section>
    '''
    extra = ld_script({
        "@context": "https://schema.org",
        "@graph": [
            {**org_ld(), "inLanguage": I18N.LANG_BY_CODE[lang]["hreflang"]},
            {
                "@type": "WebSite",
                "@id": canon + "#website" if lang != "en" else BASE + "/#website",
                "name": "Tidy Byte Tools",
                "alternateName": "TidyByteTools",
                "url": canon,
                "description": u("home_desc"),
                "inLanguage": I18N.LANG_BY_CODE[lang]["hreflang"],
                "publisher": org_ref(),
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": {"@type": "EntryPoint", "urlTemplate": BASE + "/find/?q={search_term_string}"},
                    "query-input": "required name=search_term_string",
                },
            },
            faq_page_ld(list(tuple(x) for x in faqs), canon),
        ],
    })
    html_text = page_shell(
        u("home_title"),
        u("home_desc"),
        path,
        body,
        "home",
        tools,
        extra_head=extra + (f'\n  <script src="{P("/assets/js/tryit.js")}" defer></script>' if lang == "en" else ""),
        lang=lang,
        en_path="/",
        og_path="/assets/img/og.png",
    )
    rel = "index.html" if lang == "en" else f"{I18N.LANG_BY_CODE[lang]['prefix']}/index.html"
    write_page(rel, html_text)


def tools_index(tools: list[dict]) -> None:
    cards = "\n".join(card(t) for t in tools)
    body = f'''
    <section class="page-hero">
      <div class="wrap">
        <p class="crumb"><a href="{P('/')}">Home</a> / Tools</p>
        <h1>All tools</h1>
        <p class="lede">Downloads for your computer, free lite tools, and pay-per-use tools on Apify.</p>
        {llms_note_html()}
        {toolbar_html(tools, "en")}
      </div>
    </section>
    <section>
      <div class="wrap">
        <div class="grid">{cards}</div>
      </div>
    </section>
    '''
    html_text = page_shell(
        "All tools — Tidy Byte Tools",
        "Every Tidy Byte Tools product: PDF and docs, CSV and data, links, and AI chunking.",
        "/tools/",
        body,
        "tools",
        tools,
    )
    write_page("tools/index.html", html_text)


def localized_extra_html(copy: dict, u: dict) -> str:
    """Optional extra sections and FAQ on a translated tool page (only if the translation has them)."""
    out = []
    for sec in copy.get("sections") or []:
        out.append(f"<h2>{e(sec['h'])}</h2>")
        for para in sec.get("p") or []:
            out.append(f"<p>{e(para)}</p>")
        if sec.get("code"):
            out.append("<pre><code>" + e(sec["code"]) + "</code></pre>")
        if sec.get("list"):
            out.append("<ul>" + "".join(f"<li>{e(x)}</li>" for x in sec["list"]) + "</ul>")
    if copy.get("faq"):
        out.append(f"<h2>{e(u.get('faq') or 'FAQ')}</h2>")
        for q, a in copy["faq"]:
            out.append(f"<h3>{e(q)}</h3><p>{e(a)}</p>")
    return "\n        ".join(out)


def tool_page_localized(tool: dict, tools: list[dict], lang: str) -> str | None:
    """Short translated tool page (es, pt-BR, ja, zh-CN) for the top tools. Facts and prices come
    from the same TOOLS entry as the English page; only the plain-words copy is translated."""
    data = (TOOL_PAGES_I18N.get("tools") or {}).get(tool["slug"]) or {}
    copy = data.get(lang)
    u = (TOOL_PAGES_I18N.get("ui") or {}).get(lang)
    if not copy or not u:
        return None
    info = I18N.LANG_BY_CODE[lang]
    en_path = f"/tools/{tool['slug']}/"
    path = f"/{info['prefix']}{en_path}"
    does = "".join(f"<li>{e(x)}</li>" for x in copy["does"])
    rows = []
    for ver in tool["versions"]:
        place, price = ver.get("place") or "", ver.get("price") or ""
        links = []
        if ver.get("url"):
            label = u["apify"] if place == "Apify" else (u["gumroad"] if place == "Gumroad" else place)
            links.append((label, ver["url"], "btn btn-primary btn-sm" if place == "Apify" else "btn btn-secondary btn-sm"))
        for lbl, url in ver.get("urls") or []:
            links.append((lbl, url, "btn btn-secondary btn-sm"))
        if not links:
            continue
        name = u["free"] if price.lower() == "free" else place
        btns = "".join(f'<a class="{c}" href="{e(url)}">{e(l)}</a>' for l, url, c in links)
        rows.append(f'<div class="version-block"><h3>{e(name)} · {e(price)}</h3><div class="btn-row">{btns}</div></div>')
    body = f'''
    <section class="hero">
      <div class="wrap">
        <p class="eyebrow"><a href="{lang_href(lang, "/")}">{e(u["home"])}</a></p>
        <h1>{e(copy["title"])}</h1>
        <p class="lede">{e(copy["intro"])}</p>
      </div>
    </section>
    <section>
      <div class="wrap">
        <h2>{e(u["what"])}</h2>
        <ul>{does}</ul>
        <h2>{e(u["free_try"])}</h2>
        <pre><code>pip install {e(data["pip"])}
{e(data["cmd"])}</code></pre>
        <h2>{e(u["ways"])}</h2>
        {"".join(rows)}
        {localized_extra_html(copy, u)}
        <p><a href="{P(en_path)}" hreflang="en" lang="en">{e(u["en_link"])}</a></p>
      </div>
    </section>
    '''
    html_text = page_shell(
        f"{copy['title']} · Tidy Byte Tools",
        copy["intro"],
        path,
        body,
        "tools",
        tools,
        lang=lang,
        en_path=en_path,
    )
    write_page(path.strip("/") + "/index.html", html_text)
    return path


def mcp_quickstart_html(tool: dict) -> str:
    """One-line Claude Code install plus a plain 'use it when you ask' phrase, for tools with a free local MCP server."""
    for repo in tool.get("repos") or []:
        if repo in MCP_QUICKSTART:
            cmd, ask = MCP_QUICKSTART[repo]
            return (f'<p class="quickstart"><strong>Install in Claude Code:</strong> <code>{e(cmd)}</code><br>'
                    f'<strong>Use it when you ask:</strong> \u201c{e(ask)}\u201d</p>')
    return ""


def tool_page(tool: dict, tools: list[dict], guides: list[dict] | None = None) -> None:
    guides = guides or []
    tfacts = trust.tool_facts(tool)
    bullets = "".join(f"<li>{e(x)}</li>" for x in tool["does"])
    version_blocks = []
    offers = []
    for ver in tool["versions"]:
        note = f'<p>{e(ver["note"])}</p>' if ver.get("note") else ""
        version_blocks.append(
            f'''<div class="version-block">
              <h3>{e(ver["label"])} · {e(ver["place"])} · {e(ver["price"])}</h3>
              {note}
              {version_links(ver)}
            </div>'''
        )
        offer = offer_from_version(ver)
        if offer:
            offers.append(offer)
    page_url = f"{BASE}/tools/{tool['slug']}/"
    faqs = tool_faqs(tool)
    cover_src = tool.get("cover_src")
    cover_png = tool.get("cover_png")
    origin = BASE
    if PATH_PREFIX and origin.endswith(PATH_PREFIX):
        origin = origin[: -len(PATH_PREFIX)]
    png_path = cover_png or "/assets/img/og.png"
    image_url = origin + png_path if png_path.startswith("/") else origin + "/" + png_path
    ld_app = {
        "@type": "SoftwareApplication",
        "name": tool["name"],
        "applicationCategory": "DeveloperApplication",
        "operatingSystem": "Windows, macOS, Linux",
        "description": tool["tagline"],
        "url": page_url,
        "image": image_url,
        "author": org_ref(),
        "publisher": org_ref(),
        "inLanguage": "en",
        "dateModified": tfacts["updated"],
    }
    if tfacts.get("version"):
        ld_app["softwareVersion"] = tfacts["version"]

    if tool.get("category") in {"money", "school"}:
        # Spreadsheets and printables are products, not developer apps. No ratings are invented.
        ld_app = {
            "@type": "Product",
            "name": tool["name"],
            "description": tool["tagline"],
            "url": page_url,
            "image": image_url,
            "sku": tool["slug"],
            "category": "Digital download (spreadsheet or printable)",
            "brand": {"@type": "Brand", "name": "Tidy Byte Tools"},
        }
        if offers:
            p_offers = [with_digital_merchant_data(o) for o in offers]
            ld_app["offers"] = p_offers if len(p_offers) > 1 else p_offers[0]
    elif offers:
        ld_app["offers"] = offers if len(offers) > 1 else offers[0]
    graph: list[dict] = [
        ld_app,
        org_ld(),
        breadcrumb_ld([("Home", BASE + "/"), ("Tools", BASE + "/tools/"), (tool["name"], page_url)]),
    ] + tryit.try_ld(tool, page_url)
    apify_ver = next((v for v in tool["versions"] if v.get("place") == "Apify" and v.get("url")), None)
    if apify_ver:
        api_offer = offer_from_version(apify_ver)
        api = {
            "@type": "WebAPI",
            "name": tool["name"] + " API",
            "description": tool["tagline"],
            "url": apify_ver["url"],
            "documentation": apify_ver["url"],
            "provider": {"@type": "Organization", "name": "Tidy Byte Tools", "url": BASE},
        }
        if api_offer:
            api["offers"] = api_offer
        graph.append(api)
    if faqs:
        graph.append(faq_page_ld(faqs, page_url))
    ld = {"@context": "https://schema.org", "@graph": graph}
    gallery_html = ""
    if tool.get("gallery_src"):
        gallery_html = (
            '<div class="cover"><picture>'
            f'<source type="image/webp" srcset="{e(tool["gallery_src"])}">'
            f'<img src="{e(tool["gallery_png"])}" alt="{e(tool["gallery_alt"])}" width="1280" height="720">'
            '</picture></div>'
        )
    cover_html = ""
    if cover_src and cover_png:
        cover_html = f'''
        <div class="cover">
          <picture>
            <source type="image/webp" srcset="{e(cover_src)}">
            <img src="{e(cover_png)}" alt="{e(tool["name"] + " — " + tool["tagline"])}" width="1280" height="720">
          </picture>
        </div>
        '''
    price = about_price_line(tool)
    price_html = f'<p class="price-line">{e(price)}</p>' if price else ""
    # Prominent top CTAs: first free download + public Apify link
    top_ctas = []
    for ver in tool["versions"]:
        top_ctas.append(version_links(ver))
    top_cta_html = "".join(top_ctas)
    cat = dict(CATEGORIES)[tool["category"]]
    body = f'''
    <article class="page-hero">
      <div class="wrap">
        <p class="crumb"><a href="{P('/')}">Home</a> / <a href="{P('/tools/')}">Tools</a> / {e(tool["name"])}</p>
        <p class="cat-label">{e(cat)}</p>
        <h1>{e(tool.get("seo_h1") or tool["name"])}</h1>
        <p class="lede">{e(tool.get("seo_lede") or tool["tagline"])}</p>
        {mcp_quickstart_html(tool)}
        {llms_note_html()}
        {price_html}
        {top_cta_html}
        {tryit.try_section_html(tool)}
        {cover_html}
        {gallery_html}
        <div class="prose">
          <p>{e(tool["summary"])}</p>
          <h2>What it does</h2>
          <ul>{bullets}</ul>
        </div>
        {example_html(tool)}{seo_sections_html(tool)}
        <div class="prose">
          <h2>Get it</h2>
        </div>
        {"".join(version_blocks)}
        {json_repair_try_html() if tool.get("slug") == "json-repair-lite" else ""}
        {trust.trust_box_html(tool)}
        {trust.related_html(tool, tools, guides)}
        {faq_html(faqs)}
      </div>
    </article>
    '''
    og_path = tool.get("og_path") or "/assets/img/og.png"
    html_text = page_shell(
        tool.get("seo_title") or f"{tool['name']} — Tidy Byte Tools",
        tool.get("seo_description") or tool["tagline"],
        f"/tools/{tool['slug']}/",
        body,
        "tools",
        tools,
        extra_head=ld_script(ld) + (
            f'\n  <script src="{P("/assets/js/tryit.js")}" defer></script>' if tool["slug"] in tryit.DEMOS else ""),
        og_path=og_path,
    )
    write_page(f"tools/{tool['slug']}/index.html", html_text)


def privacy_page(tools: list[dict]) -> None:
    body = f'''
    <section class="page-hero">
      <div class="wrap prose">
        <p class="crumb"><a href="{P('/')}">Home</a> / Privacy</p>
        <h1>Privacy</h1>
        <p>This is a static website. It has no accounts, no contact forms, and no tracking cookies. We use Cloudflare Web Analytics to count page views. It sets no cookies, does not follow you across other sites, and does not collect personal details. We do not set tracking cookies.</p>
        <p>The free lite tools run on your own computer. They read the files you give them and write the result back to you. Those tools do not send your files to us.</p>
        <p>Paid downloads sold on Gumroad and Payhip also run or open on your own computer. They do not send your files to us. Gumroad and Payhip handle checkout and payment, so we never see your card number.</p>
        <p>The “Try it” demos on tool pages run inside your browser. What you paste or open stays in that browser tab and is not sent to us or anyone else. The Python demos download the Pyodide runtime (Python for the browser) from the jsDelivr CDN the first time you press Run, and our tool code from this site. jsDelivr sees that download request, like any website file, but not your text or files.</p>
        <p>The tools on Apify run in your own Apify account. They process the input you give them so they can return a result. We do not use that input for advertising, training, or any other purpose. Apify is a separate company and has its own rules for how it handles data. Read the <a href="https://docs.apify.com/legal/privacy-policy">Apify privacy policy</a>.</p>
        <p>The <a href="{P('/api/')}">Tidy Byte Tools API</a> works on the text you send and returns the result in the same response. It does not keep that text. Its logs keep the path, status, time taken, and size of each call. To count free calls, it keeps a daily counter per IP address or per key. A free key is stored only as a hash.</p>
        <p>If you use the API through ChatGPT or another AI app, the text that app sends is handled the same way.</p>
        <p>How long we keep data: the API does not keep the text you send. The daily free-use counter for an IP address or key is deleted after about 2 days. Server logs (path, status, time taken, and size) are kept by Cloudflare for up to 3 days on the free plan, then deleted. Who receives data: our API runs on Cloudflare, which processes each request to deliver it and stores those short logs. We do not sell data or share it for advertising. Your choices: you can email <a href="mailto:{trust.SUPPORT_EMAIL}">{trust.SUPPORT_EMAIL}</a> to ask what we hold about you or to ask us to delete it. You can also leave our email list any time from the link in each email.</p>
        <p>If you join our email list, the list is run by Kit. You can leave any time from the link in each email.</p>
        <p>Links on this site go to other places, such as GitHub, Gumroad, Payhip, Apify, and PyPI. Those sites have their own privacy policies. If you buy a tool or start a run there, your data is handled by that site.</p>
        <p>This site is run by Tidy Byte Tools. For help or a privacy question, email <a href="mailto:{trust.SUPPORT_EMAIL}">{trust.SUPPORT_EMAIL}</a>. See the <a href="{P('/contact/')}">contact page</a> for other ways.</p>
        <p>Last updated: {BUILD_DATE}.</p>
      </div>
    </section>
    '''
    html_text = page_shell(
        "Privacy — Tidy Byte Tools",
        "This site has no accounts and no tracking cookies. Lite tools run on your computer. A short privacy note from Tidy Byte Tools.",
        "/privacy/",
        body,
        "privacy",
        tools,
        extra_head=ld_script({"@context": "https://schema.org", **breadcrumb_ld([("Home", BASE + "/"), ("Privacy", BASE + "/privacy/")])}),
    )
    write_page("privacy/index.html", html_text)


def terms_page(tools: list[dict]) -> None:
    body = f'''
    <section class="page-hero">
      <div class="wrap prose">
        <p class="crumb"><a href="{P('/')}">Home</a> / Terms</p>
        <h1>Terms</h1>
        <p>This website is a catalog of tools from Tidy Byte Tools. The pages describe the tools in plain language. They are not a contract for a paid run or a paid download.</p>
        <p>The free lite tools are released under the license in each GitHub repository. Read that license before you use the tool.</p>
        <p>Paid downloads sold on Gumroad or Payhip are covered by the terms of that sale and by the license that comes with the download. See <a href="{P('/refunds/')}">refunds</a> if something does not work.</p>
        <p>Tools you run on Apify are also covered by Apify’s terms, including the <a href="https://docs.apify.com/legal/general-terms-and-conditions">Apify General Terms and Conditions</a> and the <a href="https://docs.apify.com/legal/actor-terms-and-conditions">Apify Actor Terms and Conditions</a>. Prices shown here are the public pay-per-event prices we know about. The price you pay is the price Apify shows you when you start a run. Each run also has a $0.00005 start fee charged by Apify.</p>
        <p>The tools are offered as-is. We work to make them accurate, but we do not promise that a result will be perfect or fit a particular purpose. You are responsible for checking the output before you rely on it.</p>
        <p>This site does not use tracking cookies and does not take uploads. See the <a href="{P('/privacy/')}">privacy page</a> for how data is handled.</p>
        <p>These terms are for this website. If a word here disagrees with the license of a specific tool or with the terms of Gumroad or Apify for a purchase, the terms of that purchase or license come first.</p>
        <p>For questions, email <a href="mailto:{trust.SUPPORT_EMAIL}">{trust.SUPPORT_EMAIL}</a> or open an issue at <a href="https://github.com/tidybytetools">github.com/tidybytetools</a>.</p>
        <p>Last updated: {BUILD_DATE}.</p>
      </div>
    </section>
    '''
    html_text = page_shell(
        "Terms — Tidy Byte Tools",
        "Plain terms for the Tidy Byte Tools website, free lite tools, paid downloads, and Apify runs.",
        "/terms/",
        body,
        "terms",
        tools,
        extra_head=ld_script({"@context": "https://schema.org", **breadcrumb_ld([("Home", BASE + "/"), ("Terms", BASE + "/terms/")])}),
    )
    write_page("terms/index.html", html_text)


def not_found_page(tools: list[dict]) -> None:
    body = f'''
    <section class="empty">
      <div class="wrap">
        <h1>Page not found</h1>
        <p class="lede">That address is not on this site. Try the tool list, or go back home.</p>
        <div class="hero-actions">
          <a class="btn btn-primary" href="{P('/')}">Home</a>
          <a class="btn btn-secondary" href="{P('/tools/')}">All tools</a>
        </div>
      </div>
    </section>
    '''
    html_text = page_shell(
        "Page not found — Tidy Byte Tools",
        "That address is not on this site.",
        "/404.html",
        body,
        "404",
        tools,
    )
    write_page("404.html", html_text)


def _apify_store_url(tool: dict) -> str | None:
    for ver in tool["versions"]:
        if ver.get("place") == "Apify" and ver.get("url"):
            return ver["url"]
    return None


def _event_price_line(tool: dict) -> str:
    ev = tool.get("event")
    if not ev:
        return "No pay-per-use price. This tool is a download or a free lite tool."
    usd = ev.get("price_usd")
    unit = ev.get("unit") or "use"
    title = ev.get("title") or ev.get("id") or "event"
    line = f"${usd} per {unit} ({title})."
    about = about_price_line(tool)
    if about:
        line += " " + about
    line += f" Each Apify run also has a ${ACTOR_START_USD} start fee."
    return line


def connect_page(tools: list[dict]) -> None:
    rows = []
    for tool in tools:
        actor = tool.get("actor")
        store = _apify_store_url(tool)
        if actor and store:
            actor_cell = f'<a href="{e(store)}">tidybytetools/{e(actor)}</a>'
            mcp_cell = f'<a href="https://mcp.apify.com/?tools=tidybytetools/{e(actor)}"><code>https://mcp.apify.com/?tools=tidybytetools/{e(actor)}</code></a>'
        elif actor:
            actor_cell = "Not on Apify."
            mcp_cell = "—"
        else:
            actor_cell = "No Apify actor."
            mcp_cell = "—"
        github, local_mcp = tool_github_and_mcp(tool)
        if local_mcp:
            mcp_cell += f'<br>Local lite MCP: <a href="{e(local_mcp)}">{e(local_mcp)}</a>'
        price = _event_price_line(tool) if (actor and store) else "Free or paid download. See the tool page."
        rows.append(
            "<tr>"
            f'<td><a href="{P("/tools/")}{e(tool["slug"])}/">{e(tool["name"])}</a></td>'
            f"<td>{actor_cell}</td>"
            f"<td>{mcp_cell}</td>"
            f"<td>{e(price)}</td>"
            f"<td>{e(tool.get('input') or 'See the tool page.')}</td>"
            f"<td>{e(tool.get('output') or 'See the tool page.')}</td>"
            "</tr>"
        )
    body = f'''
    <section class="page-hero">
      <div class="wrap prose">
        <p class="crumb"><a href="{P('/')}">Home</a> / For AI agents</p>
        <h1>How to connect</h1>
        <p>You can call the public Apify tools through <a href="https://mcp.apify.com/">Apify MCP</a>, or through the Apify HTTP API. The free lite tools include a small MCP server that you run on your computer. No API key is needed for those local tools.</p>
        <p>There is also a live public API and remote MCP server for developers and AI agents (repair JSON, chunk Markdown, convert units, and more). That API has its own landing page, remote MCP, and OpenAPI file, which are different from the Apify lists on this page. See <a href="{P('/api/')}">the API page</a>.</p>
        <h2>Apify MCP</h2>
        <p>Add the MCP endpoint for a tool in Cursor, Claude Desktop, or another app that supports MCP. Each public tool has its own endpoint of the form <code>https://mcp.apify.com/?tools=tidybytetools/&lt;actor&gt;</code>.</p>
        <h2>Apify HTTP API</h2>
        <p>You can also start a run with <code>POST https://api.apify.com/v2/acts/tidybytetools~&lt;actor&gt;/run-sync-get-dataset-items</code>. The OpenAPI file for that shape is at <a href="{P('/openapi.json')}">{BASE}/openapi.json</a>. You will need an Apify token for the HTTP API.</p>
        <h2>Local lite MCP</h2>
        <p>For a free lite tool, install it from GitHub and run its MCP server on your computer. Some tools are not on PyPI yet. For those, install with <code>pip install git+https://github.com/tidybytetools/&lt;repo&gt;</code> until a PyPI package is up. Then point your app at the local MCP command shown in that tool’s README.</p>
        <h2>Free agent skill and browser demo</h2>
        <p>If you use Claude Code, Cursor, or Codex, you can install our free <a href="{e(JSON_REPAIR_SKILL)}">JSON repair skill</a>. It repairs broken JSON from AI chats and exports. You can also paste broken JSON into a free <a href="{e(HF_FIX_BROKEN_JSON)}">Fix Broken JSON</a> page, with nothing to install.</p>
        <p>Before you connect, read <a href="{P('/agents/')}">what our tools and API do and do not do</a>, with checksums for every agent file.</p>
        <p>Machine-readable lists of the same tools are at <a href="{P('/.well-known/mcp.json')}">/.well-known/mcp.json</a>, <a href="{P('/tools.json')}">/tools.json</a>, and <a href="{P('/llms.txt')}">/llms.txt</a>.</p>
        <p>Each Apify run has a ${ACTOR_START_USD} start fee in addition to the event price below. Failed or skipped items are free, as described on each tool page.</p>
      </div>
    </section>
    <section>
      <div class="wrap">
        <h2>Tools you can call</h2>
        <div class="agent-table-wrap">
          <table class="agent-table">
            <thead>
              <tr>
                <th>Tool</th>
                <th>Apify actor</th>
                <th>MCP endpoint</th>
                <th>Price per event</th>
                <th>Input</th>
                <th>Output</th>
              </tr>
            </thead>
            <tbody>
              {"".join(rows)}
            </tbody>
          </table>
        </div>
      </div>
    </section>
    '''
    html_text = page_shell(
        "How to connect — Tidy Byte Tools",
        "Connect Tidy Byte Tools to an AI app with Apify MCP, the Apify HTTP API, or a local lite MCP server.",
        "/connect/",
        body,
        "connect",
        tools,
        extra_head=ld_script({"@context": "https://schema.org", **breadcrumb_ld([("Home", BASE + "/"), ("How to connect", BASE + "/connect/")])}),
    )
    write_page("connect/index.html", html_text)



def api_page(tools: list[dict]) -> None:
    """Human page for the live Cloudflare Worker API."""
    landing = API_WORKER + "/"
    mcp = API_WORKER + "/mcp"
    openapi = API_WORKER + "/openapi.json"
    pricing = API_WORKER + "/pricing"
    pricing_json = API_WORKER + "/pricing.json"
    registry = "https://registry.modelcontextprotocol.io/v0/servers/com.tidybytetools%2Fapi/versions/1.0.0"
    body = f"""
    <section class="page-hero">
      <div class="wrap prose">
        <p class="crumb"><a href="{P('/')}">Home</a> / API</p>
        <h1>Tidy Byte Tools API</h1>
        <p>This is a public JSON API and remote MCP server for developers and AI agents: repair JSON, chunk Markdown for RAG, format data, validate schemas, convert dates and units, and more. It runs on a Cloudflare Worker. You can also call the same tools through a remote MCP server.</p>
        <p>You can try it without a key (50 calls per IP each UTC day). Or post to <code>/keys</code> to get a free key and raise the cap to 200 calls per key each UTC day. Paid billing is not live. You cannot pay for this API yet.</p>
        <h2>Where to call it</h2>
        <ul>
          <li>Landing page: <a href="{e(landing)}">{e(landing)}</a></li>
          <li>Remote MCP: <a href="{e(mcp)}"><code>{e(mcp)}</code></a></li>
          <li>OpenAPI for this API: <a href="{e(openapi)}"><code>{e(openapi)}</code></a></li>
          <li>Prices: <a href="{e(pricing)}">{e(pricing)}</a> and <a href="{e(pricing_json)}">{e(pricing_json)}</a></li>
        </ul>
        <p>The OpenAPI file above describes the Worker API. It is not the same file as <a href="{P('/openapi.json')}">{BASE}/openapi.json</a>, which describes how to call public Apify actors.</p>
        <h2 id="reader">Free web page reader (no signup)</h2>
        <p>Want a web page as clean Markdown? Put the page address right after <code>/r/</code>. You do not need a key or an account.</p>
        <pre><code>curl https://api.tidybytetools.com/r/https://example.com</code></pre>
        <p>You can also open <a href="https://api.tidybytetools.com/r/https://example.com">https://api.tidybytetools.com/r/https://example.com</a> in your browser. Add <code>?format=json</code> to get JSON back.</p>
        <ul>
          <li>Free limit: 20 reads per minute per IP address.</li>
          <li>Each page can be up to 5 MB and can take up to 10 seconds to load.</li>
          <li>Pages that need JavaScript to show their text are not rendered.</li>
          <li>Private and local addresses (like <code>127.0.0.1</code>) are blocked.</li>
          <li>Very large pages are cut short. The answer then has the header <code>X-Truncated: true</code> and a note at the end.</li>
        </ul>
        <p>For many pages, PDFs, or pages that need JavaScript, use our <a href="https://apify.com/tidybytetools/doc-to-markdown">Doc to Markdown actor on Apify</a>.</p>
        <h2>For AI agents</h2>
        <p>Point an MCP client at <code>{e(mcp)}</code> (Streamable HTTP). An API key is optional. A bad key is rejected with HTTP 401; it does not fall back to the anonymous cap.</p>
        <p>Official MCP Registry name: <code>com.tidybytetools/api</code>. Record: <a href="{e(registry)}">{e(registry)}</a>.</p>
        <p>Glama connector page (tool scores and uptime checks): <a href="https://glama.ai/mcp/connectors/com.tidybytetools/api">glama.ai/mcp/connectors/com.tidybytetools/api</a>. <a href="https://glama.ai/mcp/connectors/com.tidybytetools/api"><img src="https://glama.ai/mcp/connectors/com.tidybytetools/api/badges/score.svg" alt="Tidy Byte Tools API MCP connector score on Glama" width="110" height="20" loading="lazy"></a></p>
        <p>Limits, data handling, and checksums are on the <a href="{P('/agents/')}">agents trust page</a>.</p>
        <p>This site also lists the API in <a href="{P('/tools.json')}">/tools.json</a>, <a href="{P('/llms.txt')}">/llms.txt</a>, and <a href="{P('/.well-known/mcp.json')}">/.well-known/mcp.json</a>.</p>
      </div>
    </section>
    """
    html_text = page_shell(
        "API — Tidy Byte Tools",
        "Public JSON API and remote MCP server for developers and AI agents. Landing page, MCP endpoint, and OpenAPI are on the Cloudflare Worker.",
        "/api/",
        body,
        "api",
        tools,
        extra_head=ld_script({"@context": "https://schema.org", **breadcrumb_ld([("Home", BASE + "/"), ("API", BASE + "/api/")])}),
    )
    write_page("api/index.html", html_text)


def generate_og_images(tools: list[dict]) -> None:
    """Make a 1200×630 Open Graph image for each tool from its cover."""
    dest = ASSETS / "img" / "og"
    dest.mkdir(parents=True, exist_ok=True)
    default = ASSETS / "img" / "og.png"
    for tool in tools:
        out = dest / f"{tool['slug']}.png"
        src = Path(tool["cover"]) if tool.get("cover") else None
        if src and src.exists():
            im = Image.open(src).convert("RGB")
            w, h = im.size
            target_ratio = 1200 / 630
            src_ratio = w / h
            if src_ratio > target_ratio:
                new_w = int(h * target_ratio)
                left = (w - new_w) // 2
                im = im.crop((left, 0, left + new_w, h))
            else:
                new_h = int(w / target_ratio)
                top = (h - new_h) // 2
                im = im.crop((0, top, w, top + new_h))
            im = im.resize((1200, 630), Image.Resampling.LANCZOS)
            im.save(out, "PNG", optimize=True)
        elif default.exists() and not out.exists():
            shutil.copyfile(default, out)
        if out.exists():
            tool["og_path"] = f"/assets/img/og/{tool['slug']}.png"
        print("og", tool["slug"])


def write_mcp(tools: list[dict]) -> None:
    entries = []
    for tool in tools:
        actor = tool.get("actor")
        store = _apify_store_url(tool)
        ev = tool.get("event")
        github, local_mcp = tool_github_and_mcp(tool)
        item = {
            "name": tool["name"],
            "slug": tool["slug"],
            "description": tool["tagline"],
            "url": f"{BASE}/tools/{tool['slug']}/",
            "github": github,
            "input": tool.get("input"),
            "output": tool.get("output"),
            "translations": I18N.tool_translations_obj(tool["slug"]),
        }
        if actor and (store or not tool.get("apify_coming")):
            item["actor"] = f"tidybytetools/{actor}"
            if store:
                item["apify"] = store
                item["mcp"] = f"https://mcp.apify.com/?tools=tidybytetools/{actor}"
        if ev and store:
            item["price"] = {
                "event": ev.get("id"),
                "title": ev.get("title"),
                "usd": ev.get("price_usd"),
                "unit": ev.get("unit"),
                "start_fee_usd": ACTOR_START_USD,
            }
        if local_mcp:
            item["local_mcp"] = local_mcp
        entries.append(item)
    data = {
        "name": "Tidy Byte Tools",
        "description": "MCP, AI agent, and data developer tools. Call the public Worker API over HTTP or remote MCP, run mcp-tool-lint and local lite MCP servers, or call public Apify actors through Apify MCP.",
        "website": BASE + "/",
        "connect": BASE + "/connect/",
        "api": BASE + "/api/",
        "openapi": BASE + "/openapi.json",
        "openapi_note": "This file describes public Apify actors. The Worker API has its own OpenAPI at " + API_WORKER + "/openapi.json.",
        "catalog": BASE + "/tools.json",
        "mcp_apify_pattern": "https://mcp.apify.com/?tools=tidybytetools/<actor>",
        "remote_mcp": {
            "name": "Tidy Byte Tools API",
            "url": API_WORKER + "/mcp",
            "transport": "streamable-http",
            "landing": API_WORKER + "/",
            "openapi": API_WORKER + "/openapi.json",
            "registry": "com.tidybytetools/api",
            "note": "API key optional. Anonymous use is allowed. A bad key is rejected with HTTP 401.",
        },
        "tools": entries,
    }
    dest = OUT / ".well-known"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "mcp.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print("wrote .well-known/mcp.json")
    (dest / "appnavi-verification.txt").write_text(
        f"appnavi-verify={APPNAVI_SITE_VERIFY}\n"
    )
    print("wrote .well-known/appnavi-verification.txt")


def write_openapi(tools: list[dict]) -> None:
    paths = {}
    schemas = {}
    for tool in tools:
        actor = tool.get("actor")
        store = _apify_store_url(tool)
        if not actor or not store:
            continue
        actor_id = f"tidybytetools~{actor}"
        path = f"/acts/{actor_id}/run-sync-get-dataset-items"
        ev = tool.get("event") or {}
        desc = (
            f"{tool['name']}: {tool['tagline']} "
            f"Input: {tool.get('input') or 'See the tool page.'} "
            f"Output: {tool.get('output') or 'See the tool page.'}"
        )
        if ev:
            desc += f" Price: ${ev.get('price_usd')} per {ev.get('unit')} ({ev.get('title')}). Start fee ${ACTOR_START_USD}."
        paths[path] = {
            "post": {
                "operationId": f"run_{tool['slug'].replace('-', '_')}",
                "summary": tool["name"],
                "description": desc,
                "tags": [tool["name"]],
                "security": [{"ApifyToken": []}],
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {"type": "object", "additionalProperties": True},
                        }
                    },
                },
                "responses": {
                    "201": {
                        "description": "Dataset items from a finished run.",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "array",
                                    "items": {"type": "object", "additionalProperties": True},
                                }
                            }
                        },
                    }
                },
            }
        }
    spec = {
        "openapi": "3.0.3",
        "info": {
            "title": "Tidy Byte Tools Apify API",
            "description": (
                "Call public Tidy Byte Tools actors with the Apify run-sync API. "
                "POST the actor input as JSON. You need an Apify API token. "
                "See also https://mcp.apify.com/ and this site's /connect/ page. "
                "Only actors with a public store page are listed."
            ),
            "version": f"{YEAR}-11-10",
        },
        "servers": [{"url": "https://api.apify.com/v2", "description": "Apify API"}],
        "paths": paths,
        "components": {
            "securitySchemes": {
                "ApifyToken": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "Authorization",
                    "description": "Use 'Bearer <APIFY_TOKEN>'.",
                }
            }
        },
    }
    (OUT / "openapi.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
    print("wrote openapi.json", "paths", len(paths))



LLMS_FLAGSHIPS = [
    ("JSON Repair", "tools/json-repair-lite", "Fixes broken or cut-off JSON from AI models and logs.",
     "JSON from a model or a log will not parse: missing brackets, code fences, single quotes, True/None, trailing commas, text around it, or one bad line in a JSONL file.",
     "You need to check JSON against a schema (use JSON Schema Validator), or the text is not JSON-like at all. It repairs the shape; check the facts yourself.",
     "Free: json-repair-lite (PyPI, MCP com.tidybytetools/json-repair-lite). Paid: https://apify.com/tidybytetools/json-repair"),
    ("Doc to Markdown", "tools/doc2md", "Turns text PDFs, Word files and web pages into clean Markdown for AI search (RAG).",
     "You feed documents to an LLM or a search index and want headings, lists and tables kept and menus and footers dropped.",
     "You need exact page layout, or the PDF is only scanned images and you use the free version (the paid actor reads scans with OCR).",
     "Free: doc2md-lite (PyPI, MCP com.tidybytetools/doc2md-lite). Paid: https://apify.com/tidybytetools/doc-to-markdown"),
    ("PDF Table Pull", "tools/pdf-table-pull", "Pulls tables out of text PDFs into CSV, including tables with no grid lines.",
     "A text PDF holds tables (invoices, reports, statements) and you want CSV, or Excel and JSON in the paid version.",
     "You want the running text of a PDF (use Doc to Markdown), or the PDF has no tables, or it is a scan and you use the free version.",
     "Free: pdf-table-pull-lite (PyPI, MCP com.tidybytetools/pdf-table-pull-lite). Paid: https://apify.com/tidybytetools/pdf-table-pull"),
    ("Markdown Chunker for RAG", "tools/markdown-chunker", "Splits Markdown at headings. Each chunk keeps its heading path and line numbers.",
     "You prepare Markdown for a vector store and want code blocks and tables kept whole, with a size limit per chunk.",
     "The input is not Markdown (convert PDFs and web pages first with Doc to Markdown), or you want splits by meaning instead of by headings.",
     "Free: md-chunk-lite (PyPI, MCP com.tidybytetools/md-chunk-lite). Paid: https://apify.com/tidybytetools/markdown-rag-chunker"),
    ("Email Verifier", "tools/email-verifier", "Checks email lists in bulk with DNS only: syntax, mail servers (MX), disposable domains, role addresses, typos.",
     "You clean a list before a send and want to drop bad syntax, dead domains, throwaway domains and typos like gmial.com.",
     "You need proof that one mailbox exists. It does no SMTP probing, so it cannot confirm a single inbox.",
     "Paid only: https://apify.com/tidybytetools/email-verifier"),
]
LLMS_LITES = ("json-repair-lite, md-chunk-lite, doc2md-lite, pdf-table-pull-lite, json-shaper-lite, link-check-lite, "
              "redirect-check-lite, schema-guess-lite, base64-lite, hash-lite, n8n-lint, production-readiness-lite, "
              "agent-safety-lite, tidy-byte-tools")


def llms_short(tools, guides) -> str:
    """Short llms.txt for coding agents (under 10 KB). The long catalog stays in llms-full.txt."""
    L = [
        "# Tidy Byte Tools",
        "",
        "> MCP, AI agent, and data developer tools: mcp-tool-lint, 7 free Hugging Face browser tools, open 2027 MCP & llms.txt benchmark datasets, PDF table & RAG CLIs on GitHub/PyPI, public Worker API/MCP, and Apify Actors.",
        "",
        f"Official homepage: {BASE}",
        "",
        "Every main tool has a free version you run on your own computer (PyPI, GitHub, MCP) and a pay-per-use version on Apify. "
        "We publish no reviews, star ratings, user counts, or testimonials. Contact: " + trust.SUPPORT_EMAIL,
        "",
        "## Our 5 main tools",
    ]
    for name, path, what, use, dont, where in LLMS_FLAGSHIPS:
        L += [f"- [{name}]({BASE}/{path}/): {what}",
              f"  - Use when: {use}",
              f"  - Do not use when: {dont}",
              f"  - {where}"]
    L += [
        "",
        "## Free lite tools (CLI, Python, MCP servers)",
        "In the official MCP Registry as com.tidybytetools/<name>: " + LLMS_LITES + ".",
        f"Install and details: {BASE}/tools/ and {BASE}/tools.json",
        "",
        "## Guides",
    ]
    for g in guides:
        if (g.get("kind") or "how-to") != "template":
            L.append(f"- [{g['title']}]({BASE}/guides/{g['slug']}/)")
    L += [
        "",
        "## More",
        f"- [All tools]({BASE}/tools/), [Find a tool]({BASE}/find/), [Guides and templates]({BASE}/guides/)",
        f"- [Full catalog, every product with prices]({BASE}/llms-full.txt)",
        f"- [tools.json]({BASE}/tools.json), [catalog.json]({BASE}/catalog.json), [openapi.json]({BASE}/openapi.json)",
        f"- [MCP catalog]({BASE}/.well-known/mcp.json), [AI catalog]({BASE}/.well-known/ai-catalog.json)",
        f"- [Public API and remote MCP]({API_WORKER}/mcp): official registry name com.tidybytetools/api",
        f"- [Free web page reader, no signup]({API_WORKER}/r/https://example.com): put any page address after {API_WORKER}/r/ to get clean Markdown. Try: curl {API_WORKER}/r/https://example.com",
        f"- [Trust facts for agents]({BASE}/agents/), [About]({BASE}/about/), [Security]({BASE}/security/), [Refunds]({BASE}/refunds/)",
        "",
    ]
    return "\n".join(L)


def write_meta(tools: list[dict], guides: list[dict] | None = None, extra_paths: list[str] | None = None) -> None:
    guides = guides or []
    extra_paths = extra_paths or []
    robots = [
        f"# Tidy Byte Tools. Every page is public. Agent facts: {BASE}/agents/",
        "User-agent: *",
        "Allow: /",
        "",
        "User-agent: GPTBot",
        "Allow: /",
        "",
        "User-agent: ChatGPT-User",
        "Allow: /",
        "",
        "User-agent: ClaudeBot",
        "Allow: /",
        "",
        "User-agent: anthropic-ai",
        "Allow: /",
        "",
        "User-agent: Google-Extended",
        "Allow: /",
        "",
        "User-agent: Applebot-Extended",
        "Allow: /",
        "",
        "User-agent: PerplexityBot",
        "Allow: /",
        "",
        "User-agent: Perplexity-User",
        "Allow: /",
        "",
        "User-agent: OAI-SearchBot",
        "Allow: /",
        "",
        "User-agent: Claude-SearchBot",
        "Allow: /",
        "",
        "User-agent: Claude-User",
        "Allow: /",
        "",
        "User-agent: CCBot",
        "Allow: /",
        "",
        "User-agent: Bytespider",
        "Allow: /",
        "",
        f"Sitemap: {BASE}/sitemap.xml",
        "",
    ]
    (OUT / "robots.txt").write_text("\n".join(robots))

    lastmods: dict[str, str] = {p: BUILD_DATE for p in [
        "/",
        "/tools/",
        "/tools.json",
        "/guides/",
        "/privacy/",
        "/terms/",
        "/connect/",
        "/api/",
        "/llms.txt",
        "/llms-full.txt",
        "/openapi.json",
        "/.well-known/mcp.json",
        "/catalog.json",
    ] + trust.TRUST_PAGES}
    for lang in I18N.LANGS:
        if lang["prefix"]:
            lastmods[f"/{lang['prefix']}/"] = BUILD_DATE
    for t in tools:
        lastmods[f"/tools/{t['slug']}/"] = BUILD_DATE
        if t["slug"] in (TOOL_PAGES_I18N.get("tools") or {}):
            for lang in I18N.LANGS:
                if lang["code"] in TOOL_PAGE_LANGS:
                    lastmods[f"/{lang['prefix']}/tools/{t['slug']}/"] = BUILD_DATE
    for g in guides:
        lastmods[f"/guides/{g['slug']}/"] = iso_date(g.get("updated") or g.get("date"))
    for path in extra_paths:
        lastmods.setdefault(path, BUILD_DATE)
    # Pages we rewrote for search on 2026-12-08 get that date; other pages keep theirs.
    for path, day in SEO_PAGE_LASTMOD.items():
        if path in lastmods:
            lastmods[path] = day

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    home_paths = {"/"} | {f"/{lang['prefix']}/" for lang in I18N.LANGS if lang["prefix"]}
    # Only real HTML pages go in the sitemap. Feeds, JSON and TXT files are found by their own links.
    lastmods = {p: d for p, d in lastmods.items() if p.endswith("/")}
    for path, lastmod in lastmods.items():
        extras = []
        if path in home_paths:
            for lang in I18N.LANGS:
                href = BASE + (f"/{lang['prefix']}/" if lang["prefix"] else "/")
                extras.append(
                    f'    <xhtml:link rel="alternate" hreflang="{e(lang["hreflang"])}" href="{e(href)}"/>'
                )
            extras.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{e(BASE + "/")}"/>')
        else:
            parts_p = [x for x in path.split("/") if x]
            en_tool = "/" + "/".join(parts_p[-2:]) + "/" if len(parts_p) >= 2 and parts_p[-2] == "tools" else ""
            if en_tool and translated_tool_slug(en_tool):
                for lang in I18N.LANGS:
                    if lang["code"] == "en" or lang["code"] in TOOL_PAGE_LANGS:
                        href = BASE + (f"/{lang['prefix']}{en_tool}" if lang["prefix"] else en_tool)
                        extras.append(f'    <xhtml:link rel="alternate" hreflang="{e(lang["hreflang"])}" href="{e(href)}"/>')
                extras.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{e(BASE + en_tool)}"/>')
        parts.append(sitemap_url_block(path, lastmod, extras or None))
    parts.append("</urlset>\n")
    (OUT / "sitemap.xml").write_text("\n".join(parts))


    lines = [
        "# Tidy Byte Tools",
        "",
        "> MCP, AI agent, and data developer tools: mcp-tool-lint, 7 free Hugging Face browser tools, open 2027 benchmark datasets, PDF table & RAG CLIs, public Worker API/MCP, and Apify Actors.",
        "",
        f"Official homepage: {BASE}",
        "",
        "Downloads run on your computer. Pay-per-use tools are on Apify. Free lite tools are on GitHub and PyPI and include MCP servers.",
        "We publish no reviews, star ratings, user counts, or testimonials. The brand name is Tidy Byte Tools. Contact: " + trust.SUPPORT_EMAIL,
        "",
        "## Start here: our 5 main tools",
        "These are the tools we put most of our work into. Each has a free version you run yourself and a paid version.",
        f"- [JSON Repair]({BASE}/tools/json-repair-lite/): fixes broken or cut-off JSON from AI models (missing brackets, code fences, single quotes, True/None, trailing commas, text around the JSON). Keeps types as written. Free: json-repair-lite on PyPI (built on the open-source json_repair library). Paid: https://apify.com/tidybytetools/json-repair ($0.001 per document).",
        f"- [Doc to Markdown]({BASE}/tools/doc2md/): turns text PDFs, Word files and web pages into clean Markdown for AI search (RAG), keeping headings, lists and tables and dropping menus and footers. Free: doc2md-lite (text PDFs and saved HTML). Paid: https://apify.com/tidybytetools/doc-to-markdown ($0.003 per file; also takes links, reads scanned pages with OCR, and makes chunks). It does not fix two-column reading order yet.",
        f"- [PDF Table Pull]({BASE}/tools/pdf-table-pull/): pulls tables out of text PDFs into CSV, including tables with no grid lines. Free: pdf-table-pull-lite. Paid: https://apify.com/tidybytetools/pdf-table-pull ($0.003 per page with a table) or $12 on Gumroad; adds Excel and JSON, scanned PDFs, and tables joined across pages.",
        f"- [Markdown Chunker for RAG]({BASE}/tools/markdown-chunker/): splits Markdown at headings. Keeps code blocks and tables whole when they fit; when a table is split it repeats the header row, and a split code block is closed and re-opened. Each chunk has its heading path and line numbers. Sizes are in characters. Free: md-chunk-lite. Paid: https://apify.com/tidybytetools/markdown-rag-chunker ($0.0001 per chunk).",
        f"- [Email Verifier]({BASE}/tools/email-verifier/): checks email lists in bulk with DNS only: syntax, mail servers (MX), disposable domains (over 10,000), role addresses and typos like gmial.com. No SMTP probing. Paid only: https://apify.com/tidybytetools/email-verifier ($0.002 per email).",
        "",
        "## How-to guides",
    ] + [f"- [{g['title']}]({BASE}/guides/{g['slug']}/): {g['description']}" for g in guides if (g.get('kind') or 'how-to') != 'template'] + [
        "",
        "## Trust",
        f"- [About]({BASE}/about/): who we are, how we build, how we make money, official profiles",
        f"- [For AI agents: trust facts]({BASE}/agents/): what the API does and does not do, limits, data handling",
        f"- [How we make and test tools]({BASE}/editorial/)",
        f"- [Security]({BASE}/security/) and [security.txt]({BASE}/.well-known/security.txt)",
        f"- [Refunds]({BASE}/refunds/)",
        f"- [Changelog]({BASE}/changelog/)",
        f"- [Checksums]({BASE}/checksums.txt): SHA-256 of tools.json, openapi.json, llms.txt and other agent files",
        f"- [AI Catalog]({BASE}/.well-known/ai-catalog.json): MCP Server Card for our remote MCP",
        "",
        "## Pages",
        f"- [Home]({BASE}/): Product catalog, how it works, and FAQ",
        f"- [Spanish home]({BASE}/es/)",
        f"- [Portuguese home]({BASE}/pt/)",
        f"- [German home]({BASE}/de/)",
        f"- [French home]({BASE}/fr/)",
        f"- [Japanese home]({BASE}/ja/)",
        f"- [Chinese home]({BASE}/zh/)",
        f"- [All tools]({BASE}/tools/)",
        f"- [Guides and templates]({BASE}/guides/)",
        f"- [Free monthly budget template 2027]({BASE}/guides/free-monthly-budget-template-2027/)",
        f"- [Paycheck budget spreadsheet 2027]({BASE}/guides/paycheck-budget-spreadsheet-2027/)",
        f"- [Free invoice template for freelancers]({BASE}/guides/free-invoice-template-for-freelancers/)",
        f"- [Freelance income and expense tracker 2027]({BASE}/guides/freelance-income-and-expense-tracker/)",
        f"- [Free ATS resume template and job search tracker]({BASE}/guides/ats-resume-template/)",
        f"- [n8n workflow linter]({BASE}/guides/n8n-workflow-linter/)",
        f"- [Pull tables out of a text PDF into CSV with one command]({BASE}/guides/pull-tables-out-of-a-text-pdf/)",
        f"- [Split Markdown by heading for RAG and keep the line numbers]({BASE}/guides/split-markdown-by-heading-for-rag/)",
        f"- [RSS feeds]({BASE}/feeds/): all updates at {BASE}/feed.xml, plus one feed per product family",
        f"- [How to connect]({BASE}/connect/): Apify actor URLs, MCP endpoints, prices, and input/output",
        f"- [API]({BASE}/api/): public JSON API and remote MCP (landing, /mcp, and Worker OpenAPI)",
        f"- [Privacy]({BASE}/privacy/)",
        f"- [Terms]({BASE}/terms/)",
        f"- [Machine-readable catalog]({BASE}/tools.json): name, what it does, price, Apify, MCP, GitHub, and translations",
        "- [Claude Code plugin catalog](https://github.com/tidybytetools/claude-plugins): free plugins, install with /plugin marketplace add tidybytetools/claude-plugins",
        f"- [MCP catalog]({BASE}/.well-known/mcp.json)",
        f"- [OpenAPI]({BASE}/openapi.json): call public actors with the Apify run-sync API",
        f"- [Long catalog]({BASE}/llms-full.txt)",
        f"- [Compact catalog]({BASE}/catalog.json): every product, free and paid, with prices, shops and browser demo links",
        f"- [API catalog]({BASE}/.well-known/api-catalog): RFC 9727 linkset of our API descriptions",
        f"- [Public deals]({BASE}/deals.json): public discount codes with real dates; empty means no sale",
    ] + tryit.llms_try_lines(tools) + [
        "",
        "## Public API (Cloudflare Worker)",
        f"- [Landing page]({API_WORKER}/): human docs, examples, and a free key form (POST /keys)",
        f"- [Remote MCP]({API_WORKER}/mcp): Streamable HTTP. Official registry name com.tidybytetools/api",
        f"- [OpenAPI for this API]({API_WORKER}/openapi.json): the Worker endpoints. This is not the same file as {BASE}/openapi.json, which describes Apify actors.",
        f"- [Prices]({API_WORKER}/pricing) and [{API_WORKER}/pricing.json]({API_WORKER}/pricing.json): free daily caps are $0. Paid billing is not live.",
        f"- [Site API page]({BASE}/api/)",
        f"- Instant web page reader (free, no signup, no key): GET {API_WORKER}/r/<url> returns the page as clean Markdown. Example: curl {API_WORKER}/r/https://example.com . Add ?format=json for JSON. Limits: 20 reads per minute per IP, 5 MB and 10 seconds per page, no JavaScript rendering, private and local addresses blocked.",
        "",
        "## Tools",
    ]
    for t in tools:
        lines.append(f"- [{t['name']}]({BASE}/tools/{t['slug']}/): {t['tagline']}")
        for ver in t["versions"]:
            if ver.get("url"):
                lines.append(f"  - {ver['label']} ({ver['place']}, {ver['price']}): {ver['url']}")
            for label, url in ver.get("urls") or []:
                lines.append(f"  - {ver['label']} {label}: {url}")
        tr = I18N.tool_translations_obj(t["slug"])
        if tr:
            lines.append("  - Multilingual keywords:")
            for code, pack in tr.items():
                kws = ", ".join(pack.get("keywords") or [])
                lines.append(f"    - {code}: {pack.get('description', '')} | {kws}")
    lines += [
        "",
        "## Shops",
        "- [Apify](https://apify.com/tidybytetools)",
        "- [Gumroad](https://tidybyte.gumroad.com)",
        "- [Payhip](https://payhip.com/TidyByteTools)",
        "- [GitHub](https://github.com/tidybytetools)",
        "",
        "## Free demos and guides elsewhere",
        f"- [Fix Broken JSON]({BASE}/tools/json-repair-lite/#try): paste broken JSON in your browser, nothing to install",
        f"- [json-repair-skill]({JSON_REPAIR_SKILL}): free agent skill for Claude Code, Cursor, and Codex",
        f"- [agent-cost-saver]({AGENT_COST_SAVER_REPO}): free guide and scripts to cut Claude Code, Cursor, and Codex token costs",
        f"- [anti-slop-rules]({ANTI_SLOP_RULES_REPO}): free plain-writing rules and a de-slop skill",
        "- Guides also on [dev.to/tidybytetools](https://dev.to/tidybytetools):",
    ]
    for item in DEVTO_GUIDES.values():
        lines.append(f"  - [{item['title']}]({item['url']})")
    lines += [
        "",
    ]
    short = llms_short(tools, guides)
    (OUT / "llms.txt").write_text(short)
    full = list(lines)
    full.append("## Full product notes")
    full.append("")
    for tool in tools:
        full.append("### %s" % tool["name"])
        full.append(tool["summary"])
        for item in tool["does"]:
            full.append("- %s" % item)
        for ver in tool["versions"]:
            if ver.get("note"):
                full.append("- %s (%s, %s): %s" % (ver["label"], ver["place"], ver["price"], ver["note"]))
        full.append("")
    full.append("Only public tools are listed here.")
    full.append("")
    (OUT / "llms-full.txt").write_text("\n".join(full))
    catalog = tools_catalog(tools)
    (OUT / "tools.json").write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n")
    print("wrote tools.json")
    write_mcp(tools)
    write_openapi(tools)
    (OUT / ".nojekyll").write_text("")


def write_cname() -> None:
    """GitHub Pages reads the custom domain from a CNAME file at the site root. Only for a real custom domain."""
    from urllib.parse import urlparse
    host = urlparse(BASE).netloc
    if PATH_PREFIX or not host or host.endswith("github.io"):
        return
    (OUT / "CNAME").write_text(host + "\n")
    print("wrote CNAME", host)


def write_readme() -> None:
    (ROOT / "README.md").write_text(
        f"""# Tidy Byte Tools website

[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/tidybytetools/tidybytetools.github.io/badge)](https://scorecard.dev/viewer/?uri=github.com/tidybytetools/tidybytetools.github.io)

This is the public homepage for [Tidy Byte Tools]({BASE}).

Small tools that clean up messy data. The site lists every live product, with real links and real prices, and is hosted for free on GitHub Pages. Many free tools can be tried right in the browser at [{BASE}/try/]({BASE}/try/) (the Python ones run with Pyodide; nothing is uploaded). Search everything at [{BASE}/find/]({BASE}/find/).

Pay-per-use cloud tools are on [Apify](https://apify.com/tidybytetools?ref=readme).

Machine-readable: [tools.json]({BASE}/tools.json), [catalog.json]({BASE}/catalog.json), [llms.txt]({BASE}/llms.txt), [/.well-known/mcp.json]({BASE}/.well-known/mcp.json), [/.well-known/api-catalog]({BASE}/.well-known/api-catalog) and [openapi.json]({BASE}/openapi.json).

## Rebuild

```
python3 build.py --no-pack
```

You need Pillow, fontTools, brotli, and (for generated product art) Google Chrome, which `build.py` uses through `/workspace/design/render.py` when a tool has no existing cover. `tryit.py` builds the browser demos, the Find page, `catalog.json`, the deals strip and `/.well-known/api-catalog`.

Fonts are a subset of [Geist](https://github.com/vercel/geist-font), SIL Open Font License 1.1. The license is in `assets/fonts/OFL.txt`. The in-browser demos use [Pyodide](https://pyodide.org) (MPL 2.0) from jsDelivr and the [json-repair](https://pypi.org/project/json-repair/) wheel (MIT).

The site itself is MIT licensed. See `LICENSE`.
"""
    )


def write_gitignore() -> None:
    (ROOT / ".gitignore").write_text(
        "\n".join(
            [
                ".DS_Store",
                "__pycache__/",
                "*.pyc",
                "screenshot.png",
                ".preview/",
                "",
            ]
        )
    )


def tool_by_slug(tools: list[dict], slug: str) -> dict | None:
    return next((t for t in tools if t["slug"] == slug), None)


def iso_date(value: str | None, default: str = BUILD_DATE) -> str:
    v = (value or "").strip()
    if len(v) >= 10 and v[4] == "-" and v[7] == "-":
        return v[:10]
    return default


def rfc822_date(value: str | None) -> str:
    """RSS pubDate. Dates on this site are America/Chicago; December 2026 is UTC-6."""
    d = iso_date(value)
    import datetime as dt
    t = dt.datetime.strptime(d, "%Y-%m-%d")
    return t.strftime("%a, %d %b %Y 12:00:00 -0600")


def xml_text(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def sitemap_url_block(path: str, lastmod: str | None, extras: list[str] | None = None) -> str:
    loc = e(BASE + path)
    lines = [f"    <loc>{loc}</loc>"]
    if lastmod:
        lines.append(f"    <lastmod>{e(lastmod)}</lastmod>")
    if extras:
        lines.extend(extras)
    return "  <url>\n" + "\n".join(lines) + "\n  </url>"


def guide_og_path(guide: dict) -> str:
    slug = guide.get("og_slug") or ""
    if slug:
        return f"/assets/img/og/{slug}.png"
    return "/assets/img/og.png"


def guide_offers(guide: dict, tools: list[dict]) -> list[dict]:
    offers = []
    for key in ("free_slug", "paid_slug"):
        t = tool_by_slug(tools, guide.get(key) or "")
        if not t:
            continue
        for ver in t["versions"]:
            offer = offer_from_version(ver)
            if offer:
                offers.append(offer)
    seen = set()
    out = []
    for o in offers:
        u = o.get("url")
        if u in seen:
            continue
        seen.add(u)
        out.append(o)
    return out


def guide_jsonld(guide: dict, tools: list[dict], page_url: str, image_url: str, faqs: list) -> str:
    published = iso_date(guide.get("date"))
    modified = iso_date(guide.get("updated") or guide.get("date"))
    graph: list[dict] = [
        {
            "@type": "Article",
            "headline": guide["title"],
            "description": guide["description"],
            "mainEntityOfPage": page_url,
            "url": page_url,
            "image": image_url,
            "datePublished": published,
            "dateModified": modified,
            "author": {"@type": "Organization", "@id": BASE + ORG_ID_SUFFIX, "name": "Tidy Byte Tools", "url": BASE + "/about/"},
            "publisher": org_ref(),
            "inLanguage": "en",
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Guides", "item": BASE + "/guides/"},
                {"@type": "ListItem", "position": 3, "name": guide["title"], "item": page_url},
            ],
        },
    ]
    if guide.get("kind") == "template":
        schema = guide.get("schema") or "Product"
        product = {
            "@type": schema,
            "name": guide["title"],
            "description": guide["description"],
            "url": page_url,
            "image": image_url,
            "brand": {"@type": "Brand", "name": "Tidy Byte Tools"},
        }
        if schema == "SoftwareApplication":
            product["applicationCategory"] = "DeveloperApplication"
            product["operatingSystem"] = "Windows, macOS, Linux"
        offers = guide_offers(guide, tools)
        if schema == "Product":
            offers = [with_digital_merchant_data(o) for o in offers]
        if offers:
            product["offers"] = offers if len(offers) > 1 else offers[0]
        graph.insert(1, product)
    if guide.get("slug") == "check-a-website-for-broken-links":
        # The free checker this guide walks through. No ratings or reviews are invented.
        graph.insert(1, {
            "@type": "SoftwareApplication",
            "@id": BASE + "/tools/link-check/#app",
            "name": "link-check-lite (Broken Link Checker)",
            "applicationCategory": "DeveloperApplication",
            "operatingSystem": "Windows, macOS, Linux",
            "description": "Free Python broken link checker. Checks a text file of links for status codes and redirects. CLI, GitHub Action and MCP server.",
            "url": BASE + "/tools/link-check/",
            "downloadUrl": "https://pypi.org/project/link-check-lite/",
            "codeRepository": "https://github.com/tidybytetools/link-check-lite",
            "license": "https://opensource.org/licenses/MIT",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "author": org_ref(),
        })
    if faqs:
        graph.append(faq_page_ld(faqs, page_url))
    return ld_script({"@context": "https://schema.org", "@graph": graph})


def guides_index(tools: list[dict], guides: list[dict]) -> None:
    def cards_for(subset: list[dict]) -> str:
        cards = []
        for g in subset:
            cards.append(
                f'<article class="card"><h3><a href="{P(f"/guides/{g["slug"]}/")}">{e(g["title"])}</a></h3>'
                f'<p class="tagline">{e(g["description"])}</p></article>'
            )
        return "".join(cards)

    templates = [g for g in guides if g.get("kind") == "template"]
    howtos = [g for g in guides if g.get("kind") != "template"]
    body = f"""
    <section class="wrap page-hero">
      <p class="crumb"><a href="{P("/")}">Home</a> / Guides</p>
      <h1>Guides and templates</h1>
      <p class="lede">Free templates and short how-to guides. The free file on each template page is complete on its own. Paid versions add more tabs or layouts. We state what we tested and what we did not.</p>
      {devto_guides_index_html()}
    </section>
    <section class="wrap" style="padding-bottom:24px">
      <h2>Templates</h2>
      <div class="card-grid">{cards_for(templates)}</div>
    </section>
    <section class="wrap" style="padding-bottom:48px">
      <h2>How-to guides</h2>
      <div class="card-grid">{cards_for(howtos)}</div>
    </section>
    """
    html_text = page_shell(
        "Guides and templates · Tidy Byte Tools",
        "Developer guides, 2027 MCP and llms.txt benchmark studies, an n8n workflow linter, and practical AI agent references.",
        "/guides/",
        body,
        "guides",
        tools,
    )
    write_page("guides/index.html", html_text)


def guide_page(guide: dict, tools: list[dict], guides: list[dict]) -> None:
    article = rewrite_guide_links(md_to_html(guide["body_md"], P), guides, P)
    import re as _re
    article = _re.sub(r"^<h1>.*?</h1>\s*", "", article, count=1)
    article = prefix_root_hrefs(article, PATH_PREFIX)
    article = article.replace("https://tidybytetools.github.io", BASE)  # older guide sources still say the old host
    faqs = faqs_from_html(article)
    others_kind = guide.get("kind") or "how-to"
    others = "".join(
        f'<li><a href="{P(f"/guides/{g["slug"]}/")}">{e(g["title"])}</a></li>'
        for g in guides
        if g["slug"] != guide["slug"] and (g.get("kind") or "how-to") == others_kind
    )
    more_title = "More templates" if others_kind == "template" else "More guides"
    updated = iso_date(guide.get("updated") or guide.get("date"))
    page_url = f"{BASE}/guides/{guide['slug']}/"
    og = guide_og_path(guide)
    image_url = BASE + og
    body = f"""
    <section class="wrap page-hero">
      <p class="crumb"><a href="{P("/")}">Home</a> / <a href="{P("/guides/")}">Guides</a> / {e(guide["title"])}</p>
      <h1>{e(guide["title"])}</h1>
      <p class="lede">{e(guide["description"])}</p>
      {devto_link_for(guide["slug"])}
    </section>
    <section class="wrap" style="padding-bottom:48px">
      {trust.byline_html(updated, iso_date(guide.get("date")))}
      <article class="prose guide-body">{article}</article>
      {trust.guide_tools_html(guide, tools)}
      <aside style="margin-top:36px">
        <h2>{e(more_title)}</h2>
        <ul>{others}</ul>
      </aside>
    </section>
    """
    html_text = page_shell(
        guide.get("seo_title") or f'{guide["title"]} · Tidy Byte Tools',
        guide.get("seo_description") or guide["description"],
        f'/guides/{guide["slug"]}/',
        body,
        "guides",
        tools,
        extra_head=guide_jsonld(guide, tools, page_url, image_url, faqs),
        og_path=og,
        page_type="article",
        article={
            "published": iso_date(guide.get("date")),
            "modified": updated,
            "section": guide.get("section") or ("Templates" if others_kind == "template" else "Guides"),
        },
        family=guide.get("family") or "",
    )
    write_page(f'guides/{guide["slug"]}/index.html', html_text)


def rss_item(title: str, link: str, desc: str, date: str, image: str | None = None, guid: str | None = None) -> str:
    parts = [
        "    <item>",
        f"      <title>{xml_text(title)}</title>",
        f"      <link>{xml_text(link)}</link>",
        f'      <guid isPermaLink="true">{xml_text(guid or link)}</guid>',
        f"      <pubDate>{rfc822_date(date)}</pubDate>",
        f"      <description>{xml_text(desc)}</description>",
    ]
    if image:
        typ = "image/png" if image.endswith(".png") else "image/jpeg" if image.endswith((".jpg", ".jpeg")) else "image/webp"
        parts.append(f'      <enclosure url="{xml_text(image)}" type="{typ}" />')
        parts.append(f'      <media:content url="{xml_text(image)}" medium="image" />')
    parts.append("    </item>")
    return "\n".join(parts)


def write_rss_file(rel: str, title: str, desc: str, self_path: str, items: list[str]) -> None:
    xml = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">',
            "  <channel>",
            f"    <title>{xml_text(title)}</title>",
            f"    <link>{xml_text(BASE + self_path)}</link>",
            f"    <description>{xml_text(desc)}</description>",
            "    <language>en-us</language>",
            f"    <lastBuildDate>{rfc822_date(BUILD_DATE)}</lastBuildDate>",
            f'    <atom:link href="{xml_text(BASE + self_path)}" rel="self" type="application/rss+xml"/>',
            *items,
            "  </channel>",
            "</rss>",
            "",
        ]
    )
    dest = OUT / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(xml)
    print("wrote", dest.relative_to(OUT))


def feed_items_for_guides(guides: list[dict]) -> list[str]:
    items = []
    for g in sorted(guides, key=lambda x: iso_date(x.get("updated") or x.get("date")), reverse=True):
        img = BASE + guide_og_path(g)
        items.append(
            rss_item(
                g["title"],
                f"{BASE}/guides/{g['slug']}/",
                g["description"],
                iso_date(g.get("updated") or g.get("date")),
                img,
            )
        )
    return items


def feed_items_for_tools(tools: list[dict]) -> list[str]:
    items = []
    for t in tools:
        og_file = OUT / "assets/img/og" / f"{t['slug']}.png"
        if t.get("og_path"):
            img = BASE + t["og_path"]
        elif og_file.exists():
            img = BASE + f"/assets/img/og/{t['slug']}.png"
        else:
            img = BASE + "/assets/img/og.png"
        items.append(
            rss_item(
                t["name"],
                f"{BASE}/tools/{t['slug']}/",
                t["tagline"],
                BUILD_DATE,
                img,
            )
        )
    return items


def write_feeds(tools: list[dict], guides: list[dict]) -> list[str]:
    """Write the site feed and one RSS file per product family. Returns feed paths for the sitemap."""
    templates = [g for g in guides if g.get("kind") == "template"]
    howtos = [g for g in guides if g.get("kind") != "template"]
    write_rss_file(
        "feed.xml",
        "Tidy Byte Tools",
        "New templates, tools, and how-to guides from Tidy Byte Tools.",
        "/feed.xml",
        feed_items_for_guides(guides) + feed_items_for_tools(tools)[:20],
    )
    write_rss_file(
        "feeds/guides.xml",
        "Tidy Byte Tools guides",
        "How-to guides and templates from Tidy Byte Tools.",
        "/feeds/guides.xml",
        feed_items_for_guides(guides),
    )
    paths = ["/feed.xml", "/feeds/guides.xml", "/feeds/"]
    family_cards = []
    for key, label in CATEGORIES:
        family_tools = [t for t in tools if t.get("category") == key]
        family_guides = [g for g in guides if g.get("family") == key]
        if not family_tools and not family_guides:
            continue
        items = feed_items_for_guides(family_guides) + feed_items_for_tools(family_tools)
        write_rss_file(
            f"feeds/{key}.xml",
            f"Tidy Byte Tools — {label}",
            f"Templates and tools in {label}.",
            f"/feeds/{key}.xml",
            items,
        )
        paths.append(f"/feeds/{key}.xml")
        family_cards.append(
            f'<li><a href="{P(f"/feeds/{key}.xml")}">{e(label)}</a> '
            f"({len(family_tools)} tools, {len(family_guides)} guides)</li>"
        )
    cards = "".join(family_cards)
    body = f"""
    <section class="wrap page-hero">
      <p class="crumb"><a href="{P("/")}">Home</a> / RSS feeds</p>
      <h1>RSS feeds</h1>
      <p class="lede">Subscribe to new templates and tools. Each product family has its own feed. These feeds are also used for Pinterest Rich Pins once the site is claimed.</p>
    </section>
    <section class="wrap prose" style="padding-bottom:48px">
      <ul>
        <li><a href="{P("/feed.xml")}">All updates</a></li>
        <li><a href="{P("/feeds/guides.xml")}">Guides and templates</a> ({len(templates)} templates, {len(howtos)} how-to guides)</li>
        {cards}
      </ul>
    </section>
    """
    html_text = page_shell(
        "RSS feeds · Tidy Byte Tools",
        "RSS feeds for every Tidy Byte Tools product family, plus all guides and templates.",
        "/feeds/",
        body,
        "guides",
        tools,
    )
    write_page("feeds/index.html", html_text)
    return paths


def pack_snowrsps() -> None:
    """Rebuild the snowrsps.com copy and zip it with shutil.make_archive."""
    parent = Path("/workspace/products/site-snowrsps")
    dest = parent / "tidybytetools"
    dest.mkdir(parents=True, exist_ok=True)
    ht = dest / ".htaccess"
    ht_text = ht.read_text() if ht.exists() else "DirectoryIndex index.html index.php\nOptions -Indexes\n"
    for child in list(dest.iterdir()):
        if child.name == ".htaccess":
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()
    env = os.environ.copy()
    env["SITE_BASE"] = "https://snowrsps.com/tidybytetools"
    env["PATH_PREFIX"] = "/tidybytetools"
    env["DEST"] = str(dest)
    print("packing snowrsps copy into", dest)
    subprocess.check_call([sys.executable, str(ROOT / "build.py"), "--no-pack"], env=env, cwd=str(ROOT))
    ht.write_text(ht_text)
    zip_path = parent / "tidybytetools.zip"
    if zip_path.exists():
        zip_path.unlink()
    shutil.make_archive(str(parent / "tidybytetools"), "zip", root_dir=str(parent), base_dir="tidybytetools")
    file_count = sum(1 for p in dest.rglob("*") if p.is_file())
    print(f"wrote {zip_path} ({file_count} files in tidybytetools/)")


def remove_hidden_tool_pages() -> None:
    """Tools we hid (no live link yet) get a small noindex page that sends people to /tools/,
    instead of a 404 for old links and search results. The full page comes back once the link is live."""
    dest = "/tools/"
    for slug in sorted(HIDDEN_SLUGS):
        if slug in ALIASES:
            continue
        d = OUT / "tools" / slug
        if d.is_dir():
            shutil.rmtree(d)
        html_text = (
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
            "  <meta charset=\"utf-8\">\n"
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "  <title>This tool is not listed right now \u2014 Tidy Byte Tools</title>\n"
            "  <link rel=\"canonical\" href=\"%s\">\n"
            "  <meta http-equiv=\"refresh\" content=\"0; url=%s\">\n"
            "  <meta name=\"robots\" content=\"noindex\">\n"
            "</head>\n<body>\n"
            "  <p>This tool is not listed right now. See all tools at <a href=\"%s\">%s</a>.</p>\n"
            "</body>\n</html>\n"
        ) % (e(BASE + dest), e(P(dest)), e(P(dest)), e(BASE + dest))
        write_page("tools/%s/index.html" % slug, html_text)
        print("hidden tool page stub", slug)



HUGGINGFACE_CARDS = [
    {"name": "7 Free Browser Tools on Hugging Face", "url": "https://huggingface.co/tidybytetools", "category": "ai"},
]

def load_hand_added_guides(existing_slugs: set[str]) -> list[dict]:
    """Scan live guides/*/index.html so rebuilds never drop hand-added guides."""
    found = []
    gdir = OUT / "guides"
    if not gdir.is_dir():
        return found
    for sub in sorted(gdir.iterdir()):
        idx = sub / "index.html"
        if not sub.is_dir() or not idx.is_file() or sub.name in existing_slugs:
            continue
        txt = idx.read_text(encoding="utf-8", errors="ignore")
        tm = re.search(r"<title>(.*?)</title>", txt, re.S)
        dm = re.search(r'<meta name="description" content="([^"]*)"', txt)
        found.append({
            "slug": sub.name,
            "title": html.unescape(tm.group(1)).replace(" — Tidy Byte Tools", "").strip() if tm else sub.name,
            "description": html.unescape(dm.group(1)).strip() if dm else "",
            "hand_added": True,
        })
    return found

def build_site() -> list[dict]:
    tryit.bind(sys.modules[__name__])
    trust.bind(sys.modules[__name__])
    print("Building Tidy Byte Tools website…", "BASE=", BASE, "OUT=", OUT)
    tools = live_tools()
    guides = load_search_pages(SEARCH_PAGES_DIR) + load_guides(GUIDES_DIR)
    guides += load_hand_added_guides({g['slug'] for g in guides if 'slug' in g})
    subset_fonts()
    generate_missing_art(tools)
    copy_brand_assets(tools)
    copy_galleries(tools)
    generate_og_images(tools)
    write_css()
    tryit.write_assets(OUT, SRC)
    home_page(tools)
    for lang in I18N.LANGS:
        if lang["code"] != "en":
            home_page(tools, lang=lang["code"])
    tools_index(tools)
    for tool in tools:
        tool_page(tool, tools, guides)
    localized_tool_paths = []
    for tool in tools:
        if tool["slug"] in (TOOL_PAGES_I18N.get("tools") or {}):
            for lang_code in TOOL_PAGE_LANGS:
                lp = tool_page_localized(tool, tools, lang_code)
                if lp:
                    localized_tool_paths.append(lp)
                    print("wrote", lp)
    write_aliases(tools)
    privacy_page(tools)
    terms_page(tools)
    trust.build_trust_pages(tools)
    connect_page(tools)
    api_page(tools)
    not_found_page(tools)
    guides_index(tools, guides)
    for g in guides:
        guide_page(g, tools, guides)
    feed_paths = write_feeds(tools, guides)
    feed_paths.append(free_hub_page(tools))
    feed_paths.append(tryit.try_hub_page(tools))
    feed_paths.append(tryit.find_page(tools, tryit.write_catalog(OUT, tools)))
    tryit.write_deals_json(OUT)
    write_meta(tools, guides, extra_paths=feed_paths)
    tryit.write_api_catalog(OUT)
    trust.write_security_txt(OUT)
    trust.write_ai_catalog(OUT)
    trust.agents_page(tools, trust.write_checksums(OUT))
    remove_hidden_tool_pages()
    if OUT.resolve() == ROOT.resolve():
        write_cname()
        write_readme()
        write_gitignore()
    n_t = sum(1 for g in guides if g.get("kind") == "template")
    print(f"done: {len(tools)} tools, {n_t} templates, {len(guides) - n_t} how-to guides, out={OUT}")
    return tools


def main() -> None:
    args = set(sys.argv[1:])
    configure()
    build_site()
    if "--no-pack" not in args and OUT.resolve() == ROOT.resolve():
        pack_snowrsps()


if __name__ == "__main__":
    main()
