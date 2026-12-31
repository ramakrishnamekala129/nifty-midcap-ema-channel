---
name: blood-upstox-backtest
description: >-
  Use this skill when building, debugging, linting, or running Blood (v0.0.28)
  trading scanners, backtesters, or Upstox V3 historical OHLCV fetchers in this
  repository.
---

# Blood & Upstox V3 Backtest Workflow

## Blood `v0.0.28` Gotchas (Verified)
- **Toolchain PATH**: `export PATH="$HOME/.blood/bin:$PATH"` (installed in `~/.blood/bin/blood`, Clang 18+).
- **Mutability syntax**: Write `mut param: T`, never `param: mut T`.
- **Strings**: `str` values and `s[a..b]` slices are already owned `str` — use `.clone()`, never `.to_owned()`. Do **not** add `.to_owned()` to string literals.
- **`@derive(Copy)`**: Any struct holding a `str` (or `Vec`) cannot derive `Copy`.
- **`Map.lookup` returns a copy**: Never mutate a `Vec` returned by `map.lookup(key)` (it silently mutates a temporary copy). Store rows in a flat `Vec<T>` and bucket indices by `day_ord`.
- **Float list literals**: Annotate the first element, e.g., `[1.5f64, 2.0, 3.0]`.
- **Effects**: `std.sys.Fs.exists(path)?` raises `std.sys.IoError` — propagate with `?`.
- **Moving out in tuples**: Pass `move out_csv: str` (not `mut`) when returning a string inside a tuple.
- **Lint hygiene**: Use `priv fn` for internal helpers taking multiple `bool` params (`bool_param_flag`), and use `for ... { ... break true } else { false }` instead of `found` flags (`manual_for_else`).
- **Build & verify gate**:
  ```bash
  cd <package_dir>
  blood check --all-errors
  blood lint
  blood test
  blood build -o <bin_name>
  ```
- **Gitignore**: Add every compiled binary (`blood_*/<bin_name>`) to `.gitignore`.

## Upstox V3 Data Quirks (Verified)
- **Auth**: Loaded from `~/.config/upstox/token` into `$UPSTOX_ACCESS_TOKEN` via `~/.bashrc` / `~/.profile`. Never print or commit the token.
- **Static IP error (`UDAPI1221`)**: `/v2/user/profile` rejects non-static IPs with HTTP 401, **but** `/v3/historical-candle/...` works normally without a static IP.
- **Interval chunk limits**:
  - `minutes/5`: fetch in **~1-month chunks** (`<end>/<start>` order in URL: `/v3/historical-candle/{enc_key}/minutes/5/{END}/{START}`).
  - `minutes/60`: fetch in **~3-month chunks**.
  - `days/1`: supports multi-year single calls.
- **Instrument master**: `https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz` (match Nifty 500 `ISIN Code` against `segment == "NSE_EQ"` and `instrument_type == "EQ"`; indices live under `segment == "NSE_INDEX"`).
- **Session filter**: Keep `09:15 <= hhmm <= 15:25` for NSE intraday `5m` candles; exclude `15:30` (0-vol) and `15:35` (post-market auction).
- **Cache layout** (gitignored under `data/cache/`):
  - `data/cache/nifty500_manifest.csv`
  - `data/cache/upstox_5m/<SYMBOL>.csv` (`YYYY-MM-DD HH:MM,o,h,l,c,v` ascending)
  - `data/cache/indices_1d/<CODE>.csv` & `data/cache/indices_1h/<CODE>.csv`

## Standard Backtest Outputs (`reports/`)
- Full trades CSV + `latest_50_trades.csv` (Rule 6)
- Grid/comparison CSV with `pos_days`, `neg_days`, `no_trade_days`, `pos_day_pct`, `max_win_streak`, `max_loss_streak` (Rule 10)
- Update `reports/BEST_RESULTS.md` and `README.md`, commit, and push to `origin/main` (Rules 7–9, 15).
