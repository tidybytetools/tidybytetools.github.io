"""Preview wrapper for the in-browser PDF table demo on tidybytetools.com.

Reads one PDF with the free pdf-table-pull-lite code (MIT) and prints each table it finds as CSV text.
Only the first 3 pages are read and at most 12 rows of each table are shown. Nothing is saved or uploaded:
it runs inside your browser tab.
"""
import argparse
import csv
import io

import pdf_table_pull_lite as lite

PREVIEW_PAGES = "1-3"
SHOW_ROWS = 12


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--strategy", choices=["auto", "lines", "text"], default="auto")
    a = ap.parse_args(argv)
    tables, scanned = lite.extract(a.pdf, pages=PREVIEW_PAGES, strategy=a.strategy)
    out = []
    for n, t in enumerate(tables, 1):
        rows = t["rows"]
        cols = max((len(r) for r in rows), default=0)
        out.append(f"# Table {n} (page {t['page']}): {len(rows)} rows, {cols} columns")
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows(rows[:SHOW_ROWS])
        out.append(buf.getvalue().rstrip("\n"))
        if len(rows) > SHOW_ROWS:
            out.append(f"... {len(rows) - SHOW_ROWS} more rows (the command line tool saves every row)")
        out.append("")
    if not tables:
        out.append("No tables found in the first 3 pages.")
    if scanned:
        out.append("Scanned pages skipped (no text layer): " + ", ".join(str(p) for p in scanned))
        out.append("The paid version reads scanned pages with OCR.")
    print("\n".join(out).rstrip())
    return 0
