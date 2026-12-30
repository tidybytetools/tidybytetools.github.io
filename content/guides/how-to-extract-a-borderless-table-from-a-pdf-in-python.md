---
title: Extract a borderless table from a PDF in Python (no grid lines)
description: Tables lined up by spacing, with no lines around the cells, trip up most PDF tools. A real test with pdf-table-pull-lite, the setting that matters, and where it still goes wrong.
seo_description: Extract a borderless table from a PDF in Python. A real pdf-table-pull-lite test on tables lined up by spacing, the setting that matters, and limits.
date: 2026-12-15
updated: 2026-12-15
slug: extract-a-borderless-table-from-a-pdf-in-python
free_slug: pdf-table-pull
paid_slug: pdf-table-pull
og_slug: pdf-table-pull
section: Guides
seo_title: Extract a Borderless Table From a PDF in Python (No Lines)
---
# Extract a borderless table from a PDF in Python (no grid lines)

Many reports draw tables with no lines at all. The columns are just lined up with spaces. A tool that looks for ruled lines finds nothing. A tool that looks at spacing has to guess where each column starts.

## A real test

I made a one-page PDF with a title and one table of 5 rows, no lines anywhere:

```
Quarterly orders
Region    Orders   Revenue   Returns
North     120      $4,800    3
South     98       $3,920    5
...
```

Then I ran pdf-table-pull-lite (free, MIT license, built on pdfplumber):

```
pipx install pdf-table-pull-lite
pdf-table-pull-lite borderless.pdf -o tables/
```

Real output:

```
Found 1 table(s).
  page1_table1: 6 rows x 4 columns
Saved: tables/page1_table1.csv
```

And the CSV:

```
Quarterly orders,,,
Region,Orders,Revenue,Returns
North,120,"$4,800",3
South,98,"$3,920",5
East,143,"$5,720",2
West,77,"$3,080",1
Central,110,"$4,400",4
```

All 5 rows and 4 columns came out right. One thing to clean: the title "Quarterly orders" sits right above the table, so it was read as an extra first row. Drop that row in your code or crop the page.

## The setting that matters

The tool has three strategies:

- `-s lines` looks for ruled lines. Use it for tables with borders.
- `-s text` lines up columns by spacing. Use it for borderless tables.
- `-s auto` (the default) tries lines first, then text.

On this file, `auto` and `text` gave the same result. If `auto` misses a table, force `-s text`.

## Where it goes wrong

Be ready for these with any spacing-based reader, ours included:

- **Two tables close together** can be merged into one. In [another test](./how-to-pull-tables-out-of-a-text-pdf.md) three borderless tables stacked on a page came out as one 14-row table.
- **A cell that wraps onto two lines** can become two rows.
- **Scanned pages** (a photo of a page) have no text to read. The free tool skips and lists them.
- **Numbers stay as text.** `"$4,800"` is not turned into 4800.

## In Python

The lite tool is a command line tool. To do the same thing in your own code, call pdfplumber with the text strategy:

```python
import csv
import pdfplumber

settings = {"vertical_strategy": "text", "horizontal_strategy": "text"}
with pdfplumber.open("borderless.pdf") as pdf:
    for n, page in enumerate(pdf.pages, 1):
        for i, table in enumerate(page.extract_tables(settings), 1):
            with open(f"page{n}_table{i}.csv", "w", newline="") as f:
                csv.writer(f).writerows(table)
```

## Free or paid

| | pdf-table-pull-lite (free) | PDF Table Pull (paid) |
|---|---|---|
| Output | CSV | CSV, Excel and JSON |
| Scanned PDFs | Skipped and listed | Handled |
| Tables split across pages | Separate tables | Joined |
| Where | Your computer | Your computer ($12 on Gumroad) or Apify ($0.003 per page with a table) |

Try the free one first. If your files are scanned or your tables run over many pages, look at [PDF Table Pull](https://apify.com/tidybytetools/pdf-table-pull).

## Questions

### Why do borderless tables fail in some PDF tools?

A PDF does not store "a table". It stores text placed at x and y positions. With no lines, the tool has to guess the columns from the gaps between words, and wide or wrapped cells make that guess harder.

### Do I need OCR for a borderless table?

Only if the page is scanned. If you can select the text in a PDF viewer, the text is there and no OCR is needed.

### Why is there an extra row at the top of my CSV?

A title or caption right above the table was read as part of it. Drop the first row if it has text in only one cell.
