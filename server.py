#!/usr/bin/env python3
"""Vesper by SypherScore - Official Read-Only MCP Server (Zero External Dependencies).

Implements the Model Context Protocol (MCP) JSON-RPC 2.0 over stdio using Python
standard library only (Python 3.9+). Exposes public, unauthenticated, read-only
Perp DEX analytics, live funding spreads, QFEX $170M execution benchmarks, CPM
calculators, and non-custodial mode recommendations from https://sypherscore.com.

Never handles private keys, wallet signatures, or user trading accounts.
"""
import json
import math
import re
import socket
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
from typing import Any, Dict, List, Optional

SERVER_NAME = "vesper-sypherscore-mcp"
SERVER_VERSION = "1.6.0"
PROTOCOL_VERSION = "2024-11-05"
BASE_URL = "https://sypherscore.com"
USER_AGENT = f"{SERVER_NAME}/{SERVER_VERSION} (+https://sypherscore.com/mcp)"
IMPERIAL_CALCULATOR = f"{BASE_URL}/imperial-season-1-airdrop-calculator"
DEPOSIT_SIMULATOR = f"{BASE_URL}/perp-dex-deposit-simulator"
POINTS_CALCULATOR = f"{BASE_URL}/perp-dex-points-value"
SCANNER_PATH = "/api/public/stock-perps-scanner"

SEASON_1 = {
    "announced": "2026-12-25", "supply_pct": 16,
    "points_cap": 1_000_000, "minted_points": 675_000, "remaining_points": 325_000,
    "cut_date": "2027-01-03", "cut_pct": 25, "weekly_before": 20_000, "weekly_after": 15_000,
    "season_end": "2027-05-15", "expected_airdrop": "2027-06-15",
    "fee_bps": 1, "maelstrom_threshold_usd": 25_000,
}
# The HTTP catalog also exposes the announcement under these field names.
IMPERIAL_METADATA = {
    "calculator_url": IMPERIAL_CALCULATOR,
    "season_1": {
        **SEASON_1,
        "points_total": SEASON_1["points_cap"], "s1_supply_pct": SEASON_1["supply_pct"],
        "minted_at_announcement": SEASON_1["minted_points"],
        "remaining_at_announcement": SEASON_1["remaining_points"],
        "weekly_points_before": SEASON_1["weekly_before"], "weekly_points_after": SEASON_1["weekly_after"],
        "cut_week": SEASON_1["cut_date"], "lock_and_roll_to_s2": SEASON_1["season_end"],
        "approx_airdrop_date": SEASON_1["expected_airdrop"],
        "value_model": "0.16 * FDV / 1000000 per point. No guaranteed value.",
    },
}
LEGATUS_THRESHOLDS = (250_000, 500_000, 1_000_000, 2_000_000, 3_000_000, 5_000_000, 7_500_000, 10_000_000)
IMPERIAL_INPUTS = {
    "deposit_usd": {"type": "number", "default": 1000, "exclusiveMinimum": 0, "maximum": 1_000_000_000},
    "leverage": {"type": "number", "default": 10, "minimum": 1, "maximum": 1000},
    "daily_rounds": {"type": "integer", "default": 20, "minimum": 0, "maximum": 100_000,
                     "description": "Completed round trips per day. Each has two sides."},
    "oi_share": {"type": "number", "default": 0.25, "minimum": 0, "maximum": 1,
                 "description": "Fraction of leveraged capital held as average open interest."},
    "existing_points": {"type": "number", "default": 0, "minimum": 0, "maximum": SEASON_1["points_cap"]},
    "weekly_points": {"type": "number", "default": 0, "minimum": 0, "maximum": SEASON_1["weekly_before"],
                      "description": "Your estimated weekly points before the cut. No automatic volume conversion."},
    "fdv_usd": {"type": "number", "default": 250_000_000, "exclusiveMinimum": 0, "maximum": 2_000_000_000},
}

