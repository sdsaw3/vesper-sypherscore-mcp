# Vesper by SypherScore MCP Server v1.8.0

[English](README.md) | [中文](README.zh-CN.md) | [한국어](README.ko.md) | [日本語](README.ja.md)

읽기 전용 도구 10개로 거래소 29곳의 펀딩비와 주식 무기한 선물, 거래 비용을 조회합니다. 계정 키를 요구하거나 주문을 제출하지 않습니다.

- `get_qfex_benchmark` QFEX의 7일 체결 비용과 과거 기준값 조회
- `get_funding_opportunities` 실시간 펀딩비 차이 조회
- `get_funding_history` 과거 펀딩비 분석
- `get_stock_perps_scanner` 주식, 지수, 금속 무기한 선물 검색
- `check_risex_wallet` RISEx 공개 지갑 정보 조회
- `estimate_points_roi` 포인트 손익분기점 추정
- `calculate_perp_dex_cpm` 거래량 100만 달러당 총비용 계산
- `recommend_vesper_mode` 자금과 목표에 맞는 모드 추천
- `get_live_modes_catalog` 모드별 비용과 최소 자금 조회
- `estimate_qfex_tier_climb` QFEX Tier 5에서 Tier 4로 이동하는 비용 추정

30일 유효 거래량 200만 달러를 채울 때 테이커 비중이 30%인 SNDK-USD의 예상 비용은 104달러입니다. 메이커 수수료가 2bp인 US500-USD는 약 1,030달러입니다. 수수료가 없는 체결은 실적에서 제외됩니다. [30% 할인](https://qfex.com/@Vesper)은 QFEX 웹에서 직접 거래할 때만 적용되며 API 봇 거래에는 적용되지 않습니다.

Solana의 Imperial V2에서 Legatus는 하루 거래량과 평균 미결제약정의 35.7배 중 작은 값을 인정합니다. 주간 포인트 발행량은 2027-01-03에 줄고 포인트는 2027-05-15에 잠깁니다. 에어드롭 예정일은 2027-06-15입니다.

[QFEX Tier 5 Fast-Track](https://sypherscore.com/ko/qfex-tier-5-fast-track) | [Imperial](https://sypherscore.com/imperial-season-1-airdrop-calculator) | [Simulator](https://sypherscore.com/perp-dex-deposit-simulator) | [Vesper](https://sypherscore.com/vesper/connect) | [Velog](https://velog.io/@vesper_mm) | [Note](https://note.com/vesper_mm)

## Claude Desktop, Cursor, Windsurf, Cline, Antigravity

[HTTP MCP](https://sypherscore.com/mcp) / stdio (Python 3.9+)

```bash
git clone https://github.com/sdsaw3/vesper-sypherscore-mcp.git
```

원격 연결

```json
{
  "mcpServers": {
    "vesper": {
      "url": "https://sypherscore.com/api/mcp"
    }
  }
}
```

짧은 주소

```json
{
  "mcpServers": {
    "vesper": {
      "url": "https://sypherscore.com/mcp"
    }
  }
}
```

serverUrl을 쓰는 클라이언트

```json
{
  "mcpServers": {
    "vesper": {
      "serverUrl": "https://sypherscore.com/api/mcp"
    }
  }
}
```

macOS 또는 Linux 로컬 실행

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

Windows 로컬 실행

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
