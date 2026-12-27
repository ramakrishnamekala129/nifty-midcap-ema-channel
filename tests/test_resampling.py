"""Unit tests for NSE session-aligned 1H -> 2H resampling."""

import pandas as pd

from ema_channel.data_loader import resample_to_2h


def test_resample_2h_no_overnight_bleeding():
    # Two trading days, 6 hourly bars per day starting 09:15 IST
    ts_day1 = pd.date_range("2026-02-02 09:15", periods=6, freq="1h", tz="Asia/Kolkata")
    ts_day2 = pd.date_range("2026-02-03 09:15", periods=6, freq="1h", tz="Asia/Kolkata")
    idx = ts_day1.append(ts_day2)

    df_1h = pd.DataFrame(
        {
            "Open": [100, 102, 104, 106, 108, 110, 200, 202, 204, 206, 208, 210],
            "High": [103, 105, 107, 109, 111, 113, 203, 205, 207, 209, 211, 213],
            "Low": [99, 101, 103, 105, 107, 109, 199, 201, 203, 205, 207, 209],
            "Close": [102, 104, 106, 108, 110, 112, 202, 204, 206, 208, 210, 212],
            "Volume": [10] * 12,
        },
        index=idx,
    )

    df_2h = resample_to_2h(df_1h)
    # 6 bars/day -> 3 two-hour buckets/day -> 6 total bars
    assert len(df_2h) == 6
    # First bucket of Day 1
    assert df_2h.iloc[0]["Open"] == 100
    assert df_2h.iloc[0]["High"] == 105
    assert df_2h.iloc[0]["Low"] == 99
    assert df_2h.iloc[0]["Close"] == 104
    assert df_2h.iloc[0]["Volume"] == 20
    # First bucket of Day 2 must NOT mix with Day 1
    assert df_2h.iloc[3]["Open"] == 200
    assert df_2h.iloc[3]["Close"] == 204
    assert df_2h.iloc[3]["Volume"] == 20
