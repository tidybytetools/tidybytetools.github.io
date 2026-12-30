---
title: Read a two-column PDF in the right order in Python
description: Simple PDF text extraction reads straight across both columns and mixes the sentences. A real example of the problem, and a short pdfplumber script that reads the left column first.
seo_description: Read a two-column PDF in the right order in Python. Why plain text extraction mixes columns, and a short pdfplumber script that reads the left column first.
date: 2026-12-15
updated: 2026-12-15
slug: read-a-two-column-pdf-in-the-right-order-in-python
free_slug: doc2md
paid_slug: doc2md
og_slug: doc2md
section: Guides
seo_title: Read a Two-Column PDF in the Right Order in Python
---
# Read a two-column PDF in the right order in Python

Papers, newsletters and many reports use two columns. If you pull the text with a simple reader, it goes straight across the page, so line 1 of the left column is followed by line 1 of the right column. The sentences get mixed, and anything you feed to an AI or a search index is garbled.

## The problem, for real

I made a test page with a title and two columns. The left column ends with LEFT-END and the right column ends with RIGHT-END. Then I ran our own free tool, doc2md-lite, on it:

```
doc2md-lite twocol.pdf -o -
```

Real output:

```
# Two Column Test Report

Column one starts here. This is the first Column two starts here. A reader should
paragraph of the left column and it keeps only reach this text after the whole left ...
```

That is wrong. doc2md-lite reads straight across and does not detect columns yet. I am showing this so you know before you rely on it. Many simple PDF-to-text tools do the same.

## A short fix with pdfplumber

The idea: find where the page splits, read the full-width part at the top (like the title), then the left half, then the right half.

```python
import sys
import pdfplumber

def read_columns(path, gap=20):
    """Read a PDF page by page, left column first, then right column."""
    out = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = page.extract_words()
            if not words:
                continue
            mid = page.width / 2
            # A word that crosses the middle means this part is one wide column.
            crossing = [w for w in words if w["x0"] < mid - gap and w["x1"] > mid + gap]
            body_top = max((w["bottom"] for w in crossing), default=0)
            top = page.crop((0, 0, page.width, body_top)) if body_top else None
            left = page.crop((0, body_top, mid, page.height))
            right = page.crop((mid, body_top, page.width, page.height))
            for part in (top, left, right):
                if part is not None:
                    text = part.extract_text() or ""
                    if text.strip():
                        out.append(text.strip())
    return "\n\n".join(out)

if __name__ == "__main__":
    print(read_columns(sys.argv[1]))
```

Run it:

```
pip install pdfplumber
python columns.py twocol.pdf
```

Real output on the same page:

```
Two Column Test Report
Column one starts here. This is the first
paragraph of the left column and it keeps
going for a few lines so the reader can
see the order. LEFT-END marks the end.
LEFT-END

Column two starts here. A reader should
only reach this text after the whole left
column is done. RIGHT-END marks the end
of the right column on this page.
RIGHT-END
```

Now the whole left column comes before the right one.

## Limits of this script

- It assumes the split is in the middle of the page. For uneven columns, find the widest empty vertical gap between words instead of using `page.width / 2`.
- A wide picture or table in the middle of the page breaks the "top part" guess.
- Three columns need a third crop.
- Scanned pages have no text. You need OCR first.

For hard layouts, a layout-aware tool such as Docling reads columns and reading order with a model. It is much bigger to install, but it handles more cases. See our [MarkItDown vs Docling vs doc2md-lite](./how-to-markitdown-vs-docling-vs-doc2md-lite.md) comparison.

## Where our tools fit

doc2md-lite and the paid [Doc to Markdown](https://apify.com/tidybytetools/doc-to-markdown) are good at single-column text PDFs, Word files and web pages: headings, lists and tables come out as clean Markdown, and the paid one can read scanned pages with OCR. Neither one fixes two-column reading order today. For two-column files, run the script above first.

## Questions

### Why does my PDF text come out mixed up?

PDFs store words at positions on the page, not in reading order. A simple reader sorts by line from top to bottom, so it reads across both columns at once.

### How do I tell if a page has two columns?

Look for a tall empty gap down the middle where no words sit. In code, check whether most words end before the middle or start after it, with few words crossing it.

### Does this work on scanned PDFs?

No. A scanned page is a picture, so there are no words to sort. Run OCR first, then sort the OCR words the same way.
