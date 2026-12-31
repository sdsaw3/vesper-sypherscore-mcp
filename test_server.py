"""Offline regression and wire tests for the stdio server."""
import io
import json
import re
import subprocess
import sys
import unittest
import urllib.error
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest import mock

import server


ROOT = Path(__file__).resolve().parent
MODEL = "model_imperial_season_1"
SCANNER = "get_stock_perps_scanner"
TOOLS = [
    "get_qfex_benchmark", "get_funding_opportunities", "get_funding_history",
    SCANNER, "check_risex_wallet", "estimate_points_roi", "calculate_perp_dex_cpm",
    "recommend_vesper_mode", "get_live_modes_catalog", "estimate_qfex_tier_climb",
]
CALC = "https://sypherscore.com/imperial-season-1-airdrop-calculator"
SIM = "https://sypherscore.com/perp-dex-deposit-simulator"


def request(method, params=None, request_id=1):
    return {"jsonrpc": "2.0", "id": request_id, "method": method,
            "params": {} if params is None else params}


def call(name, **args):
    return request("tools/call", {"name": name, "arguments": args})


def stdio(lines):
    proc = subprocess.run(
        [sys.executable, str(ROOT / "server.py")],
        input="\n".join(lines) + "\n", capture_output=True, text=True, check=True, timeout=10,
    )
    return [json.loads(line) for line in proc.stdout.splitlines()]


def response(obj):
    return io.BytesIO(json.dumps(obj).encode())


def remote_result(body, is_error=False):
    return response({"jsonrpc": "2.0", "id": 1, "result": {
        "isError": is_error, "content": [{"type": "text", "text": json.dumps(body)}],
    }})


class OfflineCase(unittest.TestCase):
    def setUp(self):
        patch = mock.patch("urllib.request.urlopen", side_effect=AssertionError("unexpected network"))
        self.http = patch.start()
        self.addCleanup(patch.stop)

    def invoke(self, name, *, error=False, **args):
        reply = server.handle_request(call(name, **args))
        self.assertIn("result", reply, reply.get("error"))
        result = reply["result"]
        self.assertEqual(result["isError"], error, result)
        self.assertEqual(result["content"][0]["type"], "text")
        body = json.loads(result["content"][0]["text"], parse_float=Decimal)
        if error:
            self.assertFalse(body["ok"])
            self.assertTrue(body["error"])
        return body


