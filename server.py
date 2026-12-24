#!/usr/bin/env python3
"""Vesper by SypherScore - Official Read-Only MCP Server (Zero External Dependencies).

Implements the Model Context Protocol (MCP) JSON-RPC 2.0 over stdio using Python
standard library only (Python 3.9+). Exposes public, unauthenticated, read-only
Perp DEX analytics, live funding spreads, QFEX $170M execution benchmarks, CPM
calculators, and non-custodial mode recommendations from https://sypherscore.com.

Never handles private keys, wallet signatures, or user trading accounts.
"""
import json
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

SERVER_NAME = "vesper-sypherscore-mcp"
SERVER_VERSION = "1.4.0"
PROTOCOL_VERSION = "2024-11-05"
BASE_URL = "https://sypherscore.com"
USER_AGENT = f"{SERVER_NAME}/{SERVER_VERSION} (+https://sypherscore.com/mcp)"

MODES_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "popdex_cup",
        "name": "PopDEX Trading Cup Auto-Pilot (Official Partner)",
        "venues": ["popdex"],
        "type": "taker_cup_autopilot",
        "min_start_usd": 50,
        "subscription_usd_mo": 0,
        "summary": "Official PopDEX Trading Partner (Dec 14, 2026 to Jan 11, 2027). 100% Taker volume counts toward $124K Cup + $100K+/wk MegaPop pools (personal API scripts excluded by PopDEX). Optional referral code SYPHER gives 20% off PopDEX fees.",
        "guide_url": "https://sypherscore.com/vesper/guide/popdex-cup",
        "cabinet_url": "https://sypherscore.com/vesper-popdex",
    },
    {
        "id": "vesper_axis",
        "name": "Vesper AXIS (Hyperliquid HIP-3 x Lighter RH)",
        "venues": ["hyperliquid", "entropy", "lighter"],
        "type": "cross_venue_delta_neutral",
        "min_start_usd": 50,
        "subscription_usd_mo": 0,
        "summary": "Non-custodial cross-venue delta-neutral spread trading across 18 stock, index, and metal pairs 24/7 (Pass #35 Profit Floor >= 4.70 bp). Starts from $50 ($25 USDC + $25 USDG), 0% performance fee, 0% withdrawal fee, 0% Lighter Standard taker, 0.2 bp HL builder fee, targeting ~$0/M net cost while keeping 100% exchange points.",
        "guide_url": "https://sypherscore.com/vesper/guide/axis",
        "cabinet_url": "https://sypherscore.com/vesper-axis",
    },
    {
        "id": "qfex",
        "name": "Vesper QFEX (Smart Taker + Maker)",
        "venues": ["qfex"],
        "type": "single_venue_maker_smart_taker",
        "min_start_usd": 50,
        "subscription_usd_mo": 0,
        "summary": "Officially whitelisted on QFEX (domain=sypherscore.com). Over $530M traded ($133.4M 7d rolling as of Dec 18, 2026). US500 7d rolling CPM: $36/M ($39.61/M 10d benchmark); US100: $62/M 7d. Stack 30% referral rebate (qfex.com/@Vesper) + weekly Vesper Reward Pool.",
        "guide_url": "https://sypherscore.com/vesper/guide/qfex",
        "cabinet_url": "https://sypherscore.com/pilot/vesper/connect?venue=qfex",
    },
    {
        "id": "imperial_solana",
        "name": "Vesper Imperial (Solana Hedged Pairs & Legatus)",
        "venues": ["imperial", "solana"],
        "type": "single_account_delta_neutral",
        "min_start_usd": 100,
        "subscription_usd_mo": 0,
        "summary": "Correlated hedged pairs (US500+SPY, XAU+PAXG, US100+QQQ, up to 4 slots) in one Solana account at flat 1 bps Imperial fee. Dedicated Legatus mode automates $250K+ daily held-volume points boost (+0.25x to +10x).",
        "guide_url": "https://sypherscore.com/vesper/guide/imperial",
        "cabinet_url": "https://sypherscore.com/pilot/vesper/connect?venue=imperial",
    },
    {
        "id": "vesper_lr",
        "name": "Vesper LR (RISEx x Lighter RH)",
        "venues": ["risex", "lighter"],
        "type": "cross_venue_delta_neutral",
        "min_start_usd": 100,
        "subscription_usd_mo": 0,
        "summary": "RISEx maker + Lighter RH hedge across 29 crypto, stock, index, and commodity perps with round-end flat verification. Dec 6 test wallet: $97/M SPY, $139/M BTC (excl. funding).",
        "guide_url": "https://sypherscore.com/vesper/guide/risex-lighter",
        "cabinet_url": "https://sypherscore.com/pilot/vesper/connect",
    },
    {
        "id": "txflow_mm",
        "name": "TxFlow Maker v3.1 (Multi-Market Maker)",
        "venues": ["txflow"],
        "type": "single_venue_maker",
        "min_start_usd": 100,
        "subscription_usd_mo": 0,
        "summary": "Two-sided maker quoting on up to 3 TxFlow markets simultaneously (XAU, XAG, SPY, QQQ) with Maker v3.1 micro-dust exit bypass, per-market leverage, and separate funding accounting.",
        "guide_url": "https://sypherscore.com/vesper/guide/txflow-mm",
        "cabinet_url": "https://sypherscore.com/pilot/vesper/connect",
    },
    {
        "id": "dn_txflow_arcus",
        "name": "DN TxFlow (TxFlow x Arcus)",
        "venues": ["txflow", "arcus"],
        "type": "cross_venue_delta_neutral",
        "min_start_usd": 100,
        "subscription_usd_mo": 0,
        "summary": "Coordinated long/short delta-neutral pairs across TxFlow (maker) and Arcus (hedge) on SPY, QQQ, NVDA, and GLD with protective exits and flat checks.",
        "guide_url": "https://sypherscore.com/vesper/guide/dn-txflow",
        "cabinet_url": "https://sypherscore.com/pilot/vesper/connect",
    },
    {
        "id": "dn_arcus_risex",
        "name": "Arcus x RISEx Delta-Neutral",
        "venues": ["arcus", "risex"],
        "type": "cross_venue_delta_neutral",
        "min_start_usd": 100,
        "subscription_usd_mo": 0,
        "summary": "Arcus maker leg paired with RISEx hedge from one EVM wallet with separate venue margin and round-end flat confirmation.",
        "guide_url": "https://sypherscore.com/vesper/guide/dn-risex",
        "cabinet_url": "https://sypherscore.com/pilot/vesper/connect",
    },
    {
        "id": "dn_arcus_lighter",
        "name": "Arcus x Lighter RH Delta-Neutral",
        "venues": ["arcus", "lighter"],
        "type": "cross_venue_delta_neutral",
        "min_start_usd": 100,
        "subscription_usd_mo": 0,
        "summary": "Arcus maker paired with Lighter on Robinhood Chain hedge with unified Stop and flat verification on both exchanges.",
        "guide_url": "https://sypherscore.com/arcus-lighter-delta-neutral-guide",
        "cabinet_url": "https://sypherscore.com/pilot/vesper/connect",
    },
    {
        "id": "entropy_atmos",
        "name": "Entropy ATMOS (Hyperliquid HIP-3)",
        "venues": ["entropy", "hyperliquid"],
        "type": "single_venue_maker",
        "min_start_usd": 100,
        "subscription_usd_mo": 0,
        "summary": "Dedicated HIP-3 maker mode for ANTH and SNDK on Hyperliquid via one-click trade-only agent key.",
        "guide_url": "https://sypherscore.com/entropy-trading-bot",
        "cabinet_url": "https://sypherscore.com/pilot/vesper/connect?venue=entropy",
    },
    {
        "id": "ondo_lumen",
        "name": "Ondo Perps (LUMEN Multi-Market & Volume+Liquidity)",
        "venues": ["ondo"],
        "type": "single_venue_maker",
        "min_start_usd": 100,
        "subscription_usd_mo": 0,
        "summary": "Runs up to 3 markets per session from 20 Ondo reward markets (XAU, US500, US100, COIN, META, TSLA) with dedicated Volume + Liquidity pool support and $0/mo subscription.",
        "guide_url": "https://sypherscore.com/ondo-perps-trading-bot",
        "cabinet_url": "https://sypherscore.com/vesper/connect?venue=ondo",
    },
    {
        "id": "arcus_cypher",
        "name": "Arcus Cypher (Single-Venue Maker)",
        "venues": ["arcus"],
        "type": "single_venue_maker",
        "min_start_usd": 100,
        "subscription_usd_mo": 0,
        "summary": "Single-venue automated market making on Arcus with live session CPM tracking, automatic inventory reduction, and public orderbook monitoring at sypherscore.com/arcus.",
        "guide_url": "https://sypherscore.com/arcus-market-making-bot",
        "cabinet_url": "https://sypherscore.com/pilot/vesper/connect?venue=arcus",
    },
    {
        "id": "bulk_phoenix",
        "name": "BULK / Phoenix (Solana Maker)",
        "venues": ["bulk", "phoenix", "solana"],
        "type": "single_venue_maker",
        "min_start_usd": 100,
        "subscription_usd_mo": 0,
        "summary": "Solana perpetuals market making (BULK AURA points, Phoenix Phantom delegated key) with $0/mo subscription.",
        "guide_url": "https://sypherscore.com/vesper-venues",
        "cabinet_url": "https://sypherscore.com/pilot/vesper/connect",
    },
]


