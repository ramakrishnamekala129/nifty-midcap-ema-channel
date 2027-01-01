# Floor Pivot (`R1–R3`) + Time-of-Day `RVol` & `VWAP` Scanner (`blood_pivot_rvol_scan`)

Native **Blood `v0.0.28`** scanner evaluating strictly causal **T-1 Standard Floor Pivots (`PP, R1, R2, R3`)**, **20-prior-trading-day time-of-day matched `Cum RVol`**, and **intraday causal `VWAP`** on NSE `5m` regular-session candles (`09:15–15:25 IST`, excluding shortened sessions `< 70` bars and `15:30`/`15:35` auction bars).

## Methodology
- **Universe:** Complete **`500 / 500`** Nifty 500 stocks cached in `data/cache/upstox_5m/<SYMBOL>.csv` (5Y: `2022-01` to `2026-12`, Upstox V3 `5m`; *current* constituent list used retroactively — survivorship bias flagged).
- **Touch Rule:** First `5m` bar closing strictly above `R1`, `R2`, or `R3` (`close > level`, tie-break `R1 < R2 < R3`). Entry = touch bar close.
- **Groups:**
  - `T1`: `Cum RVol >= 1.5x` at first `close > R1/R2/R3`.
  - `T2`: `EOD RVol >= 1.5x`, `Cum RVol < 1.5x` at all first touches.
  - `T3`: Quiet control (`Cum RVol < 1.5x` and `EOD RVol < 1.5x`).
- **Exits Tested (gap-aware SL per Rule 16):**
  1. `EOD` (`15:25` close)
  2. `Fixed -1.0% SL` (`min(sl, open)` conservative fill)
  3. `1st Close < Touch Pivot`
  4. `1st Close < VWAP`
  5. `2 consec Closes < VWAP`
- **Dual-Cost + Stress Testing (Rules 17 & 18):** `0.000%` Gross, `0.060%` RT Model (`₹30` per `₹50k` slot), `0.110%` RT Realistic Retail (`₹55` per `₹50k` slot), `0.165%` RT `1.5×` Stress (`₹82.50` per `₹50k` slot).

## Build & Run
```bash
cd blood_pivot_rvol_scan
blood check --all-errors
blood lint
blood build -o pivot_rvol_scan
cd ..
./blood_pivot_rvol_scan/pivot_rvol_scan
```

## Key Findings (5Y: `2022-02-01` to `2026-12-30`, `1,215` Days, `208,624` Events)
- **RVol Screening Power:** `HMLM` (`MFE >= +2%`, `MAE >= -1%`) rises from **`16.7%`** (`< 1.0x`) → **`44.6%`** (`>= 1.5x`) → **`47.1%`** (`>= 3.0x`).
- **Realized Risk-to-Reward (`T1`, `n = 62,572`):** Stop-based exits achieve `1.9:1` to `3.0:1` R:R (`2 consec < VWAP` gross `PF 1.07`, `+0.038%`/trade), but flip negative after fees (`-0.022%` at `0.06%` RT; `-0.072%` at `0.11%` RT).
- **Rule 18 Status:** **REJECTED** for blind breakout-buy trading. Use `Cum RVol >= 1.5x` as a **volatility / mover screener** only, paired with pullback/retest or fade entries.

## Outputs
- 5-page PDF Report (with Glossary, Charts, Cost Tiers, Rule 18 Audit & Risk-to-Reward Page 5): [STRATEGIES_AND_RVOL_5Y_500STOCKS_REPORT.pdf](../reports/STRATEGIES_AND_RVOL_5Y_500STOCKS_REPORT.pdf)
- 5Y Markdown Report: [PIVOT_RVOL_5Y_500STOCKS_REPORT.md](../reports/PIVOT_RVOL_5Y_500STOCKS_REPORT.md)
- 5Y CSVs: `reports/pivot_rvol_5y_500stocks_summary.csv`, `reports/pivot_rvol_5y_500stocks_all_t1_trades.csv` (`62,572` `T1` trades, `6.7 MB`), `reports/pivot_rvol_5y_500stocks_all_events.csv.gz` (`208,624` total events, `6.9 MB`), `reports/pivot_rvol_5y_500stocks_latest_50_trades.csv`
- Earlier 1D / 1M / 6M reports in `reports/`: `PIVOT_RVOL_SCAN_2026-12-30.md`, `PIVOT_RVOL_1M_REPORT_DEC2026.md`, `PIVOT_RVOL_6M_REPORT_H2_2026.md`.