class TestImperial(OfflineCase):
    def test_snapshot_and_default_day(self):
        body = self.invoke(MODEL)
        expected = {
            "announced": "2026-12-25", "supply_pct": 16, "points_cap": 1_000_000,
            "minted_points": 675_000, "remaining_points": 325_000,
            "cut_date": "2027-01-03", "cut_pct": 25, "weekly_before": 20_000,
            "weekly_after": 15_000, "season_end": "2027-05-15",
            "expected_airdrop": "2027-06-15", "point_value_usd": 40,
            "avg_oi": 2500, "daily_volume": 100_000, "effective_daily_volume": 89_250,
            "legatus_tier": "L0", "maelstrom_eligible": True, "daily_fee_usd": 10,
            "calculator_url": CALC, "projected_total_points": 0,
        }
        self.assertEqual({key: body[key] for key in expected}, expected)
        self.assertEqual(body["inputs"], {
            "deposit_usd": 1000, "leverage": 10, "daily_rounds": 20,
            "oi_share": Decimal("0.25"), "existing_points": 0, "weekly_points": 0,
            "fdv_usd": 250_000_000,
        })
        self.assertRegex(body["disclaimer"], r"FDV.*illustrative.*not guaranteed")
        self.http.assert_not_called()

    def test_fdv_presets_and_table(self):
        presets = [(100, 16), (250, 40), (500, 80), (1000, 160)]
        for millions, value in presets:
            with self.subTest(fdv=millions):
                result = self.invoke(MODEL, fdv_usd=millions * 1_000_000, existing_points=2.5)
                self.assertEqual(result["point_value_usd"], value)
                self.assertEqual(result["projected_value_usd"], value * 2.5)
                self.assertEqual([(r["fdv_usd"], r["point_value_usd"])
                                  for r in result["sensitivity_table"]],
                                 [(m * 1_000_000, v) for m, v in presets])

    def test_decimal_precision_across_stdio(self):
        # Both values would round to an integer with the default json.loads float parser.
        line = json.dumps(call(MODEL, deposit_usd=123, leverage=1, oi_share=1,
                               daily_rounds=1, fdv_usd=456))
        line = line.replace("123", "12499.999999999999999").replace("456", "250000000.000000001")
        reply, = stdio([line])
        self.assertIn("result", reply)
        out = json.loads(reply["result"]["content"][0]["text"], parse_float=Decimal)
        self.assertEqual(out["point_value_usd"], Decimal("40.00000000000000016"))
        self.assertEqual(out["daily_fee_usd"], Decimal("2.4999999999999999998"))
        self.assertFalse(out["maelstrom_eligible"])

    def test_raw_volume_vs_held_volume(self):
        for rounds, raw, effective in [(0, 0, 0), (17, 34_000, 34_000),
                                       (18, 36_000, 35_700), (100, 200_000, 35_700)]:
            out = self.invoke(MODEL, deposit_usd=1000, leverage=2, oi_share=0.5,
                              daily_rounds=rounds)
            self.assertEqual((out["daily_volume"], out["effective_daily_volume"]), (raw, effective))
            self.assertEqual(out["daily_fee_usd"], Decimal(raw) / 10000)
        for deposit, eligible in [(124.99, False), (125, True)]:
            out = self.invoke(MODEL, deposit_usd=deposit, leverage=1, oi_share=1, daily_rounds=100)
            self.assertLess(out["effective_daily_volume"], 25_000)
            self.assertIs(out["maelstrom_eligible"], eligible)

    def test_legatus_thresholds_inclusive(self):
        for level, threshold in enumerate((250_000, 500_000, 1_000_000, 2_000_000,
                                           3_000_000, 5_000_000, 7_500_000, 10_000_000), 1):
            for gap in (1, 0):
                with self.subTest(level=level, gap=gap):
                    out = self.invoke(MODEL, deposit_usd=(threshold - gap) / 2,
                                      leverage=1, oi_share=1, daily_rounds=1)
                    self.assertEqual(out["legatus_tier"], f"L{level - gap}")
        held = self.invoke(MODEL, deposit_usd=7000, leverage=1, oi_share=1, daily_rounds=100)
        self.assertEqual(held["legatus_tier"], "L0")  # 249,900 credited, 1.4M traded

    def test_cut_and_lock_use_utc_days_and_only_user_points(self):
        for today, pre, days in [(date(2026, 12, 25), 9, 141), (date(2027, 1, 3), 0, 132),
                                 (date(2027, 5, 14), 0, 1), (date(2027, 5, 15), 0, 0),
                                 (date(2027, 6, 15), 0, 0)]:
            with self.subTest(today=today), mock.patch.object(server, "_today_utc", return_value=today):
                out = self.invoke(MODEL, existing_points=10, weekly_points=28)
                self.assertEqual(out["days_to_lock"], days)
                self.assertEqual(out["weekly_points_after_cut"], 21)
                self.assertEqual(out["projected_total_points"], 10 + 4 * pre + 3 * (days - pre))
                self.assertEqual(out["projected_fees_usd"], 10 * days)
                self.assertEqual(self.invoke(MODEL, daily_rounds=100_000)["projected_new_points"], 0)

    def test_projection_caps(self):
        with mock.patch.object(server, "_today_utc", return_value=date(2026, 12, 25)):
            out = self.invoke(MODEL, weekly_points=20_000, existing_points=999_999)
            self.assertEqual(out["projected_total_points"], 1_000_000)
            self.assertEqual(out["projected_new_points"], 1)
            self.assertLessEqual(self.invoke(MODEL, weekly_points=20_000)["projected_new_points"], 325_000)

    def test_valid_bounds(self):
        out = self.invoke(MODEL, deposit_usd=1_000_000_000, leverage=1000, daily_rounds=100_000,
                          oi_share=1, existing_points=1_000_000, weekly_points=20_000,
                          fdv_usd=2_000_000_000)
        self.assertEqual(out["projected_total_points"], 1_000_000)
        self.assertEqual(out["legatus_tier"], "L8")
        self.assertEqual(out["daily_volume"], 200_000_000_000_000_000)
        self.assertEqual(self.invoke(MODEL, oi_share=0)["daily_fee_usd"], 0)

    def test_reject_out_of_range_wrong_types_and_non_finite(self):
        invalid = {
            "deposit_usd": [0, -1, 1_000_000_001], "leverage": [0, 0.9, 1001],
            "daily_rounds": [-1, 0.5, 100_001], "oi_share": [-0.1, 1.01],
            "existing_points": [-1, 1_000_001], "weekly_points": [-1, 20_001],
            "fdv_usd": [0, -1, 2_000_000_001],
        }
        for field, values in invalid.items():
            for value in values + [None, True, False, [], {}, "100", "NaN", "Infinity",
                                   float("nan"), float("inf"), float("-inf"), Decimal("1e-5000")]:
                with self.subTest(field=field, value=value):
                    out = self.invoke(MODEL, error=True, **{field: value})
                    self.assertIn(field, out["error"])
                    self.assertNotRegex(out["error"], r"NaN|Infinity")
        self.http.assert_not_called()


