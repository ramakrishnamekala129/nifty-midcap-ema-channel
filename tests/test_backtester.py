"""Unit tests for the multi-day backtester and stop-loss / channel-exit logic."""

import numpy as np
import pandas as pd

from ema_channel.backtester import backtest_symbol, summarize_trades
from ema_channel.config import CostConfig, StrategyConfig
from ema_channel.data_loader import resample_to_2h


def _synthetic_trend_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    # 30 daily bars: steady uptrend then sharp drop below channel
    d1_idx = pd.date_range("2026-01-01 09:15", periods=30, freq="1D", tz="Asia/Kolkata")
    d1_closes = [100.0 + i * 2.0 for i in range(22)] + [142.0, 130.0, 118.0, 110.0, 108.0, 106.0, 105.0, 104.0]
    df_1d = pd.DataFrame(
        {
            "Open": d1_closes,
            "High": [c + 1.5 for c in d1_closes],
            "Low": [c - 1.5 for c in d1_closes],
            "Close": d1_closes,
            "Volume": [10000.0] * 30,
        },
        index=d1_idx,
    )

    # Build 6 hourly bars per day matching daily drift with a dip & breakout on day 12
    rows = []
    for day_i, d_ts in enumerate(d1_idx):
        base = d1_closes[day_i]
        for h in range(6):
            ts = d_ts + pd.Timedelta(hours=h)
            bump = -2.0 if (day_i == 11 and h < 3) else (1.8 if (day_i == 11 and h == 3) else 0.0)
            c = base + bump
            rows.append(
                {
                    "Datetime": ts,
                    "Open": c - 0.3,
                    "High": c + 0.8,
                    "Low": c - 0.8,
                    "Close": c,
                    "Volume": 1000.0,
                }
            )
    df_1h = pd.DataFrame(rows).set_index("Datetime")
    df_2h = resample_to_2h(df_1h)
    return df_1d, df_1h, df_2h


def test_backtest_executes_and_summarizes():
    df_1d, df_1h, df_2h = _synthetic_trend_data()
    cfg = StrategyConfig(ema_length=9, entry_tf="1h", exit_tf="1d", stop_loss_type="pct", stop_loss_pct=5.0)
    costs = CostConfig(slippage_pct=0.05, round_trip_fee_pct=0.25)

    trades = backtest_symbol("TESTMID", df_1d, df_1h, df_2h, cfg, costs)
    assert len(trades) >= 1
    assert all(t.exit_reason in {"stop_loss", "ema_low_1d"} for t in trades)

    summary = summarize_trades(trades, cfg, symbols_tested=1)
    assert summary.total_trades == len(trades)
    assert np.isfinite(summary.expectancy_pct)
    assert summary.max_drawdown_pct >= 0.0
