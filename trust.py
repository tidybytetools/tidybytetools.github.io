"""Trust pages and files for the Tidy Byte Tools site (Dec 2026).

About, contact, security, refunds, editorial (how we make and test), changelog,
agents trust page, short-path redirects, /.well-known/security.txt (RFC 9116),
/.well-known/ai-catalog.json with an inline MCP Server Card (SEP-2127),
/checksums.txt, per-tool trust boxes, related tools and guide links.

Rules: brand name only, no personal name or address, no reviews, counts or
badges we cannot prove. Every fact here comes from the catalog, the git log,
GitHub, PyPI, or the live API's own pricing file.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import html
import json
import re
import subprocess
import urllib.request
from pathlib import Path

B = None  # the build module

SUPPORT_EMAIL = "support@tidybytetools.com"
STARTED = "2026-11"
CACHE = Path("/workspace/products/_build/trust-cache.json")
PYPI_NAMES = {  # GitHub repo -> PyPI project (only ones that are really on PyPI)
    "pdf-table-pull-lite": "pdf-table-pull-lite",
    "doc2md-lite": "doc2md-lite",
    "json-shaper-lite": "json-shaper-lite",
    "link-check-lite": "link-check-lite",
    "md-chunk-lite": "md-chunk-lite",
    "base64-lite": "base64-lite",
    "json-repair-lite": "json-repair-lite",
}
# Short paths people type. Value: real page they go to.
REDIRECTS = {
    "/store/": "/tools/",
    "/shop/": "/tools/",
    "/trust/": "/agents/",
    "/how-we-test/": "/editorial/",
    "/refund/": "/refunds/",
    "/support/": "/contact/",
}
TRUST_PAGES = ["/about/", "/contact/", "/security/", "/refunds/", "/editorial/", "/changelog/", "/agents/"]
HASHED_FILES = [
    "llms.txt", "llms-full.txt", "tools.json", "catalog.json", "openapi.json",
    ".well-known/mcp.json", ".well-known/api-catalog", ".well-known/ai-catalog.json",
    ".well-known/security.txt", "deals.json", "robots.txt", "sitemap.xml",
]


def bind(build_module) -> None:
    global B
    B = build_module


def e(s) -> str:
    return html.escape(str(s), quote=True)


def today() -> str:
    return B.BUILD_DATE


# ---------- repo facts (cached so a build without network still works) ----------

def _load_cache() -> dict:
    try:
        return json.loads(CACHE.read_text())
    except Exception:
        return {}


_CACHE: dict | None = None


def repo_facts(repo: str) -> dict:
    """Last commit date on GitHub and the PyPI version, when we can read them."""
    global _CACHE
    if _CACHE is None:
        _CACHE = _load_cache()
    if repo in _CACHE and _CACHE[repo].get("checked") == today():
        return _CACHE[repo]
    facts: dict = {"repo": f"https://github.com/tidybytetools/{repo}", "checked": today()}
    try:
        out = subprocess.run(
            ["gh", "api", f"repos/tidybytetools/{repo}", "--jq", "[.pushed_at, .license.spdx_id, .private] | @json"],
            capture_output=True, text=True, timeout=30,
        )
        if out.returncode == 0:
            pushed, lic, private = json.loads(out.stdout)
            if private:
                return {}
            facts["updated"] = (pushed or "")[:10]
            facts["license"] = lic if lic and lic != "NOASSERTION" else None
    except Exception:
        facts.update({k: v for k, v in (_CACHE.get(repo) or {}).items() if k in ("updated", "license")})
    pypi = PYPI_NAMES.get(repo)
    if pypi:
        try:
            with urllib.request.urlopen(f"https://pypi.org/pypi/{pypi}/json", timeout=20) as r:
                d = json.load(r)
            facts["version"] = d["info"]["version"]
            facts["pypi"] = f"https://pypi.org/project/{pypi}/"
        except Exception:
            old = _CACHE.get(repo) or {}
            if old.get("version"):
                facts["version"], facts["pypi"] = old["version"], old.get("pypi")
    _CACHE[repo] = facts
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(_CACHE, indent=2))
    except Exception:
        pass
    return facts


def tool_facts(tool: dict) -> dict:
    places = {v.get("place", "") for v in tool["versions"]}
    github, _ = B.tool_github_and_mcp(tool)
    repo = None
    if tool.get("repos"):
        repo = tool["repos"][0]
    elif github and github.startswith("https://github.com/tidybytetools/"):
        repo = github.rsplit("/", 1)[-1]
    rf = repo_facts(repo) if repo else {}
    is_file = tool.get("category") in {"money", "school"}
    runs = []
    if any(p.startswith("GitHub") for p in places):
        runs.append("On your own computer (the free version from GitHub" + (" or PyPI" if rf.get("pypi") else "") + ").")
    if "Gumroad" in places or "Payhip" in places:
        runs.append("As a file you open in Excel, Google Sheets, Word, or Google Docs." if is_file
                    else "As a download that runs or opens on your own computer.")
    if "Apify" in places:
        runs.append("In your own Apify account, when you start a run there.")
    stored = ["This website never takes uploads."]
    if any(p.startswith("GitHub") for p in places) or "Gumroad" in places or "Payhip" in places:
        stored.append("Downloads do not send your files or data to us.")
    if "Apify" in places:
        stored.append("Apify runs save results in your own Apify account, under Apify's rules. We do not copy them.")
    return {
        "runs": runs,
        "stored": stored,
        "repo": rf.get("repo") if rf else None,
        "license": rf.get("license"),
        "version": rf.get("version"),
        "pypi": rf.get("pypi"),
        "updated": rf.get("updated") or today(),
        "code_updated": bool(rf.get("updated")),
    }


def trust_box_html(tool: dict) -> str:
    f = tool_facts(tool)
    rows = [
        ("Where it runs", " ".join(f["runs"]) or "See the versions below."),
        ("What happens to your data", " ".join(f["stored"])),
    ]
    if f["repo"]:
        code = f'<a href="{e(f["repo"])}">{e(f["repo"].replace("https://", ""))}</a>'
        if f["license"]:
            code += f' ({e(f["license"])} license)'
        rows.append(("Source code", code))
    else:
        rows.append(("Source code", "No public repo for this one. You get the full files when you download it."))
    if f["version"]:
        rows.append(("Version", f'<a href="{e(f["pypi"])}">{e(f["version"])} on PyPI</a>'))
    rows.append(("Last updated", e(f["updated"]) + (" (last change to the code on GitHub)" if f["code_updated"] else " (this page)")))
    rows.append(("Questions", f'<a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a> · <a href="{B.P("/editorial/")}">How we make and test tools</a>'))
    body = "".join(
        f"<tr><th scope=\"row\">{e(k)}</th><td>{v if k in ('Source code', 'Version', 'Last updated', 'Questions') else e(v)}</td></tr>"
        for k, v in rows
    )
    return f'<section class="trust-box" aria-labelledby="trust-{e(tool["slug"])}"><h2 id="trust-{e(tool["slug"])}">Facts about this tool</h2><table>{body}</table></section>'


def related_tools(tool: dict, tools: list[dict], n: int = 4) -> list[dict]:
    same = [t for t in tools if t["slug"] != tool["slug"] and t["category"] == tool["category"]]
    # Put tools that share a word in the slug first (free and paid twins).
    words = set(tool["slug"].split("-")) - {"free", "lite", "kit", "pack"}
    same.sort(key=lambda t: -len(words & set(t["slug"].split("-"))))
    return same[:n]


def guides_for_tool(tool: dict, guides: list[dict]) -> list[dict]:
    out = []
    for g in guides:
        if tool["slug"] in (g.get("free_slug"), g.get("paid_slug")) or f"/tools/{tool['slug']}/" in g.get("body_md", ""):
            out.append(g)
    return out


def tools_for_guide(guide: dict, tools: list[dict]) -> list[dict]:
    by = {t["slug"]: t for t in tools}
    slugs = [guide.get("free_slug"), guide.get("paid_slug")]
    slugs += re.findall(r"/tools/([a-z0-9\-]+)/", guide.get("body_md", ""))
    out, seen = [], set()
    for s in slugs:
        if s and s in by and s not in seen:
            seen.add(s)
            out.append(by[s])
    return out


def related_html(tool: dict, tools: list[dict], guides: list[dict]) -> str:
    rel = related_tools(tool, tools)
    gs = guides_for_tool(tool, guides)
    parts = []
    if gs:
        items = "".join(f'<li><a href="{B.P("/guides/" + g["slug"] + "/")}">{e(g["title"])}</a></li>' for g in gs)
        parts.append(f"<h2>Guides that use this tool</h2><ul>{items}</ul>")
    if rel:
        items = "".join(
            f'<li><a href="{B.P("/tools/" + t["slug"] + "/")}">{e(t["name"])}</a>: {e(t["tagline"])}</li>' for t in rel
        )
        parts.append(f"<h2>Related tools</h2><ul>{items}</ul>")
    if not parts:
        return ""
    return '<div class="prose related">' + "".join(parts) + "</div>"


def guide_tools_html(guide: dict, tools: list[dict]) -> str:
    ts = tools_for_guide(guide, tools)
    if not ts:
        return ""
    items = "".join(
        f'<li><a href="{B.P("/tools/" + t["slug"] + "/")}">{e(t["name"])}</a>: {e(t["tagline"])}</li>' for t in ts
    )
    return f'<aside class="prose related" style="margin-top:28px"><h2>Tools in this guide</h2><ul>{items}</ul></aside>'


def byline_html(updated: str, published: str) -> str:
    pub = f"First posted {e(published)}. " if published and published != updated else ""
    return (
        f'<p class="byline">By <a href="{B.P("/about/")}">Tidy Byte Tools</a>. {pub}Last updated {e(updated)}. '
        f'<a href="{B.P("/editorial/")}">How we write and test</a>.</p>'
    )


# ---------- pages ----------

def _crumb_ld(name: str, path: str) -> dict:
    return B.breadcrumb_ld([("Home", B.BASE + "/"), (name, B.BASE + path)])


def _page(path: str, title: str, desc: str, name: str, inner: str, tools, page_type_ld: str = "WebPage", nav: str = "") -> None:
    url = B.BASE + path
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": page_type_ld, "@id": url + "#page", "url": url, "name": title.split(" — ")[0],
         "description": desc, "dateModified": today(), "inLanguage": "en",
         "publisher": B.org_ref(), "isPartOf": {"@id": B.BASE + "/#website"}},
        B.org_ld(),
        _crumb_ld(name, path),
    ]}
    body = f'''
    <section class="page-hero">
      <div class="wrap prose">
        <p class="crumb"><a href="{B.P('/')}">Home</a> / {e(name)}</p>
        {inner}
        <p class="note">Last updated: {e(today())}.</p>
      </div>
    </section>
    '''
    html_text = B.page_shell(title, desc, path, body, nav or name.lower(), tools, extra_head=B.ld_script(ld))
    B.write_page(path.strip("/") + "/index.html", html_text)


def _cat_counts(tools):
    labels = dict(B.CATEGORIES)
    counts: dict[str, int] = {}
    for t in tools:
        counts[t["category"]] = counts.get(t["category"], 0) + 1
    return ", ".join(f"{n} {labels.get(c, c).lower()}" for c, n in sorted(counts.items(), key=lambda x: -x[1]))


def profiles() -> list[tuple[str, str]]:
    return [
        ("GitHub (all free code)", "https://github.com/tidybytetools"),
        ("Hugging Face (7 free browser tools & 2027 MCP dataset)", "https://huggingface.co/tidybytetools"),
        ("Apify (pay-per-use tools)", "https://apify.com/tidybytetools"),
        ("Gumroad (downloads)", "https://tidybyte.gumroad.com"),
        ("Payhip (spreadsheets and templates)", "https://payhip.com/TidyByteTools"),
        ("PyPI (Python packages)", "https://pypi.org/user/tidybytetools/"),
        ("dev.to (guides)", "https://dev.to/tidybytetools"),
        ("YouTube", "https://www.youtube.com/@tidybytetools"),
        ("X", "https://x.com/tidybytetool"),
        ("Official MCP Registry entry", "https://registry.modelcontextprotocol.io/v0/servers/com.tidybytetools%2Fapi/versions/1.0.0"),
    ]


def about_page(tools):
    plist = "".join(f'<li><a href="{e(u)}">{e(n)}</a></li>' for n, u in profiles())
    inner = f'''
        <h1>About Tidy Byte Tools</h1>
        <p class="lede">We build MCP, AI agent, and data developer tools — fast, transparent, and verifiable.</p>
        <h2>What we make</h2>
        <p>Right now there are {len(tools)} products on this site: {e(_cat_counts(tools))}. Many have a free version. When there is a paid version, the free one still works on its own.</p>
        <p>We started in November 2026. Everything here is sold under the name Tidy Byte Tools.</p>
        <h2>How we build</h2>
        <p>We use AI coding tools to help write code and docs. We do not hide that. What keeps the tools honest is what you can check yourself:</p>
        <ul>
          <li>The free versions are open source on <a href="https://github.com/tidybytetools">GitHub</a>. You can read every line.</li>
          <li>Most free tools have automated tests in their repo. You can see if the latest run passed.</li>
          <li>Every tool page shows where the tool runs, what happens to your data, and when it was last changed.</li>
          <li>Our changes are listed on the <a href="{B.P('/changelog/')}">changelog</a>.</li>
        </ul>
        <p>Read more on <a href="{B.P('/editorial/')}">how we make and test tools</a>.</p>
        <h2>How we make money</h2>
        <p>We sell downloads on Gumroad and Payhip, and pay-per-use runs on Apify. That is all. This site has no ads, no affiliate links, and no tracking cookies. We never sell data.</p>
        <h2>What we will not do</h2>
        <ul>
          <li>Post fake reviews, star ratings, user counts, or testimonials.</li>
          <li>Show "was" prices that were never real, or fake countdown timers.</li>
          <li>Hide instructions for AI agents inside our pages.</li>
        </ul>
        <h2>Where to find us</h2>
        <p>These are our only official profiles. If you see Tidy Byte Tools somewhere else, check that it links back here.</p>
        <ul>{plist}</ul>
        <h2>Contact</h2>
        <p>Email <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a>. See the <a href="{B.P('/contact/')}">contact page</a> for more ways.</p>
    '''
    _page("/about/", "About — Tidy Byte Tools", "Who makes Tidy Byte Tools, how we build and test, how we make money, and our official profiles.", "About", inner, tools, "AboutPage", nav="about")


def contact_page(tools):
    inner = f'''
        <h1>Contact</h1>
        <p class="lede">The best way to reach us is email.</p>
        <ul>
          <li>Email: <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a></li>
          <li>Bug in a free tool: open an issue on that tool's repo at <a href="https://github.com/tidybytetools">github.com/tidybytetools</a>.</li>
          <li>Security problem: see the <a href="{B.P('/security/')}">security page</a>.</li>
          <li>Refund or a file that does not work: see <a href="{B.P('/refunds/')}">refunds</a>.</li>
        </ul>
        <h2>What to send</h2>
        <p>Tell us the tool name, what you expected, and what happened. For an Apify run, add the run ID. Please do not send passwords, API keys, or private files.</p>
        <p>We do not call or text. If someone says they are us and asks for money, a password, or a code, it is not us.</p>
    '''
    _page("/contact/", "Contact — Tidy Byte Tools", "How to reach Tidy Byte Tools: email support, report a bug, report a security problem, or ask for a refund.", "Contact", inner, tools, "ContactPage")


def security_page(tools):
    inner = f'''
        <h1>Security</h1>
        <p class="lede">If you find a security problem, please tell us first so we can fix it.</p>
        <h2>How to report</h2>
        <p>Email <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a> with "Security" in the subject. Say what you found and how to see it. We will reply, fix it as fast as we can, and thank you by name in the changelog if you want.</p>
        <p>Please do not run load tests, spam, or try to read other people's data. Our machine-readable contact file is <a href="{B.P('/.well-known/security.txt')}">/.well-known/security.txt</a> (RFC 9116).</p>
        <h2>What is in scope</h2>
        <ul>
          <li>This website, tidybytetools.com.</li>
          <li>The free tools in <a href="https://github.com/tidybytetools">our GitHub repos</a>.</li>
          <li>The <a href="{B.P('/api/')}">Tidy Byte Tools API</a> and its remote MCP server.</li>
          <li>Our actors on Apify. Problems with Apify itself go to Apify.</li>
        </ul>
        <h2>How we keep things safe</h2>
        <ul>
          <li>The site is static. It has no logins, no forms that store data, and no tracking cookies.</li>
          <li>All pages are served over HTTPS.</li>
          <li>Free tools are open source, so anyone can check them.</li>
          <li>Downloads run on your computer and do not send your files to us.</li>
          <li>The agent files on this site have published SHA-256 checksums. See <a href="{B.P('/agents/')}">the agents page</a>.</li>
          <li>We never ask for your passwords or API keys by email.</li>
        </ul>
    '''
    _page("/security/", "Security — Tidy Byte Tools", "How to report a security problem to Tidy Byte Tools, what is in scope, and how we keep the site and tools safe.", "Security", inner, tools)


def refunds_page(tools):
    inner = f'''
        <h1>Refunds</h1>
        <p class="lede">If something you bought does not work, email us and we will help.</p>
        <h2>Downloads (Gumroad and Payhip)</h2>
        <p>Email <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a> and we will help. Tell us what you bought and what went wrong. Refunds follow the store you bought from (the <a href="https://gumroad.com/terms">Gumroad</a> or <a href="https://payhip.com/terms">Payhip</a> refund policy).</p>
        <p>Most paid products have a free version. Try the free one first so you know what you are getting.</p>
        <h2>Pay-per-use runs (Apify)</h2>
        <p>Apify bills these runs, not us. Our tools are set so failed or skipped items are free. If you think a run charged you for something it did not do, email us with the run ID and we will look into it with you. Apify's own <a href="https://docs.apify.com/legal/general-terms-and-conditions">terms</a> also apply.</p>
        <h2>Free tools</h2>
        <p>Free tools cost nothing, so there is nothing to refund. If one is broken, please tell us so we can fix it.</p>
    '''
    _page("/refunds/", "Refunds — Tidy Byte Tools", "How refunds work for Tidy Byte Tools downloads on Gumroad and Payhip, and for pay-per-use runs on Apify.", "Refunds", inner, tools)


def editorial_page(tools):
    inner = f'''
        <h1>How we make and test tools</h1>
        <p class="lede">These are the rules we follow for every tool, page, and guide.</p>
        <h2>Tools</h2>
        <ul>
          <li>Each tool does one job. The page says what goes in and what comes out.</li>
          <li>Free versions are open source. Most have automated tests that run on GitHub.</li>
          <li>Before a tool goes up, we run it on sample files, including messy ones, and check the output.</li>
          <li>We use AI coding tools to help write code and docs, and we say so.</li>
        </ul>
        <h2>Pages and guides</h2>
        <ul>
          <li>Guides say what we tested and what we did not.</li>
          <li>Every guide shows when it was posted and last updated.</li>
          <li>Prices come from the shop page. If a shop price changes, the shop price is the real one.</li>
          <li>We do not post fake reviews, star ratings, user counts, testimonials, or badges.</li>
          <li>We do not show "was" prices that were never real, or fake timers.</li>
          <li>Deals are only listed when they are real, with real dates, in <a href="{B.P('/deals.json')}">deals.json</a>.</li>
        </ul>
        <h2>Mistakes</h2>
        <p>If you find a mistake, email <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a>. We fix it and note the change in the <a href="{B.P('/changelog/')}">changelog</a>.</p>
        <h2>Money</h2>
        <p>We earn money from our own sales only. No ads, no affiliate links, no paid placements.</p>
    '''
    _page("/editorial/", "How we make and test tools — Tidy Byte Tools", "The rules Tidy Byte Tools follows: open source free versions, tests, honest prices, no fake reviews, and how we fix mistakes.", "How we make and test tools", inner, tools)


_SKIP_LOG = re.compile(r"build\.py|readme|key file|verification|staged|snow|rsps|runescape|badge|cta with \?ref", re.I)


def changelog_entries() -> list[tuple[str, str]]:
    try:
        out = subprocess.run(["git", "log", "--date=short", "--pretty=%ad\t%s"], cwd=str(B.ROOT),
                             capture_output=True, text=True, timeout=30).stdout
    except Exception:
        out = ""
    items = []
    for line in out.splitlines():
        if "\t" not in line:
            continue
        d, s = line.split("\t", 1)
        if _SKIP_LOG.search(s):
            continue
        s = re.sub(r"^(Site|Guides):\s*", "", s).strip().rstrip(".")
        s = s[0].upper() + s[1:] if s else s
        items.append((d, s))
    return items


CHANGELOG_TODAY = [
    "Add About, Contact, Security, Refunds, Changelog, and How we test pages",
    "Add a facts box to every tool page: where it runs, what happens to your data, source code, and last update",
    "Add an agents trust page with checksums for our agent files, plus security.txt and an AI catalog",
]


def changelog_page(tools):
    entries = [(today(), s) for s in CHANGELOG_TODAY] + changelog_entries()
    by_day: dict[str, list[str]] = {}
    for d, s in entries:
        by_day.setdefault(d, [])
        if s not in by_day[d]:
            by_day[d].append(s)
    blocks = "".join(
        f'<h2><time datetime="{e(d)}">{e(d)}</time></h2><ul>' + "".join(f"<li>{e(s)}</li>" for s in items) + "</ul>"
        for d, items in sorted(by_day.items(), reverse=True)
    )
    inner = f'''
        <h1>Changelog</h1>
        <p class="lede">What changed on this site and when. The full history is public on <a href="https://github.com/tidybytetools/tidybytetools.github.io/commits/main">GitHub</a>.</p>
        <p>Each free tool also has its own history in its GitHub repo. Updates are in the <a href="{B.P('/feed.xml')}">RSS feed</a> too. This page has its own feeds: <a href="{B.P('/changelog/feed.xml')}">RSS</a> and <a href="{B.P('/changelog/feed.json')}">JSON Feed</a>.</p>
        {blocks}
    '''
    _page("/changelog/", "Changelog — Tidy Byte Tools", "Dated list of what changed on the Tidy Byte Tools site: new tools, guides, fixes, and trust pages.", "Changelog", inner, tools)
    write_changelog_feeds(by_day)


def write_changelog_feeds(by_day: dict) -> None:
    """RSS and JSON Feed for the changelog, so people and agents can follow changes."""
    base = B.BASE
    days = sorted(by_day.items(), reverse=True)[:40]
    rss_items = []
    json_items = []
    for d, items in days:
        dt = _dt.datetime.strptime(d, "%Y-%m-%d").replace(hour=12, tzinfo=_dt.timezone(_dt.timedelta(hours=-6)))
        body = "".join(f"<li>{e(x)}</li>" for x in items)
        rss_items.append(
            f"<item><title>Changes on {e(d)}</title><link>{base}/changelog/#{e(d)}</link>"
            f"<guid isPermaLink=\"false\">tbt-changelog-{e(d)}</guid>"
            f"<pubDate>{dt.strftime('%a, %d %b %Y %H:%M:%S %z')}</pubDate>"
            f"<description>{e('<ul>' + body + '</ul>')}</description></item>"
        )
        json_items.append({"id": f"tbt-changelog-{d}", "url": f"{base}/changelog/", "title": f"Changes on {d}",
                           "content_html": f"<ul>{body}</ul>", "date_published": dt.isoformat()})
    rss = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
        f"<title>Tidy Byte Tools changelog</title><link>{base}/changelog/</link>"
        "<description>What changed on tidybytetools.com: new tools, guides, fixes, and trust pages.</description>"
        f'<language>en-us</language><atom:link href="{base}/changelog/feed.xml" rel="self" type="application/rss+xml"/>'
        + "".join(rss_items) + "</channel></rss>\n"
    )
    (B.OUT / "changelog" / "feed.xml").write_text(rss, encoding="utf-8")
    jf = {"version": "https://jsonfeed.org/version/1.1", "title": "Tidy Byte Tools changelog",
          "home_page_url": f"{base}/changelog/", "feed_url": f"{base}/changelog/feed.json", "items": json_items}
    (B.OUT / "changelog" / "feed.json").write_text(json.dumps(jf, indent=2) + "\n", encoding="utf-8")


def _api_facts() -> dict:
    try:
        with urllib.request.urlopen(B.API_WORKER + "/pricing.json", timeout=20) as r:
            d = json.load(r)
        return {
            "anon": d["free"]["anonymous"]["calls_per_ip_per_utc_day"],
            "key": d["free"]["api_key"]["calls_per_key_per_utc_day"],
            "body": d["free"]["anonymous"]["max_body_bytes"],
            "burst": (d.get("burst") or {}).get("tool_calls_per_minute_per_actor"),
            "paid_live": d.get("paid_billing") not in ("coming_soon", None, False),
            "endpoints": len(d.get("endpoints") or []),
        }
    except Exception:
        return {"anon": 50, "key": 200, "body": 16384, "burst": 30, "paid_live": False, "endpoints": 19}


def sha_rows(out: Path) -> list[tuple[str, str, int]]:
    rows = []
    for rel in HASHED_FILES:
        p = out / rel
        if p.exists():
            data = p.read_bytes()
            rows.append((rel, hashlib.sha256(data).hexdigest(), len(data)))
    return rows


def write_checksums(out: Path) -> list[tuple[str, str, int]]:
    rows = sha_rows(out)
    lines = [f"# SHA-256 checksums for Tidy Byte Tools agent files. Built {today()}.",
             f"# Check one: curl -s {B.BASE}/tools.json | sha256sum",
             f"# History of every change: https://github.com/tidybytetools/tidybytetools.github.io/commits/main"]
    lines += [f"{h}  {rel}" for rel, h, _ in rows]
    (out / "checksums.txt").write_text("\n".join(lines) + "\n")
    return rows


def agents_page(tools, rows):
    a = _api_facts()
    paid = ("Paid billing is live. Prices are in " if a["paid_live"] else "Paid billing is not live yet. Planned prices are in ")
    table = "".join(
        f'<tr><td><a href="{B.P("/" + rel)}"><code>/{e(rel)}</code></a></td><td><code class="hash">{h}</code></td><td>{n:,}</td></tr>'
        for rel, h, n in rows
    )
    inner = f'''
        <h1>For AI agents: what you can trust here</h1>
        <p class="lede">Plain facts about what our tools and API do, so agents and the people who run them can decide fast.</p>
        <h2>What the API does</h2>
        <ul>
          <li>It runs {a["endpoints"]} small text and data jobs, like repair JSON, hash text, convert dates, and split Markdown.</li>
          <li>You send text in a request. You get the answer back in the same response.</li>
          <li>No key is needed for {a["anon"]} calls per IP each UTC day. A free key from <code>POST /keys</code> gives {a["key"]} calls per key each UTC day.</li>
          <li>Requests can be up to {a["body"]:,} bytes. Bursts are capped near {a["burst"]} tool calls a minute.</li>
          <li>Rate limit headers come back on each call: <code>X-RateLimit-Limit</code>, <code>X-RateLimit-Remaining</code>, <code>X-RateLimit-Reset</code>, and <code>Retry-After</code> when you hit the cap.</li>
          <li>{paid}<a href="{e(B.API_WORKER)}/pricing.json">pricing.json</a>.</li>
        </ul>
        <h2>What the API does not do</h2>
        <ul>
          <li>It does not keep the text you send. Logs keep the path, status, time taken, and size, not your text.</li>
          <li>It does not browse the web, run shell commands, send email, or touch your files.</li>
          <li>It does not ask for passwords, payment details, or other API keys.</li>
          <li>Output is the tool result, plus at most a short note about limits or where to run bigger jobs. It never tells your agent to run other commands.</li>
          <li>A wrong API key gets HTTP 401. It does not quietly fall back to free use.</li>
        </ul>
        <h2>No hidden instructions</h2>
        <p>Our pages and files do not contain hidden text for AI agents. Everything an agent reads here is also shown to people. If you ever find hidden instructions that claim to be from us, they are not ours. Please report them to <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a>.</p>
        <h2>Where to connect</h2>
        <ul>
          <li>Remote MCP (Streamable HTTP): <code>{e(B.API_WORKER)}/mcp</code>. Official registry name <code>com.tidybytetools/api</code>.</li>
          <li>Worker API OpenAPI: <a href="{e(B.API_WORKER)}/openapi.json">{e(B.API_WORKER)}/openapi.json</a></li>
          <li>Apify actors, MCP links, and prices: <a href="{B.P('/connect/')}">How to connect</a></li>
          <li>API details: <a href="{B.P('/api/')}">API page</a></li>
        </ul>
        <h2>Discovery files</h2>
        <ul>
          <li><a href="{B.P('/llms.txt')}">/llms.txt</a>: plain list of every tool (llmstxt.org format).</li>
          <li><a href="{B.P('/tools.json')}">/tools.json</a> and <a href="{B.P('/catalog.json')}">/catalog.json</a>: every product, price, and link.</li>
          <li><a href="{B.P('/.well-known/ai-catalog.json')}">/.well-known/ai-catalog.json</a>: AI Catalog with our MCP Server Card (MCP SEP-2127).</li>
          <li><a href="{B.P('/.well-known/api-catalog')}">/.well-known/api-catalog</a>: API catalog (RFC 9727).</li>
          <li><a href="{B.P('/.well-known/mcp.json')}">/.well-known/mcp.json</a>: our MCP and Apify list.</li>
          <li><a href="{B.P('/.well-known/security.txt')}">/.well-known/security.txt</a>: security contact (RFC 9116).</li>
        </ul>
        <h2>Checksums</h2>
        <p>These SHA-256 checksums let you check that a copy of a file is the same one we published. They are also in <a href="{B.P('/checksums.txt')}">/checksums.txt</a>. Every change to these files is public in our <a href="https://github.com/tidybytetools/tidybytetools.github.io/commits/main">GitHub history</a>.</p>
        <p>To check one: <code>curl -s {e(B.BASE)}/tools.json | sha256sum</code></p>
        <div class="agent-table-wrap"><table class="agent-table"><thead><tr><th>File</th><th>SHA-256</th><th>Bytes</th></tr></thead><tbody>{table}</tbody></table></div>
        <h2>Crawlers</h2>
        <p>Search engines and AI crawlers may read the whole site. See <a href="{B.P('/robots.txt')}">robots.txt</a>.</p>
    '''
    _page("/agents/", "For AI agents: trust facts — Tidy Byte Tools", "What the Tidy Byte Tools API does and does not do, rate limits, data handling, discovery files, and SHA-256 checksums for agents.", "For AI agents", inner, tools, nav="agents")


def write_redirects():
    for src, dest in REDIRECTS.items():
        html_text = (
            "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
            "  <meta charset=\"utf-8\">\n"
            "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "  <title>Redirecting \u2014 Tidy Byte Tools</title>\n"
            f"  <link rel=\"canonical\" href=\"{e(B.BASE + dest)}\">\n"
            f"  <meta http-equiv=\"refresh\" content=\"0; url={e(B.P(dest))}\">\n"
            "  <meta name=\"robots\" content=\"noindex\">\n"
            "</head>\n<body>\n"
            f"  <p>This page is at <a href=\"{e(B.P(dest))}\">{e(B.BASE + dest)}</a>.</p>\n"
            "</body>\n</html>\n"
        )
        B.write_page(src.strip("/") + "/index.html", html_text)


def write_security_txt(out: Path):
    build = _dt.date.fromisoformat(today())
    expires = build + _dt.timedelta(days=360)
    text = "\n".join([
        f"Contact: mailto:{SUPPORT_EMAIL}",
        f"Expires: {expires.isoformat()}T00:00:00Z",
        "Preferred-Languages: en",
        f"Canonical: {B.BASE}/.well-known/security.txt",
        f"Policy: {B.BASE}/security/",
        "",
    ])
    wk = out / ".well-known"
    wk.mkdir(exist_ok=True)
    (wk / "security.txt").write_text(text)


def server_card() -> dict:
    return {
        "$schema": "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json",
        "name": "com.tidybytetools/api",
        "title": "Tidy Byte Tools API",
        "version": "1.0.0",
        "description": "Remote MCP for JSON repair, hashing, formatting, IDs, dates, units, and other small text tools.",
        "websiteUrl": B.BASE + "/api/",
        "remotes": [{"type": "streamable-http", "url": B.API_WORKER + "/mcp"}],
    }


def write_ai_catalog(out: Path):
    cat = {
        "specVersion": "1.0",
        "entries": [{
            "identifier": "urn:air:tidybytetools.com:mcp:api",
            "type": "application/mcp-server-card+json",
            "data": server_card(),
        }],
    }
    wk = out / ".well-known"
    wk.mkdir(exist_ok=True)
    (wk / "ai-catalog.json").write_text(json.dumps(cat, indent=2) + "\n")


def build_trust_pages(tools):
    about_page(tools)
    contact_page(tools)
    security_page(tools)
    refunds_page(tools)
    editorial_page(tools)
    changelog_page(tools)
    write_redirects()