MODES_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "popdex_cup",
        "name": "PopDEX Trading Cup Auto-Pilot (Official Partner)",
        "venues": ["popdex"],
        "type": "taker_cup_autopilot",
        "min_start_usd": 15,
        "subscription_usd_mo": 0,
        "summary": "Dec 14, 2026 to Jan 11, 2027. Up to $124K across 6 Cup pools plus $300K+ weekly MegaPop. Start from $15 USDT with no gas. Eligible taker volume counts for the Cup. One MegaPop ticket per $30K of eligible weekly volume. Personal API scripts are excluded. Code SYPHER gives 20% off PopDEX fees.",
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
        "summary": "Vesper AXIS trades 18 stock, index and metal pairs across Hyperliquid HIP-3 and Lighter RH. Start from $50 ($25 USDC + $25 USDG). No performance or withdrawal fees. Lighter Standard taker fee is 0%. The HL builder fee is 0.2 bp. Traders keep all venue points.",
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
        "summary": "QFEX Tier 5 Fast-Track estimates $104 for SNDK-USD at 30% taker vs $1,030 for paid US500-USD maker fills to reach $2M effective in 30 days. Dec 28 execution estimates exclude funding and rewards. Vesper charges $0 per month and $0 per trade. The 30% discount covers manual web UI trades only.",
        "calculator_url": "https://sypherscore.com/qfex-tier-5-fast-track",
        "guide_url": "https://sypherscore.com/vesper/guide/qfex",
        "cabinet_url": "https://sypherscore.com/vesper/connect?venue=qfex",
    },
    {
        "id": "imperial_solana",
        "name": "Vesper Imperial V2 (Solana Hedged Pairs & Legatus)",
        "venues": ["imperial", "solana"],
        "type": "single_account_delta_neutral",
        "min_start_usd": 25,
        "subscription_usd_mo": 0,
        "summary": "Imperial V2 on Solana defaults to $25 margin at 20x ($34.25 USDC). Hedge correlated pairs in up to four slots at 1 bp per fill. You can switch Legatus on during a session. Maelstrom starts at $25K daily volume. Season 1 allocates 16% of supply to 1M points.",
        **IMPERIAL_METADATA,
        "guide_url": "https://sypherscore.com/vesper/guide/imperial",
        "cabinet_url": "https://sypherscore.com/vesper/connect?venue=imperial",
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
        "cabinet_url": "https://sypherscore.com/vesper/connect",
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
        "cabinet_url": "https://sypherscore.com/vesper/connect",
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
        "cabinet_url": "https://sypherscore.com/vesper/connect",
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
        "cabinet_url": "https://sypherscore.com/vesper/connect",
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
        "cabinet_url": "https://sypherscore.com/vesper/connect",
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
        "cabinet_url": "https://sypherscore.com/vesper/connect?venue=entropy",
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
        "cabinet_url": "https://sypherscore.com/vesper/connect?venue=arcus",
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
        "cabinet_url": "https://sypherscore.com/vesper/connect",
    },
]


QFEX_REFERRAL_NOTE = (
    "The 30% fee discount at https://qfex.com/@Vesper applies only to manual QFEX web UI trades, "
    "not automated API bot trades."
)


