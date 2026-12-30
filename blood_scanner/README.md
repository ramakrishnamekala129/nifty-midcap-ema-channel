# Blood Scanner & Supertrend Signal Study (`blood_scanner`)

Native [Blood](https://github.com/anomalyco/blood) (`v0.0.28`) implementation for the **Nifty 500** first-30-minute momentum scanner and **Supertrend new vs current signal** backtest comparison.

## Rules & Methodology

| Parameter | Value |
|---|---|
| Language | Blood (`v0.0.28`), pure `std` |
| Universe | Nifty 500 (`data/nifty_500.csv`) mapped to Upstox `NSE_EQ` instruments |
| Price filter | **₹300.00 – ₹3,000.00** (checked both in manifest and on each trade day at `09:45 IST`) |
| Data source | Upstox V3 `5m` historical OHLCV (`data/cache/upstox_5m/<SYMBOL>.csv`) |
| History & warmup | ~3.5 months (`2026-09-15` to `2026-12-30`), 20-day RVol warmup |
| Scan window | Latest **30 trading days**, day by day |
| First-30m window | `09:15–09:40` IST bar timestamps (6 `5m` candles, closing at `09:45 IST`) |
| Top candidates | Top **10 gainers** & Top **10 losers** by `% change` from previous trading day's close |
| Pivots | Classic Floor Pivots (`PP, R1–R3, S1–S3`) from previous day's `H/L/C` |
| Pivot condition | Gainers: `Close_0945 >= R1` (`R1_R2`, `R2_R3`, `ABOVE_R3`); Losers: `Close_0945 <= S1` (`S1_S2`, `S2_S3`, `BELOW_S3`) |
| Relative Volume | `RVol > 1.5` (`first-30m volume / prior 20-day avg first-30m volume`) |
| EMA filter | `EMA(10)` on `5m` close (`Close > EMA10` long, `Close < EMA10` short) |
| Supertrend | `ATR(10, Wilder)` × `3.0` on `5m` candles |
| Signal buckets | `NEW_FLIP` (fresh flip during `09:15–09:40`), `ALREADY_TRENDING` (already aligned before `09:15`), `CURRENT_ALL` (`NEW_FLIP + ALREADY_TRENDING`), `NO_ST_FILTER` (baseline), `OPPOSITE_ST` |
| Max concurrent positions | **10** per day |
| Backtest exit | First of Supertrend reversal (`ST_REV`) or intraday square-off at `15:15 IST` (`EOD`, `15:10` bar close) |
| Transaction cost | `0.06%` round-trip intraday estimate |

## Build & Run

From the repository root:

```bash
cd blood_scanner
blood check
blood test
blood build -o scanner
cd ..
./blood_scanner/scanner
```

## Outputs

- `output/daily_top10_scan_30d.csv` — Day-by-day Top 10 gainers & losers across the latest 30 trading days with pivots, RVol, EMA10, Supertrend bucket, and simulated intraday returns.
- `output/supertrend_backtest_trades.csv` — Trade-by-trade backtest log (at least the latest 50 trades).
- `output/supertrend_comparison.csv` — Summary comparison of `NEW_FLIP` vs `ALREADY_TRENDING` vs `CURRENT_ALL` vs `NO_ST_FILTER` vs `OPPOSITE_ST`.