def _http_get_text(path: str, timeout: float = 12.0) -> str:
    url = path if path.startswith("http") else f"{BASE_URL}{path}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/plain"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _http_get_json(path: str, timeout: float = 12.0) -> Any:
    return json.loads(_http_get_text(path, timeout=timeout))


def _http_post_mcp_tool(tool_name: str, args: Dict[str, Any], timeout: float = 15.0) -> Dict[str, Any]:
    body = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": args},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}/api/mcp",
        data=body,
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        rpc = json.loads(resp.read().decode("utf-8", errors="replace"))
    if "error" in rpc:
        raise ValueError(rpc["error"].get("message") or "Remote MCP error")
    res = rpc.get("result") or {}
    content = res.get("content") or []
    payload = json.loads(content[0]["text"]) if content else {}
    if res.get("isError"):
        raise ValueError(payload.get("error") or "Tool returned error")
    return payload


def tool_get_funding_history(args: Dict[str, Any]) -> Dict[str, Any]:
    return _http_post_mcp_tool("get_funding_history", args)


def tool_get_stock_perps_scanner(args: Dict[str, Any]) -> Dict[str, Any]:
    return _http_post_mcp_tool("get_stock_perps_scanner", args)


def tool_check_risex_wallet(args: Dict[str, Any]) -> Dict[str, Any]:
    return _http_post_mcp_tool("check_risex_wallet", args)