def tool_estimate_qfex_tier_climb(args: Dict[str, Any]) -> Dict[str, Any]:
    """Offline Tier 5 scenarios. Round monetary outputs only after computing costs."""
    def number(key, default):
        value = args.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            raise ValueError(f"{key} must be a number")
        try:
            value = float(value)
        except OverflowError:
            raise ValueError(f"{key} is out of range") from None
        if not math.isfinite(value):
            raise ValueError(f"{key} must be finite")
        return value

    target = 2_000_000
    supplied = number("current_effective_volume_usd", 0)
    reached = supplied >= target
    # Keep the reported Tier 5 input below the threshold, without charging
    # another cent of volume to an account that has already reached Tier 4.
    current = target - 0.01 if reached else max(0.0, supplied)
    remaining = 0.0 if reached else target - current
    share = number("taker_share", 0.30)
    if not 0.05 <= share <= 1:
        raise ValueError("taker_share must be between 0.05 and 1")
    deposit = number("deposit_usd", 0) if "deposit_usd" in args else None
    if deposit is not None and deposit <= 0:
        raise ValueError("deposit_usd must be positive")

    turns_per_day = 100

    def route(symbol, weight, taker, maker_bps, taker_bps, execution):
        paid_maker = 1 - taker if maker_bps else 0
        paid_taker = taker if taker_bps else 0
        credit = weight * (paid_taker + 0.20 * paid_maker)
        raw = remaining / credit
        fees = 100 * (paid_taker * taker_bps + paid_maker * maker_bps)
        cost = raw * (fees + execution) / 1_000_000
        row = {
            "symbol": symbol, "weight": weight, "effective_multiplier": round(credit, 10),
            "maker_fee_bps": maker_bps, "taker_fee_bps": taker_bps,
            "raw_volume_usd": round(raw, 2), "paid_taker_usd": round(raw * paid_taker, 2),
            "paid_maker_usd": round(raw * paid_maker, 2),
            "execution_cpm_usd": execution, "fee_cpm_usd": round(fees, 2),
            "total_cpm_usd": round(execution + fees, 2), "total_cost_usd": round(cost, 2),
        }
        if deposit is not None:
            turns = raw / deposit
            if not math.isfinite(turns):
                raise ValueError("deposit_usd is too small to model turnover")
            row.update(required_turns=round(turns, 6), required_turns_per_day_30d=round(turns / 30, 6),
                       estimated_days=round(turns / turns_per_day, 6), within_30_days=turns <= 30 * turns_per_day)
        return row, cost

    sndk, stock_cost = route("SNDK-USD", 5, share, 0, 1.5, 33)
    us500, index_cost = route("US500-USD", 2, 0, 2, 5, 6)
    result = {
        "target_tier": 4, "window_days": 30, "target_effective_volume_usd": target,
        "current_effective_volume_usd": current, "volume_clamped": current != supplied,
        "tier_already_reached": reached,
        "remaining_effective_volume_usd": round(remaining, 8), "taker_share": share,
        "formula": "weight * (paid_taker + 0.20 * paid_maker). Zero-fee fills earn no credit.",
        "sndk": sndk, "us500": us500,
        "savings_usd": round(index_cost - stock_cost, 2),
        "savings_pct": round(100 * (1 - stock_cost / index_cost), 2) if index_cost else 0,
        "assumptions": "SNDK-USD uses the QFEX 0% maker / 1.5 bps taker deposit promo rate "
                       "(standard Tier 5 stock fee is 5/10 bps per docs.qfex.com/qfex/fees, "
                       "which raises the 30% taker scenario to ~$620.91). "
                       "US500 assumes paid Tier 5 maker fills at 2 bps. Check your actual QFEX account fees. "
                       "Dec 28, 2026 execution estimates exclude funding and rewards. "
                       "Existing credit may expire as the 30 UTC dates roll.",
        "referral_note": QFEX_REFERRAL_NOTE,
        "calculator_url": "https://sypherscore.com/qfex-tier-5-fast-track",
        "localized_urls": {lang: f"https://sypherscore.com/{lang}/qfex-tier-5-fast-track"
                           for lang in ("ko", "zh", "ja")},
        "cabinet_url": "https://sypherscore.com/vesper/connect",
    }
    if deposit is not None:
        result.update(deposit_usd=deposit, assumed_turns_per_day=turns_per_day,
                      turnover_note="One turn is raw volume equal to the deposit. Days are illustrative. "
                                    "A pace taking over 30 days cannot reach the target before credit expires.")
    return result


def _today_utc() -> date:
    return datetime.now(timezone.utc).date()


def _decimal_json(value: Any) -> str:
    """Keep JSON number tokens exact without routing Decimal through binary floats."""
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("Non-finite number")
        return format(value, "f")
    if isinstance(value, dict):
        return "{" + ", ".join(json.dumps(k) + ": " + _decimal_json(v) for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_decimal_json(v) for v in value) + "]"
    return json.dumps(value, allow_nan=False)


def _number(key: str, value: Any, spec: Dict[str, Any]) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"{key} must be a number")
    n = Decimal(str(value))
    if not n.is_finite():
        raise ValueError(f"{key} must be finite")
    if spec["type"] == "integer" and n != n.to_integral_value():
        raise ValueError(f"{key} must be an integer")
    if "exclusiveMinimum" in spec and n <= spec["exclusiveMinimum"]:
        raise ValueError(f"{key} must be greater than {spec['exclusiveMinimum']}")
    if "minimum" in spec and n < Decimal(str(spec["minimum"])):
        raise ValueError(f"{key} must be at least {spec['minimum']}")
    if "maximum" in spec and n > spec["maximum"]:
        raise ValueError(f"{key} must be at most {spec['maximum']}")
    return n if n else Decimal(0)


