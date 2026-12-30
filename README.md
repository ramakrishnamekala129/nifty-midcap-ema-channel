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

## Antigravity AI Visual Confirmation Skill
A workspace-scoped Antigravity skill is included at `.agents/skills/ema-channel-visual-confirm/SKILL.md`. Ask the Antigravity agent to visually confirm scan signals or backtest trades and it will review `output/chart_data.json` against the structured checklist and generate an interactive HTML report.

## Blood Nifty 500 Scanner (`blood_scanner/`)
Per [AGENTS.md](AGENTS.md), new development uses **Blood** (`v0.0.28`, pure `std`) on **Nifty 500** stocks priced **₹300–₹3,000** using **Upstox V3 `5m` OHLCV** data (3.5 months cached in `data/cache/upstox_5m/`).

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

