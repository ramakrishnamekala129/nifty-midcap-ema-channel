# Blood 3-Month Backtest & Max-Return / Min-Loss Optimizer (`blood_optimizer`)

Native [Blood](https://github.com/anomalyco/blood) (`v0.0.28`, pure `std`) parameter-grid optimizer for the **Nifty 500** (`₹300–₹3,000`) first-30-minute breakout strategy over a full **3-month (`65` trading days: `2026-09-23` to `2026-12-29`)** Upstox V3 `5m` OHLCV backtest (with 20+ prior days of RVol warmup from `2026-08-15`).

## Search Space (972 combinations, 963 valid with ≥ 25 trades)

| Dimension | Values |
|---|---|
| `st_mode` | `ALREADY_TRENDING`, `NEW_FLIP`, `CURRENT_ALL`, `ANY` |
| `side` | `BOTH`, `SHORT_ONLY`, `LONG_ONLY` |
| `pivot_zone` | `R1_PLUS` (`>= R1`/`<= S1`), `R1_R2` (`R1..R2`/`S1..S2`), `R2_PLUS` (`>= R2`/`<= S2`) |
| `rvol_min` | `1.5`, `2.0`, `3.0` |
| `exit_mode` | `ST_ONLY`, `SL1.0_ST`, `SL1.0_TP2.5`, `SL1.5_TP3.0`, `SL1.0_TP3.0`, `SL0.8_TP2.0`, `SL1.0_EOD`, `SL1.5_EOD`, `EMA10_TRAIL` |

Ranking metric: **Return / Max Drawdown** (`sum_net_pct / max(max_dd_pct, 0.5)`), with conservative intra-bar stop-loss checked before take-profit, max **10 concurrent positions/day**, and `0.06%` round-trip intraday cost estimate.

## Build & Run

```bash
cd blood_optimizer
blood check
blood test
blood build -o optimizer
cd ..
./blood_optimizer/optimizer
```

## Key Results (`2026-09-23` to `2026-12-29`, 65 trading days)

- **Best Risk-Adjusted (`Ret/DD = 5.09`)**: `ANY | LONG_ONLY | R1_R2 | RVol > 3.0 | EMA10_TRAIL` — `89` trades, `37.08%` win rate, **`+34.45%` net**, PF **`1.84`**, MaxDD **`6.77%`**, worst trade **`-1.06%`**, best trade **`+9.86%`**.
- **Highest Total Return**: `ALREADY_TRENDING | LONG_ONLY | R1_PLUS | RVol > 2.0 | SL1.0_TP3.0` — `185` trades, **`+49.02%` net**, PF `1.46`, MaxDD `11.55%`, Ret/DD `4.24`.
- **Lowest Drawdown**: `ALREADY_TRENDING | BOTH | R1_R2/S1_S2 | RVol > 3.0 | SL0.8_TP2.0` — `50` trades, `+16.88%` net, PF `1.75`, **MaxDD `3.63%`**, worst trade **`-0.86%`**.
- **Best Short-Only**: `NEW_FLIP | SHORT_ONLY | S2_PLUS | RVol > 3.0 | ST_ONLY` — `38` trades, `44.74%` win rate, `+24.07%` net, **PF `2.05`**, MaxDD `4.97%`.

## Outputs (`reports/`)

- `reports/backtest_3m_grid_summary.csv` — All 963 valid parameter combinations ranked by Return/Drawdown.
- `reports/backtest_3m_best_trades.csv` — Full **89 trades** of the #1 winning strategy.
- `reports/backtest_3m_best_latest_50_trades.csv` — Latest **50 trades** of the #1 winning strategy.
- `reports/backtest_3m_top_stocks.csv` — Per-stock return/loss leaderboard for the winning strategy.
