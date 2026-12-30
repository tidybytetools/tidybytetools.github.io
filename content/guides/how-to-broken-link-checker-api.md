---
title: A broken link checker API: check links with one HTTP call
description: Send a list of links to a hosted broken link checker API and get back the status, redirect chain and final URL for each one. Real request and response, in curl and Python.
seo_description: Broken link checker API: send a list of links and get the status, redirect chain and final URL for each one. Real request and response in curl and Python.
date: 2026-12-15
updated: 2026-12-15
slug: broken-link-checker-api
free_slug: link-check
paid_slug: link-check
og_slug: link-check
section: Guides
seo_title: Broken Link Checker API: Check Links With One HTTP Call
---
# A broken link checker API: check links with one HTTP call

An API is useful when you want to check links from a server, a scheduled job, or an app, without installing a tool. You send the links, and you get a result for each one.

Our hosted Broken Link Checker runs on Apify. This page shows a real call and the real answer.

## The request

You need an Apify account and its API token. Put the token in an environment variable, never in code you share.

```
curl -X POST "https://api.apify.com/v2/acts/tidybytetools~broken-link-checker/run-sync-get-dataset-items" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"urls": [{"url": "https://example.com/"},
                {"url": "https://github.com/tidybytetools/this-page-does-not-exist"},
                {"url": "https://httpbin.org/redirect/3"}]}'
```

Note the shape: each link is an object with a `url` field, like Apify's request list format. A plain list of strings is rejected with "do not contain valid URLs".

`run-sync-get-dataset-items` waits for the run to finish and returns the results in one response.

## The real response

From a run on December 15, 2026 (shortened):

```json
[
  {"url": "https://example.com/", "status": 200, "ok": true,
   "final_url": "https://example.com/", "redirects": 0, "ms": 14},
  {"url": "https://github.com/tidybytetools/this-page-does-not-exist", "status": 404, "ok": false,
   "final_url": "https://github.com/tidybytetools/this-page-does-not-exist", "redirects": 0, "ms": 142},
  {"url": "https://httpbin.org/redirect/3", "status": 200, "ok": true,
   "final_url": "https://httpbin.org/get", "redirects": 3,
   "chain": ["302 https://httpbin.org/redirect/3",
             "302 https://httpbin.org/relative-redirect/2",
             "302 https://httpbin.org/relative-redirect/1"],
   "notes": ["long redirect chain (3 hops)"]}
]
```

Each row tells you if the link works (`ok`), the status code, where redirects end (`final_url`), each step of the redirect chain, and the response time in `ms`.

## In Python

```python
import os, requests

links = ["https://example.com/", "https://example.com/nope"]
r = requests.post(
    "https://api.apify.com/v2/acts/tidybytetools~broken-link-checker/run-sync-get-dataset-items",
    headers={"Authorization": f"Bearer {os.environ['APIFY_TOKEN']}"},
    json={"urls": [{"url": u} for u in links]},
    timeout=300,
)
r.raise_for_status()
for row in r.json():
    print("OK  " if row["ok"] else "BAD ", row["status"], row["url"])
```

## Other inputs

- `sitemapUrls`: give sitemap links, and every page in them is checked.
- `pagesToScan`: give page links, and the tool finds the links on each page and checks them. You can limit it to internal or external links with `linkScope`.
- `onlyProblems`: true returns only broken links and links with a note.

The tool waits between requests to the same site (0.5 seconds by default) and follows robots.txt by default.

## Price

$0.001 per link checked and $0.002 per page scanned. Links skipped because of robots.txt are free. Apify also adds its small start fee per run.

## Or skip the API

If you only need to check a list on your own computer, the free [link-check-lite](https://github.com/tidybytetools/link-check-lite) does it with no account: `pipx install link-check-lite`. See [Check a website for broken links in Python](./how-to-check-broken-links-in-python.md).

## Questions

### Is there a free broken link checker API?

This API is pay per use, not free. The free way is to run link-check-lite on your own computer, or as a GitHub Action in your repo.

### Can the API check a whole website?

Yes. Give it the site's sitemap in `sitemapUrls`, or give it pages in `pagesToScan` and it checks the links it finds on them.

### Why do I get 403 for a page that opens in my browser?

Some sites block automated requests. Check those links by hand before you call them broken.
