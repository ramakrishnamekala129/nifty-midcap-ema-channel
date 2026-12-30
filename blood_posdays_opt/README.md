# Blood 1-Year Positive-Days Optimizer (`blood_posdays_opt`)

Native [Blood](https://github.com/anomalyco/blood) (`v0.0.28`, pure `std`) optimizer built for **Rule 11 (Maximize Positive Trading Days)** across **304 Nifty 500 stocks (`₹300–₹3,000`)** over **250 trading days** (`2025-12-23` to `2026-12-29`).

## Search Space (1,620 combinations → 136 qualifying with `PF >= 1.15`, `trades >= 50`, `active_days >= 40`)
- **12 exit modes**: tight TPs (`SL1.0_TP1.0`, `SL1.5_TP1.0`, `SL2.0_TP1.0`, `SL2.0_TP1.5`, etc.), conservative **breakeven locks** (`SL1.5_BE0.6_TP2.0`, `SL1.5_BE0.8_TP2.5`, `SL1.5_BE1.0_EOD`, `SL1.0_BE0.5_TP1.5` — active SL checked *before* arming BE for the *next* bar, zero lookahead), and `SL1.0_ST` baseline.
- **5 ADX(14) modes**: `NO_ADX`, `NIFTY_1D>25`, `SECTOR_1H>25`, `SECTOR_1D>25`, `SECTOR_1D>25_DI` (strictly prior completed bar).
- **3 pivot zones** × **3 RVol thresholds (`1.5`, `2.0`, `3.0`)** × **3 directions (`BOTH`, `LONG_ONLY`, `SHORT_ONLY`)**.

## Build & Run

```bash
cd blood_posdays_opt
blood check
blood test
blood build -o posdays_opt
cd ..
./blood_posdays_opt/posdays_opt
```

## Key Winners (Full 1-Year, `0.06%` Round-Trip Cost Model)

| Rank | Strategy | Trades | WR % | Sum Net % | PF | 10-Slot DD % | Pos | Neg | No-Tr | **% Green** | Win/Loss Streak | OOS % Green / PF |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **1** | `SECTOR_1D>25_DI \| SHORT_ONLY \| S1_PLUS \| RVol>3.0 \| SL1.5_BE0.6_TP2.0` | 73 | **78.08%** | +20.29% | **2.08** | **0.43%** | 36 | 10 | 204 | **78.26%** | **15 / 2** | **86.96%** / 2.22 |
| **2** | `SECTOR_1D>25_DI \| BOTH \| R1_R2/S1_S2 \| RVol>3.0 \| SL1.5_BE0.6_TP2.0` | 80 | 75.00% | +20.67% | 1.86 | 0.60% | 43 | 16 | 191 | **72.88%** | 13 / 2 | 77.14% / 2.16 |
| **6** | `SECTOR_1D>25_DI \| BOTH \| R1/S1_PLUS \| RVol>3.0 \| SL1.5_BE0.6_TP2.0` *(Most total green days)* | 239 | 69.46% | +20.85% | 1.23 | 1.73% | **77** | 33 | 140 | **70.00%** | **16 / 3** | 72.41% / 1.37 |
| **8** | `SECTOR_1D>25 \| SHORT_ONLY \| S1_S2 \| RVol>3.0 \| SL2.0_TP1.0` *(No BE scratches)* | 64 | 70.31% | +12.87% | 1.53 | 0.56% | 36 | 16 | 198 | **69.23%** | 6 / 2 | 71.43% / 1.22 |
| **14** | `SECTOR_1D>25 \| SHORT_ONLY \| S1_S2 \| RVol>3.0 \| SL2.0_TP1.5` *(No BE, highest net)* | 64 | 65.63% | **+21.80%** | 1.78 | 0.52% | 35 | 17 | 198 | **67.31%** | 6 / 4 | 71.43% / 1.52 |

> **Real-fee note (`₹55/trade` at 5 slots × `₹50,000`)**: On Rank #1 (`BE_SL`: 37, `TP`: 19, `SL`: 11, `EOD`: 6), `BE_SL` (`+0.077%` avg gross) becomes a tiny scratch after `₹55` fees — real take-home net is **`+₹8,321` (`+16.6%`)** with **`22` positive / `24` negative days (`47.83%`)**. If using a flat ₹20/order broker, set the BE lock trigger slightly higher (e.g., lock `+0.20%` instead of `+0.10%`) or prefer pure TP modes (`SL2.0_TP1.0` / `SL2.0_TP1.5`).

## Outputs (`reports/`)
- `reports/posdays_1y_grid.csv` — All 136 qualifying strategies ranked by `% positive days`.
- `reports/posdays_1y_best_trades.csv` — Full **73 trades** of Rank #1.
- `reports/posdays_1y_best_latest_50_trades.csv` — Latest **50 trades** CSV (Rule 6).