def tool_model_imperial_season_1(args: Dict[str, Any]) -> Dict[str, Any]:
    if args.keys() - IMPERIAL_INPUTS.keys():
        raise ValueError("Unknown Imperial model input")
    inputs = {}
    for key, spec in IMPERIAL_INPUTS.items():
        n = _number(key, args.get(key, spec["default"]), spec)
        if n.as_tuple().exponent < -18:
            raise ValueError(f"{key} accepts at most 18 decimal places")
        inputs[key] = n

    s = SEASON_1
    today = max(_today_utc(), date.fromisoformat(s["announced"]))
    days = max(0, (date.fromisoformat(s["season_end"]) - today).days)
    pre = max(0, (date.fromisoformat(s["cut_date"]) - today).days)
    with localcontext() as ctx:
        # Three factors with up to 18 fractional places, then up to 100,000 round trips.
        ctx.prec = 96
        oi = inputs["deposit_usd"] * inputs["leverage"] * inputs["oi_share"]
        volume = 2 * oi * inputs["daily_rounds"]
        effective = min(volume, oi * Decimal("35.7"))
        tier = sum(effective >= threshold for threshold in LEGATUS_THRESHOLDS)
        fee = volume * s["fee_bps"] / 10_000
        unit = Decimal(s["supply_pct"]) / 100 / s["points_cap"]
        point_value = inputs["fdv_usd"] * unit

        # Only the user's estimate earns points. Prorated sevenths can recur.
        after = inputs["weekly_points"] * s["weekly_after"] / s["weekly_before"]
        earned = (inputs["weekly_points"] * pre + after * (days - pre)) / 7
        earned = min(earned.quantize(Decimal("1e-18")), s["remaining_points"],
                     s["points_cap"] - inputs["existing_points"])
        total = inputs["existing_points"] + earned
        return {
            "inputs": inputs, **s,
            "point_value_usd": point_value,
            "sensitivity_table": [
                {"fdv_usd": fdv, "point_value_usd": unit * fdv}
                for fdv in (100_000_000, 250_000_000, 500_000_000, 1_000_000_000)
            ],
            "avg_oi": oi, "daily_volume": volume, "effective_daily_volume": effective,
            "legatus_tier": f"L{tier}", "maelstrom_eligible": volume >= s["maelstrom_threshold_usd"],
            "daily_fee_usd": fee, "as_of": today.isoformat(), "days_to_lock": days,
            "weekly_points_after_cut": after, "projected_new_points": earned,
            "projected_total_points": total, "projected_value_usd": total * point_value,
            "projected_fees_usd": fee * days,
            "calculator_url": IMPERIAL_CALCULATOR,
            "disclaimer": "FDV sensitivity is illustrative arithmetic. Point value, eligibility and airdrop timing are not guaranteed.",
        }


def _http_get_text(path: str, timeout: float = 12.0) -> str:
    url = path if path.startswith("http") else f"{BASE_URL}{path}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/plain"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _reject_constant(_value: str) -> None:
    raise ValueError("Invalid JSON number")


def _http_get_json(path: str, timeout: float = 12.0) -> Any:
    return json.loads(_http_get_text(path, timeout=timeout), parse_constant=_reject_constant)


def _http_post_mcp_tool(tool_name: str, args: Dict[str, Any], timeout: float = 15.0) -> Dict[str, Any]:
    body = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": args},
    }, default=float, allow_nan=False).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}/api/mcp",
        data=body,
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        rpc = json.loads(resp.read().decode("utf-8", errors="replace"), parse_constant=_reject_constant)
    if not isinstance(rpc, dict):
        raise ValueError("Invalid remote MCP response")
    if "error" in rpc:
        raise ValueError(rpc["error"].get("message") or "Remote MCP error")
    res = rpc.get("result") or {}
    content = res.get("content") or []
    if not content or not isinstance(content[0], dict) or not isinstance(content[0].get("text"), str):
        raise ValueError("Invalid remote MCP content")
    payload = json.loads(content[0]["text"], parse_constant=_reject_constant)
    if not isinstance(payload, dict):
        raise ValueError("Invalid remote MCP payload")
    if res.get("isError"):
        raise ValueError(payload.get("error") or "Tool returned error")
    return payload