def tool_estimate_points_roi(args: Dict[str, Any]) -> Dict[str, Any]:
    return _http_post_mcp_tool("estimate_points_roi", args)


def tool_get_qfex_benchmark(args: Dict[str, Any]) -> Dict[str, Any]:
    symbol = str(args.get("symbol") or "").strip().upper()
    include_dataset = bool(args.get("include_10d_dataset", True))
    live = _http_get_json("/static/qfex_public.json")
    markets = live.get("markets") or []
    if symbol:
        markets = [m for m in markets if symbol in str(m.get("sym", "")).upper()]
    out: Dict[str, Any] = {
        "source": "https://sypherscore.com/qfex-cost-benchmark",
        "live_7d_rolling": {
            "days": live.get("days", 7),
            "updated_ts": live.get("t"),
            "markets": markets,
        },
        "referral_and_pool": {
            "referral_link": "https://qfex.com/@Vesper",
            "referral_rebate": "30% of trading fees back",
            "weekly_reward_pool": "https://sypherscore.com/vesper/reward-pool",
        },
    }
    if include_dataset:
        ds = _http_get_json("/data/qfex-benchmark-dec2026.json")
        out["verified_10d_dataset_dec2026"] = {
            "dataset_url": "https://sypherscore.com/data/qfex-benchmark-dec2026.json",
            "window": ds.get("window"),
            "totals": ds.get("totals"),
            "markets": ds.get("markets"),
        }
    return out


