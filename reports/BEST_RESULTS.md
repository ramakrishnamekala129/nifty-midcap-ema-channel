# Best Verified Results Summary

All results below were generated natively in **Blood (`v0.0.28`, pure `std`)** using real **Upstox V3 `5m` / `1H` / `1D` OHLCV** data on **Nifty 500** stocks filtered to **₹300–₹3,000** (`304` stocks), with:
- Unbiased `|pct_chg|` daily ordering across combined Top-10 Gainers & Top-10 Losers before the daily position cap (max `10` concurrent positions/day)
- Zero lookahead (`RVol(20)` uses prior 20 days; `1D` ADX uses prior trading day; `1H` ADX uses prior day's last completed `1H` bar)
- Gap-aware conservative stop-loss fills (`min(sl_price, bar.open)` long / `max(sl_price, bar.open)` short)
- `0.06%` round-trip intraday cost model (plus realistic ₹20/order + 0.03% fee sensitivity below)

---

## 1. Real-Money Winner for ₹50,000 Capital @ 5× Margin (`5 Slots × ₹50,000`)

Over **250 trading days** (`2025-12-23` to `2026-12-29`), using realistic Indian discount-broker intraday fees (`₹40 RT + 0.03%` taxes ≈ `₹55/trade` at ₹50,000 size):

| Strategy *(all `BOTH`, `R1_R2/S1_S2`, `RVol > 3.0`, `1.0%` SL)* | Trades | WR | PF | Gross P&L | Net (`0.06%`) | Real Fees | **Real Take-Home Net** | Max DD (`5×`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`SL1.0_ST` + `SECTOR_1H_ADX > 25`** *(Best Real-Money Net)* | **280** | 36.07% | **1.37** | `+₹37,975` | `+₹29,575` (`+59.2%`) | `₹15,400` | **`+₹22,575` (`+45.1%`)** | **`₹8,000` (`16.0%`)** |
| **`SL1.0_ST` + `SECTOR_1D_ADX > 25 + DI`** *(Highest PF / Lowest DD)* | **77** | **41.56%** | **1.75** | `+₹18,015` | `+₹15,705` (`+31.4%`) | **`₹4,235`** | **`+₹13,780` (`+27.6%`)** | **`₹4,800` (`9.6%`)** |
| Highest Profit Hybrid *(paper-trade first)* | 453 | 34.66% | 1.27 | `+₹45,474` | `+₹31,884` (`+63.8%`) | `₹24,915` | `+₹20,559` (`+41.1%`) | `₹11,177` (`22.4%`) |
| Highest Profit Single Rule (`CURRENT_ALL` · `SL1.0_ST`) | 465 | 33.55% | 1.21 | `+₹44,310` | `+₹30,360` (`+60.7%`) | `₹25,575` | `+₹18,735` (`+37.5%`) | `₹11,050` (`22.1%`) |

> **Important**: Running **10 slots × ₹25,000** with a ₹20/order broker erodes **95–99%** of the raw 450+ trade strategies (`+₹68` and `+₹1,219` net after `₹21.5k–₹22k` fees). Use **5 slots × ₹50,000** (only `2/201` active days in the Hybrid test exceeded 5 signals).

---

## 2. Full 1-Year Backtest (`2025-12-23` to `2026-12-29`, 250 Days)

Source: [wf_1y_grid_full.csv](wf_1y_grid_full.csv) & [wf_1y_is_oos_split.csv](wf_1y_is_oos_split.csv)

- **Most Robust Single Rule**: `ANY | BOTH | R1_R2/S1_S2 | RVol > 3.00 | EMA10_TRAIL` — `473` trades · `36.36%` WR · `+35.72%` sum (`+3.57%` 10-slot) · PF `1.16` · DD `1.30%` · Ret/DD **`2.76`** · Worst `-1.06%`.
- **Highest Profit Single Rule**: `CURRENT_ALL | BOTH | R1_R2/S1_S2 | RVol > 3.00 | SL1.0_ST` — `465` trades · `33.55%` WR · **`+60.72%` sum (`+6.07%` 10-slot)** · PF `1.21` · DD `2.21%` · Ret/DD `2.74` · Worst `-1.06%`.
- **Best 70/30 OOS Survivor (from IS Top 10)**: `NEW_FLIP | BOTH | R1_R2/S1_S2 | RVol > 3.00 | EMA10_TRAIL` — IS `+11.94%` (PF `1.15`) → OOS **`+14.44%` (PF `1.36`)**, worst `-1.06%`.
- **Fixed Hybrid Playbook** (`LONG R1_R2 RVol>3.0 EMA10_TRAIL` + `SHORT S2_PLUS RVol>3.0 NEW_FLIP SL1.0_ST`): `453` trades · **`+63.77%` sum (`+6.38%` 10-slot)** · PF `1.27` · DD `2.24%` · Ret/DD **`2.85`** *(IS `+8.16%`, OOS `+55.61%` — note recent 3m overlap with discovery window)*.
- **Rolling Walk-Forward (`Train=60d, Test=20d, Step=20d`)**: `9` folds (`2` positive), `255` stitched OOS trades, `-44.16%` sum (`-4.42%` 10-slot), PF `0.75` — proving **never** to re-optimize into `LONG_ONLY` / `SHORT_ONLY` every 60 days.

---

## 3. 1-Year ADX(14) Ablation Findings

Source: [adx_1y_ablation.csv](adx_1y_ablation.csv)

- **Improves Strongly**:
  - `SECTOR_1H_ADX > 25`: keeps **95–97%** of full-year profit while cutting ~40% of trades (`SL1.0_ST`: PF `1.21 → 1.37`, DD `2.21% → 1.60%`, Ret/DD **`2.74 → 3.70`**).
  - `NIFTY_1D_ADX > 25`: on `EMA10_TRAIL`, **98% of the entire year's profit (`+35.03%` of `+35.72%`, PF `1.43`)** occurred when Nifty `1D` ADX > 25 (vs `+0.70%`, PF `1.01` when ≤ 25).
  - `SECTOR_1D_ADX > 25 + DI`: highest quality (`SL1.0_ST`: PF **`1.75`**, WR **`41.56%`**, 10-slot DD **`0.96%`**).
- **Decreases / Hurts**:
  - `STOCK_5M_ADX > 25`, `NIFTY_1H_ADX > 25`, and requiring `+DI / -DI` alignment on Nifty (`1D`/`1H`) or `SECTOR_1H`.

---

## 4. Short-Horizon Reference Studies

- **30-Day Scanner (`2026-11-16` to `2026-12-29`)** — [supertrend_comparison.csv](supertrend_comparison.csv):
  - `ALREADY_TRENDING` ALL: `126` trades · `40.48%` WR · `+3.19%` net · PF `1.03` (beats `NEW_FLIP` ALL: `-12.24%`, PF `0.88`).
- **3-Month Optimizer (`2026-09-23` to `2026-12-29`, 65 days)** — [backtest_3m_grid_summary.csv](backtest_3m_grid_summary.csv):
  - Best Ret/DD (`5.09`): `ANY | LONG_ONLY | R1_R2 | RVol > 3.00 | EMA10_TRAIL` — `89` trades · `+34.45%` sum (`+3.45%` 10-slot) · PF `1.84` · 10-slot DD `0.68%` · Worst `-1.06%`.
  - Best Short-Only: `NEW_FLIP | SHORT_ONLY | S2_PLUS | RVol > 3.00 | ST_ONLY` — `38` trades · `+24.07%` sum (`+2.41%` 10-slot) · PF `2.05`.

---

## 5. Positive-Days Optimizer (Rule 11 — Maximize Green Days)

Source: [posdays_1y_grid.csv](posdays_1y_grid.csv) (`1,620` combos, `136` qualifying with `PF >= 1.15`, `trades >= 50`, `active_days >= 40`)

| Rank | Strategy | Trades | WR % | Sum Net % | PF | 10-Slot DD % | Pos | Neg | No-Tr | **% Green** | Win/Loss Streak | OOS % Green / PF |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **1** | `SECTOR_1D>25_DI \| SHORT_ONLY \| S1_PLUS \| RVol>3.0 \| SL1.5_BE0.6_TP2.0` | 73 | **78.08%** | +20.29% | **2.08** | **0.43%** | 36 | 10 | 204 | **78.26%** | **15 / 2** | **86.96%** / 2.22 |
| **2** | `SECTOR_1D>25_DI \| BOTH \| R1_R2/S1_S2 \| RVol>3.0 \| SL1.5_BE0.6_TP2.0` | 80 | 75.00% | +20.67% | 1.86 | 0.60% | 43 | 16 | 191 | **72.88%** | 13 / 2 | 77.14% / 2.16 |
| **6** | `SECTOR_1D>25_DI \| BOTH \| R1/S1_PLUS \| RVol>3.0 \| SL1.5_BE0.6_TP2.0` *(Most green days)* | 239 | 69.46% | +20.85% | 1.23 | 1.73% | **77** | 33 | 140 | **70.00%** | **16 / 3** | 72.41% / 1.37 |
| **8** | `SECTOR_1D>25 \| SHORT_ONLY \| S1_S2 \| RVol>3.0 \| SL2.0_TP1.0` *(No BE)* | 64 | 70.31% | +12.87% | 1.53 | 0.56% | 36 | 16 | 198 | **69.23%** | 6 / 2 | 71.43% / 1.22 |
| **14** | `SECTOR_1D>25 \| SHORT_ONLY \| S1_S2 \| RVol>3.0 \| SL2.0_TP1.5` *(No BE, top net)* | 64 | 65.63% | **+21.80%** | 1.78 | 0.52% | 35 | 17 | 198 | **67.31%** | 6 / 4 | 71.43% / 1.52 |

- **Real-fee audit (`₹55/trade` @ 5× `₹50,000`) on Rank #1**: `BE_SL` (`n=37`, `+0.077%` avg gross) becomes a tiny scratch after `₹55` fees → **Real Net: `+₹8,321` (`+16.6%`)**, `22` pos / `24` neg days (`47.83%`). For flat ₹20/order brokers, use `SL2.0_TP1.5` (`+1.5%` TP, no BE scratches) or raise the BE lock cushion to `+0.20%`.

### Top `RVol > 1.50` Strategies (1-Year, `250` Days)
- **Rank #9 (Highest `% Green` at `RVol > 1.50`)**: `SECTOR_1D>25_DI | SHORT_ONLY | S1_PLUS | RVol>1.50 | SL1.5_BE0.6_TP2.0` — `149` trades · `72.48%` WR · `+12.73%` sum (`+1.27%` 10-slot) · PF `1.24` · DD `0.79%` · **`47` pos / `21` neg / `182` no-trade (`69.12%` green)** · Win/Loss streak **`8 / 3`** · OOS `+6.23%` / PF `1.19` / **`71.43%` green**.
  - *Real-fee audit (`₹55/trade` @ 5× `₹50k`)*: Gross `+₹10,832` − Fees `₹8,195` = **`+₹2,637` (`+5.3%`)** (`31` pos / `37` neg, `45.59%` green).
- **Rank #27 (Most Green Days at `RVol > 1.50` BE)**: `SECTOR_1D>25 | SHORT_ONLY | S1_S2 | RVol>1.50 | SL1.5_BE0.6_TP2.0` — `139` trades · `69.78%` WR · `+13.74%` sum · PF `1.26` · **`56` pos / `30` neg / `164` no-trade (`65.12%` green)** · OOS **`+13.77%` / PF `1.55` / `68.18%` green**.
- **Rank #107 (Best Pure TP Profit at `RVol > 1.50`, No BE)**: `SECTOR_1D>25 | SHORT_ONLY | S1_S2 | RVol>1.50 | SL1.5_TP1.5` — `139` trades · `57.55%` WR · **`+22.09%` sum (`+2.21%` 10-slot)** · PF **`1.30`** · Ret/DD **`1.76`** · **`45` pos / `41` neg / `164` no-trade (`52.33%` green)** · OOS **`+11.37%` / PF `1.29` / `56.82%` green**.
- Trade logs: [posdays_1y_rvol15_best_trades.csv](posdays_1y_rvol15_best_trades.csv) (`149` trades) & [posdays_1y_rvol15_best_latest_50_trades.csv](posdays_1y_rvol15_best_latest_50_trades.csv) (latest `50`).

---

## 6. Simple & Effective Winners (Anti-Overfitting — Rule 12)

Stripping away stacked filters (no DI direction, no BE scratch locks, no L/S hybrid splitting, no rolling re-optimization), these **4 simple, high-sample rules** all stayed profitable in **both** Full 1-Year (`250d`) **and** unseen 30% OOS (`75d`):

| Goal | Simple Strategy *(fewest rules)* | Trades | WR % | Sum Net % | PF | 10-Slot DD % | **Pos / Neg / No-Tr** | **% Green** | Win/Loss Streak | OOS Sum % / PF / % Green |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **Simplest Max Profit** *(no ADX)* | `NO_ADX \| BOTH \| R1_R2/S1_S2 \| RVol>3.0 \| SL1.0_ST` | **473** | 33.83% | **+59.17%** | 1.21 | 2.21% | 84 / 131 / 35 | 39.07% | 3 / 6 | **`+27.73%`** / 1.31 / 39.68% |
| **Best Balanced (1 filter)** | `SECTOR_1H>25 \| BOTH \| R1_R2/S1_S2 \| RVol>3.0 \| SL1.0_ST` | **283** | 36.40% | **+59.86%** | **1.37** | **1.60%** | 62 / 96 / 92 | 39.24% | 4 / 11 | **`+20.42%`** / **1.40** / 41.67% |
| **Best Simple High-Green (1 filter)** | `SECTOR_1D>25 \| SHORT_ONLY \| S1_S2 \| RVol>2.0 \| SL1.5_TP1.5` | **104** | **60.58%** | +25.18% | **1.49** | **0.76%** | **42 / 32 / 176** | **56.76%** | **4 / 4** | **`+10.68%`** / **1.42** / **61.11%** |
| **Best Simple High-Green (no ADX)** | `NO_ADX \| SHORT_ONLY \| S1_S2 \| RVol>3.0 \| SL2.0_TP1.5` | **152** | **60.53%** | +19.25% | 1.21 | 1.53% | **67 / 43 / 140** | **60.91%** | **8 / 4** | **`+5.06%`** / 1.18 / **65.63%** |

> **Why these beat the heavily filtered winners**: Every rule above uses `104–473` trades, requires zero narrow threshold stacking, avoids tiny `BE_SL` fee scratches, and held its edge **both** in-sample and out-of-sample.

---

## 7. High-Frequency, Fee-Safe Win-Rate Study (Rules 13 & 14)

Source: [freq_wr75_1y_grid.csv](freq_wr75_1y_grid.csv) (`TOP10` vs `TOP20` pool, `trades >= 250/yr`, tested at **both** `0.06%` model cost and **`0.11%` realistic retail fee = `₹55/₹50k`**)

| Rank | Pool | Strategy | Trades | Active (Tr/d) | WR (`0.06%` / `0.11%`) | Sum (`0.06%` / `0.11%`) | PF (`0.11%`) | 10-Slot DD (`0.11%`) | **Pos / Neg / No-Tr (`0.11%`)** | **% Green (`0.11%`)** | Win/Loss Strk | OOS (`0.11%`) Sum / PF / WR |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **#1** | `TOP20` | `NO_ADX \| SHORT_ONLY \| S1_PLUS \| RVol>3.0 \| SL2.0_BE0.6_L0.20_TP2.0` | **517** | 189 (`2.74`) | **70.60% / 68.67%** | **+38.26% / +12.41%** | 1.05 | 3.84% | **115 / 74 / 61** | **60.85%** | **8 / 5** | **`+7.36%` / `1.12` / `69.86%`** |
| **#2** | `TOP10` | `NO_ADX \| SHORT_ONLY \| S1_PLUS \| RVol>3.0 \| SL2.0_BE0.6_L0.20_TP2.0` | **441** | 185 (`2.38`) | **70.29% / 68.48%** | +13.09% (`0.11%`) | 1.07 | 4.11% | **111 / 74 / 65** | **60.00%** | 8 / 7 | **`+7.20%` / `1.14` / `70.16%`** |
| **#3** | `TOP10` | `SECTOR_1H>25 \| BOTH \| R1_R2/S1_S2 \| RVol>3.0 \| SL1.0_ST` | **283** | 158 (`1.79`) | 36.40% / 36.40% | **`+45.71%` (`0.11%`)** | **1.27** | **1.68%** | 62 / 96 / 92 | 39.24% | 4 / 11 | **`+15.97%` / `1.30` / `33.71%`** |
| **#7** | `TOP10` | `NO_ADX \| BOTH \| R1_R2/S1_S2 \| RVol>3.0 \| SL1.0_ST` | **473** | **215** (`2.20`) | 33.83% / 33.83% | **`+35.52%` (`0.11%`)** | 1.12 | 3.16% | 81 / 134 / 35 | 37.67% | 3 / 6 | **`+20.43%` / `1.22` / `31.51%`** |

- Trade logs: [freq_wr75_1y_best_trades.csv](freq_wr75_1y_best_trades.csv) (`517` trades) & [freq_wr75_1y_best_latest_50_trades.csv](freq_wr75_1y_best_latest_50_trades.csv) (latest `50`).

---

## 8. 1-Year Month-by-Month Backtest & Rule 18 Audit (`blood_5y_monthly/`)

Freshly fetched **304 / 304 Nifty 500 stocks (₹300–₹3,000)** from Upstox V3 (`2025-12-30` to `2026-12-30`, **`247` trading days**, **`6,052,197` 5m bars**). Source: [bt_5y_strategy_summary.csv](bt_5y_strategy_summary.csv) & [bt_5y_monthly_all.csv](bt_5y_monthly_all.csv).

| Strategy | Trades | Active | WR (`0.06%`/`0.11%`) | Sum (`0.06%`/`0.11%`) | PF (`0.06%`/`0.11%`) | 10-Slot DD (`0.11%`) | Pos / Neg / No-Tr (`0.11%`) | % Green (`0.11%`) | Streaks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`S3_FREQ_HIGHWR`** *(Best `0.11%` Net)* | **517** | 188 | **70.60% / 68.67%** | **`+40.06%` / `+14.21%`** | 1.18 / 1.06 | 3.71% | **115 / 73 / 59** | **61.17%** | 8W / 5L |
| **`S6_PEAK_WR_DI`** | 74 | 47 | 29.73% / 29.73% | `+16.77%` / `+13.07%` | **1.80 / 1.55** | **0.50%** | 22 / 25 / 200 | 46.81% | 5W / 5L |
| **`S2_SEC1H_SL10_ST`** *(EMA-only entry)* | 503 | 192 | 32.60% / 32.41% | `+36.44%` / `+11.29%` | 1.12 / 1.03 | 4.62% | 80 / 112 / 55 | 41.67% | 5W / 9L |
| `S5_NO_ADX_GREEN` | 276 | 152 | 56.88% / 56.52% | `+10.81%` / `-2.99%` | 1.06 / 0.98 | 2.76% | 84 / 68 / 95 | 55.26% | 8W / 4L |
| `S4_SIMPLE_GREEN` | 172 | 100 | 51.74% / 51.16% | `+0.64%` / `-7.96%` | 1.01 / 0.93 | 1.93% | 47 / 53 / 147 | 47.00% | 4W / 5L |
| `S1_NO_ADX_SL10_ST` *(EMA-only entry)* | 878 | 243 | 31.21% / 30.98% | `+15.00%` / `-28.90%` | 1.03 / 0.95 | 8.63% | 90 / 153 / 4 | 37.04% | 7W / 10L |

> *Note*: In `blood_5y_monthly`, `S1`/`S2` omitted the `ST` entry-direction check used in earlier `CURRENT_ALL` runs (`blood_walkforward`), increasing trade count and lowering PF relative to Section 1.

### `S3_FREQ_HIGHWR` Month-by-Month (`8 / 12` Full Months of 2026 Positive @ `0.11%` RT)

| Month | Days | Trades | Active | WR (`0.06%`/`0.11%`) | Sum (`0.06%`/`0.11%`) | PF (`0.11%`) | DD (`0.11%`) | Pos / Neg / No-Tr (`0.11%`) | % Green (`0.11%`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2025-12` *(2d)* | 2 | 2 | 1 | 100.00% / 100.00% | `+2.08%` / `+1.98%` | 99.99 | 0.00% | 1 / 0 / 1 | 100.00% |
| `2026-01` | 20 | 65 | 17 | 72.31% / 67.69% | `-2.82%` / `-6.07%` | 0.80 | 1.31% | 10 / 7 / 3 | 58.82% |
| **`2026-02`** | 21 | 46 | 16 | **82.61% / 82.61%** | **`+26.33%` / `+24.03%`** | **3.59** | 0.42% | **13 / 3 / 5** | **81.25%** |
| `2026-03` | 19 | 22 | 13 | 63.64% / 63.64% | `-4.54%` / `-5.64%` | 0.58 | 1.26% | 10 / 3 / 6 | 76.92% |
| **`2026-04`** | 20 | 29 | 16 | 72.41% / 72.41% | `+8.51%` / `+7.06%` | 1.72 | 0.49% | 10 / 6 / 4 | 62.50% |
| `2026-05` | 19 | 65 | 19 | 69.23% / 66.15% | `+5.50%` / `+2.25%` | 1.08 | 0.71% | 10 / 9 / 0 | 52.63% |
| `2026-06` | 21 | 25 | 11 | 64.00% / 64.00% | `-5.16%` / `-6.41%` | 0.63 | 1.41% | 6 / 5 / 10 | 54.55% |
| `2026-07` | 23 | 58 | 19 | 55.17% / 51.72% | `-19.87%` / `-22.77%` | 0.37 | 2.28% | 6 / 13 / 4 | 31.58% |
| `2026-08` | 21 | 49 | 16 | 73.47% / 73.47% | `+6.45%` / `+4.00%` | 1.19 | 0.42% | 9 / 7 / 5 | 56.25% |
| `2026-09` | 21 | 36 | 15 | 66.67% / 63.89% | `+2.83%` / `+1.03%` | 1.05 | 0.92% | 9 / 6 / 6 | 60.00% |
| **`2026-10`** | 20 | 50 | 17 | **78.00% / 74.00%** | **`+10.60%` / `+8.10%`** | 1.44 | 0.60% | **12 / 5 / 3** | **70.59%** |
| `2026-11` | 19 | 44 | 16 | 68.18% / 68.18% | `+3.72%` / `+1.52%` | 1.10 | 0.54% | 11 / 5 / 3 | 68.75% |
| **`2026-12`** | 21 | 26 | 12 | **80.77% / 80.77%** | **`+6.43%` / `+5.13%`** | **1.76** | **0.20%** | 8 / 4 / 9 | 66.67% |

### Rule 18 (`VALIDATION_RULES`) Audit on `S3_FREQ_HIGHWR`
- **`min_trades >= 300`**: **PASS** (`517`)
- **Net profit after costs**: **PASS** (`+40.06%` @ `0.06%`, `+14.21%` @ `0.11%`)
- **Chronological 70/30 OOS (`n=156`)**: **PASS** (`+0.1511%/tr`, PF `1.40` @ `0.06%`; `+0.1011%/tr`, PF `1.26` @ `0.11%`)
- **Bootstrap 95% CI lower > 0**: **FAIL** (`[-0.0333%, +0.1860%]` @ `0.06%`; `[-0.0833%, +0.1360%]` @ `0.11%`)
- **`1.5×` Cost Stress**: **PASS** @ `0.09%` RT (`+24.55%`), **FAIL** @ `0.165%` RT (`-14.23%`)
- **Preferred PF `>= 1.50` / Sharpe `>= 1.50`**: **FAIL** (`PF 1.18 / Sharpe 1.41` @ `0.06%`; `PF 1.06 / Sharpe 0.50` @ `0.11%`)
- **Monte Carlo 95th-pct DD (10-slot)**: `3.25%` (`0.06%`) / `4.07%` (`0.11%`)
- **Survivorship bias**: **WARN** (uses current Nifty 500 constituents)
- Trade logs: [bt_5y_best_trades.csv](bt_5y_best_trades.csv) (`517` trades) & [bt_5y_best_latest_50_trades.csv](bt_5y_best_latest_50_trades.csv) (latest `50`).

---

## 9. Market Participant Behaviour & Strategic Interaction Engine (`blood_game_theory/`)

Tested all **4 game theory pillars** natively in Blood (`v0.0.28`) across **304 / 304 Nifty 500 stocks (`₹300–₹3,000`, `2025-12-30` to `2026-12-30`, `247` days)**. Source: [gt_comparison.csv](gt_comparison.csv).

| Strategy | Trades | Active | WR (`0.06%`/`0.11%`) | Sum (`0.06%`/`0.11%`) | Minimax `0.11%` | PF (`0.06%`/`0.11%`) | 10-Slot DD (`0.11%`) | Pos / Neg / No-Tr (`0.11%`) | % Green (`0.11%`) | Streaks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`GT2_PRISONER_FADE`** *(Pillar 3 — NEW High-WR `0.11%` Peak!)* | **483** | **199** | **69.98% / 69.36%** | **`+46.53%` / `+22.38%`** | **`+9.85%`** | **1.21 / 1.10** | **`1.95%`** | **123 / 76 / 48** | **`61.81%`** | **9W / 5L** |
| `GT5_FADE_CROWD_LONG` *(P1+P2)* | 305 | 159 | 62.95% / 62.62% | `-25.16%` / `-40.41%` | `-26.43%` | 0.85 / 0.77 | 4.47% | 94 / 65 / 88 | 59.12% | 7W / 5L |
| `GT4_FULL_4PILLARS` *(All 4)* | 1,195 | 242 | 46.78% / 46.11% | `-33.78%` / `-93.53%` | `-86.14%` | 0.93 / 0.81 | 10.32% | 99 / 143 / 5 | 40.91% | 4W / 11L |
| `GT3_POST_SWEEP` *(P4)* | 1,474 | 245 | 45.79% / 45.25% | `-42.34%` / `-116.04%` | `-108.77%` | 0.92 / 0.80 | 11.83% | 97 / 148 / 2 | 39.59% | 5W / 9L |
| `GT0_BASELINE_CONT` *(Crowd-follow)* | 2,359 | 247 | 31.41% / 30.69% | `-45.09%` / `-163.04%` | `-163.04%` | 0.97 / 0.90 | 20.89% | 102 / 145 / 0 | 41.30% | 8W / 9L |
| `GT1_CROWD_FADE_ALL` *(P1 naive fade)* | 2,155 | 247 | 35.82% / 35.55% | `-70.56%` / `-178.31%` | `-174.96%` | 0.94 / 0.85 | 18.73% | 98 / 149 / 0 | 39.68% | 4W / 8L |

### Rule 18 (`VALIDATION_RULES`) Audit on `GT2_PRISONER_FADE`
- **PASS**: `min_trades >= 300` (`483`), net profit after costs (`+46.53%` @ `0.06%`, `+22.38%` @ `0.11%`), Sharpe **`1.74`** @ `0.06%` (preferred `>= 1.50`), low stock concentration (`GRAVITA` only `5.4%–5.8%`), `1.5×` cost stress @ `0.09%` RT (`+32.03%`).
- **FAIL / CAVEAT (not live-ready yet)**: Chronological 70/30 OOS (`n=145`) is flat @ `0.06%` (`+0.0028%/tr`, PF `1.01`) and **negative @ `0.11%`** (`-0.0472%/tr`, PF `0.90`); bootstrap 95% CI lower bound < 0 (`-0.0219%` @ `0.06%`, `-0.0719%` @ `0.11%`); `1.5×` cost stress @ `0.165%` RT is `-4.19%`; survivorship bias `WARN` (current Nifty 500 constituents).
- **Monte Carlo 95th-pct DD (10-slot)**: `3.02%` (`0.06%`) / `3.68%` (`0.11%`).
- Trade logs: [gt_best_trades.csv](gt_best_trades.csv) (`483` trades) & [gt_best_latest_50_trades.csv](gt_best_latest_50_trades.csv) (latest `50`).

---

## 10. 10-Year Multi-Day Portfolio Management Engine (`blood_multiday_pm/`)

True mark-to-market **10-slot** portfolio backtest across **304 / 304 Nifty 500 stocks (`₹300–₹3,000`)** over **10 full calendar years (`2017-01-02` to `2026-12-30`, `2,477` days, `120` months, `642,145` Upstox V3 `1D` bars)**. Zero lookahead (`T+1` Open fills), gap-aware SL, max `2`/sector cap, `NIFTY_50 EMA(200)` regime throttle, realistic **`0.25%` RT** NSE delivery cost (+ **`0.375%` `1.5×` stress**). Source: [pm_10y_summary.csv](pm_10y_summary.csv), [pm_10y_yearly.csv](pm_10y_yearly.csv), [pm_10y_monthly.csv](pm_10y_monthly.csv).

| Strategy | Trades | WR % | Total Ret (`0.25%`) | CAGR (`0.25%`) | **PF** | Max DD % | Sharpe | Avg Hold | Pos / Neg / Flat Days | % Green | `1.5×` Cost CAGR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| *`NIFTY_50` Buy & Hold* | *1* | *100%* | *`+206.60%`* | *`11.82%`* | *—* | *`38.44%`* | *—* | *2,477d* | *—* | *—* | *`11.82%`* |
| **`PM2_RS_MOM_126D`** *(Best CAGR & PF)* | **497** | 35.21% | **`+138.90%`** | **`9.07%`** | **`1.66`** | 32.67% | 0.61 | 25.2d | 935 / 820 / 721 | 53.28% | **`8.43%`** |
| **`PM3_RS_MOM_63D_FAST`** | **598** | 32.44% | `+137.15%` | `8.99%` | **1.53** | 32.53% | 0.56 | 25.2d | 1,006 / 843 / 627 | 54.41% | `8.23%` |
| `PM1_EMA13_CHANNEL` | 1,240 | 34.35% | `+111.74%` | `7.77%` | 1.27 | 37.99% | 0.51 | 16.2d | 1,218 / 1,019 / 239 | 54.45% | `6.20%` |
| **`PM4_GT_SWING_REV`** *(8/10 Yrs Green!)* | 270 | **61.48%** | `+25.73%` | `2.31%` | **1.47** | **`4.87%`** | **`0.83`** | **3.6d** | 376 / 359 / 1,741 | 51.16% | `1.96%` |
| `PM5_VCP_BREAKOUT` | 1,168 | 31.51% | `+20.79%` | `1.90%` | 1.11 | 39.95% | 0.20 | 14.8d | 1,134 / 1,027 / 315 | 52.48% | `0.50%` |

### Key Highlights
- **`PM4_GT_SWING_REV` (Game Theory Capitulation Reversal)**: **8 of 10 years positive** (`2017 +3.63%`, `2020 +3.05%`, `2021 +2.11%`, `2022 +2.59%`, `2023 +2.94%`, **`2024 +8.81%`**, `2025 +2.25%`, `2026 +0.30%`), **Max DD only `4.87%`**, highest Sharpe **`0.83`**, yet flat **70% of all days** — ideal for deploying idle cash alongside `PM2_RS_MOM_126D`.
- **Rule 18 (`VALIDATION_RULES`) Audit on `PM2_RS_MOM_126D`**:
  - **PASS**: `trades = 497 >= 300`, **`PF = 1.66 >= 1.50`**, **bootstrap 95% CI `[+0.640%, +4.957%]` (`ci_lo > 0`)**, `1.5×` cost stress (`0.375%` RT): **`+2.478%/tr`**, net positive after costs.
  - **FAIL / CAVEAT**: Chronological 70/30 OOS (`2024-04` to `2026-12`, `n=150`): **`-0.895%/tr`, `PF 0.76`** (momentum struggled in 2024–2026); `ADANIENT` = `13.6%` of positive stock PnL; survivorship bias `WARN` (current Nifty 500 list over 10Y).
- Trade logs: [pm_10y_best_trades.csv](pm_10y_best_trades.csv) (`497` trades) & [pm_10y_best_latest_50_trades.csv](pm_10y_best_latest_50_trades.csv) (latest `50`).




---

## 5-Year Floor Pivot (`R1–R3`) + Time-of-Day `RVol` & `VWAP` Screening Study (`blood_pivot_rvol_scan/`)

Evaluated across **all `500 / 500` Nifty 500 stocks** (`2022-02-01` to `2026-12-30`, `1,215` trading days, **`208,624` `close > R1/R2/R3` events**; *current* list used retroactively — survivorship bias `WARN`). Full docs: [blood_pivot_rvol_scan/README.md](../blood_pivot_rvol_scan/README.md), [PIVOT_RVOL_5Y_500STOCKS_REPORT.md](PIVOT_RVOL_5Y_500STOCKS_REPORT.md), and 5-page PDF [STRATEGIES_AND_RVOL_5Y_500STOCKS_REPORT.pdf](STRATEGIES_AND_RVOL_5Y_500STOCKS_REPORT.pdf).

### Controlled `RVol` Ablation (`n = 208,624`)
- `< 1.0x` (Quiet, `n=116,193`): `HMLM` (`MFE >= +2%`, `MAE >= -1%`) = **`16.7%`**, Med MFE/MAE `+0.92% / -0.66%`, EOD (`0.06%`) `-0.208%` (`PF 0.67`)
- `>= 1.5x` (High/`T1`, `n=62,733`): `HMLM` = **`44.6%`** (**2.7× lift**), Med MFE/MAE `+2.24% / -0.52%`, EOD (`0.06%`) `-0.111%` (`PF 0.88`)
- `>= 3.0x` (Extreme, `n=18,675`): `HMLM` = **`47.1%`**, Med MFE/MAE `+2.69% / -0.62%`, EOD (`0.06%`) `-0.226%` (`PF 0.81`)

### Realized Risk-to-Reward (`T1`, `n = 62,572`) & Rule 18 Verdict
| Exit Rule | R:R (`0.00%`) | Gross `PF` / Exp | `0.06%` RT `PF` / Exp | `0.11%` RT `PF` / Exp |
|---|---:|---:|---:|---:|
| `2 consec Closes < VWAP` | `1.92 : 1` | **`1.07`** / **`+0.038%`** | `0.96` / `-0.022%` | `0.88` / `-0.072%` |
| `1st Close < VWAP` | `2.01 : 1` | **`1.07`** / **`+0.033%`** | `0.95` / `-0.027%` | `0.86` / `-0.077%` |
| `Fixed -1.0% SL` (gap-aware) | `2.11 : 1` | `1.03` / `+0.016%` | `0.93` / `-0.044%` | `0.86` / `-0.094%` |
| `1st Close < Touch Pivot` | `3.02 : 1` | `1.00` / `+0.001%` | `0.90` / `-0.059%` | `0.83` / `-0.109%` |
| `EOD (15:25 close)` | `1.19 : 1` | `0.94` / `-0.049%` | `0.88` / `-0.109%` | `0.83` / `-0.159%` |

- **Verdict (`Rule 18`):** **REJECTED** for blind `close > R1/R2/R3` breakout buying (`0.06%` 10-slot `-368.0%`, DD `-369.8%`, `39.2%` pos days; `0.11%` `-428.5%`; `0.165%` `1.5×` stress `-495.1%`). Keep `Cum RVol >= 1.5x` strictly as a **volatility/mover screener**.
- CSVs: [pivot_rvol_5y_500stocks_summary.csv](pivot_rvol_5y_500stocks_summary.csv), [pivot_rvol_5y_500stocks_latest_50_trades.csv](pivot_rvol_5y_500stocks_latest_50_trades.csv).
