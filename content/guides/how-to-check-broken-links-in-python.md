---
title: Check a website for broken links in Python
description: Find 404s and redirects with a few lines of Python. Real output from link-check-lite, both from the command line and from your own script, plus how to check every page in a sitemap.
seo_description: Check a website for broken links in Python with a few lines of code. Real link-check-lite output from the command line and a script, plus sitemap checks.
date: 2026-12-15
updated: 2026-12-15
slug: check-broken-links-in-python
free_slug: link-check
paid_slug: link-check
og_slug: link-check
section: Guides
seo_title: Check a Website for Broken Links in Python (Free Script)
---
# Check a website for broken links in Python

A broken link is a link that leads to an error page, usually a 404. You can find them with a short Python script: ask each URL for its status code and write down the answer.

## The quick way: a free command line tool

I make link-check-lite (free, MIT license). It checks a text file of links, one per line.

```
pipx install link-check-lite
link-check-lite links.txt
```

Real output on 3 test links (December 15, 2026):

```
OK   200 https://example.com/
FAIL 404 https://github.com/tidybytetools/this-page-does-not-exist
OK   200 https://httpbin.org/redirect/3  -> https://httpbin.org/get (3 redirects)

3 checked, 2 ok, 1 broken
```

The exit code is 1 when any link is broken, so you can use it in a script or a CI job. If you want the response time too, use the `status` command, which reads the file or standard input:

```
link-check-lite status < links.txt
```

```
200     81ms  https://example.com/
404    271ms  https://github.com/tidybytetools/this-page-does-not-exist
302    351ms  https://httpbin.org/redirect/3  -> https://httpbin.org/get (200)

3 checked
```

## In your own Python code

```python
from link_check_lite import check_links

urls = ["https://example.com/", "https://example.com/nope"]
broken = 0
for r in check_links(urls):
    print(r["status"], r["url"], "->", r["final_url"])
    if not r["ok"]:
        broken += 1
print(broken, "broken")
```

Real output:

```
200 https://example.com/ -> https://example.com/
404 https://example.com/nope -> https://example.com/nope
1 broken
```

Each result is a dict with `url`, `status`, `ok`, `final_url`, `redirects`, `error` and `ms` (response time).

## With only the standard library

If you don't want to install anything, `urllib` works for a few links:

```python
import urllib.request, urllib.error

def status(url):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "link-check/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code          # 404, 500, ...
    except Exception as e:
        return str(e)          # DNS error, timeout, ...

for u in ["https://example.com/", "https://example.com/nope"]:
    print(status(u), u)
```

Some servers reject HEAD requests. If you get 405, try GET. For many links you also want retries, a pause between requests to the same site, and parallel checks. That is what link-check-lite already does.

## Check every page in a sitemap

Most sites list their pages in `/sitemap.xml`. Pull the URLs out, save them to a file, and check the file:

```python
import re, urllib.request

xml = urllib.request.urlopen("https://example.com/sitemap.xml", timeout=20).read().decode()
urls = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
open("links.txt", "w").write("\n".join(urls) + "\n")
```

```
link-check-lite links.txt
```

If the sitemap is a sitemap index (it lists other sitemaps), do this for each one. The free tool checks the links you give it; it does not crawl a site by following links from page to page.

## Things that look broken but are not

- **403 or 429**: some sites block scripts or ask you to slow down. Open the link in a browser before you call it broken.
- **Redirects**: a 301 is not broken, but a chain of 3 or more redirects is slow. If you moved a site, test old-to-new pairs with the [redirect map tool](/tools/redirect-map-checker/).
- **Links added by JavaScript**: they are not in the saved HTML, so a simple scan of the page source will miss them.

## Free or paid

link-check-lite is free and runs on your computer. It is also a [GitHub Action](https://github.com/tidybytetools/link-check-lite), so a workflow can fail when a link breaks. The hosted [Broken Link Checker on Apify](https://apify.com/tidybytetools/broken-link-checker) costs $0.001 per link and can read sitemaps and scan pages for their links, which is handy for scheduled checks. The desktop version on Gumroad is $7.

## Questions

### How do I check broken links in Python without installing anything?

Use `urllib.request` from the standard library with a HEAD request, and read `HTTPError.code` for errors. For many links, a tool that retries and runs checks in parallel is easier.

### What status code means a broken link?

Usually 404 (not found) or 410 (gone). 5xx means the server had an error. 403 and 429 often mean the site blocked the checker, not that the page is gone.

### Can Python find links that only appear after JavaScript runs?

Not with a plain HTTP request. You need a headless browser such as Playwright for those pages.