class TestScanner(OfflineCase):
    def setUp(self):
        super().setUp()
        self.rows = [
            {"category": "stock", "symbol": "NVDA", "name": "NVIDIA Perp", "best_long": None},
            {"category": "index", "symbol": "US500", "qfex_live_7d": {"cpm": 32}},
            {"category": "metal", "symbol": "XAU", "name": "Gold Perp"},
            {"category": "metal", "symbol": "XAG", "name": "Silver Perp"},
        ]
        self.snapshot = {"ok": True, "updated_ts": 1234, "markets": self.rows}
        self.http.side_effect = lambda *a, **k: response(self.snapshot)

    def test_public_get_and_combined_filters_before_limit(self):
        body = self.invoke(SCANNER, category="metal", symbol=" xag ", limit=1)
        self.assertEqual(body["markets"], [self.rows[3]])
        self.assertEqual(body["timestamp"], 1234)
        self.assertEqual((body["returned"], body["total_matched"]), (1, 1))
        self.assertIn("cpm_calculator", body["execution_links"])
        req = self.http.call_args.args[0]
        self.assertEqual(req.full_url, "https://sypherscore.com/api/public/stock-perps-scanner")
        self.assertEqual(req.get_method(), "GET")
        self.assertTrue(0 < self.http.call_args.kwargs["timeout"] <= 15)

    def test_categories_partial_search_legacy_alias_and_no_matches(self):
        self.assertEqual(self.invoke(SCANNER, category="stock", symbol="nvidia")["markets"], self.rows[:1])
        self.assertEqual(self.invoke(SCANNER, category="index")["markets"], self.rows[1:2])
        self.assertEqual(self.invoke(SCANNER, category="metal", symbol="xa")["returned"], 2)
        old = self.invoke(SCANNER, category="commodity", limit=1)
        self.assertEqual((old["category"], old["total_matched"], old["returned"]), ("commodity", 2, 1))
        self.assertEqual(old["markets"][0]["category"], "commodity")
        self.assertEqual(self.invoke(SCANNER, symbol="NVDA", category="metal")["markets"], [])

    def test_oil_is_a_commodity_and_never_a_metal(self):
        oil = [{"symbol": sym, "category": "commodity"} for sym in ("WTI", "BRENTOIL", "CL", "OIL")]
        self.rows.extend(oil)
        self.assertEqual(self.invoke(SCANNER, category="metal")["returned"], 2)
        self.assertEqual(self.invoke(SCANNER, category="commodity")["returned"], 6)
        self.assertEqual(self.invoke(SCANNER, symbol="brent")["markets"], oil[1:2])
        self.assertEqual(self.invoke(SCANNER, symbol="WTI")["markets"], oil[:1])

    def test_default_and_limit_cover_all_23(self):
        self.snapshot["markets"] = [{"category": "stock", "symbol": f"S{n}"} for n in range(23)]
        self.assertEqual(self.invoke(SCANNER)["returned"], 15)
        self.assertEqual(self.invoke(SCANNER, category="all", limit=30)["returned"], 23)
        self.assertEqual(self.invoke(SCANNER, symbol="S22")["returned"], 1)

    def test_bad_arguments_do_not_make_requests(self):
        for args in ({"category": "bond"}, {"symbol": []}, {"limit": 0}, {"limit": 31},
                     {"limit": True}, {"limit": 1.5}):
            with self.subTest(args=args):
                self.invoke(SCANNER, error=True, **args)
        self.http.assert_not_called()

    def test_network_and_service_errors(self):
        cases = [
            (TimeoutError(), "timed out"),
            (urllib.error.URLError(TimeoutError()), "timed out"),
            (urllib.error.URLError("failure"), "unavailable"),
            (urllib.error.HTTPError("url", 503, "down", {}, None), "503"),
            (io.BytesIO(b"<html>"), "invalid"),
            (response({"ok": False}), "unavailable"),
            (response({"markets": {}}), "invalid"),
            (response({"markets": [None]}), "invalid"),
            (response({"markets": [], "updated_ts": 0}), "unavailable"),
        ]
        for reply, message in cases:
            with self.subTest(message=message):
                self.http.side_effect = [reply]
                self.assertIn(message, self.invoke(SCANNER, error=True)["error"].lower())


