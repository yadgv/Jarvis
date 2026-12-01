---
type: code
area: skills
path: skills/mcp_tools.py
summary: "Use any MCP server's tools (Model Context Protocol, modelcontextprotocol.io)"
aliases: [mcp_tools.py]
tags: [code, skills]
updated: 2026-12-01
---
# skills/mcp_tools.py

Use any MCP server's tools (Model Context Protocol, modelcontextprotocol.io).

## Docstring (more)
List servers in mcp_servers.json next to config.py, in the same format as
Claude Desktop's config, so examples can be pasted straight in:

    {"mcpServers": {
        "files": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "C:/Users/me/Documents"]},
        "home":  {"url": "http://homeassistant.local:8123/api/mcp", "headers": {"Authorization": "Bearer ..."}}
    }}

Each server's tools become Hikari tools named <server>__<tool>. Servers start
in the background when Hikari starts; one that fails is skipped (see the log).
Needs: pip install mcp

## Public names
- `load_servers`
- `tool_name`
- `result_text`
- `start`

## Tests
`tests/test_mcp_tools.py`

## Lines
137

Part of [[Skills]]
