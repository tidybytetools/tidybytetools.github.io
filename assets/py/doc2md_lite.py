#!/usr/bin/env python3
"""doc2md-lite: turn a text PDF or a saved HTML page into clean Markdown. Tables stay Markdown tables.
Free, MIT license. Runs offline.

Usage:
  doc2md-lite report.pdf             # writes report.md
  doc2md-lite page.html -o page.md
  doc2md-lite page.html -o -         # print to screen

Paid version (Word files, RAG chunks, whole folders, page picking): https://tidybyte.gumroad.com/l/frlkv
"""
import argparse, json, os, re, sys
from collections import Counter

__version__ = "1.3.0"
PAID_URL = "https://tidybyte.gumroad.com/l/frlkv"


# ---------- shared helpers ----------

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
        raise ValueError(f"page {bad[0]} is out of range (file has {total} pages)")
    return sorted(set(pages))


def _clean_cell(c):
    if c is None:
        return ""
    return re.sub(r"\s+", " ", str(c)).strip()


def clean_table(rows):
    rows = [[_clean_cell(c) for c in r] for r in rows]
    rows = [r for r in rows if any(r)]
    if not rows:
        return []
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    keep = [i for i in range(width) if any(r[i] for r in rows)]
    return [[r[i] for i in keep] for r in rows]


def md_table(rows):
    """Rows (first row = header) -> Markdown table text."""
    rows = clean_table(rows)
    if not rows:
        return ""
    esc = lambda c: c.replace("\\", "\\\\").replace("|", "\\|")
    head = rows[0]
    out = ["| " + " | ".join(esc(c) for c in head) + " |",
           "|" + "|".join(" --- " for _ in head) + "|"]
    out += ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows[1:]]
    return "\n".join(out)


def block(kind, text, page=None, level=0):
    return {"kind": kind, "text": text, "page": page, "level": level}


def blocks_to_md(blocks):
    out = []
    for b in blocks:
        if b["kind"] == "heading":
            out.append("#" * b["level"] + " " + b["text"])
        else:
            out.append(b["text"])
    md = "\n\n".join(x.strip("\n") for x in out if x.strip())
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip() + "\n"


# ---------- PDF ----------

BULLET_RE = re.compile(r"^\s*[\u2022\u25cf\u25aa\u2013\u00b7*\-]\s+")
NUM_RE = re.compile(r"^\s*(\d{1,3})[.)]\s+")


# ---------- page layout helpers (same code in doc2md-lite and pdf-table-pull-lite) ----------
# Cheap page triage, optional OCR of flagged pages, watermark and running header/footer removal,
# XY-cut reading order and borderless table detection from word positions. Standard library + pdfplumber only.

_PAGE_NUM_RE = re.compile(r"^(?:page|pg\.?|p\.)?\s*#+(?:\s*(?:of|/)\s*#+)?$|^[-\u2013\u2014]\s*#+\s*[-\u2013\u2014]$")
_OCR_ENGINE = {}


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


def ocr_engine(pref="auto"):
    """Find an installed OCR engine: RapidOCR (pip install the [ocr] extra) or the tesseract program. None if neither."""
    if pref in (None, False, "off"):
        return None
    if pref in _OCR_ENGINE:
        return _OCR_ENGINE[pref]
    eng = None
    if pref in ("auto", "rapidocr"):
        for mod in ("rapidocr", "rapidocr_onnxruntime"):
            try:
                m = __import__(mod)
                try:
                    inst = m.RapidOCR(params={"Global.log_level": "critical"})  # rapidocr 3.x: quiet
                except Exception:
                    inst = m.RapidOCR()
                eng = ("rapidocr", inst)
                break
            except Exception:
                continue
    if eng is None and pref in ("auto", "tesseract"):
        import shutil
        exe = shutil.which("tesseract")
        if exe:
            eng = ("tesseract", exe)
    _OCR_ENGINE[pref] = eng
    return eng