class TestMarketTools(OfflineCase):
    def test_qfex_live_filter_and_dataset_toggle(self):
        live = {"t": 12, "markets": [{"sym": "US500"}, {"sym": "GOLD"}]}
        dataset = {"window": "10d", "totals": {"rounds": 206974}, "markets": live["markets"]}
        self.http.side_effect = [response(live), response(dataset), response(live)]
        qfex = self.invoke("get_qfex_benchmark", symbol=" gold ")
        self.assertEqual(qfex["live_7d_rolling"], {"days": 7, "updated_ts": 12, "markets": [{"sym": "GOLD"}]})
        self.assertEqual(qfex["verified_10d_dataset_dec2026"]["totals"], dataset["totals"])
        self.assertIn("referral_link", qfex["referral_and_pool"])
        short = self.invoke("get_qfex_benchmark", include_10d_dataset=False)
        self.assertNotIn("verified_10d_dataset_dec2026", short)
        self.assertEqual([c.args[0].selector for c in self.http.call_args_list],
                         ["/static/qfex_public.json", "/data/qfex-benchmark-dec2026.json",
                          "/static/qfex_public.json"])

    def test_funding_list_and_dex_filter(self):
        data = {"dex_exchanges": ["hyperliquid", "lighter", "risex"], "cex_exchanges": ["bybit"],
                "spreads": [
                    {"symbol": "BTC", "long_exchange": "bybit", "short_exchange": "hyperliquid", "apr": 99},
                    {"symbol": "SPY", "long_exchange": "risex", "short_exchange": "lighter", "apr": 42.5},
                ]}
        self.http.side_effect = [response(data)]
        result = self.invoke("get_funding_opportunities", mode="dex", limit=30)
        self.assertEqual(result["opportunities"], data["spreads"][1:])
        self.assertEqual(self.http.call_args.args[0].selector, "/api/funding")

    def test_funding_dict_sort_limit_and_symbol(self):
        data = {"spreads": {"eth": {"spread": 2}, "BTC": {"spread": 5, "min_exchange": "BYBIT"},
                            "invalid": None}}
        self.http.side_effect = [response(data), response(data)]
        top = self.invoke("get_funding_opportunities", mode="all", limit=1)
        self.assertEqual(top["returned"], 1)
        self.assertEqual(top["opportunities"][0]["long_exchange"], "bybit")
        filtered = self.invoke("get_funding_opportunities", mode="all", symbol="et")
        self.assertEqual(filtered["opportunities"][0]["symbol"], "ETH")

    def test_history_wallet_and_roi_proxy_preserve_contract(self):
        examples = [
            ("get_funding_history", {"symbol": "BTC", "days": 1}, {"spread_stats": {"avg_apr_pct": 18.5}}),
            ("get_funding_history", {"symbol": "ETH", "days": 30, "include_daily_series": False},
             {"symbol": "ETH"}),
            ("check_risex_wallet", {"address": "0x" + "1" * 40}, {"indexed": True, "score": 907}),
            ("estimate_points_roi", {"venue": "qfex_us500", "budget_usd": 240},
             {"venue": "qfex_us500", "estimated_volume_usd": 10_000_000}),
        ]
        for tool, args, expected in examples:
            with self.subTest(tool=tool):
                self.http.side_effect = [remote_result(expected)]
                self.assertEqual(self.invoke(tool, **args), expected)
                req = self.http.call_args.args[0]
                self.assertEqual(req.get_method(), "POST")
                self.assertEqual(req.full_url, "https://sypherscore.com/api/mcp")
                self.assertEqual(json.loads(req.data), call(tool, **args))

    def test_remote_errors_are_tool_errors(self):
        self.http.side_effect = [response({"error": {"message": "unavailable"}}),
                                 remote_result({"error": "invalid ticker"}, is_error=True),
                                 io.BytesIO(b"bad JSON"), response({"result": {"content": []}})]
        for expected in ("unavailable", "invalid ticker", "invalid", "invalid"):
            out = self.invoke("get_funding_history", error=True, symbol="BTC")
            self.assertIn(expected, out["error"].lower())

    def test_imperial_roi_adds_metadata_without_changing_the_price_assumption(self):
        old = {"venue": "imperial_solana", "points_model": {"assumed_point_price_usd": 0.05},
               "estimated_volume_usd": 2_000_000, "disclaimer": "hypothetical"}
        self.http.side_effect = [remote_result(old)]
        out = self.invoke("estimate_points_roi", venue="imperial_solana", budget_usd=300)
        self.assertEqual(out["points_model"]["assumed_point_price_usd"], Decimal("0.05"))
        self.assertEqual(out["disclaimer"], "hypothetical")
        self.assertEqual(out["calculator_url"], CALC)
        self.assertEqual(out["interactive_calculator_url"], CALC)
        self.assertEqual(out["deposit_simulator_url"], SIM)
        self.assertEqual(out["season_1"]["remaining_points"], 325_000)

        self.assertIn("BRENTOIL", out["oil_perps"])
        self.assertIn("$125.3M+", out["volume_snapshot"])

    def test_roi_aliases_and_live_metadata_precedence(self):
        self.http.side_effect = [remote_result({"venue": "vesper_axis"}),
                                 remote_result({"venue": "imperial_solana", "volume_snapshot": "updated"})]
        self.assertIn("RISEx x AXIS DN", self.invoke("estimate_points_roi", venue="axis")["routes"])
        self.assertEqual(self.invoke("estimate_points_roi", venue="solana")["volume_snapshot"], "updated")

    def test_qfex_market_alias(self):
        self.http.side_effect = [response({"markets": [{"sym": "CL"}, {"sym": "GOLD"}]})]
        out = self.invoke("get_qfex_benchmark", market="CL", include_10d_dataset=False)
        self.assertEqual(out["live_7d_rolling"]["markets"], [{"sym": "CL"}])

    def test_bad_market_tool_inputs(self):
        for tool, args in [
            ("get_funding_opportunities", {"mode": "bad"}),
            ("get_funding_opportunities", {"limit": 31}),
            ("get_qfex_benchmark", {"include_10d_dataset": "no"}),
            ("get_funding_history", {}), ("get_funding_history", {"symbol": "BTC", "days": 31}),
            ("check_risex_wallet", {"address": "invalid"}),
            ("estimate_points_roi", {"budget_usd": 9}), ("estimate_points_roi", {"venue": "bad"}),
        ]:
            with self.subTest(tool=tool, args=args):
                self.invoke(tool, error=True, **args)
        self.http.assert_not_called()


