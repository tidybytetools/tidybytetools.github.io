---
title: Repair a broken JSONL file line by line (batch LLM output)
description: One bad line can stop a whole JSONL import. How to find and fix the broken lines, keep the good ones as they are, and get a report of what changed.
date: 2026-12-15
updated: 2026-12-15
slug: repair-a-jsonl-file-line-by-line
free_slug: json-repair-lite
paid_slug: json-repair-lite
og_slug: json-repair-lite
section: Guides
seo_title: Repair a Broken JSONL File Line by Line (Python, CLI)
---
# Repair a broken JSONL file line by line (batch LLM output)

JSONL (JSON Lines) has one JSON value per line. Batch jobs, logs and LLM eval runs use it a lot. When one line is broken, many loaders stop at that line and you lose the rest.

Here is a 3-line file where 2 lines are broken:

```
{"a":1}
{"b":2,
{"c":"x"
```

## Fix every line in one pass

json-repair-lite (free, MIT license) has a `--json-lines` switch. It treats each non-empty line as its own document.

```
pipx install json-repair-lite
json-repair-lite -q --json-lines batch.jsonl > fixed.jsonl
```

Real output:

```
{"a": 1}
{"b": 2}
{"c": "x"}
```

## See which lines were changed

Add `--json` to get a report with one entry per line:

```
json-repair-lite -q --json-lines --json batch.jsonl
```

Trimmed real output:

```
{"ok": true, "count": 3, "failed": 0,
 "documents": [
  {"index": 1, "wasValid": true,  "repaired": false, "value": {"a": 1}},
  {"index": 2, "wasValid": false, "repaired": true,  "value": {"b": 2}},
  {"index": 3, "wasValid": false, "repaired": true,  "value": {"c": "x"}}
 ]}
```

`index` is the line number among non-empty lines. Use it to log or review the repaired rows.

## Do it in Python and keep a list of bad lines

```python
import json
from json_repair_lite import repair_json

good, fixed, failed = [], [], []
with open("batch.jsonl", encoding="utf-8") as f:
    for n, line in enumerate(f, 1):
        line = line.strip()
        if not line:
            continue
        try:
            good.append(json.loads(line))
            continue
        except json.JSONDecodeError:
            pass
        try:
            value = json.loads(repair_json(line))
            if value in ("", None):
                raise ValueError("nothing to repair")
            fixed.append((n, value))
        except Exception:
            failed.append(n)

print(len(good), "ok,", len(fixed), "repaired,", len(failed), "failed")
```

Keep the failed line numbers. A line with no JSON in it should be looked at, not filled with an empty object.

## Watch out for one thing

JSONL needs each value on one line. If your source wrote pretty-printed JSON with line breaks inside a value, line-by-line repair will see pieces, not whole objects. In that case, repair the whole text without `--json-lines`.

## Free or paid

The free tool is fine for files on your computer. For large batches in a pipeline, the [JSON Repair Actor on Apify](https://apify.com/tidybytetools/json-repair) costs $0.001 per document and runs without an install.

## Questions

### Does one bad line stop the whole file?

Not with `--json-lines`. Each line is handled on its own, so good lines pass through and bad lines are repaired or reported.

### Are valid lines changed?

Their values are kept. The output is re-written as compact JSON, so spacing may change, but the data does not.

### What happens to a line that cannot be repaired?

It is reported as failed, with `ok: false`. Nothing is made up for it.
