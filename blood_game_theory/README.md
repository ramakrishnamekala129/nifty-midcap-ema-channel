# Market Participant Behaviour & Strategic Interaction Engine (`blood_game_theory`)

Native [Blood](https://github.com/anomalyco/blood) (`v0.0.28`, pure `std`) **Game Theory** engine & backtester encoding the **4 pillars of game-theoretic trading** and testing them directly against our crowd-following baseline on **304 Nifty 500 stocks (`₹300–₹3,000`, `2025-12-30` to `2026-12-30`)**.

## The 4 Pillars Implemented in `main.blood`
1. **Crowd Dominant Strategy (`eval_crowd_state`)**: Flags when the opening-30m crowd is extended (`|pct_chg| >= 2.0%`, `RVol >= 2.0`, at/beyond `R1`/`S1`).
2. **Minimax Risk Sizing (`compute_minimax_risk`)**: Protects against the worst realistic adversarial move (short squeeze / gap against you) with capped invalidation stops (`max_sl_pct`) and bounded risk-normalized sizing (`size_mult` in `[0.35, 1.0]`).
3. **Prisoner's Dilemma Moments (`prisoner_long_fade` / `prisoner_short_fade`)**: Detects panic flushes or blow-off spikes (`|pct_chg| >= 1.5%`, `RVol >= 2.0`, pivot sweep) with strong wick rejection (`close_pos >= 0.55` long / `<= 0.45` short).
4. **Anti-Predictable Execution (`find_post_sweep_entry`)**: Avoids predictable `09:45` breakouts and tight retail stop clusters by waiting (`09:45–11:00`) for a sweep of `OR_H`/`OR_L` followed by a rejection close back inside, placing stops beyond the sweep extreme + `0.15%` anti-hunt buffer.

## Strategies Compared (`reports/gt_comparison.csv`)
- `GT0_BASELINE_CONT` — Current crowd-following bot baseline (`09:45`, `EMA10+ST`, fixed `SL1.0% + ST`).
- `GT1_CROWD_FADE_ALL` — Pillar 1: fade crowded `09:45` moves.
- `GT2_PRISONER_FADE` — Pillar 3: Prisoner's Dilemma capitulation fade.
- `GT3_POST_SWEEP` — Pillar 4: anti-predictable post-sweep entry + invalidation stop.
- `GT4_FULL_4PILLARS` — All 4 pillars combined.
- `GT5_FADE_CROWD_LONG` — Pillar 1+2: fade crowded retail longs with weak upper close (`close_pos <= 0.55`).

## Build & Run
```bash
export PATH="$HOME/.blood/bin:$PATH"
cd blood_game_theory
blood check --all-errors
blood test
blood build -o game_theory
cd ..
./blood_game_theory/game_theory
```

## Outputs (`reports/`)
- `reports/gt_comparison.csv` — Side-by-side comparison at `0.06%` & `0.11%` RT (including minimax-sized returns & daily green counts).
- `reports/gt_best_trades.csv` / `reports/gt_best_latest_50_trades.csv` — Full & latest 50 trades (Rule 6).