def tool_get_funding_opportunities(args: Dict[str, Any]) -> Dict[str, Any]:
    mode = str(args.get("mode") or "dex").strip().lower()
    symbol_filter = str(args.get("symbol") or "").strip().upper()
    limit = max(1, min(int(args.get("limit") or 10), 30))

    data = _http_get_json("/api/funding", timeout=15.0)
    dex_set = {str(x).lower() for x in (data.get("dex_exchanges") or [])}
    raw_spreads = data.get("spreads") or {}

    normalized: List[Dict[str, Any]] = []
    if isinstance(raw_spreads, dict):
        for sym, row in raw_spreads.items():
            if not isinstance(row, dict):
                continue
            normalized.append({
                "symbol": str(sym).upper(),
                "long_exchange": str(row.get("min_exchange") or "").lower(),
                "long_exchange_display": row.get("min_exchange_display") or row.get("min_exchange"),
                "long_rate_pct": row.get("min_rate"),
                "short_exchange": str(row.get("max_exchange") or "").lower(),
                "short_exchange_display": row.get("max_exchange_display") or row.get("max_exchange"),
                "short_rate_pct": row.get("max_rate"),
                "spread_pct": row.get("spread"),
            })
    elif isinstance(raw_spreads, list):
        for row in raw_spreads:
            if isinstance(row, dict):
                normalized.append(row)

    filtered = []
    for row in normalized:
        sym = str(row.get("symbol") or row.get("coin") or "").upper()
        if symbol_filter and symbol_filter not in sym:
            continue
        long_ex = str(row.get("long_exchange") or row.get("long") or "").lower()
        short_ex = str(row.get("short_exchange") or row.get("short") or "").lower()
        if mode == "dex" and dex_set:
            if long_ex not in dex_set or short_ex not in dex_set:
                continue
        filtered.append(row)

    def _score(r: Dict[str, Any]) -> float:
        for k in ("spread_pct", "apr", "spread_apr", "annualized_spread", "spread", "rate_diff"):
            v = r.get(k)
            if isinstance(v, (int, float)):
                return float(v)
        return 0.0

    filtered.sort(key=_score, reverse=True)
    return {
        "source": "https://sypherscore.com/auto-radar",
        "timestamp": data.get("timestamp"),
        "dex_exchanges_count": len(dex_set),
        "cex_exchanges_count": len(data.get("cex_exchanges") or []),
        "mode": mode,
        "returned": len(filtered[:limit]),
        "opportunities": filtered[:limit],
    }


def tool_calculate_perp_dex_cpm(args: Dict[str, Any]) -> Dict[str, Any]:
    monthly_vol = float(args.get("monthly_volume_usd") or 1_000_000.0)
    if monthly_vol <= 0:
        raise ValueError("monthly_volume_usd must be positive")
    maker_fee_bps = float(args.get("maker_fee_bps") if args.get("maker_fee_bps") is not None else 0.0)
    taker_fee_bps = float(args.get("taker_fee_bps") if args.get("taker_fee_bps") is not None else 2.0)
    maker_share = max(0.0, min(1.0, float(args.get("maker_share") if args.get("maker_share") is not None else 0.85)))
    fee_rebate_pct = max(0.0, min(1.0, float(args.get("fee_rebate_pct") or 0.0)))
    adverse_bps = float(args.get("adverse_selection_bps") if args.get("adverse_selection_bps") is not None else 0.40)
    builder_bps = float(args.get("builder_fee_bps") or 0.0)
    points_per_1m = float(args.get("points_per_1m") or 0.0)

    blended_fee_bps = (maker_share * maker_fee_bps + (1.0 - maker_share) * taker_fee_bps) * (1.0 - fee_rebate_pct)
    exch_cpm = blended_fee_bps * 100.0
    builder_cpm = builder_bps * 100.0
    slip_cpm = adverse_bps * 100.0

    plans = [
        ("Vesper by SypherScore ($0/mo, $0 VPS)", 0.0),
        ("Self-Hosted Open-Source Bot ($20/mo VPS)", 20.0),
        ("SaaS Bot Standard ($49/mo)", 49.0),
        ("SaaS Bot Pro ($149/mo)", 149.0),
    ]
    comparison = []
    for label, fixed_mo in plans:
        fixed_cpm = fixed_mo / (monthly_vol / 1_000_000.0)
        total_cpm = exch_cpm + builder_cpm + slip_cpm + fixed_cpm
        monthly_cost = total_cpm * (monthly_vol / 1_000_000.0)
        row: Dict[str, Any] = {
            "platform": label,
            "exchange_cpm_usd": round(exch_cpm, 2),
            "builder_cpm_usd": round(builder_cpm, 2),
            "adverse_selection_cpm_usd": round(slip_cpm, 2),
            "fixed_drag_cpm_usd": round(fixed_cpm, 2),
            "total_all_in_cpm_usd": round(total_cpm, 2),
            "estimated_monthly_cost_usd": round(monthly_cost, 2),
        }
        if points_per_1m > 0:
            row["breakeven_usd_per_point"] = round(total_cpm / points_per_1m, 6)
        comparison.append(row)

    return {
        "inputs": {
            "monthly_volume_usd": monthly_vol,
            "maker_fee_bps": maker_fee_bps,
            "taker_fee_bps": taker_fee_bps,
            "maker_share": maker_share,
            "fee_rebate_pct": fee_rebate_pct,
            "adverse_selection_bps": adverse_bps,
            "builder_fee_bps": builder_bps,
        },
        "comparison": comparison,
        "calculator_repo": "https://github.com/sdsaw3/perp-dex-cpm-calculator",
        "live_pricing_url": "https://sypherscore.com/pricing.md",
    }


