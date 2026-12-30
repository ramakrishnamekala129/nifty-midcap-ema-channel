# Blood 1-Year ADX(14) Ablation Study (`blood_adx_study`)

Native [Blood](https://github.com/anomalyco/blood) (`v0.0.28`, pure `std`) ablation study testing Wilder **`ADX(14) > 25`** (and `+DI / -DI` alignment) on **Stock**, **Nifty 50**, and **15 NSE Sector Indices** across **`5m`**, **`1H`**, and **`1D`** timeframes over **250 trading days** (`2025-12-23` to `2026-12-29`).

## Zero-Lookahead Rules
- **`5m`**: Stock's live `09:40` bar close.
- **`1H`**: Last **completed** `1H` bar from the **previous trading day** (both Stock and Indices).
- **`1D`**: **Previous trading day's** completed daily bar (both Stock and Indices).

## Build & Run

```bash
cd blood_adx_study
blood check
blood test
blood build -o adx_study
cd ..
./blood_adx_study/adx_study
```

## Key Findings (Saved in `reports/adx_1y_ablation.csv`)

### Improves Performance Strongly
- **`SECTOR_1H_ADX > 25`** *(best all-around)*: keeps **95–97% of full-year profit** while cutting trades ~40% and slashing drawdown:
  - `EMA10_TRAIL`: PF `1.16 → 1.28`, DD `1.30% → 1.22%`, Ret/DD `2.76 → 2.79` (`+33.92%` sum, `283` trades)
  - `SL1.0_ST`: PF `1.21 → 1.37`, DD `2.21% → 1.60%`, Ret/DD `2.74 → 3.70` (`+59.15%` sum, `280` trades)
- **`NIFTY_1D_ADX > 25`** *(huge regime filter)*:
  - `EMA10_TRAIL`: **98% of the year's profit (`+35.03%` of `+35.72%`)** came on Nifty `1D` ADX > 25 days (PF **`1.43`**, WR **`41.40%`**); when Nifty `1D` ADX <= 25, profit was only `+0.70%` (PF `1.01`).
  - `SL1.0_ST`: PF `1.21 → 1.34`, DD `2.21% → 1.81%`.
- **`SECTOR_1D_ADX > 25_DI`** *(highest quality)*:
  - `SL1.0_ST`: PF `1.21 → 1.75`, WR `33.55% → 41.56%`, DD `2.21% → 0.96%`, Ret/DD `2.74 → 3.26` (`77` trades, `+31.41%` sum).
  - `EMA10_TRAIL`: PF `1.16 → 1.42`, WR `36.36% → 42.50%`, DD `1.30% → 0.77%` (`80` trades, `+13.92%` sum).

### Decreases / Hurts Performance
- `STOCK_5M_ADX > 25`: reduces PF on both baselines (`1.16 → 1.12`, `1.21 → 1.17`) and raises drawdown.
- `NIFTY_1H_ADX > 25`: reduces PF (`1.16 → 1.12`, `1.21 → 1.13`) and raises drawdown.
- Requiring `_DI` direction match on Nifty (`1D`/`1H`) or `SECTOR_1H` severely cuts profits.
- Combining `STOCK_1D_ADX > 25 && SECTOR_1D_ADX > 25` over-filters (`~70` trades, degraded PF).
