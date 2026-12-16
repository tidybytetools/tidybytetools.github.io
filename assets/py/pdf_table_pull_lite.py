#!/usr/bin/env python3
"""pdf-table-pull-lite: pull the tables out of a text PDF into CSV files.

Free, MIT-licensed lite edition. The paid version (pdf-table-pull) adds Excel and
JSON output, scanned-PDF OCR, joining tables across pages, and number cleanup:
https://tidybyte.gumroad.com/l/hkxqxh

Usage:
  pdf-table-pull-lite report.pdf
  pdf-table-pull-lite report.pdf -o out_dir/ --pages 2-5
"""
import argparse, csv, os, re, sys
from collections import Counter

__version__ = "1.4.0"
PRO_URL = "https://tidybyte.gumroad.com/l/hkxqxh"
PRO_LINE = f"Need Excel output, scanned PDFs or tables joined across pages? pdf-table-pull (paid): {PRO_URL}"


def parse_pages(spec, total):
    """'1,3-5' -> [1,3,4,5] (1-based). None means every page."""
    if not spec:
        return list(range(1, total + 1))
    pages = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            pages.extend(range(int(a) if a else 1, (int(b) if b else total) + 1))
        else:
            pages.append(int(part))
    bad = [p for p in pages if p < 1 or p > total]
    if bad:
        raise ValueError(f"page {bad[0]} is out of range (PDF has {total} pages)")
    return sorted(set(pages))


def _clean_cell(c):
    return "" if c is None else re.sub(r"\s+", " ", str(c)).strip()


def _clean_table(rows):
    rows = [[_clean_cell(c) for c in r] for r in rows]
    rows = [r for r in rows if any(r)]
    if not rows:
        return []
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    keep = [i for i in range(width) if any(r[i] for r in rows)]
    return [[r[i] for i in keep] for r in rows]


# ---------- page layout helpers (shared with doc2md-lite) ----------
# Cheap page triage, watermark and running header/footer removal,
# XY-cut reading order and borderless table detection from word positions. Standard library + pdfplumber only.

_PAGE_NUM_RE = re.compile(r"^(?:page|pg\.?|p\.)?\s*#+(?:\s*(?:of|/)\s*#+)?$|^[-\u2013\u2014]\s*#+\s*[-\u2013\u2014]$")


def _is_bad_char(t):
    return t == "\ufffd" or t.startswith("(cid:")


def page_triage(page):
    """Cheap per-page check, no rendering: text-layer size, share of the page covered by images,
    and share of characters that are replacement or unmapped (cid) glyphs.
    flag: '' (good text layer), 'scanned' (no or almost no text, page is mostly image) or 'garbled'."""
    W, H = float(page.width) or 1.0, float(page.height) or 1.0
    chars = page.chars
    n = len(chars)
    img = 0.0
    for im in page.images:
        x0, x1 = max(0.0, float(im["x0"])), min(W, float(im["x1"]))
        t, b = max(0.0, float(im["top"])), min(H, float(im["bottom"]))
        if x1 > x0 and b > t:
            img += (x1 - x0) * (b - t)
    image_ratio = round(min(1.0, img / (W * H)), 3)
    bad = sum(1 for c in chars if _is_bad_char(c["text"]))
    repl = round(bad / n, 3) if n else 0.0
    flag = ""
    if n == 0 or (image_ratio >= 0.6 and n < 80):
        flag = "scanned"
    elif n >= 20 and repl >= 0.3:
        flag = "garbled"
    return {"page": page.page_number, "chars": n, "image_ratio": image_ratio, "replacement_ratio": repl, "flag": flag}


def _light(color):
    if color is None:
        return False
    if isinstance(color, (int, float)):
        color = (color,)
    try:
        c = [float(v) for v in color]
    except (TypeError, ValueError):
        return False
    if len(c) == 1 or len(c) == 3:
        return min(c) >= 0.7
    if len(c) == 4:  # CMYK: light when there is little ink
        return max(c) <= 0.3
    return False