class TestLocalTools(OfflineCase):
    def test_cpm_legacy_plans_and_points(self):
        out = self.invoke("calculate_perp_dex_cpm", monthly_volume_usd=500_000,
                          maker_fee_bps=0, taker_fee_bps=2, maker_share=0.90,
                          fee_rebate_pct=0.30, adverse_selection_bps=0.35,
                          builder_fee_bps=0.2, points_per_1m=1000)
        plans = out["comparison"]
        self.assertEqual(len(plans), 4)
        self.assertEqual(plans[0]["fixed_drag_cpm_usd"], 0)
        self.assertEqual(plans[0]["total_all_in_cpm_usd"], 69)
        self.assertEqual(plans[0]["breakeven_usd_per_point"], Decimal("0.069"))
        self.assertEqual(plans[3]["total_all_in_cpm_usd"], 367)

    def test_http_cpm_overheads_are_separate_from_legacy_plans(self):
        out = self.invoke("calculate_perp_dex_cpm", monthly_volume_usd=500_000,
                          subscription_usd_mo=49, vps_usd_mo=20)
        self.assertEqual(out["net_fee_bps"], Decimal("0.3"))
        self.assertEqual(out["variable_cpm_usd"], 70)
        self.assertEqual(out["fixed_cost_drag_cpm_usd"], 138)
        self.assertEqual(out["all_in_cpm_usd_per_1m"], 208)
        self.assertEqual(out["monthly_total_cost_usd"], 104)
        self.assertEqual(out["comparison"][0]["total_all_in_cpm_usd"], 70)
        self.assertNotIn("breakeven_usd_per_point", out["comparison"][0])

    def test_recommendations_and_preference(self):
        for venue, goal, capital, top in [
            ("popdex", "cup", 100, "popdex_cup"),
            ("hyperliquid", "delta-neutral", 50, "vesper-axis"),
            ("ondo", "liquidity", 200, "lumen_ondo"),
            ("imperial", "legatus", 100, "imperial_solana"),
        ]:
            result = self.invoke("recommend_vesper_mode", venue=venue, goal=goal, capital_usd=capital)
            self.assertEqual(result["recommendations"][0]["id"], top)
        preferred = self.invoke("recommend_vesper_mode", prefer_delta_neutral=True)
        self.assertTrue(preferred["query"]["prefer_delta_neutral"])
        self.assertIn("delta_neutral", preferred["recommendations"][0]["type"])

    def test_catalog_legacy_keys_and_imperial(self):
        catalog = self.invoke("get_live_modes_catalog")
        self.assertEqual(catalog["modes_count"], len(catalog["modes"]))
        self.assertEqual([m["id"] for m in catalog["modes"]], [
            "popdex_cup", "vesper-axis", "qfex", "imperial_solana", "lumen_ondo",
            "txflow_mm", "vesper_lr", "arcus_cypher",
        ])
        self.assertEqual(catalog["subscription_usd_mo"], 0)
        self.assertEqual(catalog["deposit_simulator_url"], SIM)
        imperial = next(m for m in catalog["modes"] if m["id"] == "imperial_solana")
        self.assertEqual(imperial["calculator_url"], CALC)
        self.assertEqual(imperial["season_1"]["s1_supply_pct"], 16)
        self.assertEqual(imperial["season_1"]["weekly_points_after"], 15000)
        self.assertEqual(imperial["season_1"]["cut_date"], "2027-01-03")
        self.assertIn("Legatus", imperial["summary"])

        for phrase in ("24/7 Crude Oil", "WTI", "BRENTOIL", "Standard", "15x", "not in Legatus"):
            self.assertIn(phrase, imperial["oil_perps"])
        for phrase in ("2026-12-31", "99% of Solana perp interface volume on DeFiLlama",
                       "$10.42M in one UTC day", "$125.3M+"):
            self.assertIn(phrase, imperial["volume_snapshot"])
        self.assertEqual(imperial["oil_guide_url"], "https://sypherscore.com/imperial-oil-perps-bot")

    def test_axis_routes_venue_defaults_and_shortfall(self):
        for venue, expected in (("qfex", "qfex"), ("risex", "vesper_lr")):
            rec = self.invoke("recommend_vesper_mode", venue=venue)
            self.assertEqual(rec["recommendations"][0]["id"], expected)
            dn = self.invoke("recommend_vesper_mode", venue=venue, prefer_delta_neutral=True)
            self.assertEqual(dn["recommendations"][0]["id"], "vesper-axis")
        for args in ({"venue": "axis"}, {"venue": "delta_neutral"}, {"venue": "vesper_axis"},
                     {"goal": "QFEX x AXIS DN"}, {"preference": "RISEx x AXIS DN"}):
            best = self.invoke("recommend_vesper_mode", **args)["recommendations"][0]
            self.assertEqual(best["routes"], ["Hyperliquid HIP-3 x Lighter RH",
                                              "QFEX x AXIS DN", "RISEx x AXIS DN"])
        low = self.invoke("recommend_vesper_mode", venue="axis", capital_usd=40)
        self.assertEqual(low["shortfall_usd"], 10)
        self.assertEqual(low["lowest_minimum_option"]["id"], "vesper-axis")
        self.http.assert_not_called()

    def test_bad_costs_and_preferences(self):
        for args in ({"monthly_volume_usd": 0}, {"monthly_volume_usd": -1},
                     {"maker_share": float("nan")}, {"maker_fee_bps": float("inf")},
                     {"subscription_usd_mo": -1}, {"vps_usd_mo": 100001}):
            self.invoke("calculate_perp_dex_cpm", error=True, **args)
        self.invoke("recommend_vesper_mode", error=True, capital_usd=-1)
        self.invoke("recommend_vesper_mode", error=True, prefer_delta_neutral="false")


