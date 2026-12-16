# Vesper by SypherScore MCP Server (`vesper-sypherscore-mcp`)

Official, zero-dependency, **100% read-only** Model Context Protocol (MCP) server for **Vesper by SypherScore** (`https://sypherscore.com`, not affiliated with Vesper Finance).

Connect Claude Desktop, Cursor, Antigravity, VS Code, Windsurf, or custom AI agents directly to live Perp DEX funding rates across 29 exchanges, verified QFEX $170M execution CPM benchmarks, all-in CPM / points break-even calculators, and non-custodial bot mode recommendations.

- **Zero dependencies:** runs on Python 3.9+ standard library only (`no pip install` needed).
- **Zero custody / zero API keys:** strictly read-only public endpoints; never touches wallets, signatures, or user accounts.

## Quick Setup (Claude Desktop / Cursor / Antigravity)

```bash
git clone https://github.com/sdsaw3/vesper-sypherscore-mcp.git
```

Add to your MCP configuration (`claude_desktop_config.json`, `.cursor/mcp.json`, or Antigravity MCP config):

```json
{
  "mcpServers": {
    "vesper-sypherscore": {
      "command": "python3",
      "args": ["/absolute/path/to/vesper-sypherscore-mcp/server.py"]
    }
  }
}
```

## Available Tools

| Tool | Description |
|---|---|
| `get_qfex_benchmark` | Live 7-day rolling QFEX CPM & volume (`/static/qfex_public.json`) plus the verified 206,974-round ($170.19M) Dec 2026 dataset across US500, US100, GOLD, AAPL, TSLA, and SNDK. |
| `get_funding_opportunities` | Live perpetual funding rates and top cross-exchange arbitrage spreads across 22 DEX and 7 CEX venues (`/api/funding`). |
| `calculate_perp_dex_cpm` | Computes all-in Cost per $1M Volume (CPM), monthly cost, and points break-even comparing Vesper ($0/mo, $0 VPS) against self-hosted VPS and SaaS plans. |
| `recommend_vesper_mode` | Recommends the right non-custodial Vesper mode by venue (`popdex`, `qfex`, `hyperliquid`, `lighter`, `imperial`, `risex`, `txflow`, `arcus`, `entropy`, `bulk`, `phoenix`, `ondo`), capital, and goal. |
| `get_live_modes_catalog` | Returns the full structured catalog of all live modes, $0/month pricing, referral rebates, and setup guides. |

## Available Resources

- `vesper://llms.txt` - Compact AI context map (https://sypherscore.com/llms.txt)
- `vesper://pricing.md` - Structured pricing and per-venue fee schedule (https://sypherscore.com/pricing.md)

## Run Tests

```bash
python3 -W error -m unittest discover -s . -p "test_*.py" -v
```

## Public Discovery Endpoints

- MCP & Developer Hub: https://sypherscore.com/mcp
- OpenAPI 3.1 Spec: https://sypherscore.com/openapi.json
- A2A Agent Card: https://sypherscore.com/.well-known/agent-card.json
- MCP Server Card: https://sypherscore.com/.well-known/mcp/server-card.json
- Connect Cabinet (14 Live Modes): https://sypherscore.com/pilot/vesper/connect

## License

MIT. Historical benchmarks do not guarantee future performance. Perpetual futures trading carries real risk of loss.
