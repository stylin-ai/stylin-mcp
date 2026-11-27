# Stylin MCP server

Shoppable outfit ideas from [Stylin](https://stylinai.com), the AI stylist app,
for ChatGPT, Claude, Grok, Perplexity, Le Chat, Gemini CLI and any other MCP
client.

Ask your assistant *"what should I wear to a winter wedding under £300?"* and it
gets complete outfits from Stylin: a photo of the look, why it works, and every
piece with brand, price and shop link.

## Connect

| Client | URL |
|---|---|
| ChatGPT | `https://mcp.stylinai.com/chatgpt` |
| Claude | `https://mcp.stylinai.com/claude` |
| Grok | `https://mcp.stylinai.com/grok` |
| Perplexity | `https://mcp.stylinai.com/perplexity` |
| Le Chat | `https://mcp.stylinai.com/mistral` |
| Anything else | `https://mcp.stylinai.com/mcp` |

Gemini CLI:

```bash
gemini extensions install https://github.com/stylin-ai/stylin-mcp
```

No account and no sign-in: every tool is read-only and the server knows nothing
about you.

## Tools

| Tool | What it does |
|---|---|
| `find_outfits` | Outfits for an occasion, vibe or season, optionally under a budget |
| `get_weekly_drop` | This week's new outfits from Stylin |
| `get_outfit` | One outfit by `look_id`, with every piece |

Every tool is annotated `readOnlyHint: true`, `destructiveHint: false`.

## How it works

The server reads one public JSON catalog (`CATALOG_URL`, the weekly-drop export
today) and searches it in memory. It calls no Stylin backend, database or
account system. Each directory has its own path so the "try it on in Stylin"
links can be attributed per assistant (`pid=mcp_<source>` on the AppsFlyer
OneLink).

## Develop

```bash
python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/stylin-mcp        # serves http://127.0.0.1:8765/<source>
```

## Deploy

AWS Lambda behind an API Gateway HTTP API, eu-north-1. See the header of
[`infra/template.yaml`](infra/template.yaml) for the build, preview and apply
commands; [`scripts/build_lambda.sh`](scripts/build_lambda.sh) builds the arm64
zip.

## Privacy

The server stores nothing and receives no personal data: tool inputs are
occasion, vibe, season and budget words. Each call logs the tool name, the
directory path and the result count. Stylin's privacy policy:
<https://stylinai.com/privacy-policy.html>.