class TestProtocol(OfflineCase):
    def test_initialize_ping_and_discovery(self):
        resp = server.handle_request(request("initialize", request_id="x"))
        self.assertEqual(resp["id"], "x")
        self.assertEqual(resp["result"]["serverInfo"],
                         {"name": "vesper-sypherscore-mcp", "version": "1.8.0"})
        self.assertEqual(resp["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(server.handle_request(request("ping", request_id=0)),
                         {"jsonrpc": "2.0", "id": 0, "result": {}})
        tools = server.handle_request(request("tools/list"))["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], TOOLS)
        self.assertEqual(set(server.TOOL_HANDLERS), set(TOOLS))
        for tool in tools:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["annotations"]["destructiveHint"])
            self.assertEqual(tool["inputSchema"]["type"], "object")
        props = {t["name"]: t["inputSchema"]["properties"] for t in tools}
        self.assertEqual(set(props[SCANNER]["category"]["enum"]),
                         {"all", "stock", "index", "metal", "commodity"})
        self.assertIn("vps_usd_mo", props["calculate_perp_dex_cpm"])
        self.assertIn("prefer_delta_neutral", props["recommend_vesper_mode"])
        self.assertEqual({k: v["default"] for k, v in server.IMPERIAL_INPUTS.items()},
                         self.invoke(MODEL)["inputs"])

    def test_prompts_discovery_and_rendering(self):
        init = server.handle_request(request("initialize"))["result"]
        self.assertEqual(init["capabilities"]["prompts"], {"listChanged": False})
        prompts = server.handle_request(request("prompts/list"))["result"]["prompts"]
        self.assertEqual([p["name"] for p in prompts], ["qfex-fast-track", "compare-stock-perps",
                         "estimate-points-roi", "find-funding-arb", "recommend-vesper-bot"])
        for p in prompts:
            result = server.handle_request(request("prompts/get", {"name": p["name"]}))["result"]
            self.assertEqual(result["description"], p["description"])
            self.assertEqual(result["messages"][0]["role"], "user")
        args = {"name": "estimate-points-roi", "arguments": {"venue": "axis", "budget_usd": "250"}}
        msg = server.handle_request(request("prompts/get", args))["result"]["messages"][0]
        self.assertEqual(json.loads(msg["content"]["text"].splitlines()[-1])["budget_usd"], 250)
        self.http.assert_not_called()

    def test_invalid_prompts(self):
        for name, args in [("missing", {}), ("qfex-fast-track", {"deposit_usd": 0}),
                           ("estimate-points-roi", {"budget_usd": "NaN"}),
                           ("estimate-points-roi", {"budget_usd": 9}),
                           ("find-funding-arb", {"symbol": "bad input"}),
                           ("compare-stock-perps", {"other": 1})]:
            resp = server.handle_request(request("prompts/get", {"name": name, "arguments": args}))
            self.assertEqual(resp["error"]["code"], -32602)

    def test_qfex_tier_scenarios(self):
        result = self.invoke("estimate_qfex_tier_climb", capital_usd=250)
        self.assertEqual(result["deposit_usd"], 250)
        self.assertEqual(result["deposit_promo"], result["sndk"])
        self.assertEqual(result["tier5_standard"]["total_cost_usd"], Decimal("620.91"))
        self.assertIn("oil", result["guide_urls"])

    def test_tier_climb_stdio(self):
        wire = [call("estimate_qfex_tier_climb", **kw) for kw in
                ({}, {"taker_share": 0.5, "deposit_usd": 1000}, {"taker_share": 0})]
        replies = stdio([json.dumps(req) for req in wire])
        self.assertEqual(len(replies), 3)
        default, custom, error = [r["result"] for r in replies]
        self.assertEqual(json.loads(default["content"][0]["text"])["savings_usd"], 926)
        self.assertEqual(json.loads(custom["content"][0]["text"])["sndk"]["required_turns"], 800)
        self.assertTrue(error["isError"])

    def test_resource_discovery_and_read(self):
        paths = {r["uri"]: r["mimeType"]
                 for r in server.handle_request(request("resources/list"))["result"]["resources"]}
        self.assertEqual(paths, {"vesper://llms.txt": "text/markdown",
                                 "vesper://pricing.md": "text/markdown",
                                 "vesper://live-metrics.json": "application/json"})
        for uri, mime in paths.items():
            body = '{"venues":[]}' if mime == "application/json" else "markdown"
            self.http.side_effect = [io.BytesIO(body.encode())]
            result = server.handle_request(request("resources/read", {"uri": uri}))["result"]
            self.assertEqual(result["contents"], [{"uri": uri, "mimeType": mime, "text": body}])
        self.assertEqual([c.args[0].selector for c in self.http.call_args_list],
                         ["/llms.txt", "/pricing.md", "/static/data/vesper-live-metrics.json"])

    def test_resource_outage_returns_protocol_error(self):
        self.http.side_effect = TimeoutError()
        result = server.handle_request(request("resources/read", {"uri": "vesper://pricing.md"}))
        self.assertEqual(result["error"]["code"], -32603)
        self.assertEqual(server.handle_request(request("ping"))["result"], {})

    def test_notifications_are_silent(self):
        for method in ("notifications/initialized", "notifications/cancelled", "unknown", "ping", "tools/call"):
            self.assertIsNone(server.handle_request({"jsonrpc": "2.0", "method": method}))
        self.http.assert_not_called()

    def test_invalid_messages(self):
        for msg, code in [
            (None, -32600), ([], -32600), ({"jsonrpc": "1.0", "id": 1, "method": "ping"}, -32600),
            (request(None), -32600), (request("ping", request_id=True), -32600),
            (request("unknown"), -32601), (request("tools/call", []), -32602),
            (request("tools/call", {"name": []}), -32602),
            (request("tools/call", {"name": MODEL, "arguments": []}), -32602),
            (call("unknown"), -32602), (call(MODEL, typo=5), -32602),
            (request("resources/read", {"uri": "file:///bad"}), -32602),
        ]:
            with self.subTest(msg=msg):
                self.assertEqual(server.handle_request(msg)["error"]["code"], code)
        self.http.assert_not_called()

    def test_stdio_recovers_from_parse_and_tool_errors(self):
        lines = ["", "{bad", json.dumps(request("initialize")),
                 '{"jsonrpc":"2.0","method":"notifications/initialized"}',
                 json.dumps(call(MODEL, leverage=-1)), json.dumps(call("get_live_modes_catalog")),
                 json.dumps(request("ping", request_id="ok"))]
        replies = stdio(lines)
        self.assertEqual(len(replies), 5)
        self.assertEqual(replies[0]["error"]["code"], -32700)
        self.assertEqual(replies[1]["result"]["serverInfo"]["version"], "1.8.0")
        self.assertTrue(replies[2]["result"]["isError"])
        self.assertEqual(len(json.loads(replies[3]["result"]["content"][0]["text"])["modes"]), 8)
        self.assertEqual(replies[4]["id"], "ok")

    def test_stdio_strict_json(self):
        lines = [json.dumps(call(MODEL, deposit_usd=value)) for value in (float("nan"), float("inf"))]
        replies = stdio(lines + ["null", json.dumps(request("ping"))])
        self.assertEqual([r["error"]["code"] for r in replies[:3]], [-32700, -32700, -32600])
        self.assertEqual(replies[-1]["result"], {})


class TestRelease(unittest.TestCase):
    def test_manifest_versions_and_urls(self):
        registry = json.loads((ROOT / "server.json").read_text())
        self.assertEqual(registry["name"], "com.sypherscore/vesper")
        self.assertEqual(registry["version"], "1.8.0")
        self.assertEqual(registry["version"], server.SERVER_VERSION)
        self.assertLessEqual(len(registry["description"]), 100)
        self.assertEqual(registry["remotes"], [
            {"type": "streamable-http", "url": "https://sypherscore.com/mcp"}])
        self.assertEqual(registry["websiteUrl"], "https://sypherscore.com/mcp")
        self.assertRegex((ROOT / "pyproject.toml").read_text(), r'(?m)^version = "1\.8\.0"$')
        self.assertIn("sdsaw3", json.loads((ROOT / "glama.json").read_text())["maintainers"])

    def test_localized_readmes_and_json_configs(self):
        names = ["README.md", "README.zh-CN.md", "README.ko.md", "README.ja.md"]
        for name in names:
            with self.subTest(name=name):
                doc = (ROOT / name).read_text(encoding="utf-8")
                self.assertNotRegex(doc, r"[\u2013\u2014\u2600-\u27bf\ufe0f\u200d\U0001f000-\U0001faff]")
                for word in TOOLS + names + ["1.8.0", "Claude Desktop", "Cursor", "Windsurf",
                                            "Cline", "Antigravity", "https://sypherscore.com/mcp",
                                            "imperial-season-1-airdrop-calculator", "perp-dex-deposit-simulator",
                                            "35.7", "2027-01-03", "2027-05-15", "2027-06-15"]:
                    self.assertIn(word, doc)
                configs = [json.loads(block)["mcpServers"] for block in
                           re.findall(r"```json\n(.*?)\n```", doc, re.S)]
                self.assertGreaterEqual(len(configs), 5)
                for cfg in configs:
                    self.assertEqual(len(cfg), 1)
                    entry, = cfg.values()
                    if "command" in entry:
                        self.assertIn("server.py", str(entry["args"]))
                        self.assertNotIn("/absolute/path/", str(entry))
                    else:
                        self.assertIn(entry.get("url") or entry.get("serverUrl"),
                                      ("https://sypherscore.com/mcp", "https://sypherscore.com/api/mcp"))


if __name__ == "__main__":
    unittest.main()