def ocr_words(page, engine, resolution=200):
    """OCR one page. Returns word dicts in PDF points (x0, x1, top, bottom, text, size) like pdfplumber words."""
    import io
    img = page.to_image(resolution=resolution).original.convert("RGB")
    k = 72.0 / resolution
    buf = io.BytesIO()
    img.save(buf, "PNG")
    out = []
    kind, eng = engine
    if kind == "rapidocr":
        res = eng(buf.getvalue())
        if hasattr(res, "txts"):  # rapidocr 3.x
            items = list(zip(res.boxes if res.boxes is not None else [], res.txts or [], res.scores or []))
        else:  # rapidocr_onnxruntime: (result, elapse)
            items = [(r[0], r[1], r[2]) for r in ((res[0] if isinstance(res, tuple) else res) or [])]
        for box, txt, score in items:
            xs = [float(p[0]) for p in box]; ys = [float(p[1]) for p in box]
            if txt and str(txt).strip() and float(score) >= 0.3:
                top, bottom = min(ys) * k, max(ys) * k
                out.append({"text": str(txt).strip(), "x0": min(xs) * k, "x1": max(xs) * k, "top": top, "bottom": bottom,
                            "size": (bottom - top) * 0.8, "fontname": "", "upright": True})
    else:
        import subprocess
        p = subprocess.run([eng, "stdin", "stdout", "--psm", "3", "tsv"], input=buf.getvalue(), capture_output=True, timeout=300)
        for row in p.stdout.decode("utf-8", "replace").splitlines()[1:]:
            f = row.split("\t")
            if len(f) < 12 or f[0] != "5" or not f[11].strip():
                continue
            try:
                conf = float(f[10])
            except ValueError:
                conf = 0
            if conf < 0:
                continue
            x, y, w, h = (float(v) for v in f[6:10])
            out.append({"text": f[11].strip(), "x0": x * k, "x1": (x + w) * k, "top": y * k, "bottom": (y + h) * k,
                        "size": h * k, "fontname": "", "upright": True})
    return out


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


def header_footer_keys(pages_lines, heights, band=0.08):
    """Running headers/footers: text lines in the top or bottom 8% of the page that repeat on 2+ pages
    (digits masked), plus page-number lines like 'Page 3', '3 of 9', '- 3 -'. Returns a predicate."""
    def key(text):
        return re.sub(r"\d+", "#", re.sub(r"\s+", " ", text.lower())).strip()
    seen = Counter()
    for lines, H in zip(pages_lines, heights):
        keys = {key(t) for t, top, bottom in lines if bottom <= H * band or top >= H * (1 - band)}
        seen.update(keys)
    many = len(pages_lines) >= 2
    def is_hf(text, top, bottom, H):
        if not (bottom <= H * band or top >= H * (1 - band)):
            return False
        k = key(text)
        return bool(_PAGE_NUM_RE.match(k)) or (many and seen[k] >= 2)
    return is_hf


def _gutters(atoms, min_gap):
    xs = _union([(a["x0"], a["x1"]) for a in atoms])
    return [(a[1], b[0]) for a, b in zip(xs, xs[1:]) if b[0] - a[1] >= min_gap]


def _ybands(atoms):
    bands = []
    for a in sorted(atoms, key=lambda a: a["top"]):
        if bands and a["top"] < bands[-1]["bottom"] - 0.5:
            bands[-1]["atoms"].append(a); bands[-1]["bottom"] = max(bands[-1]["bottom"], a["bottom"])
        else:
            bands.append({"top": a["top"], "bottom": a["bottom"], "atoms": [a]})
    return bands


def xy_cut(atoms, min_gap, line_h, depth=0):
    """Recursive XY-cut: split a page into reading-order regions. Bands of text that share one tall
    empty vertical strip (a column gutter) are read left column first, then right column."""
    if len(atoms) < 2 or depth > 40:
        return [atoms] if atoms else []
    bands = _ybands(atoms)
    out, i = [], 0
    while i < len(bands):
        common = _gutters(bands[i]["atoms"], min_gap)
        j = i + 1
        while common and j < len(bands):
            nxt = []
            for a, b in common:
                for c, d in _gutters(bands[j]["atoms"], min_gap) or []:
                    lo, hi = max(a, c), min(b, d)
                    if hi - lo >= min_gap * 0.5:
                        nxt.append((lo, hi))
            if not nxt:
                break
            common = nxt; j += 1
        group = [a for b in bands[i:j] for a in b["atoms"]]
        height = bands[j - 1]["bottom"] - bands[i]["top"] if common else 0
        if common and height >= line_h * 3:
            lo, hi = max(common, key=lambda g: g[1] - g[0])
            cut = (lo + hi) / 2
            left = [a for a in group if (a["x0"] + a["x1"]) / 2 < cut]
            right = [a for a in group if (a["x0"] + a["x1"]) / 2 >= cut]
            if left and right:
                out += [(r, "region") for r in xy_cut(left, min_gap, line_h, depth + 1) + xy_cut(right, min_gap, line_h, depth + 1)]
                i = j
                continue
        if out and out[-1][1] == "band":
            out[-1][0].extend(bands[i]["atoms"])  # neighbouring one-column bands stay one region
        else:
            out.append((list(bands[i]["atoms"]), "band"))
        i += 1
    return [r for r, _ in out]


