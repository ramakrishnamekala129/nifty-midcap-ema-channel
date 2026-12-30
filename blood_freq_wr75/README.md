# Blood High-Frequency, Fee-Safe 75%+ WR Study (`blood_freq_wr75`)

Native [Blood](https://github.com/anomalyco/blood) (`v0.0.28`, pure `std`) 1-year optimizer (`250` trading days: `2025-12-23` to `2026-12-29`) built for **Rules 10–14**:
- **High trade frequency / slot utilization** (Rule 14): requires `trades >= 250/yr`, compares **`TOP10`** vs **`TOP20`** G/L candidate pools (still capped at max **10 concurrent positions/day**).
- **Fee-safe profit locks** (Rule 13): tests `+0.20%` and `+0.25%` lock cushions so winners clear **both** `0.06%` model cost **and** **`0.11%` realistic retail fees (`₹55/trade` on `₹50k` slot)**.
- **Simple, robust rules** (Rule 12): no DI stacking, no hybrid splitting, full 70/30 OOS validation.

## Build & Run

```bash
cd blood_freq_wr75
blood check
blood test
blood build -o freq_wr75
cd ..
./blood_freq_wr75/freq_wr75
```

## Key Findings (`reports/freq_wr75_1y_grid.csv`)

1. **Best High-Frequency High-WR Rule (Rank #1 — ZERO ADX, `517` trades!)**:
   - `TOP20 | NO_ADX | SHORT_ONLY | S1_PLUS | RVol>3.00 | SL2.0_BE0.6_L0.20_TP2.0`
   - `517` trades · `189/250` active days (`2.74` tr/day) · **`70.60%` WR (`0.06%`) / `68.67%` WR (`0.11%` real fee)**
   - Net: **`+38.26%` (PF `1.17`) @ `0.06%`** · **`+12.41%` (PF `1.05`, 10-slot DD `3.84%`) @ `0.11%`**
   - Daily (`0.11%`): **`115` pos / `74` neg / `61` no-trade (`60.85%` green)** · Streaks **`8W / 5L`**
   - OOS (`0.11%`): **`+7.36%` · PF `1.12` · WR `69.86%` · `63.64%` green**
2. **Best High-Frequency Profit Rule (Rank #3 — 1 ADX filter, `283` trades)**:
   - `TOP10 | SECTOR_1H>25 | BOTH | R1_R2/S1_S2 | RVol>3.00 | SL1.0_ST`
   - `283` trades · `158/250` active days (`1.79` tr/day) · **`+45.71%` net (PF `1.27`, 10-slot DD `1.68%`) @ `0.11%` real fee** · `62` pos / `96` neg / `92` no-trade (`39.24%` green) · OOS **`+15.97%` (PF `1.30`)**

## Outputs (`reports/`)
- `reports/freq_wr75_1y_grid.csv` — All 10 qualifying high-frequency strategies (`>= 250` trades/yr, `PF(0.11%) >= 1.05`).
- `reports/freq_wr75_1y_best_trades.csv` — Full **517 trades** of Rank #1.
- `reports/freq_wr75_1y_best_latest_50_trades.csv` — Latest **50 trades** CSV (Rule 6).
