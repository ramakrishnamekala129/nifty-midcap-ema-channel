"""Lookahead-free multi-day swing backtester for the EMA High/Low Channel strategy."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from ema_channel.config import CostConfig, StrategyConfig
from ema_channel.strategy import align_mtf_signals


@dataclass(frozen=True)
class Trade:
    """Single completed multi-day swing trade."""

    symbol: str
    entry_time: str
    exit_time: str
    entry_source_tf: str
    ema_length: int
    exit_tf: str
    entry_price: float
    exit_price: float
    stop_price_initial: float | None
    exit_reason: str
    gross_return_pct: float
    net_return_pct: float
    holding_days: float
    mfe_pct: float
    mae_pct: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class BacktestSummary:
    """Aggregate performance metrics for a backtest run."""

    label: str
    ema_length: int
    entry_tf: str
    exit_tf: str
    stop_loss_type: str
    symbols_tested: int
    total_trades: int
    win_rate_pct: float
    profit_factor: float
    expectancy_pct: float
    avg_win_pct: float
    avg_loss_pct: float
    avg_holding_days: float
    total_return_sum_pct: float
    max_drawdown_pct: float
    best_trade_pct: float
    worst_trade_pct: float

    def to_dict(self) -> dict:
        return asdict(self)


def _initial_stop_price(
    entry_price: float,
    atr_value: float,
    config: StrategyConfig,
) -> float | None:
    if config.stop_loss_type == "pct":
        return entry_price * (1.0 - config.stop_loss_pct / 100.0)
    if config.stop_loss_type == "atr" and np.isfinite(atr_value) and atr_value > 0:
        return entry_price - config.atr_multiplier * atr_value
    return None


def backtest_symbol(
    symbol: str,
    df_1d: pd.DataFrame,
    df_1h: pd.DataFrame,
    df_2h: pd.DataFrame,
    config: StrategyConfig,
    costs: CostConfig | None = None,
) -> list[Trade]:
    """Simulate trades for a single stock with next-bar-open entries and realistic costs."""
    cost_cfg = costs or CostConfig()
    aligned = align_mtf_signals(df_1d, df_1h, df_2h, config, strict_lookahead_free=True)
    if aligned.empty or len(aligned) < 3:
        return []

    trades: list[Trade] = []
    slip = cost_cfg.slippage_pct / 100.0
    fee_pct = cost_cfg.round_trip_fee_pct

    n = len(aligned)
    idx = aligned.index
    opens = aligned["Open"].to_numpy(dtype=float)
    highs = aligned["High"].to_numpy(dtype=float)
    lows = aligned["Low"].to_numpy(dtype=float)
    closes = aligned["Close"].to_numpy(dtype=float)
    atrs = aligned["atr"].to_numpy(dtype=float)
    entry_sigs = aligned["entry_signal"].to_numpy(dtype=bool)
    exit_sigs = aligned["exit_signal"].to_numpy(dtype=bool)
    sources = aligned["entry_source_tf"].to_numpy(dtype=str)

    in_pos = False
    entry_price = 0.0
    entry_time: pd.Timestamp | None = None
    entry_source = ""
    stop_price_init: float | None = None
    active_stop: float | None = None
    highest_high = 0.0
    lowest_low = 0.0

    i = 0
    while i < n:
        if not in_pos:
            # Signal observed at close of bar i -> enter at open of bar i + 1
            if entry_sigs[i] and i + 1 < n:
                raw_open = opens[i + 1]
                if not np.isfinite(raw_open) or raw_open <= 0:
                    i += 1
                    continue
                entry_price = raw_open * (1.0 + slip)
                entry_time = idx[i + 1]
                entry_source = str(sources[i]) or config.entry_tf
                stop_price_init = _initial_stop_price(entry_price, atrs[i], config)
                active_stop = stop_price_init
                highest_high = highs[i + 1]
                lowest_low = lows[i + 1]
                in_pos = True
                i += 1
                continue
            i += 1
            continue

        # Currently in position on bar i
        bar_high = highs[i]
        bar_low = lows[i]
        bar_close = closes[i]
        bar_ts = idx[i]

        highest_high = max(highest_high, bar_high)
        lowest_low = min(lowest_low, bar_low)

        # Optional ATR trailing stop update
        if (
            config.trailing_stop
            and config.stop_loss_type == "atr"
            and np.isfinite(atrs[i])
            and atrs[i] > 0
        ):
            trail = highest_high - config.atr_multiplier * atrs[i]
            if active_stop is None or trail > active_stop:
                active_stop = trail

        exit_reason: str | None = None
        raw_exit = 0.0

        # 1. Stop-loss check (intraday low)
        if active_stop is not None and bar_low <= active_stop:
            exit_reason = "stop_loss"
            raw_exit = min(opens[i], active_stop) if opens[i] < active_stop else active_stop
        # 2. Lower channel exit check (bar close < EMA_Low on configured exit_tf)
        elif exit_sigs[i]:
            exit_reason = f"ema_low_{config.exit_tf}"
            raw_exit = bar_close
        # 3. Max holding days safety valve
        elif config.max_hold_days is not None and entry_time is not None:
            held_days = (bar_ts - entry_time).total_seconds() / 86400.0
            if held_days >= config.max_hold_days:
                exit_reason = "max_hold_days"
                raw_exit = bar_close

        if exit_reason is not None and entry_time is not None:
            exit_price = raw_exit * (1.0 - slip)
            gross_pct = (exit_price - entry_price) / entry_price * 100.0
            net_pct = gross_pct - fee_pct
            holding_days = max((bar_ts - entry_time).total_seconds() / 86400.0, 0.0)
            mfe_pct = (highest_high - entry_price) / entry_price * 100.0
            mae_pct = (lowest_low - entry_price) / entry_price * 100.0

            trades.append(
                Trade(
                    symbol=symbol,
                    entry_time=entry_time.isoformat(),
                    exit_time=bar_ts.isoformat(),
                    entry_source_tf=entry_source,
                    ema_length=config.ema_length,
                    exit_tf=config.exit_tf,
                    entry_price=round(entry_price, 2),
                    exit_price=round(exit_price, 2),
                    stop_price_initial=round(stop_price_init, 2) if stop_price_init is not None else None,
                    exit_reason=exit_reason,
                    gross_return_pct=round(gross_pct, 3),
                    net_return_pct=round(net_pct, 3),
                    holding_days=round(holding_days, 2),
                    mfe_pct=round(mfe_pct, 3),
                    mae_pct=round(mae_pct, 3),
                )
            )
            in_pos = False
            entry_time = None
            stop_price_init = None
            active_stop = None

        i += 1

    return trades


def summarize_trades(
    trades: list[Trade],
    config: StrategyConfig,
    symbols_tested: int,
    label: str = "",
) -> BacktestSummary:
    """Compute aggregate backtest statistics across a list of completed trades."""
    run_label = label or f"EMA{config.ema_length} entry={config.entry_tf} exit={config.exit_tf} sl={config.stop_loss_type}"
    if not trades:
        return BacktestSummary(
            label=run_label,
            ema_length=config.ema_length,
            entry_tf=config.entry_tf,
            exit_tf=config.exit_tf,
            stop_loss_type=config.stop_loss_type,
            symbols_tested=symbols_tested,
            total_trades=0,
            win_rate_pct=0.0,
            profit_factor=0.0,
            expectancy_pct=0.0,
            avg_win_pct=0.0,
            avg_loss_pct=0.0,
            avg_holding_days=0.0,
            total_return_sum_pct=0.0,
            max_drawdown_pct=0.0,
            best_trade_pct=0.0,
            worst_trade_pct=0.0,
        )

    ordered = sorted(trades, key=lambda t: t.exit_time)
    rets = np.array([t.net_return_pct for t in ordered], dtype=float)
    holds = np.array([t.holding_days for t in ordered], dtype=float)

    wins = rets[rets > 0]
    losses = rets[rets <= 0]

    win_rate = float(len(wins) / len(rets) * 100.0)
    gross_profit = float(wins.sum()) if len(wins) else 0.0
    gross_loss = float(abs(losses.sum())) if len(losses) else 0.0
    profit_factor = (
        round(gross_profit / gross_loss, 2)
        if gross_loss > 0
        else (float("inf") if gross_profit > 0 else 0.0)
    )

    # Sequential cumulative equity curve for trade-level max drawdown
    cum_eq = np.cumsum(rets)
    running_peak = np.maximum.accumulate(np.insert(cum_eq, 0, 0.0))[1:]
    drawdowns = cum_eq - running_peak
    max_dd = float(abs(drawdowns.min())) if len(drawdowns) else 0.0

    return BacktestSummary(
        label=run_label,
        ema_length=config.ema_length,
        entry_tf=config.entry_tf,
        exit_tf=config.exit_tf,
        stop_loss_type=config.stop_loss_type,
        symbols_tested=symbols_tested,
        total_trades=len(rets),
        win_rate_pct=round(win_rate, 2),
        profit_factor=profit_factor,
        expectancy_pct=round(float(rets.mean()), 3),
        avg_win_pct=round(float(wins.mean()), 3) if len(wins) else 0.0,
        avg_loss_pct=round(float(losses.mean()), 3) if len(losses) else 0.0,
        avg_holding_days=round(float(holds.mean()), 2),
        total_return_sum_pct=round(float(rets.sum()), 2),
        max_drawdown_pct=round(max_dd, 2),
        best_trade_pct=round(float(rets.max()), 2),
        worst_trade_pct=round(float(rets.min()), 2),
    )


def backtest_universe(
    market_data: dict[str, dict[str, pd.DataFrame]],
    config: StrategyConfig,
    costs: CostConfig | None = None,
    label: str = "",
) -> tuple[list[Trade], BacktestSummary]:
    """Run backtest across all symbols in `market_data`."""
    all_trades: list[Trade] = []
    tested = 0
    for symbol, tfs in market_data.items():
        d1 = tfs.get("1d", pd.DataFrame())
        h1 = tfs.get("1h", pd.DataFrame())
        h2 = tfs.get("2h", pd.DataFrame())
        if d1.empty or (h1.empty and h2.empty):
            continue
        tested += 1
        all_trades.extend(backtest_symbol(symbol, d1, h1, h2, config, costs))

    summary = summarize_trades(all_trades, config, symbols_tested=tested, label=label)
    return all_trades, summary
