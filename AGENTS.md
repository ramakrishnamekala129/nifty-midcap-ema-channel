# Project Rules

This file defines mandatory rules for working in this repository. All agents and contributors must follow them.

1. **Programming Language**: Code in **Blood** (`https://github.com/anomalyco/blood`).
2. **Stock Universe**: Focus on **Nifty 500** stocks, filtered to a price range of **₹300 minimum to ₹3,000 maximum**.
3. **Data Source**: Use market data from **Upstox** via `UPSTOX_ACCESS_TOKEN` (persisted in the VM at `~/.config/upstox/token`, mode `600`, loaded into the environment by `~/.bashrc` and `~/.profile`). Never print or commit the token. Do not substitute another data source without user approval.
4. **Max Concurrent Positions**: Trade a maximum of **10 open positions at a time**.
5. **Timeframe & History**: Focus on **5-minute (`5m`) candles**, with a minimum of the **past 3 months** of OHLCV data when historical data is required.
6. **Backtest Deliverables**: Whenever the user asks for a backtest, always provide a **CSV file containing at least the latest 50 trades**.
7. **Documentation**: Maintain accurate, up-to-date **documentation across the codebase** alongside code changes.
8. **No Assumptions**: **Never assume any data, parameter, credential, or requirement.** If anything is missing or ambiguous, stop and ask the user.
9. **Auto-Commit**: Automatically commit changes to git whenever changes occur (never commit secrets or tokens).
