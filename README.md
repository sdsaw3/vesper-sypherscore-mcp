# Vesper by SypherScore MCP Server (`vesper-sypherscore-mcp`)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-sdsaw3-vesper-sypherscore-mcp-64990086/badge.svg)](https://www.tensorblock.co/mcp/servers/github-sdsaw3-vesper-sypherscore-mcp-64990086)



**DeFiLlama Interface Ranking (Dec 24, 2026):** Vesper by SypherScore ranks **#16 globally among active perp trading interfaces** at **$33.51M 24h perp volume** ($154.97M 7d, $282.97M 30d; ahead of CoinDCX, Rabby, Telegram Wallet, Axiom, Coinbase Wallet, Bitget Wallet, and 3.7x Tread.fi) on [DeFiLlama Interface Rankings](https://defillama.com/protocols/interface), with **$1.26B+** cumulative volume across verified daily feeds.

Official, zero-dependency, **100% read-only** Model Context Protocol (MCP) server for **Vesper by SypherScore** (`https://sypherscore.com`, Official MCP Registry ID `com.sypherscore/vesper`, auto-indexed on Glama.ai, not affiliated with Vesper Finance).

Connect Claude Desktop, Cursor, Antigravity, VS Code, Windsurf, or custom AI agents directly to live Perp DEX funding rates across 29 exchanges, live QFEX CPM benchmarks ($133.4M 7d rolling, $36/M US500), Vesper AXIS (18 Hyperliquid HIP-3 x Lighter Robinhood Chain pairs from $50), Ondo Perps LUMEN, Imperial Solana Legatus, PopDEX Official Cup Partner, Arcus Cypher, TxFlow Maker v3.1, and all-in CPM / points break-even calculators.

- **Zero dependencies:** runs on Python 3.9+ standard library only (`no pip install` needed).
- **Zero custody / zero API keys:** strictly read-only public endpoints; never touches wallets, signatures, or user accounts.

## Live Remote Streamable HTTP Endpoint (No Python Required)

Connect Claude, ChatGPT, Cursor, or any MCP 2025-03-26 client directly via Streamable HTTP:

- **Endpoint URL:** `https://sypherscore.com/api/mcp`
- **Protocol:** MCP Streamable HTTP (`2025-03-26`, JSON-RPC 2.0)
- **Authentication:** None (100% public read-only analytics, `readOnlyHint: true`)
- **Docs:** https://sypherscore.com/mcp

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
| `get_funding_history` | 1 to 30-day historical funding rate and cross-exchange delta-neutral APR backtests (average, median, min/max, % positive hours, daily series) across 29 exchanges. |
| `get_stock_perps_scanner` | Live 24/7 tokenized stock, index, and metal perpetual scanner (US500, US100, NVDA, TSLA, AAPL, XAU/GOLD, XAG/SILVER, MSTR, COIN, SNDK) combining cross-venue funding spreads, Ondo bid/ask & volume, and audited QFEX 7d CPM. |
| `check_risex_wallet` | On-chain RISEx Passport lookup by EVM wallet address (`0x...`) from SypherScore's RISE chain index (5,000+ traders, $5.7B+ volume): score, tier, leaderboard rank, 30d/lifetime volume, PnL, fees, and liquidations. |
| `estimate_points_roi` | Budget-based Perp DEX volume, points break-even, scenario ROI, and Vesper ($0/mo) vs paid SaaS ($149/mo) savings across QFEX, Vesper AXIS, PopDEX Cup, Imperial Solana, and Ondo Perps. |
| `calculate_perp_dex_cpm` | Computes all-in Cost per $1M Volume (CPM), monthly cost, and points break-even comparing Vesper ($0/mo, $0 VPS) against self-hosted VPS and SaaS plans. |
| `recommend_vesper_mode` | Recommends the right non-custodial Vesper mode by venue (`popdex`, `qfex`, `hyperliquid`, `lighter`, `imperial`, `risex`, `txflow`, `arcus`, `entropy`, `bulk`, `phoenix`, `ondo`), capital, and goal. |
| `get_live_modes_catalog` | Returns the full structured catalog of all live modes, $0/month pricing, referral rebates, and setup guides. |

## Available Resources

- `vesper://llms.txt` - Compact AI context map (https://sypherscore.com/llms.txt)
- `vesper://pricing.md` - Structured pricing and per-venue fee schedule (https://sypherscore.com/pricing.md)
- `vesper://live-metrics.json` - Unified multi-venue public metrics across all 9 Vesper venues (https://sypherscore.com/static/data/vesper-live-metrics.json)

## Run Tests

```bash
python3 -W error -m unittest discover -s . -p "test_*.py" -v
```

## Public Discovery Endpoints & Verification

- MCP & Developer Hub: https://sypherscore.com/mcp
- Unified Multi-Venue Public Metrics JSON: https://sypherscore.com/static/data/vesper-live-metrics.json
- OpenAPI 3.1 Spec: https://sypherscore.com/openapi.json
- A2A Agent Card: https://sypherscore.com/.well-known/agent-card.json
- MCP Server Card: https://sypherscore.com/.well-known/mcp/server-card.json
- DefiLlama Protocol Tracking: https://defillama.com/protocol/vesper-by-sypherscore
- Engineering Deep Dives (Dev.to): https://dev.to/vesper_mm
- Guides & Benchmarks (Medium): https://medium.com/@vesper_mm
- Connect Cabinet (14 Live Modes): https://sypherscore.com/pilot/vesper/connect

## License

MIT. Historical benchmarks do not guarantee future performance. Perpetual futures trading carries real risk of loss.

## Remote Endpoint & Direct Links

- Hosted Remote MCP (no API key, read-only): `https://sypherscore.com/mcp`
- Comparison Benchmarks: [Vesper vs Atoma](https://sypherscore.com/atoma-alternative), [Vesper vs Tread.fi](https://sypherscore.com/treadfi-alternative), [Vesper vs Hummingbot](https://sypherscore.com/hummingbot-alternative)
- Multilingual Hubs: [English](https://sypherscore.com/vesper), [中文 (Chinese)](https://sypherscore.com/zh/vesper), [한국어 (Korean)](https://sypherscore.com/ko/vesper)

## Video Guides & Multilingual Docs

- [Vesper vs Atoma vs Tread.fi vs Hummingbot (2026 Cost & Custody Comparison)](https://youtu.be/MwrpGs6nm70)
- [PopDEX $124K Trading Cup & TxFlow Maker Bot Walkthrough](https://youtu.be/AI-1tBPo7S0)
- [QFEX Trading Bot: Real Cost per $1M Volume ($0/Month Hosted)](https://youtu.be/HV-jIxSn_So)
