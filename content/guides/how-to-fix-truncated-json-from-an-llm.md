---
title: Fix truncated JSON from an LLM (when the output got cut off)
description: Your model hit its token limit and the JSON stops in the middle of a string. Here is why json.loads fails, how to close it safely in Python, and what you can and cannot get back.
seo_description: Fix truncated JSON from an LLM in Python: why json.loads fails when output is cut off, how to close it safely, and what you can and cannot get back.
date: 2026-12-15
updated: 2026-12-15
slug: fix-truncated-json-from-an-llm
free_slug: json-repair-lite
paid_slug: json-repair-lite
og_slug: json-repair-lite
section: Guides
seo_title: Fix Truncated JSON From an LLM in Python (Cut-Off Output)
---
# Fix truncated JSON from an LLM (when the output got cut off)

A model writes JSON one token at a time. If it hits `max_tokens`, a timeout, or a dropped stream, the text just stops. You get something like this:

```
{"title": "Q3 report", "rows": [{"region": "North", "sales": 4800}, {"region": "So
```

Python's `json.loads` refuses it:

```
json.decoder.JSONDecodeError: Unterminated string starting at: line 1 column 80 (char 79)
```

The data before the cut is fine. Only the end is missing. So the fix is to close what was left open: the string, then the object, then the list, then the outer object, in the reverse order they were opened.

## Fix it with one command

I make json-repair-lite (free, MIT license). It is a thin command line and MCP wrapper around the open-source json_repair library, so the hard work is that library's.

```
pipx install json-repair-lite
printf '{"name": "Ada", "tags": ["math", "eng' | json-repair-lite -q
```

Real output:

```
{
  "name": "Ada",
  "tags": [
    "math",
    "eng"
  ]
}
```

## Fix it inside your Python code

```python
import json
from json_repair_lite import repair_json

raw = '{"title": "Q3 report", "rows": [{"region": "North", "sales": 4800}, {"region": "So'
try:
    data = json.loads(raw)
except json.JSONDecodeError:
    data = json.loads(repair_json(raw))
print(data)
```

Real output:

```
{'title': 'Q3 report', 'rows': [{'region': 'North', 'sales': 4800}, {'region': 'So'}]}
```

Notice the last row. It became `{"region": "So"}`. The repair closed the string where it stopped. It did not guess "South". That is the right behavior, but it means **the last item can be partial**. Check it before you save it.

## Know what was repaired

Use `--json` to get a small report for each document. `wasValid` tells you if the input was already fine, and `repaired` tells you if anything was changed:

```
printf '{"a": 1, "b": {"c": [1, 2' | json-repair-lite -q --json
```

```
{"ok": true, "count": 1, "failed": 0,
 "documents": [{"wasValid": false, "repaired": true,
   "value": {"a": 1, "b": {"c": [1, 2]}}, "ok": true, "index": 1}]}
```

If the text has no JSON in it at all (for example `hello world`), you get `"ok": false`, the error "Could not repair this JSON.", and exit code 1. It does not make up an object.

## Stop it from happening in the first place

Repair is a safety net, not a plan. These help more:

- Raise `max_tokens` or ask for fewer items per call.
- Use your provider's JSON mode or structured outputs when you can.
- Stream and check `finish_reason`. If it says `length`, the output was cut, so ask again or repair and flag it.
- Split big jobs: 10 calls of 20 rows beat 1 call of 200 rows.

## Free tool or paid version

| | json-repair-lite (free) | JSON Repair on Apify (paid) |
|---|---|---|
| Runs | On your computer | In the cloud, by API or from an AI agent |
| Cost | Free | $0.001 per document |
| Good for | Scripts, notebooks, an MCP server in your editor | Batches, schedules, no-install use in pipelines |

Both give the same kind of result. Start with the free one. Use the [Apify version](https://apify.com/tidybytetools/json-repair) when you need it in a hosted pipeline.

## Questions

### Can a repair tool get back the data that was cut off?

No. Nothing can recover text the model never sent. A repair tool closes the open strings, lists and objects so the part you did get can be parsed. The last item may be partial, so check it.

### Is it safe to repair JSON automatically?

It is safe to parse the result, but check it. Keep the original text, log when `repaired` is true, and treat the last item of a cut-off list as suspect.

### Why not just add the missing brackets with a regex?

A regex cannot tell a bracket inside a string from a real one, so it breaks on text like `"a [note]"`. A repair parser tracks whether it is inside a string and closes things in the right order.