def tool_recommend_vesper_mode(args: Dict[str, Any]) -> Dict[str, Any]:
    venue = str(args.get("venue") or "").strip().lower()
    goal = str(args.get("goal") or "").strip().lower()
    capital = float(args.get("capital_usd") or 0.0)

    matches = []
    for m in MODES_CATALOG:
        score = 0
        if venue and any(venue in v or v in venue for v in m["venues"]):
            score += 10
        if goal:
            if "cup" in goal and m["id"] == "popdex_cup":
                score += 10
            if any(k in goal for k in ("delta", "neutral", "hedge", "zero")) and "delta_neutral" in m["type"]:
                score += 6
            if "legatus" in goal and m["id"] == "imperial_solana":
                score += 10
            if any(k in goal for k in ("volume", "point", "farm", "cheap")) and m["id"] in ("qfex", "vesper_axis", "popdex_cup", "imperial_solana"):
                score += 3
        if capital > 0 and capital >= m["min_start_usd"]:
            score += 1
        elif capital > 0 and capital < m["min_start_usd"]:
            score -= 2
        if score > 0 or (not venue and not goal):
            matches.append((score, m))

    matches.sort(key=lambda x: x[0], reverse=True)
    top = [m for _, m in matches[:4]] or MODES_CATALOG[:3]
    return {
        "query": {"venue": venue or "any", "goal": goal or "general", "capital_usd": capital or None},
        "recommendations": top,
        "connect_cabinet": "https://sypherscore.com/pilot/vesper/connect",
        "non_custodial_note": "All Vesper modes trade on the user's own account via trade-only API/session keys with zero withdrawal rights and $0/month subscription.",
    }


def tool_get_live_modes_catalog(_args: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "brand": "Vesper by SypherScore (not affiliated with Vesper Finance)",
        "subscription_usd_mo": 0,
        "connect_cabinet": "https://sypherscore.com/pilot/vesper/connect",
        "pricing_md": "https://sypherscore.com/pricing.md",
        "llms_txt": "https://sypherscore.com/llms.txt",
        "modes": MODES_CATALOG,
    }


