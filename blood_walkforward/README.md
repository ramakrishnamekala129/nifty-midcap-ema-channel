# Blood 1-Year Backtest, 70/30 OOS & Rolling Walk-Forward (`blood_walkforward`)

Native [Blood](https://github.com/anomalyco/blood) (`v0.0.28`, pure `std`) validation suite covering **250 trading days** (`2025-12-23` to `2026-12-29`, after 20+ days of RVol warmup from `2025-11-15`) across **304 Nifty 500 stocks (`₹300–₹3,000`)** using **Upstox V3 `5m` OHLCV** data.

## Safeguards Built In
- Unbiased `|pct_chg|` daily ordering across combined Top-10 Gainers & Top-10 Losers before the max **10 concurrent positions/day** cap.
- Gap-aware conservative SL fills (`min(sl_price, bar.open)` long, `max(sl_price, bar.open)` short).
- Equal-weight 10-slot portfolio metrics (`port_net_pct = sum_net / 10`, `port_max_dd_pct = max_dd / 10`).
- `0.06%` round-trip intraday cost estimate.

## Build & Run

```bash
cd blood_walkforward
blood check
blood test
blood build -o wf
cd ..
./blood_walkforward/wf
```

## Key Findings (250 Trading Days)

- **Most Robust Single-Rule Strategy (Full 1Y)**: `ANY | BOTH | R1_R2/S1_S2 | RVol > 3.00 | EMA10_TRAIL` — `473` trades, `36.36%` WR, **`+35.72%` sum net (`+3.57%` 10-slot)**, PF **`1.16`**, **`1.30%` 10-slot MaxDD**, Ret/DD **`2.76`**, worst **`-1.06%`**.
- **Highest Total Return Single-Rule (Full 1Y)**: `CURRENT_ALL | BOTH | R1_R2/S1_S2 | RVol > 3.00 | SL1.0_ST` — `465` trades, **`+60.72%` sum net (`+6.07%` 10-slot)**, PF **`1.21`**, **`2.21%` 10-slot MaxDD**, Ret/DD **`2.74`**, worst **`-1.06%`**.
- **Best 70/30 OOS Survivor (from IS Top 10)**: `NEW_FLIP | BOTH | R1_R2/S1_S2 | RVol > 3.00 | EMA10_TRAIL` — IS `+11.94%` (PF `1.15`) → OOS **`+14.44%` (PF `1.36`)**, worst **`-1.06%`**.
- **Fixed Hybrid Playbook (Full 1Y)** *(note: rule discovered on recent 3m period overlapping OOS)*: `453` trades, **`+63.77%` sum net (`+6.38%` 10-slot)**, PF **`1.27`**, **`2.24%` 10-slot MaxDD**, Ret/DD **`2.85`** (IS `+8.16%` PF `1.05`; OOS `+55.61%` PF `1.78`).
- **Rolling Walk-Forward (`Train=60d, Test=20d, Step=20d`)**: `9` folds (`2` positive), `255` stitched OOS trades, **`-44.16%` sum net (`-4.42%` 10-slot)**, PF `0.75` — proving that re-optimizing direction (`LONG_ONLY` vs `SHORT_ONLY`) every 60 days overfits to the prior regime.

## Reports (`reports/`)
- `reports/wf_1y_grid_full.csv` — Full 1-year 972-config grid summary.
- `reports/wf_1y_is_oos_split.csv` — 70/30 IS vs OOS comparison.
- `reports/wf_1y_folds.csv` — 9-fold rolling Walk-Forward table.
- `reports/wf_1y_oos_trades.csv` & `reports/wf_1y_oos_latest_50_trades.csv` — Stitched WFA unseen OOS trades.
- `reports/wf_1y_hybrid_trades.csv` & `reports/wf_1y_hybrid_latest_50_trades.csv` — Full 1-year Hybrid Playbook trades.
