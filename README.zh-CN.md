# Vesper by SypherScore MCP Server v1.6.0

[English](README.md) | [中文](README.zh-CN.md) | [한국어](README.ko.md) | [日本語](README.ja.md)

通过 10 个只读工具查询 29 家交易所的资金费率、股票永续合约和交易成本。无需账户密钥，服务器不会下单。

- `get_qfex_benchmark` 查看 QFEX 过去 7 天的执行成本和历史基准
- `get_funding_opportunities` 查询实时资金费率差
- `get_funding_history` 回测历史资金费率
- `get_stock_perps_scanner` 筛选股票、指数和金属永续合约
- `check_risex_wallet` 查询公开的 RISEx 钱包数据
- `estimate_points_roi` 估算积分盈亏平衡点
- `calculate_perp_dex_cpm` 计算每百万美元成交额的总成本
- `recommend_vesper_mode` 按资金和目标选择模式
- `get_live_modes_catalog` 查看模式、费用和最低资金
- `estimate_qfex_tier_climb` 估算 QFEX 从 Tier 5 升至 Tier 4 的成本

30 天内达到 200 万美元有效成交额，按 30% 吃单比例估算，SNDK-USD 约需 104 美元。US500-USD 按 2 个基点的挂单费率计算约需 1,030 美元。零手续费成交不计入有效成交额。[30% 手续费折扣](https://qfex.com/@Vesper)仅适用于 QFEX 网页端手动交易，API 机器人不享受折扣。

Imperial V2 在 Solana 上运行。Legatus 每天取实际成交额与平均持仓价值乘以 35.7 两者中的较小值。每周积分发行量于 2027-01-03 下调，积分于 2027-05-15 锁定，预计空投日期为 2027-06-15。

[QFEX Tier 5 Fast-Track](https://sypherscore.com/zh/qfex-tier-5-fast-track) | [Imperial](https://sypherscore.com/imperial-season-1-airdrop-calculator) | [Simulator](https://sypherscore.com/perp-dex-deposit-simulator) | [Vesper](https://sypherscore.com/vesper/connect) | [Velog](https://velog.io/@vesper_mm) | [Note](https://note.com/vesper_mm)

## Claude Desktop, Cursor, Windsurf, Cline, Antigravity

[HTTP MCP](https://sypherscore.com/mcp) / stdio (Python 3.9+)

```bash
git clone https://github.com/sdsaw3/vesper-sypherscore-mcp.git
```

远程连接

```json
{
  "mcpServers": {
    "vesper": {
      "url": "https://sypherscore.com/api/mcp"
    }
  }
}
```

短地址

```json
{
  "mcpServers": {
    "vesper": {
      "url": "https://sypherscore.com/mcp"
    }
  }
}
```

使用 serverUrl 的客户端

```json
{
  "mcpServers": {
    "vesper": {
      "serverUrl": "https://sypherscore.com/api/mcp"
    }
  }
}
```

macOS 或 Linux 本地运行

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

Windows 本地运行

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