def tool_get_funding_history(args: Dict[str, Any]) -> Dict[str, Any]:
    return _http_post_mcp_tool("get_funding_history", args)


def tool_get_stock_perps_scanner(args: Dict[str, Any]) -> Dict[str, Any]:
    _validate_args("get_stock_perps_scanner", args)
    category = args.get("category", "all").strip().lower()
    symbol = args.get("symbol", "").strip().upper()
    limit = int(args.get("limit", 15))
    # Fetch the complete snapshot so a ticker outside the first page still matches.
    try:
        data = _http_get_json(SCANNER_PATH, timeout=12.0)
    except urllib.error.HTTPError as exc:
        raise ValueError(f"Scanner unavailable (HTTP {exc.code})") from exc
    except OSError as exc:
        if isinstance(getattr(exc, "reason", exc), (socket.timeout, TimeoutError)):
            raise ValueError("Scanner request timed out") from exc
        raise ValueError("Scanner unavailable") from exc
    except ValueError as exc:
        raise ValueError("Invalid scanner response") from exc
    if not isinstance(data, dict):
        raise ValueError("Invalid scanner response")
    markets = data.get("markets")
    if data.get("ok") is False or (markets == [] and data.get("updated_ts") == 0):
        raise ValueError("Scanner temporarily unavailable")
    if not isinstance(markets, list):
        raise ValueError("Invalid scanner markets")

    matches = []
    for row in markets:
        if not isinstance(row, dict) or not isinstance(row.get("symbol"), str):
            raise ValueError("Invalid scanner market")
        kind = str(row.get("category", "")).lower()
        if kind in ("metal", "commodity"):
            kind = "commodity" if category == "commodity" else "metal"
        if category != "all" and category != kind:
            continue
        if symbol and symbol not in row["symbol"].upper() and symbol not in str(row.get("name", "")).upper():
            continue
        matches.append({**row, "category": kind})
    return {
        "source": f"{BASE_URL}/best-stock-perps-trading-bot",
        "api_url": f"{BASE_URL}{SCANNER_PATH}",
        "timestamp": data.get("updated_ts", data.get("timestamp")),
        "updated_ts": data.get("updated_ts"),
        "category": category, "returned": min(len(matches), limit), "total_matched": len(matches),
        "markets": matches[:limit],
        "execution_links": {
            "vesper_axis_hl_lighter_from_50": f"{BASE_URL}/vesper-axis",
            "qfex_desk": f"{BASE_URL}/vesper/qfex",
            "cpm_calculator": POINTS_CALCULATOR,
        },
    }


def tool_check_risex_wallet(args: Dict[str, Any]) -> Dict[str, Any]:
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", args.get("address", "").strip()):
        raise ValueError("Invalid EVM address")
    return _http_post_mcp_tool("check_risex_wallet", args)


def tool_estimate_points_roi(args: Dict[str, Any]) -> Dict[str, Any]:
    out = _http_post_mcp_tool("estimate_points_roi", args)
    if str(out.get("venue") or args.get("venue")).strip().lower() == "imperial_solana":
        out = {**IMPERIAL_METADATA, "interactive_calculator_url": IMPERIAL_CALCULATOR,
               "deposit_simulator_url": DEPOSIT_SIMULATOR, **out}
    return out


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
            "referral_rebate": QFEX_REFERRAL_NOTE,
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

    variable = exch_cpm + builder_cpm + slip_cpm
    overhead = float(args.get("subscription_usd_mo", 0)) + float(args.get("vps_usd_mo", 0))
    drag = overhead * 1_000_000 / monthly_vol
    return {
        "net_fee_bps": round(blended_fee_bps, 4),
        "variable_cpm_usd": round(variable, 2),
        "fixed_cost_drag_cpm_usd": round(drag, 2),
        "all_in_cpm_usd_per_1m": round(variable + drag, 2),
        "monthly_total_cost_usd": round(variable * monthly_vol / 1_000_000 + overhead, 2),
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

    prefer_dn = args.get("prefer_delta_neutral", False)
    matches = []
    for m in MODES_CATALOG:
        score = 5 if prefer_dn and "delta_neutral" in m["type"] else 0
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
        "query": {"venue": venue or "any", "goal": goal or "general", "capital_usd": capital or None,
                  "prefer_delta_neutral": prefer_dn},
        "recommendations": top,
        "connect_cabinet": "https://sypherscore.com/vesper/connect",
        "non_custodial_note": "All Vesper modes trade on the user's own account via trade-only API/session keys with zero withdrawal rights and $0/month subscription.",
    }


