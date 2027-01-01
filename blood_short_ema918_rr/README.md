# 1-Month Short Reversal Study: `R1–R3` Breakout + `VWAP < Candle` + `EMA(9/18)` Cross Down (`blood_short_ema918_rr`)

Native **Blood `v0.0.28`** study testing **124 variants** (`2` VWAP definitions × `2` RVol filters × `31` SL/TP `R:R` exits) across **all `500 / 500` Nifty 500 stocks** for **December 2026 (`2026-12-01` to `2026-12-30`, `21` trading days)**.

## Rules
- **Setup:** Strictly causal T-1 Standard Floor Pivots (`>= 70` bar prior session). First `5m` bar closing above `R1`, `R2`, or `R3`.
- **Entry (SHORT at trigger bar close):** First subsequent bar where `EMA(9)` crosses down below `EMA(18)` AND:
  - `STRICT_LOW`: `vwap < low` (`n = 620`)
  - `VWAP_LT_CLOSE`: `vwap < close` (`n = 774`)
- **Exits (gap-aware SHORT SL `max(sl, open)`, SL checked before TP per Rule 16):**
  - `EOD` (`15:25` close)
  - `SL ∈ {0.5%, 0.75%, 1.0%, 1.5%, Swing High (0.25%–3.0%)}` × `TP ∈ {VWAP, 1:1, 1:1.5, 1:2, 1:2.5, 1:3}`

## Key Result
**0 of 124 combinations were profitable — even before fees (`0.000%` Gross).**
- **Least bad:** `VWAP_LT_CLOSE | ALL | s15_vw` (`n = 774`, Win `51.0%`, R:R `0.51:1`, Gross `-0.009%`, `0.06%` RT `-0.069%`, `0.11%` RT `-0.119%`, `PF 0.56`, Pos days `7/14 = 33.3%`).
- **Strict `vwap < low` best:** `s15_vw` (`n = 620`, Win `56.9%`, R:R `0.42:1`, Gross `-0.015%`, `0.06%` RT `-0.075%`, `0.11%` RT `-0.125%`, `PF 0.59`, Pos days `8/13 = 38.1%`).
- **Worst:** `STRICT_LOW | RVOL>=1.5 | ssw_r30` (`n = 131`, Win `32.8%`, `0.06%` RT `-0.248%`, `PF 0.34`).
- **Why it failed:** `EMA(9/18)` cross-down fires too late after the breakout peak, leaving too little room to VWAP (`0.42–0.54:1` R:R) while high-RVol breakouts frequently resume upward against wider targets (`1:1.5–1:3.0`).

## Outputs
- `reports/short_ema918_1m_dec2026_grid.csv` — All `124` variants ranked by mean return at `0.06%` RT.
- `reports/short_ema918_1m_dec2026_latest_50_trades.csv` — Latest `50` chronological `STRICT_LOW` trades (Rule 6).
