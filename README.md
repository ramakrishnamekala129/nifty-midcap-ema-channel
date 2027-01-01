# Nifty Midcap 100 EMA High/Low Channel Screener & Backtester

Multi-timeframe (`1H`, `2H`, `1D`) swing trading screener, lookahead-free backtester, and interactive visual confirmation tool for **Nifty Midcap 100** stocks using the **EMA High/Low Channel** (`length=9` or `13`).

## Strategy Rules
- **Indicator**:
  - `EMA_High = EMA(High, length)`
  - `EMA_Low = EMA(Low, length)`
  - `ATR(14)` using Wilder's smoothing for optional ATR stop-loss
- **Entry**: `1D` trend filter (`Close_1D > EMA_High_1D`) + fresh breakout above lower timeframe channel (`1H`, `2H`, or `either`).
- **Exit**: Close below lower channel (`Close < EMA_Low` on `1D`, `2H`, `1H`, or entry timeframe) **or** optional stop-loss (`pct` or `atr`), whichever triggers first.
- **Hold Style**: Multi-day swing hold with configurable NSE delivery transaction costs and slippage.

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# Set your daily Upstox API access token (default data source: Upstox V3)
export UPSTOX_ACCESS_TOKEN="<your_daily_upstox_token>"   # PowerShell: $env:UPSTOX_ACCESS_TOKEN="..."

# Scan live Nifty Midcap 100 stocks via Upstox V3 (pass --source yfinance for Yahoo Finance fallback)
python -m ema_channel scan --length 9 --entry-tf either --stop-type atr --atr-mult 2.0

# Backtest a single configuration
python -m ema_channel backtest --length 13 --entry-tf 2h --exit-tf 1d --stop-type pct --stop-pct 5.0

# Compare length 9 vs 13 across 1H, 2H, either, and exit timeframes
python -m ema_channel compare --lengths 9 13 --entry-tfs 1h 2h either --exit-tfs 1d entry

# Export chart-ready JSON and interactive HTML visual confirmation report
python -m ema_channel visualize --length 9 --entry-tf either --top 10

# Run the 6-subagent trading desk (Upstox News API + Command Code deepseek/deepseek-v4.1-flash or Gemini SDK)
export COMMANDCODE_API_KEY="<your_commandcode_key>"
python -m ema_channel desk --provider commandcode --model deepseek/deepseek-v4.1-flash --news-source upstox --top 10 --pool 25 --capital 100000 --risk-pct 1.0
```

## Antigravity AI Skills
- `.agents/skills/ema-channel-visual-confirm/SKILL.md` — Visually confirm scan signals or backtest trades from `output/chart_data.json` against the structured checklist and generate an interactive HTML report.
- `.agents/skills/blood-upstox-backtest/SKILL.md` — Verified **Blood `v0.0.28`** compiler/lint workflow, **Upstox V3** historical API conventions, and standard backtest deliverables.

## Project Rules (18 Mandatory Rules)
See [AGENTS.md](AGENTS.md) for the full normative rules. Summary:
1. **Language**: Code in **Blood** (`https://github.com/anomalyco/blood`).
2. **Universe**: **Nifty 500** stocks priced **₹300–₹3,000**.
3. **Data Source**: **Upstox V3** via `UPSTOX_ACCESS_TOKEN` (stored locally at `~/.config/upstox/token`, mode `600`; never print/commit).
4. **Max Positions**: Max **10 concurrent open positions**.
5. **Timeframe & History**: **5-minute (`5m`) candles**, minimum **3 months** OHLCV history.
6. **Backtest Deliverable**: CSV of at least the **latest 50 trades**.
7. **Documentation**: Keep docs accurate across the codebase.
8. **Auto-Commit**: Commit changes automatically (never commit secrets/tokens).
9. **Best Results to Docs & GitHub**: Record best results in `reports/BEST_RESULTS.md` & `README.md`, commit, and push to `origin`.
10. **Daily Win/Loss Reporting**: Always report **positive**, **negative**, and **no-trade** days, `% positive days`, and max win/loss streaks.
11. **Optimization Goal**: Jointly optimize for **maximum profit**, **minimum loss**, and **maximum positive trading days**.
12. **No Over-Filtering / Overfitting**: Prefer simple, robust rules validated on full history and OOS data.
13. **Ultimate Goal**: Reach a **75%+ win rate**.
14. **Slot Utilization**: Generate enough trades to meaningfully utilize **5 or 10 concurrent slots**.
15. **Document Every Edge**: Document every strategy/variant showing positive net return, `PF > 1`, and/or OOS consistency.
16. **Backtest Integrity & Anti-Bias**: Neutral `|pct_chg|` daily ranking before slot caps, gap-aware SL fills, active SL checked before arming profit locks, exclude `15:30`/`15:35` candles, prior completed `1H`/`1D` bars, distinct `R1–R3` vs `S1–S3` labels.
17. **Dual-Cost Reporting**: Report results at both **`0.06%` RT** model cost and realistic **`0.11%` RT** (`₹55` on a `₹50,000` slot).
18. **Backtest Validation Gate (`VALIDATION_RULES`)**: Require `min_trades >= 300`, positive net expectancy after costs, preferred `PF >= 1.5`, bootstrap `95%` CI lower > 0, Monte Carlo 95th-pct DD, preferred Sharpe `>= 1.5` / DSR `>= 0.95` / PBO `<= 0.20`, `1.5×` cost & slippage stress tests, 1-bar delay & neighbouring parameter checks, chronological OOS (`PF >= 1.2`) + walk-forward + untouched holdout, `>= 8` weeks paper trading, and hard-reject lookahead/leakage/negative WFA/excessive DD/holdout contamination.

