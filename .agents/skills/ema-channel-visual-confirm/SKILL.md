---
name: ema-channel-visual-confirm
description: Visually confirm Nifty Midcap 100 EMA High/Low Channel (length 9 or 13) multi-timeframe (1H, 2H, 1D) scan signals and backtest trades using structured checklists, the Antigravity Python SDK, and interactive HTML candlestick charts.
---

# EMA High/Low Channel Visual Confirmation Skill

Use this skill when reviewing or confirming Nifty Midcap 100 swing-trading signals produced by `nifty-midcap-ema-channel`.

## Workflow

1. **Locate or generate data**:
   - Check `output/chart_data.json` and `output/visual_confirmation.html`.
   - If missing or stale, run:
     ```bash
     .venv/bin/python -m ema_channel visualize --length 9 --entry-tf either --top 10
     ```
     (With `GEMINI_API_KEY` set and `google-antigravity` installed, this automatically calls the Antigravity Python SDK via `ema_channel.ai_confirm`.)
2. **Apply the Visual Confirmation Checklist** for each candidate:
   - **1D Trend Alignment**: Price (`Close`) cleanly above `EMA_High(9/13)` on daily timeframe.
   - **1D Channel Slope**: Rising (`> +0.15%/bar`) preferred; flag flat or declining channels.
   - **Entry Timing (`1H` / `2H`)**: Fresh breakout (`Close[t-1] <= EMA_High[t-1]` and `Close[t] > EMA_High[t]`) within `3%` of `EMA_High`. Flag extended breakouts for pullback.
   - **Risk Definition**: Distance from entry to `EMA_Low` / ATR or `%` stop-loss (`<= 6%` PASS, `6–10%` WARN, `> 10%` FAIL).
   - **Volume Confirmation**: Breakout bar volume relative to 20-bar average (`>= 1.2x` PASS).
3. **Assign Verdicts**:
   - `CONFIRMED`: Strong `1D` trend, fresh `1H`/`2H` breakout, defined risk, supportive volume.
   - `WAIT_PULLBACK`: `1D` trend intact, but entry is extended or still approaching `EMA_High`.
   - `SKIP`: Fails `1D` trend filter, falling channel, or excessive risk.
4. **Present Visually**:
   - Open or surface `output/visual_confirmation.html` (or copy it to the artifact directory as a standalone `generative_ui` HTML artifact) so the user can toggle `1D`/`2H`/`1H` and `EMA 9`/`13` directly on candlesticks.
