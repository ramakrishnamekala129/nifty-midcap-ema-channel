# Project Rules

This file defines mandatory rules for working in this repository. All agents and contributors must follow them.

1. **Programming Language**: Code in **Blood** (`https://github.com/anomalyco/blood`).
2. **Stock Universe**: Focus on **Nifty 500** stocks, filtered to a price range of **₹300 minimum to ₹3,000 maximum**.
3. **Data Source**: Use market data from **Upstox** via `UPSTOX_ACCESS_TOKEN` (persisted in the VM at `~/.config/upstox/token`, mode `600`, loaded into the environment by `~/.bashrc` and `~/.profile`). Never print or commit the token. Do not substitute another data source without user approval.
4. **Max Concurrent Positions**: Trade a maximum of **10 open positions at a time**.
5. **Timeframe & History**: Focus on **5-minute (`5m`) candles**, with a minimum of the **past 3 months** of OHLCV data when historical data is required.
6. **Backtest Deliverables**: Whenever the user asks for a backtest, always provide a **CSV file containing at least the latest 50 trades**.
7. **Documentation**: Maintain accurate, up-to-date **documentation across the codebase** alongside code changes.
8. **Auto-Commit**: Automatically commit changes to git whenever changes occur (never commit secrets or tokens).
9. **Best Results to Docs & GitHub**: Always record the best backtest/study results in documentation (e.g., `reports/BEST_RESULTS.md` and `README.md`), commit them to git, and push them to GitHub (`origin`).
10. **Daily Win/Loss Reporting**: Whenever running a backtest or strategy study, always report how many trading days are **positive**, **negative**, and **no-trade** (along with `% positive days` of active days and max win/loss day streaks).
11. **Goal — Maximum Profit, Minimum Loss & Positive Days**: Optimize and evaluate strategies jointly for **maximum net profit** (total return and profit factor), **minimum loss** (tight max drawdown, controlled worst-trade loss, and short losing streaks), and **maximum positive trading days** (`% positive days` of active days and total green days).
12. **Avoid Over-Filtering / Overfitting**: Do not stack excessive filters or narrow thresholds onto strategies — over-filtering causes overfitting, shrinks sample size, and breaks the strategy's out-of-sample edge. Prefer simple, robust rules validated on full history and out-of-sample (OOS) data.
13. **Ultimate Goal — 75%+ Win Rate**: The ultimate goal of this project is to reach a **75% win rate and beyond** — while still respecting Rules 10–12 (reporting daily win/loss counts, jointly tracking net profit/drawdown/positive days, and avoiding over-filtering/overfitting with honest OOS validation).
14. **Sufficient Trade Frequency / Slot Utilization**: Prefer strategies that generate **more trades** to meaningfully utilize the available **5 or 10 concurrent position slots** (avoid overly sparse strategies with excessive no-trade days or tiny sample sizes), while still respecting Rules 10–13.
15. **Document Every Strategy With Edge**: Whenever any strategy or variant produces a genuine edge (positive net return after costs, profit factor > 1, and/or OOS consistency), document it clearly in the codebase docs (e.g., `reports/BEST_RESULTS.md` and relevant package READMEs) with its exact rules, metrics, daily win/loss counts, caveats, and CSV trade log path.
16. **Backtest Integrity & Anti-Bias Checks**: Rank combined Long+Short candidates neutrally (e.g., by `|pct_chg|` descending) before enforcing daily slot caps (never fill all Longs before Shorts). Use gap-aware conservative stop-loss fills (`min(sl, open)` long / `max(sl, open)` short), check active SL before arming breakeven/profit-lock stops for *subsequent* bars, exclude `15:30`/`15:35` zero-volume/auction candles, use strictly prior completed `1H`/`1D` bars for higher-timeframe filters, and label Long (`R1–R3`) vs Short (`S1–S3`) pivot zones distinctly.
17. **Dual-Cost Reporting (Retail Brokerage Reality)**: Whenever evaluating net profit, win rate, or positive trading days, report results at **both** the baseline model cost (`0.06%` RT) **and** realistic Indian retail intraday brokerage/taxes (e.g., `0.11%` RT / `₹55` on a `₹50,000` slot), and note how flat per-order fees affect small slots or tight breakeven locks.
18. **Backtest Validation Gate (`VALIDATION_RULES`)**: Every strategy candidate promoted for live or paper trading must be evaluated against the following mandatory validation rules and hard-rejection criteria:

```python
VALIDATION_RULES = {
    "backtest": {
        "min_trades": 300,
        "min_expectancy": 0,
        "preferred_profit_factor": 1.5,
        "net_profit_after_costs": True,
        "max_drawdown_within_limit": True,
        "no_lookahead_bias": True,
        "no_survivorship_bias": True,
    },

    "statistics": {
        "bootstrap_confidence": 0.95,
        "bootstrap_expectancy_ci_lower_gt_zero": True,
        "monte_carlo_drawdown_percentile": 95,
        "preferred_sharpe": 1.5,
        "deflated_sharpe_significance": 0.95,
        "preferred_pbo_max": 0.20,
    },

    "robustness": {
        "cost_multiplier": 1.5,
        "slippage_multiplier": 1.5,
        "test_neighbouring_parameters": True,
        "test_multiple_regimes": True,
        "test_one_bar_delay": True,
        "check_trade_concentration": True,
    },

    "out_of_sample": {
        "chronological_split": True,
        "min_oos_expectancy": 0,
        "preferred_oos_profit_factor": 1.2,
        "walk_forward_required": True,
        "untouched_holdout_required": True,
    },

    "live": {
        "minimum_paper_trading_weeks": 8,
        "verify_execution_costs": True,
        "verify_signal_consistency": True,
        "risk_limits_required": True,
    },

    "hard_rejection": [
        "lookahead_bias",
        "data_leakage",
        "negative_net_expectancy",
        "negative_walk_forward_expectancy",
        "excessive_drawdown",
        "unrealistic_execution",
        "holdout_contamination",
    ]
}
```

