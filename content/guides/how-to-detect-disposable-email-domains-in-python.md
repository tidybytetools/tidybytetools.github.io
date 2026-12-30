---
title: Detect disposable email domains in Python (throwaway inbox check)
description: How to flag sign-ups from throwaway inboxes like Mailinator with a free open list, what a list check misses, and a real bulk check that also catches typos and role addresses.
seo_description: Detect disposable email domains in Python with a free open list, what a list check misses, and a bulk check that also catches typos and role addresses.
date: 2026-12-15
updated: 2026-12-15
slug: detect-disposable-email-domains-in-python
free_slug: email-verifier
paid_slug: email-verifier
og_slug: email-verifier
section: Guides
seo_title: Detect Disposable Email Domains in Python (Throwaway Check)
---
# Detect disposable email domains in Python (throwaway inbox check)

Disposable inboxes (Mailinator, 10 Minute Mail and thousands more) let people sign up without a real address. They are fine for privacy, but they ruin free-trial limits, inflate sign-up numbers, and bounce later when you email them.

The basic check is simple: take the part after the @ and look it up in a list of known throwaway domains.

## Free: check against an open list

The community list at github.com/disposable-email-domains has about 11,700 domains (11,752 when I fetched it on December 15, 2026). Load it once and keep it in memory:

```python
import re
import urllib.request

import dns.resolver  # pip install dnspython

LIST_URL = ("https://raw.githubusercontent.com/disposable-email-domains/"
            "disposable-email-domains/main/disposable_email_blocklist.conf")
DISPOSABLE = set(urllib.request.urlopen(LIST_URL, timeout=30).read().decode().split())

def is_disposable(email: str) -> bool:
    domain = email.strip().lower().rsplit("@", 1)[-1]
    # Also catch subdomains such as x.mailinator.com
    parts = domain.split(".")
    return any(".".join(parts[i:]) in DISPOSABLE for i in range(len(parts) - 1))

print(is_disposable("test@mailinator.com"))   # True
print(is_disposable("ada@gmail.com"))         # False
```

The subdomain loop matters. Some services hand out addresses on many subdomains, so an exact match alone misses them.

Update the list now and then (for example weekly). New throwaway domains appear all the time.

## What a list check misses

- **New domains** not on the list yet.
- **Typos** like `gmial.com`. That is not a throwaway service, it is a mistake, and you want to suggest the fix.
- **Dead domains** that do not exist or cannot get mail.
- **Role addresses** like `info@` or `sales@`, which are shared inboxes and often not the person who signed up.

So most sign-up checks combine: syntax, domain list, mail server (MX) lookup, typo hint, and role check.

## A real bulk check

Our paid Email Verifier on Apify does all of those with DNS only (it never contacts the mail server, so it cannot hurt your sender reputation). I ran it on 5 addresses on December 15, 2026. Trimmed real results:

| Email | Status | Reason |
|---|---|---|
| ada@gmail.com | valid | syntax ok and domain accepts mail |
| test@mailinator.com | risky | disposable / throwaway address |
| bob@no-such-domain-tbt-12345.com | invalid | domain does not exist |
| sales@gmial.com | risky | domain looks like a typo (did you mean sales@gmail.com?) |
| info@github.com | risky | role address (shared inbox) |

Each row also has fields such as `disposable`, `roleBased`, `freeProvider`, `hasMx`, `mxHosts` and `didYouMean`.

It costs $0.002 per email. You can pass a list, paste text, or point it at a CSV file. See [Email Verifier](https://apify.com/tidybytetools/email-verifier).

## What no DNS check can tell you

"Valid" means the address is well formed and the domain accepts mail. It does not prove that the inbox exists. Only sending (or an SMTP probe, which big providers often block) can try that. Use a double opt-in email if you must be sure.

## Questions

### Should I block disposable emails at sign-up?

It depends. Blocking them stops trial abuse, but some honest people use them for privacy. Many sites allow them but limit free credits until the address is confirmed.

### How often should I update the disposable list?

Weekly is a good habit. New throwaway domains appear often, and an old list misses them.

### Is gmail.com disposable?

No. Gmail is a free provider, not a throwaway service. Treat "free provider" and "disposable" as two different flags.
