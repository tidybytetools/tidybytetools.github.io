---
title: How to check a website for broken links
description: Find broken links, redirects, and slow pages on a site or sitemap. Start with a free local checker. Use the Apify Actor when you want a scheduled cloud run and a ready-made report.
seo_title: How to Check a Website for Broken Links: Python, GitHub, API
seo_description: Find broken links with a free Python checker on GitHub. Use pip, a GitHub Action, or the hosted API on Apify. Step-by-step, with an npm comparison.
date: 2026-11-09
updated: 2026-12-15
slug: check-a-website-for-broken-links
tags:
  - broken-links
  - seo
  - how-to
---

# How to check a website for broken links

A page can look fine while a button, a citation, or an old blog post points at a URL that now returns 404. After a site move, some old addresses may also fail to redirect to the new ones. This page shows how to check a list of links with a free Python broken link checker, link-check-lite, which is on GitHub. You can download it with pip and run it from the command line, use it as a GitHub Action, or call the hosted broken link checker API on Apify. We do not have an npm package; the free tool is written in Python.

## What you will get back

A useful check tells you, for each URL:

- The HTTP status (200, 301, 404, 500, and so on)
- Whether the address redirected, and to where
- Whether the page was slow
- A short report you can sort in a spreadsheet

No checker is perfect. Some sites block automated requests and return 403 even though the page works in your browser. Links that appear only after JavaScript runs will not be found by a simple scan of the HTML.

## Free local tool: link-check-lite

[link-check-lite](https://github.com/tidybytetools/link-check-lite) is a free checker you run on your own computer. It has a command-line tool and an MCP server for AI apps. There is no API key.

**What it does**

- Requests each URL and records the status code and redirects.
- Runs offline in the sense that you keep the tool and the results on your machine (it still has to request the remote pages, or it cannot check them).

**What it does not do**

- It does not crawl an entire site by itself. You give it a text file of links.
- It does not run page JavaScript.

### Install and run

You need Python 3.10 or newer.

```bash
pip install link-check-lite
link-check-lite links.txt
```

`links.txt` is a text file with one link per line. Here is the output from a real run:

```
OK   200 https://example.com/
FAIL 404 https://example.com/this-page-does-not-exist

2 checked, 1 ok, 1 broken
```

The exit code is 0 when every link works and 1 when any link is broken, so it also works in a cron job. Start with a short list so you can see the output before you check a big list. If you want a CSV report, use the paid download or the Apify version below.

You can also call it from your own Python code:

```python
from link_check_lite import check_link
print(check_link("https://example.com"))
```

### Use it in GitHub Actions

[link-check-lite is a GitHub Action too](https://github.com/marketplace/actions/link-check-lite). Add your links file to the repo, then add this step to a workflow in `.github/workflows/`:

```yaml
- uses: actions/checkout@v7
- uses: tidybytetools/link-check-lite@v1
  with:
    file: links.txt
```

The step fails if any link is broken, and it writes a short report to the run summary.

Be kind to the site: do not hammer it. A short delay between requests to the same host is the right default.

## Cloud option: the Apify Actor

[Broken Link Checker](https://apify.com/tidybytetools/broken-link-checker) runs on Apify. You can give it page links and, if you want, sitemap links. It checks the links it finds, and it writes a dataset plus `report.csv` and `report.md`.

**Price (November 2026):** $0.001 per link checked and $0.002 per page scanned. Duplicates and robots.txt skips are free. A broken link still counts as a checked link (that is the point of the tool). Apify also adds a small start fee per run.

**Honest limits:** it scans the pages you give it (or the pages listed in your sitemap input). It does not invent a full crawl of a site you did not list. It does not run JavaScript. Sites that block bots may show 403. You can turn on full GET requests if HEAD is blocked.

You can schedule the Actor once a week and send the report to a webhook, Slack, or email with Apify's integrations.

1. Open the [Actor page](https://apify.com/tidybytetools/broken-link-checker).
2. Leave the sample URLs or paste your own (the sample includes a real page and a page that should 404, so you can see both outcomes).
3. Click Start.
4. Download `report.csv` or export the dataset.

### Use it as an API

The Apify version works as a broken link checker API. Send your links with one call and get the results back. You need an Apify token.

```bash
curl -X POST "https://api.apify.com/v2/acts/tidybytetools~broken-link-checker/run-sync-get-dataset-items" \
  -H "Authorization: Bearer $APIFY_TOKEN" -H "Content-Type: application/json" \
  -d '{"urls": [{"url": "https://example.com/"}]}'
```

Each row has the status code, the redirect chain and the final URL.

## Coming from the npm broken-link-checker?

The [npm broken-link-checker](https://www.npmjs.com/package/broken-link-checker) is a Node.js tool. It opens a web page, finds the links in the HTML, and can crawl a whole site with `blc -ro`. link-check-lite is different. It is a Python tool that checks a list of links you give it. It does not crawl a site. The Apify version can open the pages you name and check the links on them.

- Want a Node.js crawler? Use the npm package, or [linkinator](https://www.npmjs.com/package/linkinator), a Node.js crawler that is kept up to date.
- Already have a list of links and use Python? Use link-check-lite.
- Want no install, sitemaps, or a weekly run? Use the Apify version.

See all the options on the [Broken Link Checker page](/tools/link-check/).

## After a site move

If you have a spreadsheet of `old_url,new_url`, you need a slightly different check: request the old URL and see whether it ends up at the new one. We published a free n8n template for that map, in addition to the tools above. A status of 200 on the old URL can still be a problem if it did not redirect.

## A short way to choose

| Your situation | What to use |
|---|---|
| A list of URLs, and you can run Python | Free [link-check-lite](https://github.com/tidybytetools/link-check-lite) |
| A scheduled cloud run, a sitemap, and a ready-made report | [Apify Actor](https://apify.com/tidybytetools/broken-link-checker) |
| A spreadsheet of old URL → new URL after a site move | The free n8n redirect-map template (submit or import from our n8n Creator Hub pack once it is published) |

## Questions

### Is there a broken link checker on GitHub?

Yes. link-check-lite is free on GitHub with an MIT license. It is also a GitHub Action, so you can check your links every time you push.

### Is there a Python broken link checker?

Yes. link-check-lite is written in Python and installs with pip. LinkChecker is another free Python tool, and it can crawl a whole site.

### Is there a broken link checker API?

Yes. The Broken Link Checker on Apify can be called as an API with curl or from Python. It takes a list of links, a sitemap, or pages to scan.

### Is a redirect a broken link?

No. A redirect still works. But it is worth updating the old link so visitors and search engines go straight to the new page.

## Related guides

- [How to extract tables from a PDF into Excel or CSV](./how-to-extract-tables-from-a-pdf-into-excel-or-csv.md)
- [How to turn a PDF or Word file into Markdown for AI and notes](./how-to-turn-a-pdf-or-word-file-into-markdown-for-ai.md)
- [How to count LLM tokens and estimate cost](./how-to-count-llm-tokens-and-estimate-cost.md)
- [Free broken link checkers compared](./how-to-free-broken-link-checkers-compared.md)

These tools are made by [Tidy Byte Tools](https://apify.com/tidybytetools).