## Blood Nifty 500 Scanner (`blood_scanner/`)
Per [AGENTS.md](AGENTS.md), new development uses **Blood** (`v0.0.28`, pure `std`) on **Nifty 500** stocks priced **₹300–₹3,000** using **Upstox V3 `5m` OHLCV** data (~13.5 months cached in `data/cache/upstox_5m/`).

See [blood_scanner/README.md](blood_scanner/README.md) for methodology, build instructions, and signal definitions.

**Latest Verified Best Results**: [reports/BEST_RESULTS.md](reports/BEST_RESULTS.md) (1-year, 70/30 OOS, Walk-Forward, ADX(14) ablation, and ₹50,000 @ 5× margin plan).

Generated CSV reports in `reports/`:
- `reports/daily_top10_scan_30d.csv` — Day-by-day Top 10 gainers & losers (600 rows across 30 trading days)
- `reports/supertrend_comparison.csv` — `NEW_FLIP` vs `ALREADY_TRENDING` vs `CURRENT_ALL` Supertrend comparison
- `reports/supertrend_backtest_trades.csv` — Full 250-trade backtest log
- `reports/supertrend_latest_50_trades.csv` — Latest 50 trades CSV

### 3-Month Max-Return / Min-Loss Optimizer (`blood_optimizer/`)
See [blood_optimizer/README.md](blood_optimizer/README.md) for the 963-combination parameter sweep over **65 trading days** (`2026-09-23` to `2026-12-29`):
- `reports/backtest_3m_grid_summary.csv` — All 963 valid combinations ranked by Return/MaxDD
- `reports/backtest_3m_best_trades.csv` — Full 89 trades of the winning strategy
- `reports/backtest_3m_best_latest_50_trades.csv` — Latest 50 trades CSV
- `reports/backtest_3m_top_stocks.csv` — Per-stock performance leaderboard