def _line_info(ln):
    """Text, font size and bold flag of a line built from pdfplumber words."""
    txt = " ".join(w["text"] for w in ln["words"])
    sizes, bold, n = Counter(), 0, 0
    for w in ln["words"]:
        k = max(1, len(w["text"]))
        sizes[round(float(w.get("size") or 0), 1)] += k
        bold += k if "Bold" in (w.get("fontname") or "") else 0
        n += k
    return txt, sizes.most_common(1)[0][0], bold > n * 0.8


def triage(path, pages=None, password=None):
    """Cheap per-page triage (no rendering): [{'page', 'chars', 'image_ratio', 'replacement_ratio', 'flag'}]."""
    import pdfplumber
    with pdfplumber.open(path, password=password) as pdf:
        return [page_triage(pdf.pages[p - 1]) for p in parse_pages(pages, len(pdf.pages))]


def pdf_blocks(path, pages=None, tables="auto", password=None, ocr="auto", keep_headers=False, table_fallback=True, stats=None):
    """Read a PDF into blocks.
    tables: 'auto' (ruled and borderless tables, default), 'text' (same as auto), 'lines' (ruled only), 'off'.
    ocr: 'auto' (OCR only pages flagged as scanned, if an OCR engine is installed), 'rapidocr', 'tesseract', 'off'.
    keep_headers: keep running headers, footers, page numbers and watermarks (removed by default).
    table_fallback: when a page looks like it holds a table we could not read, ask PyMuPDF (only if installed).
    stats (dict, optional) is filled with scanned_pages, ocr_pages, flagged pages and what was removed."""
    import pdfplumber
    if tables not in ("auto", "text", "lines", "off"):
        raise ValueError("tables must be auto, text, lines or off")
    stats = {} if stats is None else stats
    stats.update({"scanned_pages": [], "ocr_pages": [], "flagged_pages": [], "removed": {"header_footer": 0, "watermark": 0}})
    out = []
    with pdfplumber.open(path, password=password) as pdf:
        nums = parse_pages(pages, len(pdf.pages))
        sizes = Counter()
        for pno in nums:  # body size = the most common font size (rotated text, such as watermarks, left out)
            for ch in pdf.pages[pno - 1].chars:
                m = ch.get("matrix") or (1, 0, 0, 1, 0, 0)
                if abs(m[1]) < 0.01 and abs(m[2]) < 0.01:
                    sizes[round(ch["size"], 1)] += 1
        body = sizes.most_common(1)[0][0] if sizes else 10
        bigger = sorted({s for s in sizes if s >= body * 1.15 and s < body * 4}, reverse=True)[:3]
        level_of = {s: i + 1 for i, s in enumerate(bigger)}
        data = []
        for pno in nums:
            page = pdf.pages[pno - 1]
            tri = page_triage(page)
            tabs = []
            if tri["flag"]:
                stats["flagged_pages"].append(tri)
                eng = ocr_engine(ocr)
                if eng:
                    words = [dict(w, ocr=True) for w in ocr_words(page, eng)]
                    stats["ocr_pages"].append(pno)
                    if tables in ("auto", "text"):
                        for bbox, grid in find_text_tables(words, float(page.width)):
                            tabs.append((bbox, grid))
                        words = [w for w in words if not _in_box(w, [b for b, _ in tabs])]
                    data.append((pno, float(page.height), words, tabs))
                    continue
                if tri["flag"] == "scanned":
                    stats["scanned_pages"].append(pno)
                    continue
            if not keep_headers:
                page, nwm = watermark_filter(page, body)
                stats["removed"]["watermark"] += nwm
            boxes = []
            if tables != "off":
                for t in page.find_tables({"vertical_strategy": "lines", "horizontal_strategy": "lines"}):
                    rows = clean_table(t.extract())
                    ok = (len(rows) >= 2 or (rows and len(rows[0]) > 1)) if tables == "lines" else (len(rows) >= 2 and len(rows[0]) >= 2)
                    if ok:
                        boxes.append(t.bbox); tabs.append((t.bbox, rows))
            words = page_words(page)
            words = [w for w in words if not _in_box(w, boxes)] if boxes else words
            if tables in ("auto", "text"):
                found = find_text_tables(words, float(page.width))
                if not found and not tabs and table_fallback and _looks_tabular(words):
                    found = [(b, clean_table(r)) for b, r in pymupdf_tables(path, pno, password)]
                    found = [(b, r) for b, r in found if len(r) >= 2 and len(r[0]) >= 2]
                for bbox, grid in found:
                    boxes.append(bbox); tabs.append((bbox, grid))
                if found:
                    words = [w for w in words if not _in_box(w, boxes)]
            data.append((pno, float(page.height), words, tabs))
        if not keep_headers and data:
            plines = [[(" ".join(w["text"] for w in ln["words"]), ln["top"], ln["bottom"]) for ln in group_lines(ws)] for _, _, ws, _ in data]
            is_hf = header_footer_keys(plines, [h for _, h, _, _ in data])
            for k, (pno, H, ws, tabs) in enumerate(data):
                keep = []
                for ln in group_lines(ws):
                    txt = " ".join(w["text"] for w in ln["words"])
                    if is_hf(txt, ln["top"], ln["bottom"], H):
                        stats["removed"]["header_footer"] += 1
                    else:
                        keep += ln["words"]
                data[k] = (pno, H, keep, tabs)
        for pno, H, ws, tabs in data:
            atoms = list(ws) + [{"x0": b[0], "top": b[1], "x1": b[2], "bottom": b[3], "table": rows} for b, rows in tabs]
            for region in xy_cut(atoms, max(6.0, body * 1.0), body * 1.2):
                out.extend(_region_blocks(region, pno, level_of, bigger))
    return out, stats["scanned_pages"]


