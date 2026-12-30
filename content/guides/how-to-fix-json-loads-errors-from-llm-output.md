---
title: Fix json.loads errors on LLM output: code fences, single quotes, None and trailing commas
description: Models often return almost-JSON: wrapped in a code fence, with Python True and None, single quotes, comments or a trailing comma. Real examples of each and a one-line fix.
seo_description: Fix json.loads errors from LLM output: code fences, Python True and None, single quotes, comments and trailing commas, with real examples and a one-line fix.
date: 2026-12-15
updated: 2026-12-15
slug: fix-json-loads-errors-from-llm-output
free_slug: json-repair-lite
paid_slug: json-repair-lite
og_slug: json-repair-lite
section: Guides
seo_title: Fix json.loads Errors on LLM Output (Fences, Quotes, None)
---
# Fix json.loads errors on LLM output: code fences, single quotes, None and trailing commas

You asked a model for JSON. It gave you something that looks like JSON, but `json.loads` throws an error. These are the usual reasons, each with real output from json-repair-lite (our free tool, a wrapper around the open-source json_repair library).

## 1. It is wrapped in a code fence with a sentence around it

The model says "Here is the JSON:" and then puts it in a json code fence. It may also write Python instead of JSON: single quotes, `True`, `None`, and a trailing comma.

Input:

```
Here is the JSON:
  ```json
  {'name': 'Ada', 'active': True, 'boss': None, 'n': 3,}
  ```
```

Output:

```
{
  "name": "Ada",
  "active": true,
  "boss": null,
  "n": 3
}
```

The fence and the sentence are dropped, quotes become double quotes, `True` becomes `true`, `None` becomes `null`, and the trailing comma goes away.

## 2. Keys without quotes and a comment

```
{name: 'Ada', // comment
 age: 36, zip: "02134"}
```

Output:

```
{"name": "Ada", "age": 36, "zip": "02134"}
```

Look at `zip`. It stays the text `"02134"`, not the number 2134. Types are kept as written, so a leading zero is not lost.

## 3. Quotes inside a string that were not escaped

```
{"quote": "She said "stop" and left", "n": 1}
```

Output:

```
{"quote": "She said \"stop\" and left", "n": 1}
```

This is the hardest case. It worked here, but if a string has many stray quotes and commas, a repair tool has to guess where the string ends. Check these by eye.

## 4. Text after the JSON

```
Sure! Here it is:
{"a": 1, "b": "x",}
Hope this helps!
```

Output: `{"a": 1, "b": "x"}`. The chatty lines are ignored.

## Use it in Python

```python
import json
from json_repair_lite import repair_json

def parse_model_json(text: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return json.loads(repair_json(text))
```

Try `json.loads` first. Valid JSON is not touched, and you only pay for repair when it is needed.

Or from the shell:

```
pipx install json-repair-lite
cat reply.txt | json-repair-lite -q
```

## Better than repair: ask in a way that avoids it

- Use your provider's JSON mode or structured outputs if it has one.
- Say "Return only JSON. No code fence. No other text." in the prompt.
- Give one tiny example of the exact shape you want.

Even with all of that, models still slip now and then, which is why a repair step at the end is common.

## Free or paid

The free tool runs on your computer and as an MCP server (`json-repair-lite mcp`) so an AI coding agent can call it. The [JSON Repair Actor on Apify](https://apify.com/tidybytetools/json-repair) does the same for batches in the cloud at $0.001 per document.

## Questions

### Why does json.loads fail on output that looks fine?

JSON is strict. It needs double quotes, lowercase true, false and null, no trailing commas, no comments, and nothing before or after the value. Models often break one of these rules.

### Will repair change valid JSON?

If the input is already valid, it is parsed as is and the report says `wasValid: true` and `repaired: false`.

### Does it keep numbers that are in quotes as text?

Yes. `"123"` stays a string and `123` stays a number. Nothing is converted based on how it looks.