def watermark_filter(page, body):
    """Return (page without watermark chars, number of watermark words removed).
    A watermark char is big and rotated, big and very light, rotated and very light, or a rotated stamp in the side margin."""
    W = float(page.width)

    def is_wm(o):
        if o.get("object_type") != "char":
            return False
        m = o.get("matrix") or (1, 0, 0, 1, 0, 0)
        rotated = abs(m[1]) > 0.01 or abs(m[2]) > 0.01
        size = o.get("size", 0)
        if rotated:  # pdfplumber's size is the box height; for turned text use the box side across the text line
            across = (o["x1"] - o["x0"]) if abs(m[1]) > abs(m[0]) else (o["bottom"] - o["top"])
            size = max((m[0] ** 2 + m[1] ** 2) ** 0.5, across)
        big = size >= body * 1.8
        light = _light(o.get("non_stroking_color"))
        margin = rotated and size >= body * 1.3 and (o["x1"] < W * 0.1 or o["x0"] > W * 0.9)  # side stamps (for example preprint ids)
        return (rotated and big) or (light and big) or (rotated and light) or margin
    wm = [c for c in page.chars if is_wm(c)]
    if not wm:
        return page, 0
    words = 1 + sum(1 for a, b in zip(wm, wm[1:]) if abs(a["x0"] - b["x0"]) + abs(a["top"] - b["top"]) > a.get("size", 10) * 1.5)
    return page.filter(lambda o: not is_wm(o)), words


def page_words(page, extra=("size", "fontname")):
    """Words with a tolerance that scales with font size, so tight text keeps its spaces."""
    try:
        return page.extract_words(extra_attrs=list(extra), x_tolerance_ratio=0.15)
    except TypeError:  # older pdfplumber
        return page.extract_words(extra_attrs=list(extra), x_tolerance=1.5)


def group_lines(words):
    """Words -> lines (lists of words sorted left to right), top to bottom."""
    lines = []
    for w in sorted(words, key=lambda w: (round(w["top"], 1), w["x0"])):
        mid = (w["top"] + w["bottom"]) / 2
        for ln in reversed(lines[-3:]):
            if ln["top"] - 1 <= mid <= ln["bottom"] + 1:
                ln["words"].append(w)
                ln["top"] = min(ln["top"], w["top"]); ln["bottom"] = max(ln["bottom"], w["bottom"])
                break
        else:
            lines.append({"top": w["top"], "bottom": w["bottom"], "words": [w]})
    for ln in lines:
        ln["words"].sort(key=lambda w: w["x0"])
    return lines


def _segments(ws, gap):
    segs = []
    for w in ws:
        if segs and w["x0"] - segs[-1]["x1"] <= gap:
            s = segs[-1]; s["words"].append(w); s["x1"] = max(s["x1"], w["x1"])
        else:
            segs.append({"x0": w["x0"], "x1": w["x1"], "words": [w]})
    for s in segs:
        s["text"] = " ".join(w["text"] for w in s["words"])
    return segs


def _union(intervals):
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _block_table(rows):
    """rows: list of segment lists. Returns (grid, ok)."""
    body = rows[1:] if len(rows) > 2 else rows
    cols = _union([(s["x0"], s["x1"]) for r in body for s in r])
    allc = _union([(s["x0"], s["x1"]) for r in rows for s in r])
    if len(allc) >= len(cols):
        cols = allc
    if len(cols) < 2:
        return None
    grid = []
    for r in rows:
        cells = [[] for _ in cols]
        for s in r:
            best = max(range(len(cols)), key=lambda i: (min(s["x1"], cols[i][1]) - max(s["x0"], cols[i][0]),
                                                        -abs((s["x0"] + s["x1"]) / 2 - (cols[i][0] + cols[i][1]) / 2)))
            cells[best].append(s["text"])
        grid.append([" ".join(c) for c in cells])
    return grid