def _region_blocks(region, pno, level_of, bigger):
    items = [(a["top"], block("table", md_table(a["table"]), pno)) for a in region if "table" in a]
    items = [x for x in items if x[1]["text"]]
    para, last = [], None

    def flush():
        if para:
            items.append((para[0][0], block("para", " ".join(t for _, t in para), pno)))
            para.clear()
    for ln in group_lines([a for a in region if "table" not in a]):
        raw, size, bold = _line_info(ln)
        txt = re.sub(r"\(cid:\d+\)", "", raw.replace("(cid:127)", "\u2022")).strip()
        if not txt:
            continue
        is_ocr = ln["words"][0].get("ocr")
        lvl = None if is_ocr else level_of.get(size)
        if lvl is None and bold and len(txt) < 80 and not txt.endswith((".", ",", ":")):
            lvl = min(len(bigger) + 1, 6)
        if lvl:
            flush()
            items.append((ln["top"], block("heading", txt, pno, lvl)))
            last = None
            continue
        m = BULLET_RE.match(txt) or NUM_RE.match(txt)
        if m:
            flush()
            mark = (m.group(1) + ".") if m.re is NUM_RE else "-"
            items.append((ln["top"], block("list", f"{mark} {txt[m.end():].strip()}", pno)))
            last = ln
            continue
        gap = (ln["top"] - last["bottom"]) if last else 0
        if last and gap > (size or 10) * 0.9:
            flush()
        if para and para[-1][1].endswith("-") and not para[-1][1].endswith(" -"):
            para[-1] = (para[-1][0], para[-1][1][:-1] + txt)  # re-join a split word
        else:
            para.append((ln["top"], txt))
        last = ln
    flush()
    items.sort(key=lambda x: x[0])
    merged = []
    for _, b in items:  # glue list items into one list block
        if merged and b["kind"] == "list" and merged[-1]["kind"] == "list" and merged[-1]["page"] == b["page"]:
            merged[-1]["text"] += "\n" + b["text"]
        else:
            merged.append(b)
    return merged


# ---------- HTML ----------

SKIP_TAGS = {"script", "style", "noscript", "head", "template", "svg", "iframe", "form", "button"}
CHROME_TAGS = {"nav", "footer", "aside"}


def _inline(node):
    return _inline_nodes(node.children)


