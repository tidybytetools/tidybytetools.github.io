---
title: Turn a web page into clean Markdown for RAG (without the menus and footer)
description: Saved web pages are full of menus, cookie banners and footers that waste tokens and confuse search. A real example of cleaning one into Markdown with doc2md-lite.
seo_description: Turn a web page into clean Markdown for RAG. Saved pages carry menus, cookie banners and footers that waste tokens; see one cleaned with doc2md-lite.
date: 2026-12-15
updated: 2026-12-15
slug: turn-a-web-page-into-clean-markdown-for-rag
free_slug: doc2md
paid_slug: doc2md
og_slug: doc2md
section: Guides
seo_title: Turn a Web Page Into Clean Markdown for RAG (HTML to Markdown)
---
# Turn a web page into clean Markdown for RAG (without the menus and footer)

If you feed raw HTML to a model, most of the tokens are tags, scripts and menus. If you strip the tags but keep everything else, you still get the menu, the footer and the cookie banner in every chunk. That noise hurts search and costs money.

What you want is just the main text, with headings, lists and tables kept as Markdown.

## A real test

I saved a small page with a menu, a main section, a footer and a cookie banner:

```
<nav><a href="/">Home</a> <a href="/shop">Shop</a> <a href="/blog">Blog</a></nav>
<main><h1>Refund policy</h1> ... <table> ... </table></main>
<footer>© 2026 Example Inc. <a href="/privacy">Privacy</a></footer>
<div class="cookie">We use cookies. <button>OK</button></div>
```

Then ran doc2md-lite (free, MIT license):

```
pipx install doc2md-lite
doc2md-lite page.html -o -
```

Real output:

```
# Refund policy

You can ask for a refund within **30 days**.

## How to ask

1. Email support.
2. Include your order number.

| Plan | Refund window |
| --- | --- |
| Monthly | 30 days |
| Yearly | 60 days |
```

The menu, footer, cookie banner, script and style are gone. The heading levels, the bold text, the numbered list and the table are kept.

With `--json` you get a short summary for scripts:

```
{"ok": true, "input": "page.html", "output": "page.md", "chars": 209, "type": "html", "tables": 1, "headings": 2}
```

## Then split it for search

Markdown with real headings splits well. Pipe it into a heading-aware chunker:

```
doc2md-lite page.html -o page.md
md-chunk-lite page.md --prefix-path
```

See [Split Markdown by heading for RAG](./how-to-split-markdown-by-heading-for-rag.md).

## What the free tool does not do

- It reads saved HTML files. It does not fetch a URL or run JavaScript. Save the page first (or fetch it with your own code).
- Pages that build their text with JavaScript after load will look empty in a saved file. You need a headless browser for those.
- Odd layouts can still leave some extra text. Check a few pages before a big run.

## Free or paid

The paid [Doc to Markdown on Apify](https://apify.com/tidybytetools/doc-to-markdown) also takes Word files and PDFs, reads scanned PDF pages with OCR, and can write RAG chunks in the same run. It also takes a link and fetches the page itself (no browser, so no JavaScript). It costs $0.003 per file, plus $0.005 per scanned page read with OCR.

## Questions

### Why not just strip all HTML tags?

You lose the structure. Headings, lists and tables turn into flat text, and the menu and footer stay in. Markdown keeps the structure and drops the noise.

### Does it keep tables?

Yes. HTML tables become Markdown tables with a header row.

### Can it fetch a live URL?

The free tool works on saved files. The paid Doc to Markdown on Apify takes a link and fetches the page for you. Neither one runs JavaScript.
