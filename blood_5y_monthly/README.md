# Blood 5-Year Month-by-Month Backtest (`blood_5y_monthly`)

Native [Blood](https://github.com/anomalyco/blood) (`v0.0.28`, pure `std`) **5-year (`2022-01` to `2026-12`)** month-by-month backtester across the **Nifty 500** (`₹300–₹3,000` price filter, max `10` concurrent open positions/day) using **Upstox V3 `5m` / `1H` / `1D` OHLCV** data.

## Strategies Compared Side-by-Side
1. **`S1_NO_ADX_SL10_ST`**: `TOP10 | NO_ADX | BOTH | R1_R2/S1_S2 | RVol>3.0 | SL1.0_ST` (simplest max-profit baseline, 0 ADX filters)
2. **`S2_SEC1H_SL10_ST`**: `TOP10 | SEC_1H>25 | BOTH | R1_R2/S1_S2 | RVol>3.0 | SL1.0_ST` (1H sector ADX real-money leader)
3. **`S3_FREQ_HIGHWR`**: `TOP20 | NO_ADX | SHORT | S1_PLUS | RVol>3.0 | SL2.0_BE0.6_L0.20_TP2.0` (high-frequency fee-safe high-WR, 0 ADX filters)
4. **`S4_SIMPLE_GREEN`**: `TOP10 | SEC_1D>25 | SHORT | S1_S2 | RVol>2.0 | SL1.5_TP1.5` (simple 1-filter high-green)
5. **`S5_NO_ADX_GREEN`**: `TOP10 | NO_ADX | SHORT | S1_S2 | RVol>3.0 | SL2.0_TP1.5` (simple 0-filter high-green)
6. **`S6_PEAK_WR_DI`**: `TOP10 | SEC_1D>25_DI | SHORT | S1_PLUS | RVol>3.0 | SL1.5_BE0.6_TP2.0` (peak WR reference)

## Integrity & Cost Rules
- Neutral `|pct_chg|` daily ranking across combined Long+Short candidates before enforcing the `10`-position daily cap (Rule 16).
- Gap-aware conservative stop-loss fills (`min(sl, open)` long / `max(sl, open)` short); active SL checked before arming profit locks for subsequent bars.
- Excludes `15:30`/`15:35` zero-volume/auction candles (`09:15 <= hhmm <= 15:25`).
- Strictly prior completed `1H`/`1D` bars for ADX filters and prior 20 days for `RVol(20)`.
- Dual-cost reporting: **`0.06%` RT** model cost AND **`0.11%` RT** realistic Indian retail intraday brokerage/taxes (`₹55` on a `₹50,000` slot) (Rule 17).
- Full daily reporting: `pos_days`, `neg_days`, `no_trade_days`, `% positive days`, and max win/loss day streaks (Rule 10).

## Build & Run

```bash
export PATH="$HOME/.blood/bin:$PATH"
cd blood_5y_monthly
blood check --all-errors
blood test
blood build -o bt_5y_monthly
cd ..
./blood_5y_monthly/bt_5y_monthly
```

## Outputs (`reports/`)
- `reports/bt_5y_strategy_summary.csv` — Overall 5-year metrics for all 6 strategies
- `reports/bt_5y_yearly_breakdown.csv` — Year-by-year (`2022–2026`) breakdown
- `reports/bt_5y_monthly_all.csv` — Full month-by-month (`YYYY-MM`) breakdown for all 6 strategies
- `reports/bt_5y_best_trades.csv` / `reports/bt_5y_best_latest_50_trades.csv` — Full & latest 50 trades of the best `0.11%` net profit strategy
- `reports/bt_5y_highwr_trades.csv` / `reports/bt_5y_highwr_latest_50_trades.csv` — Full & latest 50 trades of `S3_FREQ_HIGHWR`