### 1-Year Backtest, 70/30 OOS & Rolling Walk-Forward (`blood_walkforward/`)
See [blood_walkforward/README.md](blood_walkforward/README.md) for the **250-trading-day** (`2025-12-23` to `2026-12-29`) validation suite:
- `reports/wf_1y_grid_full.csv` — Full 1-year parameter grid
- `reports/wf_1y_is_oos_split.csv` — 70/30 In-Sample vs Out-of-Sample comparison
- `reports/wf_1y_folds.csv` — 9-fold rolling Walk-Forward results
- `reports/wf_1y_oos_trades.csv` / `reports/wf_1y_oos_latest_50_trades.csv` — Stitched WFA OOS trades
- `reports/wf_1y_hybrid_trades.csv` / `reports/wf_1y_hybrid_latest_50_trades.csv` — Full 1-year Hybrid Playbook trades

### 1-Year ADX(14) Ablation Study (`blood_adx_study/`)
See [blood_adx_study/README.md](blood_adx_study/README.md) comparing Stock vs Nifty 50 vs 15 NSE Sector Indices across `5m`, `1H`, and `1D`:
- `reports/adx_1y_ablation.csv` — Full 20-filter ablation table across both baselines

### 1-Year Positive-Days Optimizer (`blood_posdays_opt/`)
See [blood_posdays_opt/README.md](blood_posdays_opt/README.md) for the Rule 11 optimizer maximizing `% positive days`:
- `reports/posdays_1y_grid.csv` — All 136 qualifying strategies ranked by `% positive days`
- `reports/posdays_1y_best_trades.csv` / `reports/posdays_1y_best_latest_50_trades.csv` — Full **73 trades** (+ latest **50**) of Rank #1
- `reports/posdays_1y_rvol15_best_trades.csv` / `reports/posdays_1y_rvol15_best_latest_50_trades.csv` — Full **149 trades** (+ latest **50**) of best `RVol > 1.50` strategy (Rank #9)

### 1-Year High-Frequency, Fee-Safe 75%+ WR Study (`blood_freq_wr75/`)
See [blood_freq_wr75/README.md](blood_freq_wr75/README.md) for the Rules 10–14 study (`>= 250` trades/yr, tested at `0.06%` and realistic `0.11%` retail fees):
- `reports/freq_wr75_1y_grid.csv` — All 10 qualifying high-frequency strategies
- `reports/freq_wr75_1y_best_trades.csv` / `reports/freq_wr75_1y_best_latest_50_trades.csv` — Full **517 trades** (+ latest **50**) of Rank #1

### 1-Year Month-by-Month Backtest & Rule 18 Audit (`blood_5y_monthly/`)
See [blood_5y_monthly/README.md](blood_5y_monthly/README.md) for the fresh 304-stock (`2025-12-30` to `2026-12-30`, `247` days) month-by-month breakdown and Rule 18 validation audit:
- `reports/bt_5y_strategy_summary.csv` — Overall metrics across all 6 strategies (`0.06%` & `0.11%` RT)
- `reports/bt_5y_yearly_breakdown.csv` — Year-by-year breakdown
- `reports/bt_5y_monthly_all.csv` — Month-by-month (`YYYY-MM`) breakdown for all 6 strategies
- `reports/bt_5y_best_trades.csv` / `reports/bt_5y_best_latest_50_trades.csv` — Full **517 trades** (+ latest **50**) of `S3_FREQ_HIGHWR`
- `reports/bt_5y_highwr_trades.csv` / `reports/bt_5y_highwr_latest_50_trades.csv` — Full **517 trades** (+ latest **50**) of `S3_FREQ_HIGHWR`

### Market Participant Behaviour & Strategic Interaction Engine (`blood_game_theory/`)
See [blood_game_theory/README.md](blood_game_theory/README.md) for the native Blood **4-pillar Game Theory** engine (`CrowdState`, `MinimaxRisk`, `PrisonersDilemma`, `AntiPredictableExec`):
- `reports/gt_comparison.csv` — Side-by-side comparison of all 4 pillars vs crowd-following baseline (`304` stocks, `247` days)
- `reports/gt_best_trades.csv` / `reports/gt_best_latest_50_trades.csv` — Full **483 trades** (+ latest **50**) of `GT2_PRISONER_FADE`

### 10-Year Multi-Day Portfolio Management Engine (`blood_multiday_pm/`)
See [blood_multiday_pm/README.md](blood_multiday_pm/README.md) for the mark-to-market **10-slot** Nifty 500 (`2017–2026`, `2,477` days, `120` months) portfolio backtest with sector caps, `NIFTY_50 EMA(200)` regime throttle, `T+1` Open fills, and `0.25%` RT delivery costs:
- `reports/pm_10y_summary.csv` — Overall 10Y metrics + `1.5×` cost stress vs `NIFTY_50` Buy & Hold
- `reports/pm_10y_yearly.csv` — Year-by-year (`2017–2026`) returns & DD
- `reports/pm_10y_monthly.csv` — Complete **120-month (`2017-01` to `2026-12`)** breakdown
- `reports/pm_10y_best_trades.csv` / `reports/pm_10y_best_latest_50_trades.csv` — Full **497 trades** (+ latest **50**) of `PM2_RS_MOM_126D`

## OHLCV Market Data Cache (`origin/ohlcv-data`)
The complete **Upstox V3** database for **304 Nifty 500 stocks (₹300–₹3,000)** is stored on the orphan branch `ohlcv-data` (keeping `main` lightweight; all chunks `<= 45 MB`):
- `upstox_5m_5y_304stocks.tar.gz.part_00..06` (`307 MB` total) — 5Y `5m` OHLCV for the 304 ₹300–₹3,000 stocks (`2022-01` to `2026-12`, `1.2 GB` uncompressed)
- `upstox_5m_5y_196stocks_extra.tar.gz.part_00..04` (`198 MB` total) — 5Y `5m` OHLCV for the remaining **196** Nifty 500 stocks (`2022-01` to `2026-12`), completing all **500/500** stocks (`2.0 GB` uncompressed)
- `upstox_1d_10y_304stocks.tar.gz` (`9.9 MB`) — 10.5Y `1D` OHLCV (`2016-06` to `2026-12`, `304` stocks + `NIFTY_50` + `nifty500_manifest.csv`)
- `nse_indices_5y_1d_1h.tar.gz` (`2.5 MB`) — 17 NSE sector indices (`1D` & `1H`, `2021-10` to `2026-12`)
- `SHA256SUMS.txt` — Integrity checksums

Restore locally into `data/cache/`:
```bash
git fetch origin ohlcv-data
git worktree add /tmp/ohlcv_dl origin/ohlcv-data
mkdir -p data/cache
cat /tmp/ohlcv_dl/upstox_5m_5y_304stocks.tar.gz.part_* > /tmp/upstox_5m_5y_304stocks.tar.gz
(cd /tmp && sha256sum -c /tmp/ohlcv_dl/SHA256SUMS.txt --ignore-missing)
tar -xzf /tmp/upstox_5m_5y_304stocks.tar.gz -C data/cache
cat /tmp/ohlcv_dl/upstox_5m_5y_196stocks_extra.tar.gz.part_* > /tmp/upstox_5m_5y_196stocks_extra.tar.gz
tar -xzf /tmp/upstox_5m_5y_196stocks_extra.tar.gz -C data/cache
tar -xzf /tmp/ohlcv_dl/upstox_1d_10y_304stocks.tar.gz -C data/cache
tar -xzf /tmp/ohlcv_dl/nse_indices_5y_1d_1h.tar.gz -C data/cache
git worktree remove /tmp/ohlcv_dl
rm -f /tmp/upstox_5m_5y_304stocks.tar.gz
```






### Single-Day Floor Pivot (R1–R3) + Time-of-Day RVol & VWAP Scan (`blood_pivot_rvol_scan/`)
Native Blood `v0.0.28` scanner for `2026-12-30` across the **304** cached Nifty 500 stocks (₹300–₹3,000; 196 missing from cache):
- Report: [reports/PIVOT_RVOL_SCAN_2026-12-30.md](reports/PIVOT_RVOL_SCAN_2026-12-30.md)
- CSVs: `reports/pivot_rvol_2026-12-30_table1.csv` (`n=48`), `reports/pivot_rvol_2026-12-30_table2.csv` (`n=35`), `reports/pivot_rvol_2026-12-30_fade_timeline.csv` (`n=11`), `reports/pivot_rvol_2026-12-30_exits.csv`
- **1-Month Report (`2026-12-01` to `2026-12-30`, 21 days, `close > R1/R2/R3`):** [reports/PIVOT_RVOL_1M_REPORT_DEC2026.md](reports/PIVOT_RVOL_1M_REPORT_DEC2026.md)
  - CSVs: `reports/pivot_rvol_1m_dec2026_all.csv` (`T1=557`, `T2=116`), `reports/pivot_rvol_1m_dec2026_latest_50_trades.csv`
- **PDF Strategies & RVol Screening Report:** [reports/STRATEGIES_AND_RVOL_REPORT_DEC2026.pdf](reports/STRATEGIES_AND_RVOL_REPORT_DEC2026.pdf) (why it failed, initial liking, controlled RVol vs No-RVol ablation across `2,044` events)
- **6-Month Report (`2026-07-01` to `2026-12-30`, 126 days, `13,592` events):** [reports/PIVOT_RVOL_6M_REPORT_H2_2026.md](reports/PIVOT_RVOL_6M_REPORT_H2_2026.md) | PDF: [reports/STRATEGIES_AND_RVOL_6M_REPORT_H2_2026.pdf](reports/STRATEGIES_AND_RVOL_6M_REPORT_H2_2026.pdf)
  - CSVs: `reports/pivot_rvol_6m_h2_2026_all.csv` (`T1=4,035`, `T2=641`, `T3_ctrl=8,916`), `reports/pivot_rvol_6m_h2_2026_latest_50_trades.csv`
- **5-Year Complete Nifty 500 Report (`2022-02-01` to `2026-12-30`, 500/500 stocks, 1,215 days, `208,624` events):**
  - Package Docs: [blood_pivot_rvol_scan/README.md](blood_pivot_rvol_scan/README.md)
  - PDF (5 pages: glossary/legends, charts, cost tiers, Rule 18 audit, **realized Risk-to-Reward & breakeven win rate**): [reports/STRATEGIES_AND_RVOL_5Y_500STOCKS_REPORT.pdf](reports/STRATEGIES_AND_RVOL_5Y_500STOCKS_REPORT.pdf)
  - Markdown: [reports/PIVOT_RVOL_5Y_500STOCKS_REPORT.md](reports/PIVOT_RVOL_5Y_500STOCKS_REPORT.md)
  - CSVs: `reports/pivot_rvol_5y_500stocks_summary.csv`, `reports/pivot_rvol_5y_500stocks_all_t1_trades.csv` (`62,572` `T1` trades), `reports/pivot_rvol_5y_500stocks_all_events.csv.gz` (`208,624` total events), `reports/pivot_rvol_5y_500stocks_latest_50_trades.csv`

### 1-Month Short Reversal Study: `R1–R3` Breakout + `VWAP < Candle` + `EMA(9/18)` Cross Down (`blood_short_ema918_rr/`)
Native Blood `v0.0.28` test across all **`500 / 500`** Nifty 500 stocks (`2026-12-01` to `2026-12-30`, `21` days, `124` SL/TP `R:R` variants): **0/124 profitable** (best gross `-0.009%`, `0.06%` RT `-0.069%`, `PF 0.56`).
- Docs: [blood_short_ema918_rr/README.md](blood_short_ema918_rr/README.md)
- CSVs: `reports/short_ema918_1m_dec2026_grid.csv`, `reports/short_ema918_1m_dec2026_latest_50_trades.csv`
