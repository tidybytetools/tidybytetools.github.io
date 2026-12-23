# Tidy Byte Tools

[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/tidybytetools/tidybytetools.github.io/badge)](https://scorecard.dev/viewer/?uri=github.com/tidybytetools/tidybytetools.github.io)

Official website for [Tidy Byte Tools](https://tidybytetools.com) — MCP and AI agent developer tools, schema linters, PDF table & RAG pipelines, and pay-per-use Apify Actors.

## Flagship tools & datasets

- **[mcp-tool-lint](https://github.com/tidybytetools/mcp-tool-lint)** (PyPI, Homebrew, GitHub Action, Official MCP Registry) — 30-rule MCP tool schema, token-bloat, and prompt-injection linter with SARIF output.
- **[7 free Hugging Face browser tools](https://tidybytetools.com/try/#huggingface)** — no-signup validators and converters for `SKILL.md`/`AGENTS.md`/`CLAUDE.md`, MCP schemas, PDF tables, Markdown chunking, and JSON repair.
- **[2,059-server MCP registry audit dataset](https://huggingface.co/datasets/tidybytetools/mcp-tool-lint-audit-2026)** — open benchmark data measuring real-world MCP schema defects.
- **Open-source PDF & RAG CLIs** — `doc2md-lite`, `pdf-table-pull-lite`, `md-chunk-lite`, `json-repair-lite`, and `agent-skills` on [GitHub](https://github.com/tidybytetools) and [PyPI](https://pypi.org/user/tidybytetools/).
- **54 pay-per-use cloud Actors** on [Apify](https://apify.com/tidybytetools?ref=readme) and a free HTTPS + remote MCP API at [api.tidybytetools.com](https://api.tidybytetools.com).

## Machine-readable discovery

- [apis.json](https://tidybytetools.com/apis.json) · [openapi.json](https://tidybytetools.com/openapi.json) · [tools.json](https://tidybytetools.com/tools.json) · [catalog.json](https://tidybytetools.com/catalog.json)
- [llms.txt](https://tidybytetools.com/llms.txt) · [/.well-known/agent-card.json](https://tidybytetools.com/.well-known/agent-card.json) · [/.well-known/mcp.json](https://tidybytetools.com/.well-known/mcp.json) · [/.well-known/api-catalog](https://tidybytetools.com/.well-known/api-catalog) · [status.tidybytetools.com](https://status.tidybytetools.com/)

## Rebuild

```bash
python3 build.py --no-pack
```

Fonts are a subset of [Geist](https://github.com/vercel/geist-font) (SIL OFL 1.1; see `assets/fonts/OFL.txt`). Browser demos use [Pyodide](https://pyodide.org) (MPL 2.0) and [json-repair](https://pypi.org/project/json-repair/) (MIT). Site source is MIT licensed (see `LICENSE`).
