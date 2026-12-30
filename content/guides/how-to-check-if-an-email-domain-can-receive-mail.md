---
title: Check if an email domain can receive mail (MX lookup in Python)
description: Before you send, check that each address's domain exists and has mail servers. A short dnspython script with the edge cases most snippets miss: no MX, null MX and timeouts.
seo_description: Check if an email domain can receive mail with a short dnspython MX lookup, including the no MX, null MX and timeout cases most snippets miss.
date: 2026-12-15
updated: 2026-12-15
slug: check-if-an-email-domain-can-receive-mail
free_slug: email-verifier
paid_slug: email-verifier
og_slug: email-verifier
section: Guides
seo_title: Check if an Email Domain Can Receive Mail: MX Lookup in Python
---
# Check if an email domain can receive mail (MX lookup in Python)

A lot of bounces come from addresses whose domain does not exist or has no mail servers. You can catch those before sending with a DNS lookup. No email is sent and the mail server is never contacted.

## The script

```python
import re

import dns.resolver  # pip install dnspython

def domain_accepts_mail(email: str) -> tuple[bool, str]:
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", email.strip()):
        return False, "bad syntax"
    domain = email.strip().rsplit("@", 1)[1].lower()
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=5)
    except dns.resolver.NXDOMAIN:
        return False, "domain does not exist"
    except dns.resolver.NoAnswer:
        # No MX record: mail can still go to the domain's A record (RFC 5321).
        try:
            dns.resolver.resolve(domain, "A", lifetime=5)
            return True, "no MX, falls back to A record"
        except Exception:
            return False, "no mail servers"
    except dns.exception.Timeout:
        return False, "DNS timeout (try again later)"
    hosts = [str(r.exchange).rstrip(".") for r in answers]
    if hosts == [""]:
        return False, "null MX: domain says it takes no mail"
    return True, "MX: " + ", ".join(sorted(hosts)[:2])

print(domain_accepts_mail("ada@gmail.com"))
```

Three cases most short snippets get wrong:

- **No MX record but the domain exists.** The mail rules (RFC 5321) say mail then goes to the domain's A record. So "no MX" does not always mean "no mail".
- **Null MX.** A domain can publish an MX of "." to say "we take no mail". Treat it as invalid.
- **Timeouts.** A slow DNS server is not proof the domain is bad. Mark it "unknown" and retry later instead of deleting the address.

Run lookups with a short timeout and in parallel for big lists (a thread pool works well), and cache results per domain. A list of 10,000 emails often has only a few hundred domains.

## A real bulk run

Our paid Email Verifier on Apify does this check plus syntax, disposable, typo and role checks. Real results from December 15, 2026:

| Email | hasMx | Status | Reason |
|---|---|---|---|
| ada@gmail.com | true | valid | syntax ok and domain accepts mail |
| bob@no-such-domain-tbt-12345.com | false | invalid | domain does not exist |
| sales@gmial.com | false | risky | domain looks like a typo (did you mean sales@gmail.com?) |
| info@github.com | true | risky | role address (shared inbox) |

For gmail.com it returned the mail hosts too, starting with `gmail-smtp-in.l.google.com`. It costs $0.002 per email. See [Email Verifier](https://apify.com/tidybytetools/email-verifier).

## What this does not prove

An MX record means the domain takes mail. It does not mean the inbox `ada@` exists. Checking a single inbox needs an SMTP probe, which is slow, often blocked by Gmail and Outlook, and can hurt your sending reputation. We do not do that. For sign-ups, a confirmation email is the honest way to be sure.

## Also worth checking for your own domain

If you send mail, look at your own SPF, DKIM and DMARC records too. They are TXT records, and big inbox providers now expect them from bulk senders. That is a different check from this one, which looks at the people you send to.

## Questions

### Does an MX lookup send an email?

No. It is a DNS question only. The mail server is never contacted.

### Why does my lookup say no MX for a big domain?

Some networks block or rewrite DNS answers. Try another DNS server, and treat errors and timeouts as "unknown", not "invalid".

### Can I tell if an inbox exists without sending?

Not reliably. Big providers hide it on purpose. Use a confirmation email when it matters.
