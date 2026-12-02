# Tidy Byte Tools website

This is the public homepage for [Tidy Byte Tools](https://tidybytetools.github.io).

Small tools that clean up messy data. The site lists every live product, with real links and real prices, and is hosted for free on GitHub Pages. Many free tools can be tried right in the browser at [https://tidybytetools.github.io/try/](https://tidybytetools.github.io/try/) (the Python ones run with Pyodide; nothing is uploaded). Search everything at [https://tidybytetools.github.io/find/](https://tidybytetools.github.io/find/).

Pay-per-use cloud tools are on [Apify](https://apify.com/tidybytetools?ref=readme).

Machine-readable: [tools.json](https://tidybytetools.github.io/tools.json), [catalog.json](https://tidybytetools.github.io/catalog.json), [llms.txt](https://tidybytetools.github.io/llms.txt), [/.well-known/mcp.json](https://tidybytetools.github.io/.well-known/mcp.json), [/.well-known/api-catalog](https://tidybytetools.github.io/.well-known/api-catalog) and [openapi.json](https://tidybytetools.github.io/openapi.json).

## Rebuild

```
python3 build.py --no-pack
```

You need Pillow, fontTools, brotli, and (for generated product art) Google Chrome, which `build.py` uses through `/workspace/design/render.py` when a tool has no existing cover. `tryit.py` builds the browser demos, the Find page, `catalog.json`, the deals strip and `/.well-known/api-catalog`.

Fonts are a subset of [Geist](https://github.com/vercel/geist-font), SIL Open Font License 1.1. The license is in `assets/fonts/OFL.txt`. The in-browser demos use [Pyodide](https://pyodide.org) (MPL 2.0) from jsDelivr and the [json-repair](https://pypi.org/project/json-repair/) wheel (MIT).

The site itself is MIT licensed. See `LICENSE`.
