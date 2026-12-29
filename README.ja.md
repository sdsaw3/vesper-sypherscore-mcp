# Vesper by SypherScore MCP Server v1.6.0

[English](README.md) | [中文](README.zh-CN.md) | [한국어](README.ko.md) | [日本語](README.ja.md)

読み取り専用の10個のツールで、29取引所の資金調達率、株式の無期限先物、取引コストを確認できます。アカウントの鍵は不要で、発注機能はありません。

- `get_qfex_benchmark` QFEXの直近7日間の執行コストと過去の実績
- `get_funding_opportunities` 資金調達率の差を取得
- `get_funding_history` 過去の資金調達率を検証
- `get_stock_perps_scanner` 株式、指数、金属の無期限先物を検索
- `check_risex_wallet` RISExの公開ウォレット情報を確認
- `estimate_points_roi` ポイントの損益分岐点を試算
- `calculate_perp_dex_cpm` 取引高100万ドル当たりの総費用を計算
- `recommend_vesper_mode` 資金と目的に合うモードを検索
- `get_live_modes_catalog` 各モードの手数料と最低資金を確認
- `estimate_qfex_tier_climb` QFEXのTier 5からTier 4への移行費用を試算

30日間の有効取引高200万ドルに達する費用は、テイカー比率30%のSNDK-USDで約104ドル、メイカー手数料2bpのUS500-USDで約1,030ドルです。手数料ゼロの約定は対象外です。[30%割引](https://qfex.com/@Vesper)はQFEXのウェブ画面での手動取引に限られ、APIボットには適用されません。

SolanaのImperial V2では、Legatusは日次取引高と平均建玉の35.7倍のうち小さい方を採用します。週間ポイント発行量は2027-01-03に減少し、ポイントは2027-05-15にロックされます。エアドロップの予定日は2027-06-15です。

[QFEX Tier 5 Fast-Track](https://sypherscore.com/ja/qfex-tier-5-fast-track) | [Imperial](https://sypherscore.com/imperial-season-1-airdrop-calculator) | [Simulator](https://sypherscore.com/perp-dex-deposit-simulator) | [Vesper](https://sypherscore.com/vesper/connect) | [Velog](https://velog.io/@vesper_mm) | [Note](https://note.com/vesper_mm)

## Claude Desktop, Cursor, Windsurf, Cline, Antigravity

[HTTP MCP](https://sypherscore.com/mcp) / stdio (Python 3.9+)

```bash
git clone https://github.com/sdsaw3/vesper-sypherscore-mcp.git
```

リモート接続

```json
{
  "mcpServers": {
    "vesper": {
      "url": "https://sypherscore.com/api/mcp"
    }
  }
}
```

短いURL

```json
{
  "mcpServers": {
    "vesper": {
      "url": "https://sypherscore.com/mcp"
    }
  }
}
```

serverUrlを使うクライアント

```json
{
  "mcpServers": {
    "vesper": {
      "serverUrl": "https://sypherscore.com/api/mcp"
    }
  }
}
```

macOSまたはLinuxでローカル実行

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

Windowsでローカル実行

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