def _inline_nodes(children):
    from bs4 import NavigableString, Comment
    out = []
    for c in children:
        if isinstance(c, Comment):
            continue
        if isinstance(c, NavigableString):
            out.append(re.sub(r"\s+", " ", str(c)))
            continue
        n = c.name
        if n in SKIP_TAGS:
            continue
        inner = _inline(c)
        core = inner.strip()
        if n == "br":
            out.append("  \n")
        elif n in ("strong", "b") and core:
            out.append(inner.replace(core, f"**{core}**", 1))
        elif n in ("em", "i") and core:
            out.append(inner.replace(core, f"*{core}*", 1))
        elif n == "code" and core:
            out.append(f"`{core}`")
        elif n == "a" and core and c.get("href") and not c["href"].startswith(("javascript:", "#")):
            out.append(f"[{core}]({c['href']})")
        elif n == "img":
            alt = c.get("alt", "").strip()
            if alt:
                out.append(f"![{alt}]({c.get('src', '')})")
        else:
            out.append(inner)
    return "".join(out)


def _html_list(node, depth=0):
    lines, i = [], 1
    for li in node.find_all("li", recursive=False):
        subs = [s.extract() for s in li.find_all(["ul", "ol"], recursive=False)]
        mark = f"{i}." if node.name == "ol" else "-"
        lines.append("    " * depth + f"{mark} " + re.sub(r"\s+", " ", _inline(li)).strip())
        for s in subs:
            lines.extend(_html_list(s, depth + 1))
        i += 1
    return lines


def _html_walk(node, out):
    from bs4 import NavigableString, Tag
    buf = []
    def flush():
        t = re.sub(r"[ \t]+", " ", "".join(buf)).strip()
        if t:
            out.append(block("para", t))
        buf.clear()
    for c in node.children:
        if not isinstance(c, Tag):
            if isinstance(c, NavigableString) and type(c).__name__ == "NavigableString":
                buf.append(str(c))
            continue
        n = c.name
        if n in SKIP_TAGS:
            continue
        if re.fullmatch(r"h[1-6]", n):
            flush()
            t = re.sub(r"\s+", " ", c.get_text(" ")).strip()
            if t:
                out.append(block("heading", t, level=int(n[1])))
        elif n == "p":
            flush()
            t = re.sub(r"[ \t]+", " ", _inline(c)).strip()
            if t:
                out.append(block("para", t))
        elif n in ("ul", "ol"):
            flush()
            lines = _html_list(c)
            if lines:
                out.append(block("list", "\n".join(lines)))
        elif n == "table":
            flush()
            rows = []
            for tr in c.find_all("tr"):
                if tr.find_parent("table") is not c:
                    continue
                rows.append([re.sub(r"\s+", " ", _inline(td)).strip() for td in tr.find_all(["th", "td"], recursive=False)])
            t = md_table(rows)
            if t:
                out.append(block("table", t))
        elif n == "pre":
            flush()
            code = c.get_text()
            lang = ""
            cd = c.find("code")
            if cd:
                for cls in cd.get("class", []):
                    if cls.startswith("language-"):
                        lang = cls[9:]
            out.append(block("code", f"```{lang}\n{code.strip(chr(10))}\n```"))
        elif n == "blockquote":
            flush()
            sub = []
            _html_walk(c, sub)
            txt = blocks_to_md(sub).strip()
            if txt:
                out.append(block("para", "\n".join("> " + l if l else ">" for l in txt.split("\n"))))
        elif n == "hr":
            flush()
            out.append(block("para", "---"))
        elif n in ("div", "section", "article", "main", "body", "html", "header", "figure", "nav", "footer", "aside", "dl", "details"):
            flush()
            _html_walk(c, out)
        else:
            buf.append(_inline_nodes([c]))
    flush()


