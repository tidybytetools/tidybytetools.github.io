---
title: Split Markdown tables for RAG without losing the header row
description: When a big table is cut into chunks, every chunk after the first loses its column names. A real example of a chunker that repeats the header row and heading path on every part.
seo_description: Split Markdown tables for RAG without losing the header row. A real example of a chunker that repeats the header row and heading path on every chunk.
date: 2026-12-15
updated: 2026-12-15
slug: split-markdown-tables-for-rag-without-losing-the-header
free_slug: markdown-chunker
paid_slug: markdown-chunker
og_slug: markdown-chunker
section: Guides
seo_title: Split Markdown Tables for RAG Without Losing the Header Row
---
# Split Markdown tables for RAG without losing the header row

A big table rarely fits in one chunk. A plain text splitter cuts it every N characters. The first chunk has the header row. Every later chunk is just numbers, like `| 9 | Widget 9 | 31.50 |`. When a search pulls that chunk, the model does not know which column is the price.

The fix is simple: when a table is split, copy the header row (and the line under it) to the top of every part.

## A real test

A small price list with 12 rows, split with a tiny limit of 300 characters so it must break:

```
pipx install md-chunk-lite
md-chunk-lite prices.md --max-chars 300 --prefix-path -o -
```

md-chunk-lite is our free chunker (MIT license). Here is the text of the second chunk it wrote:

```
Parts catalog > Price list

| ID | Name | Price |
| --- | --- | --- |
| 9 | Widget 9 | 31.50 |
| 10 | Widget 10 | 35.00 |
| 11 | Widget 11 | 38.50 |
| 12 | Widget 12 | 42.00 |
```

The header row came along, and `--prefix-path` put the heading path at the top, so the chunk says where it came from. The JSON for each chunk also has the line numbers (`start_line` 15, `end_line` 18 here), `part` 2 of `parts` 2, and the heading path as a list.

I also ran it on a 60-row table with a 1,200 character limit. It made 4 table chunks and all 4 started with the header row.

## Why the heading path helps too

Chunks that start with "Parts catalog > Price list" match questions like "what does the parts catalog say about prices" much better than bare rows. It also tells the reader which section to open.

## If you write your own splitter

```python
def split_table(lines, max_chars):
    header, rule, rows = lines[0], lines[1], lines[2:]
    parts, cur = [], [header, rule]
    for row in rows:
        if len("\n".join(cur + [row])) > max_chars and len(cur) > 2:
            parts.append("\n".join(cur))
            cur = [header, rule]
        cur.append(row)
    parts.append("\n".join(cur))
    return parts
```

Keep each row whole. Never cut in the middle of a row.

## Free or paid

md-chunk-lite runs on your computer and as an MCP server (`md-chunk-lite mcp`). The [Markdown Chunker for RAG on Apify](https://apify.com/tidybytetools/markdown-rag-chunker) does the same in the cloud for $0.0001 per chunk, which is handy inside a hosted pipeline.

Note that both measure size in characters, not tokens. If your embedding model has a hard token limit, leave room (about 4 characters per token is a rough guide for English).

## Questions

### Why repeat the header row in every chunk?

Each chunk is read on its own. Without the header, a row of numbers has no meaning, so search and the model both do worse.

### Will a table be split if it fits?

No. A table that fits within the size limit stays in one chunk.

### Does it split in the middle of a row?

No. It splits between rows, and each part gets the header row again.
