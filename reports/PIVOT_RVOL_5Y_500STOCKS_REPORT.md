# 5-Year Report: Nifty 500 Floor Pivot (`close > R1/R2/R3`) + ToD RVol & VWAP (2022–2026)

- **Universe:** **500 / 500 Nifty 500 stocks** (Upstox V3 `5m` regular session `09:15–15:25 IST`; *current* constituent list used retroactively — **survivorship bias applies**)
- **Window:** **1215** trading days (`2022-02-01` to `2026-12-30`), excluding shortened sessions (`< 70` bars)
- **Engine:** Native **Blood `v0.0.28`** (`blood_pivot_rvol_scan/main.blood`, `0` lint findings)
- **Total Events:** **`208,624`** (`T1 = 62,572`, `T2 = 10,122`, `T3_ctrl = 135,930`)
- **PDF Report:** `reports/STRATEGIES_AND_RVOL_5Y_500STOCKS_REPORT.pdf` (4 pages, full glossary/legends, charts, cost breakdown, Rule 18 audit)
- **CSVs:** `reports/pivot_rvol_5y_500stocks_summary.csv`, `reports/pivot_rvol_5y_500stocks_latest_50_trades.csv` (Rule 6)

## 1. Controlled RVol Ablation (`n = 208,624`)
| Cum RVol Bucket | n | HMLM (`>=2%/>=-1%`) | Med MFE / MAE | EOD Win% (`0.06%`) | EOD Mean (`0.06%`) | PF (`0.06%`) | EOD Mean (`0.11%`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| ALL (No RVol filter) | 208,624 | 24.8% | +1.19% / -0.65% | 39.3% | -0.218% | 0.71 | -0.268% |
| < 1.0x (Quiet) | 116,193 | 16.7% | +0.92% / -0.66% | 39.2% | -0.208% | 0.67 | -0.258% |
| 1.0x–1.5x (Normal) | 29,698 | 14.9% | +0.97% / -0.81% | 33.7% | -0.482% | 0.41 | -0.532% |
| >= 1.5x (High / T1) | 62,733 | 44.6% | +2.24% / -0.52% | 42.0% | -0.111% | 0.88 | -0.161% |
| >= 2.0x (Very High) | 37,044 | 45.3% | +2.39% / -0.57% | 41.4% | -0.151% | 0.85 | -0.201% |
| >= 3.0x (Extreme) | 18,675 | 47.1% | +2.69% / -0.62% | 40.4% | -0.226% | 0.81 | -0.276% |

## 2. Transaction Cost Sensitivity (`T1`, `n = 62,572`, EOD Exit)
| Cost Tier | RT Cost | ₹ / ₹50k Slot | Win % | Mean / Trade | Profit Factor | Payoff Ratio | Sum Trade % |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gross (no fees) | 0.000% | ₹0.00 | 43.5% | -0.049% | 0.94 | 1.19x | -3078.1% |
| Model Baseline | 0.060% | ₹30.00 | 42.1% | -0.109% | 0.88 | 1.21x | -6832.4% |
| Realistic Retail | 0.110% | ₹55.00 | 40.8% | -0.159% | 0.83 | 1.20x | -9961.0% |
| Stress Test (1.5×) | 0.165% | ₹82.50 | 39.7% | -0.214% | 0.78 | 1.18x | -13402.4% |

## 3. Daily Win/Loss & 10-Slot Portfolio (Rules 4, 10, 17)
| Variant | Exit | Cost | Pos / Neg / No-Trd | % Pos Days | Max W / L Strk | Trades | Port Ret % | Max DD % | Ann. Sharpe |
|---|---|---:|---|---:|---|---:|---:|---:|---:|
| T1 All (10-Slot) | EOD | 0.06% | 475 / 738 / 2 | 39.2% | 6 / 13 | 12,096 | -368.0% | -369.8% | -3.77 |
| T1 All (10-Slot) | EOD | 0.11% | 456 / 757 / 2 | 37.6% | 6 / 13 | 12,096 | -428.5% | -429.7% | -4.39 |
| T1 All (10-Slot) | EOD | 0.165% | 439 / 774 / 2 | 36.2% | 6 / 13 | 12,096 | -495.1% | -495.6% | -5.07 |
| T1 All <VWAP (10-Slot) | 1st <VWAP | 0.06% | 494 / 719 / 2 | 40.7% | 6 / 15 | 12,096 | -62.5% | -62.5% | -1.37 |
| T1 All <VWAP (10-Slot) | 1st <VWAP | 0.11% | 444 / 769 / 2 | 36.6% | 6 / 18 | 12,096 | -123.0% | -123.0% | -2.69 |
| T1 >10:30 EOD (10-Slot) | EOD | 0.06% | 577 / 633 / 5 | 47.7% | 8 / 11 | 10,781 | -35.8% | -60.8% | -0.62 |
| T1 >10:30 EOD (10-Slot) | EOD | 0.11% | 552 / 657 / 5 | 45.7% | 8 / 11 | 10,781 | -89.7% | -91.1% | -1.55 |
| T1 >10:30 <VWAP (10-Slot) | 1st <VWAP | 0.06% | 545 / 665 / 5 | 45.0% | 8 / 10 | 10,781 | -22.4% | -44.2% | -0.49 |
