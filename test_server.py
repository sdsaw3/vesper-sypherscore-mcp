import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import server


class TestVesperMcpServer(unittest.TestCase):
    def test_initialize_and_tools_list(self):
        r1 = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(r1["result"]["serverInfo"]["name"], "vesper-sypherscore-mcp")
        r2 = server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        names = [t["name"] for t in r2["result"]["tools"]]
        self.assertEqual(
            names,
            [
                "get_qfex_benchmark",
                "get_funding_opportunities",
                "get_funding_history",
                "get_stock_perps_scanner",
                "check_risex_wallet",
                "estimate_points_roi",
                "calculate_perp_dex_cpm",
                "recommend_vesper_mode",
                "get_live_modes_catalog",
            ],
        )

    def test_calculate_perp_dex_cpm(self):
        res = server.tool_calculate_perp_dex_cpm({
            "monthly_volume_usd": 500_000,
            "maker_fee_bps": 0.0,
            "taker_fee_bps": 2.0,
            "maker_share": 0.90,
            "fee_rebate_pct": 0.30,
            "adverse_selection_bps": 0.35,
            "points_per_1m": 1000,
        })
        vesper = res["comparison"][0]
        saas_pro = res["comparison"][3]
        self.assertEqual(vesper["fixed_drag_cpm_usd"], 0.0)
        self.assertLess(vesper["total_all_in_cpm_usd"], saas_pro["total_all_in_cpm_usd"])
        self.assertIn("breakeven_usd_per_point", vesper)

    def test_recommend_vesper_mode_popdex_cup(self):
        res = server.tool_recommend_vesper_mode({"venue": "popdex", "goal": "cup", "capital_usd": 100})
        self.assertEqual(res["recommendations"][0]["id"], "popdex_cup")

    def test_recommend_vesper_mode_axis(self):
        res = server.tool_recommend_vesper_mode({"venue": "hyperliquid", "goal": "delta-neutral", "capital_usd": 50})
        self.assertEqual(res["recommendations"][0]["id"], "vesper_axis")

    def test_recommend_vesper_mode_ondo_and_live_metrics_resource(self):
        res = server.tool_recommend_vesper_mode({"venue": "ondo", "goal": "liquidity", "capital_usd": 200})
        self.assertEqual(res["recommendations"][0]["id"], "ondo_lumen")
        r_list = server.handle_request({"jsonrpc": "2.0", "id": 9, "method": "resources/list", "params": {}})
        uris = [r["uri"] for r in r_list["result"]["resources"]]
        self.assertIn("vesper://live-metrics.json", uris)
        with mock.patch.object(server, "_http_get_text", return_value='{"venues": []}'):
            r_read = server.handle_request({"jsonrpc": "2.0", "id": 10, "method": "resources/read", "params": {"uri": "vesper://live-metrics.json"}})
            self.assertEqual(r_read["result"]["contents"][0]["mimeType"], "application/json")

    def test_funding_opportunities_dex_filter(self):
        fake = {
            "timestamp": "2026-12-16T12:00:00Z",
            "dex_exchanges": ["hyperliquid", "lighter", "risex"],
            "cex_exchanges": ["bybit"],
            "spreads": [
                {"symbol": "BTC", "long_exchange": "bybit", "short_exchange": "hyperliquid", "apr": 99.0},
                {"symbol": "SPY", "long_exchange": "risex", "short_exchange": "lighter", "apr": 42.5},
            ],
        }
        with mock.patch.object(server, "_http_get_json", return_value=fake):
            out = server.tool_get_funding_opportunities({"mode": "dex", "limit": 5})
        self.assertEqual(out["returned"], 1)
        self.assertEqual(out["opportunities"][0]["symbol"], "SPY")

    def test_remote_proxy_tools_history_and_stock_scanner(self):
        with mock.patch.object(server, "_http_post_mcp_tool", return_value={"symbol": "BTC", "spread_stats": {"avg_apr_pct": 18.5}}) as m_post:
            out = server.tool_get_funding_history({"symbol": "BTC", "days": 7})
            self.assertEqual(out["symbol"], "BTC")
            m_post.assert_called_once_with("get_funding_history", {"symbol": "BTC", "days": 7})
        with mock.patch.object(server, "_http_post_mcp_tool", return_value={"category": "stock", "returned": 1, "markets": [{"symbol": "NVDA"}]}) as m_post:
            out2 = server.tool_get_stock_perps_scanner({"category": "stock", "limit": 5})
            self.assertEqual(out2["returned"], 1)
            m_post.assert_called_once_with("get_stock_perps_scanner", {"category": "stock", "limit": 5})
        with mock.patch.object(server, "_http_post_mcp_tool", return_value={"indexed": True, "score": 907}) as m_post:
            out3 = server.tool_check_risex_wallet({"address": "0x0077f2a592dd51ef5fcc3a3678c277248264cccd"})
            self.assertEqual(out3["score"], 907)
            m_post.assert_called_once_with("check_risex_wallet", {"address": "0x0077f2a592dd51ef5fcc3a3678c277248264cccd"})
        with mock.patch.object(server, "_http_post_mcp_tool", return_value={"venue": "qfex_us500", "estimated_volume_usd": 10000000}) as m_post:
            out4 = server.tool_estimate_points_roi({"venue": "qfex_us500", "budget_usd": 240})
            self.assertEqual(out4["venue"], "qfex_us500")
            m_post.assert_called_once_with("estimate_points_roi", {"venue": "qfex_us500", "budget_usd": 240})

    def test_stdio_e2e_subprocess(self):
        script = str(Path(__file__).resolve().parent / "server.py")
        msgs = [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "get_live_modes_catalog", "arguments": {}}}),
        ]
        proc = subprocess.run(
            [sys.executable, script],
            input="\n".join(msgs) + "\n",
            capture_output=True,
            text=True,
            check=True,
        )
        lines = [json.loads(x) for x in proc.stdout.strip().splitlines()]
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0]["id"], 1)
        self.assertEqual(lines[1]["id"], 2)
        self.assertFalse(lines[1]["result"]["isError"])
        body = json.loads(lines[1]["result"]["content"][0]["text"])
        self.assertGreaterEqual(len(body["modes"]), 10)


if __name__ == "__main__":
    unittest.main()