def tool_get_live_modes_catalog(_args: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "brand": "Vesper by SypherScore (not affiliated with Vesper Finance)",
        "subscription_usd_mo": 0,
        "connect_cabinet": "https://sypherscore.com/vesper/connect",
        "pricing_md": "https://sypherscore.com/pricing.md",
        "llms_txt": "https://sypherscore.com/llms.txt",
        "modes_count": len(MODES_CATALOG),
        "deposit_simulator_url": DEPOSIT_SIMULATOR,
        "modes": MODES_CATALOG,
    }


READ_ONLY_ANNOTATIONS = {
    "readOnlyHint": True, "destructiveHint": False,
    "idempotentHint": True, "openWorldHint": False,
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
        "description": "Filter the live 24/7 stock, index and metal perpetual snapshot by category and ticker. Includes funding spreads, Ondo quotes and QFEX 7-day CPM where available.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "enum": ["all", "stock", "index", "metal", "commodity"], "default": "all",
                             "description": "Use metal for gold and silver. The legacy commodity alias is also accepted."},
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
        "description": f"Estimate volume, points break-even, scenario ROI and subscription savings for a cost budget. Imperial Season 1 allocates 16% to 1M points. Model FDV separately at {IMPERIAL_CALCULATOR}",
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
                "monthly_volume_usd": {"type": "number", "default": 1000000, "exclusiveMinimum": 0, "description": "Expected monthly notional volume in USD."},
                "maker_fee_bps": {"type": "number", "default": 0.0},
                "taker_fee_bps": {"type": "number", "default": 2.0},
                "maker_share": {"type": "number", "default": 0.85, "description": "Fraction of volume filled as maker (0.0 to 1.0)."},
                "fee_rebate_pct": {"type": "number", "default": 0.0, "description": "Applicable fee rebate fraction. Exclude manual-only discounts for bots."},
                "adverse_selection_bps": {"type": "number", "default": 0.40},
                "builder_fee_bps": {"type": "number", "default": 0.0},
                "subscription_usd_mo": {"type": "number", "default": 0, "minimum": 0, "maximum": 100000},
                "vps_usd_mo": {"type": "number", "default": 0, "minimum": 0, "maximum": 100000},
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
                "capital_usd": {"type": "number", "minimum": 0, "description": "Optional starting capital in USD."},
                "prefer_delta_neutral": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "get_live_modes_catalog",
        "description": "Return Vesper modes, fees, rebates, guides, Imperial Season 1 allocation, emission cut and calculator links.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "estimate_qfex_tier_climb",
        "title": "QFEX Tier 5 Fast-Track",
        "description": "Estimate Tier 5 to Tier 4 volume and costs for SNDK-USD vs paid US500-USD maker fills over 30 UTC dates. No orders or account access.",
        "annotations": READ_ONLY_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "properties": {
                "current_effective_volume_usd": {
                    "type": "number", "default": 0, "minimum": 0, "exclusiveMaximum": 2000000,
                    "description": "Credited 30-day USD volume. Negative inputs count as zero. At Tier 4 the Tier 5 input caps at $1,999,999.99 and remaining volume is zero.",
                },
                "taker_share": {"type": "number", "default": 0.30, "minimum": 0.05, "maximum": 1.0,
                                "description": "Fraction of SNDK-USD volume filled as taker."},
                "deposit_usd": {"type": "number", "exclusiveMinimum": 0,
                                "description": "Optional deposit for turnover and time scenarios."},
            },
            "additionalProperties": False,
        },
    },
]

