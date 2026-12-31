# 10-Year Multi-Day Portfolio Management Engine (`blood_multiday_pm`)

Native [Blood](https://github.com/anomalyco/blood) (`v0.0.28`, pure `std`) **10-year (`2017-01` to `2026-12`)** mark-to-market **10-slot** portfolio backtester across **304 Nifty 500 stocks (`₹300–₹3,000`)** using **Upstox V3 `1D` OHLCV** data.

## Portfolio Controls
- **Max Concurrent Positions**: `10` slots
- **Sector Concentration Cap**: Max `2` open positions per NSE sector
- **Regime Throttle**: `NIFTY_50` `1D Close > EMA(200)` (no new entries in bear regimes)
- **Zero Lookahead Execution**: Signals at day `t` close execute at day `t+1` Open
- **Gap-Aware Stop-Loss**: `min(sl_price, next_day.open)`
- **Realistic NSE Delivery Costs**: **`0.25%` RT** (plus **`1.5×` stress test = `0.375%` RT**)

## Strategies Compared vs `NIFTY_50` Buy & Hold
1. **`PM1_EMA13_CHANNEL`**: `1D` EMA High/Low Channel (`length=13`) breakout + `RVol(20) > 1.3`, exit `Close < EMA_Low(13)` or `2.5× ATR(14)` SL.
2. **`PM2_RS_MOM_126D`**: `126d` risk-adjusted Relative-Strength Momentum Rotation (20d rebalance, `Close > EMA(50)`).
3. **`PM3_RS_MOM_63D_FAST`**: Faster `63d` RS Momentum Rotation (10d rebalance, `Close > EMA(50)`).
4. **`PM4_GT_SWING_REV`**: Game Theory Capitulation Reversal Swing (`5d <= -6%`, `RVol >= 1.5`, reclaim `close_pos >= 0.60`, `Close > EMA(200)`).
5. **`PM5_VCP_BREAKOUT`**: Stage-2 Volatility Contraction tight-base breakout (`10d range < 65% of 30d range`, `Vol > 1.4× avg(20)`).

## Build & Run
```bash
export PATH="$HOME/.blood/bin:$PATH"
cd blood_multiday_pm
blood check --all-errors
blood test
blood build -o multiday_pm
cd ..
./blood_multiday_pm/multiday_pm
```

## Outputs (`reports/`)
- `reports/pm_10y_summary.csv` — Overall 10-year (`2017–2026`) metrics + `1.5×` cost stress
- `reports/pm_10y_yearly.csv` — Year-by-year (`2017–2026`) returns & max DD
- `reports/pm_10y_monthly.csv` — Complete **120-month (`2017-01` to `2026-12`)** breakdown
- `reports/pm_10y_best_trades.csv` / `reports/pm_10y_best_latest_50_trades.csv` — Full & latest 50 trades (Rule 6)
