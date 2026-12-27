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
source .venv/bin/activate
pip install -e ".[dev]"

# Scan live Nifty Midcap 100 stocks
python -m ema_channel scan --length 9 --entry-tf either --stop-type atr --atr-mult 2.0

# Backtest a single configuration
python -m ema_channel backtest --length 13 --entry-tf 2h --exit-tf 1d --stop-type pct --stop-pct 5.0

# Compare length 9 vs 13 across 1H, 2H, either, and exit timeframes
python -m ema_channel compare --lengths 9 13 --entry-tfs 1h 2h either --exit-tfs 1d entry

# Export chart-ready JSON and interactive HTML visual confirmation report
python -m ema_channel visualize --length 9 --entry-tf either --top 10
```

## Antigravity AI Visual Confirmation Skill
A workspace-scoped Antigravity skill is included at `.agents/skills/ema-channel-visual-confirm/SKILL.md`. Ask the Antigravity agent to visually confirm scan signals or backtest trades and it will review `output/chart_data.json` against the structured checklist and generate an interactive HTML report.
