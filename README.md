# Vesper by SypherScore MCP Server v1.8.1

[English](README.md) | [中文](README.zh-CN.md) | [한국어](README.ko.md) | [日本語](README.ja.md)

[![PyPI](https://img.shields.io/pypi/v/vesper-sypherscore-mcp)](https://pypi.org/project/vesper-sypherscore-mcp/) [![Glama MCP Connector](https://glama.ai/mcp/connectors/com.sypherscore/vesper/badges/score.svg)](https://glama.ai/mcp/connectors/com.sypherscore/vesper) [![Glama MCP Server](https://glama.ai/mcp/servers/sdsaw3/vesper-sypherscore-mcp/badges/score.svg)](https://glama.ai/mcp/servers/sdsaw3/vesper-sypherscore-mcp) [![Awesome MCP Servers](https://sagargupta.online/awesome-mcp-servers/badge.svg)](https://sagargupta.online/awesome-mcp-servers/?q=Vesper%20by%20SypherScore)

Use 10 read-only tools for funding spreads across 29 exchanges, stock perps, QFEX execution costs and Vesper mode discovery. The server never places orders, signs transactions or requests account credentials. Vesper by SypherScore is unrelated to Vesper Finance.

The registry name is `com.sypherscore/vesper`. Both `POST /api/mcp` and `POST /mcp` accept JSON-RPC 2.0 over Streamable HTTP (MCP 2025-03-26). [GET /mcp](https://sypherscore.com/mcp) opens the documentation. Local stdio runs on Python 3.9+ with no third-party packages.

## QFEX Tier 5 Fast-Track

Call `estimate_qfex_tier_climb` with an empty arguments object to compare the cost of reaching $2M of effective volume over 30 UTC dates. The [QFEX fee schedule](https://docs.qfex.com/qfex/fees) credits paid taker volume in full and paid maker volume at 20% before the product weight. Zero-fee fills earn no credit.

| Route | Raw volume | Cost per $1M | Estimated cost |
|---|---:|---:|---:|
| SNDK-USD, 5x weight, 30% taker | $1.33M including $400K paid taker | $33 spread + $45 fees | $104 |
| US500-USD, 2x weight, paid maker at 2 bps | $5M | $6 execution + $200 fees | ~$1,030 |

The difference is about $926 (90%) before funding and rewards. Check your account fees. The US500 comparison requires paid maker fills. The [30% referral discount](https://qfex.com/@Vesper) applies only to manual QFEX web UI trades. Automated API bot trades do not qualify.

All inputs are optional. `current_effective_volume_usd` defaults to 0. No extra volume is required once you reach Tier 4. `taker_share` accepts 0.05 to 1.0 and defaults to 0.30. A positive `deposit_usd` adds turnover estimates. One turn equals the deposit in raw volume. The time scenario assumes 100 turns per day and no expiring credit. Check the required daily pace against the rolling 30-day window.

[Calculator](https://sypherscore.com/qfex-tier-5-fast-track) | [한국어](https://sypherscore.com/ko/qfex-tier-5-fast-track) | [中文](https://sypherscore.com/zh/qfex-tier-5-fast-track) | [日本語](https://sypherscore.com/ja/qfex-tier-5-fast-track)

## Vesper modes

- Imperial V2 on Solana supports [24/7 Crude Oil perps](https://sypherscore.com/imperial-oil-perps-bot) on WTI and BRENTOIL in Standard mode only, up to 15x. The $25 margin and 20x defaults apply to non-oil pairs.
- In the 2026-12-31 snapshot, Vesper accounted for 99% of Solana perp interface volume on [DeFiLlama](https://defillama.com/protocol/vesper-by-sypherscore). Imperial volume across all pairs reached $10.42M in one UTC day and $125.3M+ in total.
- Legatus credits the lesser of traded volume and average open interest times 35.7 per UTC day. Weekly Season 1 issuance drops to 15,000 points on 2027-01-03. Points lock on 2027-05-15. The estimated airdrop date is 2027-06-15. [Season 1 calculator](https://sypherscore.com/imperial-season-1-airdrop-calculator) and [deposit simulator](https://sypherscore.com/perp-dex-deposit-simulator).
- PopDEX offers up to $124K across six Trading Cup pools plus a variable weekly MegaPop prize pool. The Cup runs from December 14, 2026 to January 11, 2027.
- Vesper AXIS covers 18 pairs on Hyperliquid HIP-3 and Lighter RH, starting at $50. Other delta-neutral routes include QFEX x AXIS DN and RISEx x AXIS DN.

## Client setup

For Claude Desktop, Cursor, Windsurf, Cline and Antigravity, choose one example matching your client's transport and field names. For stdio, clone the repo and replace the sample path with the full path to your copy.

```bash
git clone https://github.com/sdsaw3/vesper-sypherscore-mcp.git
```

Streamable HTTP with `url`

```json
{
  "mcpServers": {
    "vesper": {
      "url": "https://sypherscore.com/api/mcp"
    }
  }
}
```

Short endpoint with `url`

```json
{
  "mcpServers": {
    "vesper": {
      "url": "https://sypherscore.com/mcp"
    }
  }
}
```

Clients using `serverUrl`

```json
{
  "mcpServers": {
    "vesper": {
      "serverUrl": "https://sypherscore.com/api/mcp"
    }
  }
}
```

Local stdio on macOS or Linux

```json
{
  "mcpServers": {
    "vesper": {
      "command": "python3",
      "args": [
        "/home/user/vesper-sypherscore-mcp/server.py"
      ]
    }
  }
}
```

Local stdio with the Windows Python launcher

```json
{
  "mcpServers": {
    "vesper": {
      "command": "py",
      "args": [
        "-3",
        "C:\\src\\vesper-sypherscore-mcp\\server.py"
      ]
    }
  }
}
```

## Available tools (10)

| Tool | Description |
|---|---|
| `get_qfex_benchmark` | Live 7-day rolling QFEX CPM & volume (`/static/qfex_public.json`) plus the verified 206,974-round ($170.19M) Dec 2026 dataset across US500, US100, GOLD, AAPL, TSLA, and SNDK. |
| `get_funding_opportunities` | Live perpetual funding rates and top cross-exchange arbitrage spreads across 22 DEX and 7 CEX venues (`/api/funding`). |
| `get_funding_history` | 1 to 30-day historical funding rate and cross-exchange delta-neutral APR backtests (average, median, min/max, % positive hours, daily series) across 29 exchanges. |
| `get_stock_perps_scanner` | Live 24/7 tokenized stock, index, metal and oil perpetual scanner (WTI, BRENTOIL, CL, OIL, US500, US100, NVDA, TSLA, AAPL, XAU/GOLD, XAG/SILVER, MSTR, COIN, SNDK) combining cross-venue funding spreads, Ondo bid/ask & volume, and audited QFEX 7d CPM. |
| `check_risex_wallet` | On-chain RISEx Passport lookup by EVM wallet address (`0x...`) from SypherScore's RISE chain index (5,000+ traders, $5.7B+ volume): score, tier, leaderboard rank, 30d/lifetime volume, PnL, fees, and liquidations. |
| `estimate_points_roi` | Budget-based Perp DEX volume, points break-even, scenario ROI, and Vesper ($0/mo) vs paid SaaS ($149/mo) savings across QFEX, Vesper AXIS, PopDEX Cup, Imperial Solana, and Ondo Perps. |
| `calculate_perp_dex_cpm` | Computes all-in Cost per $1M Volume (CPM), monthly cost, and points break-even comparing Vesper ($0/mo, $0 VPS) against self-hosted VPS and SaaS plans. |
| `recommend_vesper_mode` | Recommends the right non-custodial Vesper mode by venue (`popdex`, `qfex`, `hyperliquid`, `lighter`, `imperial`, `risex`, `txflow`, `arcus`, `entropy`, `axis`, `ondo`), capital, and goal. |
| `get_live_modes_catalog` | Returns the full structured catalog of all live modes, $0/month pricing, referral rebates, and setup guides. |
| `estimate_qfex_tier_climb` | Compare the raw volume and estimated cost to move from QFEX Tier 5 to Tier 4. |

Existing stdio clients can still call `model_imperial_season_1` directly. It is omitted from the shared discovery list.

## Prompts

Use `prompts/list` to see optional arguments and `prompts/get` to load a prompt. The five prompts are `qfex-fast-track`, `compare-stock-perps`, `estimate-points-roi`, `find-funding-arb` and `recommend-vesper-bot`.

## Available Resources

- `vesper://llms.txt` - Compact AI context map (https://sypherscore.com/llms.txt)
- `vesper://pricing.md` - Structured pricing and per-venue fee schedule (https://sypherscore.com/pricing.md)
- `vesper://live-metrics.json` - Unified multi-venue public metrics across Vesper venues (https://sypherscore.com/static/data/vesper-live-metrics.json)

## Run Tests

```bash
python3 -B -W error -m unittest discover -s . -p "test_*.py" -v
```

## Public Discovery Endpoints & Verification

- MCP & Developer Hub: https://sypherscore.com/mcp
- Unified Multi-Venue Public Metrics JSON: https://sypherscore.com/static/data/vesper-live-metrics.json
- OpenAPI 3.1 Spec: https://sypherscore.com/openapi.json
- A2A Agent Card: https://sypherscore.com/.well-known/agent-card.json
- MCP Server Card: https://sypherscore.com/.well-known/mcp/server-card.json
- DefiLlama Protocol Tracking: https://defillama.com/protocol/vesper-by-sypherscore
- [Velog](https://velog.io/@vesper_mm) and [Note](https://note.com/vesper_mm)
- Guides & Benchmarks (Medium): https://medium.com/@vesper_mm
- Connect Cabinet (14 Live Modes): https://sypherscore.com/vesper/connect

## License

MIT. Historical benchmarks do not guarantee future performance. Perpetual futures trading carries real risk of loss.

## Remote Endpoint & Direct Links

- Hosted Remote MCP (no API key, read-only): `https://sypherscore.com/mcp`
- Comparison Benchmarks: [Vesper vs Atoma](https://sypherscore.com/atoma-alternative), [Vesper vs Tread.fi](https://sypherscore.com/treadfi-alternative), [Vesper vs Hummingbot](https://sypherscore.com/hummingbot-alternative)
- Multilingual Hubs: [English](https://sypherscore.com/vesper), [中文 (Chinese)](https://sypherscore.com/zh/vesper), [한국어 (Korean)](https://sypherscore.com/ko/vesper), [日本語 (Japanese)](https://sypherscore.com/ja/vesper)

## Video Guides & Multilingual Docs

- [Vesper vs Atoma vs Tread.fi vs Hummingbot (2026 Cost & Custody Comparison)](https://youtu.be/MwrpGs6nm70)
- [PopDEX $124K Trading Cup & TxFlow Maker Bot Walkthrough](https://youtu.be/AI-1tBPo7S0)
- [QFEX Trading Bot: Real Cost per $1M Volume ($0/Month Hosted)](https://youtu.be/HV-jIxSn_So)

## Open Weekly Execution Cost Index
- Live benchmark table, CSV and JSON across 8 perpetual DEXs: https://sypherscore.com/perp-dex-cost-index
