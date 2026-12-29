#!/usr/bin/env python3
"""Honest sitemap lastmod: for every <loc> in sitemap.xml, set <lastmod> to the date (UTC) of the newest commit
that changed the page's VISIBLE MAIN TEXT. Rebuilds that only touch markup, scripts, styles, or date stamps do not
count, so no fake freshness. Dates only move to real change dates; nothing is invented.
Usage: python3 .github/scripts/freshness.py [--check]   (--check: report only, exit 0)"""
import re, sys, subprocess, hashlib, html, pathlib
BASE = "https://tidybytetools.com"
DATE_RX = re.compile(r"\b(\d{4}-\d{2}-\d{2}(T[\d:.+-Z]+)?|(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2},? \d{4}|\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4})\b")

def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout

def signature(raw):
    t = raw
    m = re.search(r"<main\b.*?</main>", t, re.S | re.I)
    if m: t = m.group(0)
    else:
        m = re.search(r"<body\b.*?</body>", t, re.S | re.I); t = m.group(0) if m else t
    t = re.sub(r"<(script|style|noscript|svg)\b.*?</\1>", " ", t, flags=re.S | re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = DATE_RX.sub(" ", t)
    return hashlib.sha1(" ".join(t.split()).encode()).hexdigest()

def page_file(loc):
    p = loc[len(BASE):] if loc.startswith(BASE) else loc
    p = p.lstrip("/")
    if p == "" or p.endswith("/"): p += "index.html"
    return p

def real_date(path):
    log = git("log", "--format=%H %cs", "--", path).split("\n")
    revs = [l.split() for l in log if l.strip()]
    if not revs: return None
    sigs = {}
    def sig(h):
        if h not in sigs:
            try: sigs[h] = signature(git("show", f"{h}:{path}"))
            except subprocess.CalledProcessError: sigs[h] = None
        return sigs[h]
    cur = sig(revs[0][0]); date = revs[0][1]
    for h, d in revs[1:]:
        if sig(h) != cur: break
        date = d
    return date

def main():
    check = "--check" in sys.argv
    sm = pathlib.Path("sitemap.xml"); xml = sm.read_text()
    changed = []
    def fix(m):
        block = m.group(0); loc = re.search(r"<loc>(.*?)</loc>", block).group(1).strip()
        f = page_file(loc)
        if not pathlib.Path(f).exists(): return block
        d = real_date(f)
        old = re.search(r"<lastmod>(.*?)</lastmod>", block)
        if not d or (old and old.group(1).strip()[:10] == d): return block
        changed.append((loc, old.group(1) if old else None, d))
        if old: return block.replace(old.group(0), f"<lastmod>{d}</lastmod>")
        return block.replace("</loc>", f"</loc>\n    <lastmod>{d}</lastmod>", 1)
    new = re.sub(r"<url>.*?</url>", fix, xml, flags=re.S)
    for c in changed[:50]: print("lastmod", c[0], c[1], "->", c[2])
    print(f"{len(changed)} lastmod values corrected")
    if changed and not check: sm.write_text(new)

if __name__ == "__main__":
    main()

ROW_RX = re.compile(r'(<td><a href="/([^"]+)"><code>[^<]*</code></a></td><td><code class="hash">)([0-9a-f]{64})(</code></td><td>)([\d,]+)(</td>)')

def sync_checksums(check):
    """Keep /checksums.txt and the /agents/ checksum table equal to the real SHA-256 and byte size of each listed file.
    The weekly sitemap lastmod edit changes sitemap.xml, which used to leave both checksum lists stale."""
    ck = pathlib.Path("checksums.txt")
    if not ck.exists():
        return []
    lines = ck.read_text().split("\n")
    actual = {}
    for l in lines:
        if l.strip() and not l.startswith("#"):
            f = l.split()[1]
            if pathlib.Path(f).exists():
                data = pathlib.Path(f).read_bytes()
                actual[f] = (hashlib.sha256(data).hexdigest(), len(data))
    fixed = []
    out = []
    for l in lines:
        if l.strip() and not l.startswith("#"):
            h, f = l.split()
            if f in actual and actual[f][0] != h:
                fixed.append("checksums.txt " + f)
                l = f"{actual[f][0]}  {f}"
        out.append(l)
    if fixed and not check:
        ck.write_text("\n".join(out))
    ap = pathlib.Path("agents/index.html")
    if ap.exists():
        page = ap.read_text()
        stale = []
        def row(m):
            f = m.group(2)
            if f in actual:
                h, n = actual[f]
                if m.group(3) != h or m.group(5) != f"{n:,}":
                    stale.append(f)
                    return m.group(1) + h + m.group(4) + f"{n:,}" + m.group(6)
            return m.group(0)
        newp = ROW_RX.sub(row, page)
        if stale:
            fixed += ["agents/index.html " + f for f in stale]
            if not check:
                ap.write_text(newp)
    for f in fixed:
        print("checksum refreshed:", f)
    print(f"{len(fixed)} stale checksum entries")
    return fixed

if __name__ == "__main__":
    sync_checksums("--check" in sys.argv)