for tool in TOOLS_SPEC:
    tool["annotations"] = READ_ONLY_ANNOTATIONS
    tool["inputSchema"]["additionalProperties"] = False

TOOL_SCHEMAS = {t["name"]: t["inputSchema"] for t in TOOLS_SPEC}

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
    "estimate_qfex_tier_climb": tool_estimate_qfex_tier_climb,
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
        "description": "Structured public metrics across Vesper venues (AXIS 18 pairs, QFEX, PopDEX Cup, Imperial V2 Legatus, Ondo LUMEN, Arcus, TxFlow v3.1, RISEx, Entropy).",
        "mimeType": "application/json",
    },
]


def _validate_args(name: str, args: Dict[str, Any]) -> None:
    schema = TOOL_SCHEMAS[name]
    for key in schema.get("required", []):
        if key not in args or not args[key]:
            raise ValueError(f"{key} is required")
    for key, value in args.items():
        spec = schema["properties"][key]
        if spec["type"] in ("number", "integer"):
            _number(key, value, spec)
        elif spec["type"] == "boolean" and not isinstance(value, bool):
            raise ValueError(f"{key} must be a boolean")
        elif spec["type"] == "string":
            if not isinstance(value, str):
                raise ValueError(f"{key} must be a string")
            if "enum" in spec and value.strip().lower() not in spec["enum"]:
                raise ValueError(f"{key} must be one of {', '.join(spec['enum'])}")


def handle_request(req: Any) -> Optional[Dict[str, Any]]:
    req_id = req.get("id") if isinstance(req, dict) else None

    def ok(result: Any) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def err(code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    if isinstance(req_id, bool) or not isinstance(req_id, (str, int, type(None))):
        req_id = None
        return err(-32600, "Invalid request id")
    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0":
        return err(-32600, "Invalid Request")
    method = req.get("method")
    if not isinstance(method, str):
        return err(-32600, "Invalid method")
    if "id" not in req or method.startswith("notifications/"):
        return None
    params = req.get("params", {})
    if not isinstance(params, dict):
        return err(-32602, "params must be an object")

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
        arguments = params.get("arguments", {})
        if not isinstance(name, str) or not isinstance(arguments, dict):
            return err(-32602, "Expected a tool name and an arguments object")
        # Keep the v1.5 stdio-only model callable by existing clients.
        if name == "model_imperial_season_1":
            handler, properties = tool_model_imperial_season_1, IMPERIAL_INPUTS
        else:
            handler = TOOL_HANDLERS.get(name)
            properties = TOOL_SCHEMAS.get(name, {}).get("properties", {})
        if not handler:
            return err(-32602, f"Unknown tool: {name}")
        if arguments.keys() - properties.keys():
            return err(-32602, f"Unknown argument for {name}")
        try:
            if name not in ("model_imperial_season_1", "get_stock_perps_scanner", "estimate_qfex_tier_climb"):
                _validate_args(name, arguments)
            payload = handler(arguments)
            body = (_decimal_json(payload) if name == "model_imperial_season_1"
                    else json.dumps(payload, indent=2, allow_nan=False))
            return ok({
                "content": [{"type": "text", "text": body}],
                "isError": False,
            })
        except json.JSONDecodeError:
            message = "Invalid JSON response from upstream"
        except ValueError as exc:
            message = str(exc)
        except Exception:
            message = "Data temporarily unavailable"
        return ok({
            "content": [{"type": "text", "text": json.dumps({"ok": False, "error": message})}],
            "isError": True,
        })
    if method == "resources/list":
        return ok({"resources": RESOURCES_SPEC})
    if method == "resources/read":
        uri = params.get("uri")
        try:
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
        except OSError:
            return err(-32603, "Resource temporarily unavailable")
        return ok({"contents": [{"uri": uri, "mimeType": mime, "text": text}]})

    return err(-32601, f"Method not found: {method}")


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line, parse_float=Decimal, parse_constant=_reject_constant)
        except (ValueError, InvalidOperation, RecursionError) as e:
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
