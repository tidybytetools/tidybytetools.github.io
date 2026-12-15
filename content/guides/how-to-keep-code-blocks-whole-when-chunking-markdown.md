---
title: Keep code blocks whole when chunking Markdown for RAG
description: A splitter that cuts a code block in half leaves a chunk with an open fence and broken code. How to keep code blocks whole, and what to do when one is too big.
date: 2026-12-15
updated: 2026-12-15
slug: keep-code-blocks-whole-when-chunking-markdown
free_slug: markdown-chunker
paid_slug: markdown-chunker
og_slug: markdown-chunker
section: Guides
seo_title: Keep Code Blocks Whole When Chunking Markdown for RAG
---
# Keep code blocks whole when chunking Markdown for RAG

Docs and READMEs are full of code blocks. A simple splitter that counts characters will cut one in half. The first chunk ends with an open code fence, and the next one starts in the middle of the code with no fence at all. Search results then show broken code, and a model may read the code as plain text.

Two rules fix most of it:

1. If a code block fits in a chunk, never split it.
2. If it is too big, split it between lines, and close and re-open the fence on each part.

## A real test

A section with one 14-line bash block, split with a tiny 300 character limit so it has to break:

```
pipx install md-chunk-lite
md-chunk-lite setup.md --max-chars 300 -o -
```

md-chunk-lite (free, MIT license) made 3 parts. Real text of part 2 of 3:

```
[opening fence line: three backticks + bash]
echo "step 7: download and unpack part 7"
echo "step 8: download and unpack part 8"
echo "step 9: download and unpack part 9"
echo "step 10: download and unpack part 10"
echo "step 11: download and unpack part 11"
echo "step 12: download and unpack part 12"
[closing fence line: three backticks]
```

(The fence lines are written out in words so this page can show them.) The part opens with the same `bash` fence and closes it. No line was cut in half. Each part also carries its line numbers in the file (here lines 12 to 17), so you can link back to the exact spot.

With a normal limit (the default is 1,500 characters), this block would fit and stay in one chunk.

## Check your own chunks

A quick test you can add to any pipeline:

```python
def fences_ok(text: str) -> bool:
    return text.count("```") % 2 == 0
```

Run it on every chunk. If any fails, your splitter is cutting code blocks.

## Tips

- Keep the heading path on each chunk (`--prefix-path`), so a code-only chunk still says which section it came from.
- Very long code blocks (generated files, big JSON) often do not help search. Think about leaving them out.
- Sizes here are in characters, not tokens. Leave room if your embedding model has a hard token limit.

## Free or paid

The free tool runs on your computer and as an MCP server. The [Markdown Chunker for RAG on Apify](https://apify.com/tidybytetools/markdown-rag-chunker) does the same for $0.0001 per chunk in a hosted pipeline.

## Questions

### Why do broken code blocks hurt RAG?

The chunk no longer looks like code, the language tag is lost, and the model may mix the code with prose. Answers built on it are worse.

### What if one code block is bigger than my chunk size?

It has to be split. A good splitter splits between lines and closes and re-opens the fence on each part, so every part is valid Markdown.

### Does this work for tables too?

Yes. Tables that fit stay whole, and a split table repeats its header row on every part.