TOOLS_SPEC = [
    {
        "name": "get_qfex_benchmark",
        "description": "Fetch live 7-day rolling QFEX CPM/volume and the verified 206,974-round ($170.19M) execution cost benchmark across US500, US100, GOLD, AAPL, TSLA, and SNDK.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Optional market filter such as US500, US100, GOLD, AAPL, TSLA, or SNDK."},
                "include_10d_dataset": {"type": "boolean", "default": True, "description": "Include the verified 10-day $170.19M Dec 2026 dataset."},
            },
        },
    },
    {
        "name": "get_funding_opportunities",
        "description": "Query live perpetual funding rates and top cross-exchange arbitrage spreads across 22 DEX and 7 CEX venues from sypherscore.com/api/funding.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["dex", "all"], "default": "dex", "description": "Filter to DEX-only pairs ('dex') or all 29 DEX+CEX venues ('all')."},
                "symbol": {"type": "string", "description": "Optional asset filter (e.g. BTC, ETH, SOL, NVDA)."},
                "limit": {"type": "integer", "default": 10, "minimum": 1, "maximum": 30},
            },
        },
    },
    {
        "name": "get_funding_history",
        "description": "Analyze 1 to 30 days of historical perpetual funding rates and cross-exchange delta-neutral APR spreads (average, median, min/max, % positive hours, and daily series) from SypherScore's 29-exchange historical funding archive.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Asset ticker (e.g., BTC, ETH, SOL, NVDA, TSLA, XAU, US500, SPY)."},
                "long_exchange": {"type": "string", "description": "Optional exchange for the long leg (e.g., lighter, hyperliquid, tradexyz, ondo, rise)."},
                "short_exchange": {"type": "string", "description": "Optional exchange for the short leg (e.g., hyperliquid, tradexyz, lighter, ondo)."},
                "days": {"type": "integer", "default": 7, "minimum": 1, "maximum": 30},
                "include_daily_series": {"type": "boolean", "default": True},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_stock_perps_scanner",
        "description": "Scan live 24/7 tokenized stock, index, and metal perpetual markets (US500, US100, NVDA, TSLA, AAPL, XAU/GOLD, XAG/SILVER, MSTR, COIN, SNDK) across Perp DEXs with cross-venue funding spreads, Ondo bid/ask spreads & volume, and audited QFEX 7d CPM.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "enum": ["all", "stock", "index", "commodity"], "default": "all"},
                "symbol": {"type": "string", "description": "Optional ticker filter (e.g., NVDA, US500, XAU, TSLA, SNDK)."},
                "limit": {"type": "integer", "default": 15, "minimum": 1, "maximum": 30},
            },
        },
    },
    {
        "name": "check_risex_wallet",
        "description": "Look up a trader's on-chain RISEx Passport by EVM address (0x...) from SypherScore's RISE chain index (5,000+ traders, $5.7B+ volume): score, tier, leaderboard rank, 30d/lifetime volume, PnL, fees, liquidations, and top markets.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "address": {"type": "string", "description": "EVM wallet address (0x followed by 40 hex chars)."},
            },
            "required": ["address"],
        },
    },
    {
        "name": "estimate_points_roi",
        "description": "Estimate expected Perp DEX trading volume, points break-even, scenario ROI, and Vesper ($0/mo) vs paid SaaS subscription savings for a USD cost budget across QFEX, Vesper AXIS, PopDEX Cup, Imperial Solana, and Ondo Perps.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "venue": {"type": "string", "enum": ["qfex_us500", "qfex_sndk", "vesper_axis", "popdex_cup", "imperial_solana", "lumen_ondo"], "default": "qfex_us500"},
                "budget_usd": {"type": "number", "default": 200, "minimum": 10, "maximum": 1000000},
                "points_per_1m": {"type": "number", "minimum": 0.01},
                "assumed_point_price_usd": {"type": "number", "default": 0.05, "minimum": 0},
                "compare_saas_sub_usd_mo": {"type": "number", "default": 149, "minimum": 0, "maximum": 10000},
            },
        },
    },
    {
        "name": "calculate_perp_dex_cpm",
        "description": "Calculate true all-in Cost per $1M Notional Volume (CPM), monthly spend, and points break-even comparing Vesper ($0/mo, $0 VPS) against self-hosted VPS and SaaS bots.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "monthly_volume_usd": {"type": "number", "default": 1000000, "description": "Expected monthly notional volume in USD."},
                "maker_fee_bps": {"type": "number", "default": 0.0},
                "taker_fee_bps": {"type": "number", "default": 2.0},
                "maker_share": {"type": "number", "default": 0.85, "description": "Fraction of volume filled as maker (0.0 to 1.0)."},
                "fee_rebate_pct": {"type": "number", "default": 0.0, "description": "Referral or tier fee rebate fraction (e.g. 0.30 for 30% QFEX rebate)."},
                "adverse_selection_bps": {"type": "number", "default": 0.40},
                "builder_fee_bps": {"type": "number", "default": 0.0},
                "points_per_1m": {"type": "number", "default": 0.0, "description": "Optional estimated points earned per $1M volume to compute $/point break-even."},
            },
        },
    },
    {
        "name": "recommend_vesper_mode",
        "description": "Recommend the best non-custodial Vesper by SypherScore trading mode based on exchange/venue, starting capital, and strategy goal (PopDEX Cup, delta-neutral, QFEX volume, Imperial Legatus, etc.).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "venue": {"type": "string", "description": "Target venue (popdex, qfex, hyperliquid, lighter, imperial, risex, txflow, arcus, entropy, bulk, phoenix, ondo)."},
                "goal": {"type": "string", "description": "Goal such as 'cup', 'delta-neutral', 'low-cost volume', 'legatus', or 'points'."},
                "capital_usd": {"type": "number", "description": "Optional starting capital in USD."},
            },
        },
    },
    {
        "name": "get_live_modes_catalog",
        "description": "Return the full structured catalog of all live non-custodial Vesper modes, $0/month fee structure, rebates, and official documentation links.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

TOOL_HANDLERS = {
    "get_qfex_benchmark": tool_get_qfex_benchmark,
    "get_funding_opportunities": tool_get_funding_opportunities,
    "get_funding_history": tool_get_funding_history,
    "get_stock_perps_scanner": tool_get_stock_perps_scanner,
    "check_risex_wallet": tool_check_risex_wallet,
    "estimate_points_roi": tool_estimate_points_roi,
    "calculate_perp_dex_cpm": tool_calculate_perp_dex_cpm,
    "recommend_vesper_mode": tool_recommend_vesper_mode,
    "get_live_modes_catalog": tool_get_live_modes_catalog,
}

RESOURCES_SPEC = [
    {
        "uri": "vesper://llms.txt",
        "name": "Vesper Compact AI Context Map",
        "description": "Up-to-date 15 KB Markdown overview of all 14 Vesper modes, verified benchmarks, and guides.",
        "mimeType": "text/markdown",
    },
    {
        "uri": "vesper://pricing.md",
        "name": "Vesper Structured Pricing & Fee Table",
        "description": "Per-venue fees, $0/mo subscription details, referral rebates, and verified CPM figures.",
        "mimeType": "text/markdown",
    },
    {
        "uri": "vesper://live-metrics.json",
        "name": "Vesper Unified Multi-Venue Public Metrics (JSON)",
        "description": "Structured public metrics across all 9 Vesper venues (AXIS 18 pairs, QFEX, PopDEX Cup, Imperial Legatus, Ondo LUMEN, Arcus, TxFlow v3.1, RISEx, Entropy).",
        "mimeType": "application/json",
    },
]


def handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    def ok(result: Any) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def err(code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok({
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        })
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS_SPEC})
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        handler = TOOL_HANDLERS.get(name)
        if not handler:
            return err(-32602, f"Unknown tool: {name}")
        try:
            payload = handler(arguments)
            return ok({
                "content": [{"type": "text", "text": json.dumps(payload, indent=2, sort_keys=False)}],
                "isError": False,
            })
        except Exception as e:
            return ok({
                "content": [{"type": "text", "text": json.dumps({"ok": False, "error": str(e)})}],
                "isError": True,
            })
    if method == "resources/list":
        return ok({"resources": RESOURCES_SPEC})
    if method == "resources/read":
        uri = params.get("uri")
        if uri == "vesper://llms.txt":
            text = _http_get_text("/llms.txt")
            mime = "text/markdown"
        elif uri == "vesper://pricing.md":
            text = _http_get_text("/pricing.md")
            mime = "text/markdown"
        elif uri == "vesper://live-metrics.json":
            text = _http_get_text("/static/data/vesper-live-metrics.json")
            mime = "application/json"
        else:
            return err(-32602, f"Unknown resource URI: {uri}")
        return ok({"contents": [{"uri": uri, "mimeType": mime, "text": text}]})

    if req_id is None:
        return None
    return err(-32601, f"Method not found: {method}")


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as e:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {e}"}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