def html_blocks(path_or_text, keep_chrome=False, is_text=False):
    from bs4 import BeautifulSoup
    if is_text:
        raw = path_or_text
    else:
        with open(path_or_text, "rb") as f:
            raw = f.read()
    soup = BeautifulSoup(raw, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for t in soup.find_all(list(SKIP_TAGS)):
        t.decompose()
    if not keep_chrome:
        for t in soup.find_all(list(CHROME_TAGS)):
            t.decompose()
    root = soup.find("main") or soup.find("article") or soup.body or soup
    out = []
    _html_walk(root, out)
    if not any(b["kind"] == "heading" and b["level"] == 1 for b in out) and title:
        out.insert(0, block("heading", title, level=1))
    return out


# ---------- top level ----------

def convert(path, tables="auto", ocr="auto", keep_headers=False, table_fallback=True):
    """Return (markdown, info) for one .pdf or .html file.
    PDF options: tables auto|text|lines|off, ocr auto|rapidocr|tesseract|off (only pages flagged as scanned are OCR'd),
    keep_headers (keep running headers, footers, page numbers and watermarks), table_fallback (PyMuPDF, if installed)."""
    ext = os.path.splitext(path)[1].lower()
    info = {"type": ext[1:], "scanned_pages": []}
    if ext == ".pdf":
        st = {}
        blocks, _ = pdf_blocks(path, None, tables, ocr=ocr, keep_headers=keep_headers,
                               table_fallback=table_fallback, stats=st)
        info.update(st)
    elif ext in (".html", ".htm"):
        blocks = html_blocks(path)
    else:
        raise ValueError(f"lite reads .pdf and .html only (got '{ext}'). Word files need the paid version: {PAID_URL}")
    info["tables"] = sum(1 for b in blocks if b["kind"] == "table")
    info["headings"] = sum(1 for b in blocks if b["kind"] == "heading")
    return blocks_to_md(blocks), info


MCP_HELP = 'The MCP server needs the optional "mcp" package. Install it with:  pip install "doc2md-lite[mcp]"'


def run_mcp():
    """Start the stdio MCP server (needs the optional mcp extra)."""
    try:
        import doc2md_lite_mcp
    except ImportError as e:
        print(f"error: {MCP_HELP}\n({e})", file=sys.stderr)
        return 1
    doc2md_lite_mcp.main()
    return 0


def mcp_main():
    """Entry point for the doc2md-lite-mcp command: a friendly message if the mcp extra is missing."""
    return run_mcp()

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["mcp"]:
        return run_mcp()
    ap = argparse.ArgumentParser(description="Turn a text PDF or HTML file into clean Markdown.")
    ap.add_argument("file", help="a .pdf or .html file")
    ap.add_argument("-o", "--output", help="output .md file, or - for the screen. Default: next to the input")
    ap.add_argument("--tables", choices=["auto", "lines", "text", "off"], default="auto",
                    help="PDF tables: auto (with borders or lined up by spaces, default), lines (with borders only), text (same as auto), off")
    ap.add_argument("--ocr", choices=["auto", "rapidocr", "tesseract", "off"], default="auto",
                    help="OCR for scanned pages: auto uses RapidOCR (pip install 'doc2md-lite[ocr]') or tesseract if found; text pages are never OCR'd")
    ap.add_argument("--keep-headers", action="store_true", help="keep running headers, footers, page numbers and watermarks")
    ap.add_argument("--no-table-fallback", action="store_true", help="never ask PyMuPDF (used only if installed) for hard tables")
    ap.add_argument("--json", action="store_true", help="print a JSON summary (for scripts and agents)")
    ap.add_argument("-q", "--quiet", action="store_true", help="no tip about the paid version")
    ap.add_argument("--version", action="version", version=__version__)
    a = ap.parse_args(argv)
    try:
        if not os.path.isfile(a.file):
            raise FileNotFoundError(f"file not found: {a.file}")
        md, info = convert(a.file, a.tables, ocr=a.ocr, keep_headers=a.keep_headers, table_fallback=not a.no_table_fallback)
        out = a.output or os.path.splitext(a.file)[0] + ".md"
        if out == "-":
            sys.stdout.write(md)
            return 0
        with open(out, "w", encoding="utf-8") as f:
            f.write(md)
        if a.json:
            print(json.dumps({"ok": True, "input": a.file, "output": out, "chars": len(md), **info}))
        else:
            print(f"Saved: {out}  ({info['headings']} headings, {info['tables']} tables)")
            if info.get("ocr_pages"):
                print(f"OCR: read pages {info['ocr_pages']} from the page image (no usable text layer).")
            if info["scanned_pages"]:
                print(f"Note: pages {info['scanned_pages']} have no text (scanned) and were skipped. "
                      "For OCR: pip install 'doc2md-lite[ocr]' (or install tesseract).")
            if not a.quiet and sys.stdout.isatty():
                print(f"Need Word files, RAG chunks or whole folders? {PAID_URL}")
        return 0
    except Exception as e:
        if a.json:
            print(json.dumps({"ok": False, "error": str(e)}))
        else:
            print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