def find_text_tables(words, page_width):
    """Borderless tables from word positions: 3+ stacked lines that each split into 2+ short pieces at wide gaps,
    with the pieces lining up in steady columns. Returns [(bbox, rows)]."""
    lines = group_lines([w for w in words if w.get("upright", True)])
    if not lines:
        return []
    for ln in lines:
        size = sorted(w.get("size", 10) or 10 for w in ln["words"])[len(ln["words"]) // 2]
        ln["size"] = size
        ln["segs"] = _segments(ln["words"], max(4.0, size * 0.6))
    found, i = [], 0
    while i < len(lines):
        if len(lines[i]["segs"]) < 2:
            i += 1; continue
        j = i + 1
        while j < len(lines) and len(lines[j]["segs"]) >= 2:
            gap = lines[j]["top"] - lines[j - 1]["bottom"]
            if gap > max(lines[j]["size"], lines[j - 1]["size"]) * 2.5:
                break
            j += 1
        blk = lines[i:j]
        i = j
        if len(blk) < 3:
            continue
        segs = [s for ln in blk for s in ln["segs"]]
        words_per_cell = sum(len(s["words"]) for s in segs) / len(segs)
        chars_per_cell = sum(len(s["text"]) for s in segs) / len(segs)
        if words_per_cell > 4 or chars_per_cell > 24 or max(s["x1"] - s["x0"] for s in segs) > page_width * 0.45:
            continue  # prose (for example two text columns), not a table
        grid = _block_table([ln["segs"] for ln in blk])
        if not grid:
            continue
        cells = [c for r in grid for c in r if c]
        filled = len(cells) / float(len(grid) * len(grid[0]))
        if filled < 0.6 or sum(len(c) for c in cells) / len(cells) > 24 or sum(len(c.split()) for c in cells) / len(cells) > 4:
            continue  # sparse, or cells that hold running text
        col_len = [sum(len(r[k]) for r in grid) / max(1, sum(1 for r in grid if r[k])) for k in range(len(grid[0]))]
        if max(col_len) > 36:
            continue  # one "column" is a column of running text next to a small table or figure
        x0 = min(s["x0"] for s in segs); x1 = max(s["x1"] for s in segs)
        found.append(((x0, blk[0]["top"], x1, blk[-1]["bottom"]), grid))
    return found


def _looks_tabular(words):
    """True when 3+ stacked lines split into short pieces at wide gaps (worth a second opinion)."""
    run = 0
    for ln in group_lines([w for w in words if w.get("upright", True)]):
        size = sorted(w.get("size", 10) or 10 for w in ln["words"])[len(ln["words"]) // 2]
        segs = _segments(ln["words"], max(4.0, size * 0.6))
        short = (len(segs) >= 2 and sum(len(s["words"]) for s in segs) / len(segs) <= 4
                 and sum(len(s["text"]) for s in segs) / len(segs) <= 24)
        run = run + 1 if short else 0
        if run >= 3:
            return True
    return False


def pymupdf_tables(path, pno, password=None, _cache={}):
    """Fallback: PyMuPDF find_tables on one page, only if PyMuPDF is installed. Returns [(bbox, rows)] or []."""
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf
        except ImportError:
            return []
    try:
        key = (path, password)
        if key not in _cache:
            _cache.clear()
            doc = pymupdf.open(path)
            if password:
                doc.authenticate(password)
            _cache[key] = doc
        page = _cache[key][pno - 1]
        return [(tuple(t.bbox), t.extract()) for t in page.find_tables().tables]
    except Exception:
        return []


def _in_box(w, boxes, pad=1.0):
    x = (w["x0"] + w["x1"]) / 2; y = (w["top"] + w["bottom"]) / 2
    return any(b[0] - pad <= x <= b[2] + pad and b[1] - pad <= y <= b[3] + pad for b in boxes)


def triage(pdf_path, pages=None):
    """Cheap per-page triage (no rendering): [{'page', 'chars', 'image_ratio', 'replacement_ratio', 'flag'}]."""
    import pdfplumber
    with pdfplumber.open(pdf_path) as pdf:
        return [page_triage(pdf.pages[p - 1]) for p in parse_pages(pages, len(pdf.pages))]


def extract(pdf_path, pages=None, strategy="auto", fallback=True):
    """Return (tables, scanned_pages). tables: list of {'page', 'index', 'rows'}.
    strategy: auto (ruled tables, then borderless tables found from word alignment), lines (ruled only),
    text (borderless only). fallback: if a page looks like a table we could not read, ask PyMuPDF (only if installed).
    Pages with no usable text layer (scans) are skipped and listed in scanned_pages."""
    import pdfplumber
    if strategy not in ("auto", "lines", "text"):
        raise ValueError("strategy must be lines, text or auto")
    lines = {"vertical_strategy": "lines", "horizontal_strategy": "lines"}
    out, scanned = [], []
    with pdfplumber.open(pdf_path) as pdf:
        for pno in parse_pages(pages, len(pdf.pages)):
            page = pdf.pages[pno - 1]
            if page_triage(page)["flag"] == "scanned":
                scanned.append(pno)
                continue
            sizes = {}
            for ch in page.chars:
                k = round(ch["size"], 1); sizes[k] = sizes.get(k, 0) + 1
            page, _ = watermark_filter(page, max(sizes, key=sizes.get) if sizes else 10)
            found, boxes = [], []
            if strategy in ("auto", "lines"):
                for t in page.find_tables(lines):
                    rows = _clean_table(t.extract())
                    # Rules alone (a line under the header, a line at the bottom) can give a 1-column "table". That is not a table.
                    if rows and (strategy == "lines" or (len(rows) >= 2 and len(rows[0]) >= 2)):
                        found.append((t.bbox, rows)); boxes.append(t.bbox)
            if strategy in ("auto", "text"):
                words = [w for w in page_words(page, ("size",)) if not _in_box(w, boxes)]
                txt = find_text_tables(words, float(page.width))
                if not txt and not found and fallback and _looks_tabular(words):
                    txt = [(b, _clean_table(r)) for b, r in pymupdf_tables(pdf_path, pno)]
                    txt = [(b, r) for b, r in txt if len(r) >= 2 and len(r[0]) >= 2]
                found += txt
            found.sort(key=lambda x: (round(x[0][1]), x[0][0]))
            k = 0
            for _, rows in found:
                rows = _clean_table(rows)
                if not rows or (len(rows) < 2 and strategy != "lines"):
                    continue
                k += 1
                out.append({"page": pno, "index": k, "rows": rows})
    return out, scanned


def write_csv(tables, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for t in tables:
        p = os.path.join(out_dir, f"page{t['page']}_table{t['index']}.csv")
        with open(p, "w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f).writerows(t["rows"])
        paths.append(p)
    return paths


MCP_HELP = 'The MCP server needs the optional "mcp" package. Install it with:  pip install "pdf-table-pull-lite[mcp]"'


def run_mcp():
    """Start the stdio MCP server (needs the optional mcp extra)."""
    try:
        import pdf_table_pull_lite_mcp
    except ImportError as e:
        print(f"error: {MCP_HELP}\n({e})", file=sys.stderr)
        return 1
    pdf_table_pull_lite_mcp.main()
    return 0


def mcp_main():
    """Entry point for the pdf-table-pull-lite-mcp command: a friendly message if the mcp extra is missing."""
    return run_mcp()

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["mcp"]:
        return run_mcp()
    ap = argparse.ArgumentParser(prog="pdf-table-pull-lite",
                                 description="Pull tables out of a text PDF into CSV files (one file per table).",
                                 epilog=PRO_LINE)
    ap.add_argument("pdf")
    ap.add_argument("-o", "--output", help="output folder (default: <pdf name>_tables next to the PDF)")
    ap.add_argument("-p", "--pages", help="pages to read, e.g. 1,3-5 (default: all)")
    ap.add_argument("-s", "--strategy", choices=["auto", "lines", "text"], default="auto",
                    help="auto = ruled tables, then tables lined up by spacing (default); lines = ruled only; text = lined up by spacing only")
    ap.add_argument("-q", "--quiet", action="store_true", help="don't print the one-line note about the paid version")
    ap.add_argument("--version", action="version", version=__version__)
    a = ap.parse_args(argv)
    try:
        if not os.path.isfile(a.pdf):
            raise FileNotFoundError(f"file not found: {a.pdf}")
        tables, scanned = extract(a.pdf, a.pages, a.strategy)
        files = write_csv(tables, a.output or os.path.splitext(a.pdf)[0] + "_tables")
        print(f"Found {len(tables)} table(s).")
        for t in tables:
            print(f"  page{t['page']}_table{t['index']}: {len(t['rows']) - 1} rows x {len(t['rows'][0])} columns")
        for p in files:
            print(f"Saved: {p}")
        if scanned:
            print(f"Skipped page(s) {', '.join(map(str, scanned))}: no text layer (scanned image). The lite version reads text PDFs only.")
        elif not tables:
            print("Tip: no tables found. Try --strategy text.")
        if not a.quiet and sys.stdout.isatty():
            print(PRO_LINE)
        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
