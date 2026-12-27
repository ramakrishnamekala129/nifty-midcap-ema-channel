"""CLI entrypoint for Nifty Midcap 100 EMA High/Low Channel screener, backtester & visualizer."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import pandas as pd
from rich.console import Console
from rich.table import Table

from ema_channel.ai_confirm import confirm_candidates
from ema_channel.backtester import backtest_universe
from ema_channel.config import CostConfig, DataConfig, OUTPUT_DIR, StrategyConfig
from ema_channel.data_loader import fetch_multi_timeframe_for_stock
from ema_channel.screener import scan_universe
from ema_channel.universe import StockInfo, load_nifty_midcap_100
from ema_channel.trading_desk import run_trading_desk
from ema_channel.upstox_client import UpstoxAuthError, UpstoxClient
from ema_channel.visualizer import build_chart_bundle, write_visual_outputs

console = Console()


def _load_market_data(
    stocks: list[StockInfo],
    data_cfg: DataConfig,
) -> dict[str, dict[str, pd.DataFrame]]:
    market_data: dict[str, dict[str, pd.DataFrame]] = {}
    upstox_client: UpstoxClient | None = None
    if data_cfg.source == "upstox":
        upstox_client = UpstoxClient(
            access_token=data_cfg.upstox_access_token,
            request_delay_s=data_cfg.upstox_request_delay_s,
        )

    source_label = "Upstox V3" if data_cfg.source == "upstox" else "Yahoo Finance"
    with console.status(
        f"[bold cyan]Fetching 1D & 1H data from {source_label} for {len(stocks)} stocks...[/]"
    ):
        for stock in stocks:
            market_data[stock.symbol] = fetch_multi_timeframe_for_stock(
                stock, data_cfg, upstox_client=upstox_client
            )
    return market_data


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--source",
        choices=["upstox", "yfinance"],
        default="upstox",
        help="Market data provider (default: upstox)",
    )
    parser.add_argument("--length", type=int, default=9, help="EMA channel length (9 or 13)")
    parser.add_argument(
        "--entry-tf",
        choices=["1h", "2h", "either"],
        default="either",
        help="Lower timeframe breakout trigger",
    )
    parser.add_argument(
        "--exit-tf",
        choices=["1d", "2h", "1h", "entry"],
        default="1d",
        help="Lower-channel exit timeframe",
    )
    parser.add_argument(
        "--stop-type",
        choices=["none", "pct", "atr"],
        default="atr",
        help="Optional stop-loss type",
    )
    parser.add_argument("--stop-pct", type=float, default=5.0, help="Percent stop-loss")
    parser.add_argument("--atr-mult", type=float, default=2.0, help="ATR multiplier stop-loss")
    parser.add_argument("--trailing-stop", action="store_true", help="Enable trailing ATR stop")
    parser.add_argument("--max-hold-days", type=int, default=None, help="Optional max holding days")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of stocks scanned")
    parser.add_argument("--symbols", nargs="+", default=None, help="Explicit symbol list")
    parser.add_argument("--refresh-universe", action="store_true", help="Refresh NSE Midcap 100 CSV")
    parser.add_argument("--no-cache", action="store_true", help="Bypass local OHLCV cache")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR, help="Output directory")


def _strategy_from_args(args: argparse.Namespace) -> StrategyConfig:
    return StrategyConfig(
        ema_length=args.length,
        entry_tf=args.entry_tf,
        exit_tf=args.exit_tf,
        stop_loss_type=args.stop_type,
        stop_loss_pct=args.stop_pct,
        atr_multiplier=args.atr_mult,
        trailing_stop=args.trailing_stop,
        max_hold_days=args.max_hold_days,
    )


def _cmd_scan(args: argparse.Namespace) -> None:
    cfg = _strategy_from_args(args)
    data_cfg = DataConfig(source=args.source, use_cache=not args.no_cache)
    stocks = load_nifty_midcap_100(
        refresh=args.refresh_universe, limit=args.limit, symbols=args.symbols
    )
    market_data = _load_market_data(stocks, data_cfg)
    results = scan_universe(stocks, market_data, cfg)

    table = Table(
        title=f"Nifty Midcap 100 EMA High/Low Channel Scan (len={cfg.ema_length}, entry={cfg.entry_tf}, exit={cfg.exit_tf})",
        show_lines=False,
    )
    for col in ["Symbol", "Category", "Close", "1D", "2H", "1H", "1D% vs H", "SL", "Risk%", "VolX"]:
        table.add_column(col)

    for r in results[: args.top]:
        table.add_row(
            r.symbol,
            r.category,
            f"{r.close:.2f}",
            r.d1_status,
            r.h2_status,
            r.h1_status,
            f"{r.d1_dist_high_pct:+.2f}%",
            f"{r.suggested_sl:.2f}" if r.suggested_sl is not None else "—",
            f"{r.risk_to_sl_pct:.2f}%" if r.risk_to_sl_pct is not None else "—",
            f"{r.ltf_vol_ratio:.2f}x",
        )
    console.print(table)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / f"scan_len{cfg.ema_length}_{cfg.entry_tf}.csv"
    pd.DataFrame([r.to_dict() for r in results]).to_csv(csv_path, index=False)
    console.print(f"[green]Saved scan results to[/] {csv_path}")


def _cmd_backtest(args: argparse.Namespace) -> None:
    cfg = _strategy_from_args(args)
    costs = CostConfig(slippage_pct=args.slippage_pct, round_trip_fee_pct=args.fee_pct)
    data_cfg = DataConfig(source=args.source, use_cache=not args.no_cache)
    stocks = load_nifty_midcap_100(
        refresh=args.refresh_universe, limit=args.limit, symbols=args.symbols
    )
    market_data = _load_market_data(stocks, data_cfg)
    trades, summary = backtest_universe(market_data, cfg, costs)

    table = Table(title=f"Backtest Summary — {summary.label}")
    table.add_column("Metric")
    table.add_column("Value")
    for k, v in summary.to_dict().items():
        table.add_row(k, str(v))
    console.print(table)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    trades_path = args.output_dir / f"trades_len{cfg.ema_length}_{cfg.entry_tf}_{cfg.exit_tf}.csv"
    summary_path = args.output_dir / f"summary_len{cfg.ema_length}_{cfg.entry_tf}_{cfg.exit_tf}.json"
    pd.DataFrame([t.to_dict() for t in trades]).to_csv(trades_path, index=False)
    summary_path.write_text(json.dumps(summary.to_dict(), indent=2), encoding="utf-8")
    console.print(f"[green]Saved trades to[/] {trades_path}")


def _cmd_compare(args: argparse.Namespace) -> None:
    costs = CostConfig(slippage_pct=args.slippage_pct, round_trip_fee_pct=args.fee_pct)
    data_cfg = DataConfig(source=args.source, use_cache=not args.no_cache)
    stocks = load_nifty_midcap_100(
        refresh=args.refresh_universe, limit=args.limit, symbols=args.symbols
    )
    market_data = _load_market_data(stocks, data_cfg)

    rows = []
    for length in args.lengths:
        for entry_tf in args.entry_tfs:
            for exit_tf in args.exit_tfs:
                cfg = StrategyConfig(
                    ema_length=length,
                    entry_tf=entry_tf,
                    exit_tf=exit_tf,
                    stop_loss_type=args.stop_type,
                    stop_loss_pct=args.stop_pct,
                    atr_multiplier=args.atr_mult,
                )
                _, summary = backtest_universe(market_data, cfg, costs)
                rows.append(summary.to_dict())

    table = Table(title="EMA Channel Comparison (Lengths & Timeframes)")
    for col in ["Len", "Entry", "Exit", "SL", "Trades", "Win%", "PF", "Exp%", "AvgHoldD", "MaxDD%", "SumRet%"]:
        table.add_column(col)
    for r in rows:
        table.add_row(
            str(r["ema_length"]),
            str(r["entry_tf"]),
            str(r["exit_tf"]),
            str(r["stop_loss_type"]),
            str(r["total_trades"]),
            f"{r['win_rate_pct']:.1f}%",
            str(r["profit_factor"]),
            f"{r['expectancy_pct']:+.2f}%",
            f"{r['avg_holding_days']:.1f}",
            f"{r['max_drawdown_pct']:.2f}%",
            f"{r['total_return_sum_pct']:+.2f}%",
        )
    console.print(table)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    comp_path = args.output_dir / "compare_summary.csv"
    pd.DataFrame(rows).to_csv(comp_path, index=False)
    console.print(f"[green]Saved comparison to[/] {comp_path}")


def _cmd_visualize(args: argparse.Namespace) -> None:
    cfg = _strategy_from_args(args)
    data_cfg = DataConfig(source=args.source, use_cache=not args.no_cache)
    stocks = load_nifty_midcap_100(
        refresh=args.refresh_universe, limit=args.limit, symbols=args.symbols
    )
    market_data = _load_market_data(stocks, data_cfg)
    results = scan_universe(stocks, market_data, cfg)
    top_candidates = results[: args.top]

    verdicts = confirm_candidates(top_candidates, cfg, use_sdk=not args.no_sdk)
    bundle = build_chart_bundle(top_candidates, market_data, verdicts, cfg, max_bars=args.max_bars)
    json_path, html_path = write_visual_outputs(bundle, args.output_dir)

    table = Table(title="Visual Confirmation Verdicts")
    for col in ["Symbol", "Category", "Verdict", "Conf%", "Engine", "Summary"]:
        table.add_column(col)
    for v, r in zip(verdicts, top_candidates):
        table.add_row(v.symbol, r.category, v.verdict, f"{v.confidence}%", v.engine, v.summary)
    console.print(table)
    console.print(f"[green]Chart JSON:[/] {json_path}")
    console.print(f"[green]Interactive HTML:[/] {html_path}")


def _cmd_desk(args: argparse.Namespace) -> None:
    cfg = _strategy_from_args(args)
    data_cfg = DataConfig(source=args.source, use_cache=not args.no_cache)
    stocks = load_nifty_midcap_100(
        refresh=args.refresh_universe, limit=args.limit, symbols=args.symbols
    )
    market_data = _load_market_data(stocks, data_cfg)
    results = scan_universe(stocks, market_data, cfg)

    desk = run_trading_desk(
        results,
        market_data=market_data,
        config=cfg,
        top_n=args.top,
        max_pool=args.pool,
        capital=args.capital,
        risk_pct=args.risk_pct,
        max_per_sector=args.max_per_sector,
        reward_r1=args.reward_r1,
        reward_r2=args.reward_r2,
        enable_news=not args.no_news,
        news_source=args.news_source,
        symbol_to_key={s.symbol: s.upstox_instrument_key for s in stocks},
        symbol_to_isin={s.symbol: s.isin for s in stocks},
        enable_enrichment=not args.no_enrichment,
        use_sdk=not args.no_sdk,
        provider=args.provider,
        model=args.model,
    )

    console.print(
        f"\n[bold cyan]Market Regime:[/] {desk.market_regime} "
        f"({desk.breadth.get('above_or_breakout_pct', 0)}% ABOVE/BO, "
        f"{desk.breadth.get('below_pct', 0)}% BELOW) — {desk.regime_summary} "
        f"[dim][engine={desk.engine}][/]"
    )

    table = Table(title=f"Multi-Agent Trading Desk — Top {len(desk.entries)} Entry Setups (PAPER ONLY)")
    for col in ["#", "Symbol", "Sector", "Gr", "Verdict", "News", "Type", "Entry", "SL", "T1", "T2", "Qty", "Cap₹", "Chg₹", "Risk%", "Conf%"]:
        table.add_column(col)
    for e in desk.entries:
        table.add_row(
            str(e.rank),
            e.symbol,
            e.industry[:16],
            e.quality_grade,
            e.verdict,
            e.news_sentiment,
            e.entry_type.replace("_", " ")[:14],
            f"{e.entry_price:.2f}",
            f"{e.stop_loss:.2f}",
            f"{e.target_1:.2f}",
            f"{e.target_2:.2f}",
            str(e.quantity),
            f"{e.capital_required:,.0f}",
            f"{e.est_charges_rs:.0f}" if e.est_charges_rs > 0 else "—",
            f"{e.risk_pct:.2f}%",
            f"{e.confidence}%",
        )
    console.print(table)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / "multi_agent_top10.csv"
    json_path = args.output_dir / "multi_agent_top10.json"
    pd.DataFrame([e.to_csv_row() for e in desk.entries]).to_csv(csv_path, index=False)
    json_path.write_text(json.dumps(desk.to_dict(), indent=2), encoding="utf-8")

    by_sym = {r.symbol: r for r in results}
    top_scans = [by_sym[e.symbol] for e in desk.entries if e.symbol in by_sym]
    verdicts = [e.to_confirmation_verdict() for e in desk.entries]
    bundle = build_chart_bundle(top_scans, market_data, verdicts, cfg, max_bars=args.max_bars)
    chart_json, html_path = write_visual_outputs(bundle, args.output_dir)

    console.print(f"[green]Desk CSV:[/] {csv_path}")
    console.print(f"[green]Desk JSON:[/] {json_path}")
    console.print(f"[green]Chart JSON:[/] {chart_json}")
    console.print(f"[green]Interactive HTML:[/] {html_path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ema-channel",
        description="Nifty Midcap 100 EMA High/Low Channel (9/13) MTF Screener & Backtester",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="Scan live Nifty Midcap 100 stocks")
    _add_common_args(p_scan)
    p_scan.add_argument("--top", type=int, default=30, help="Max rows printed")
    p_scan.set_defaults(func=_cmd_scan)

    p_bt = sub.add_parser("backtest", help="Run lookahead-free multi-day backtest")
    _add_common_args(p_bt)
    p_bt.add_argument("--slippage-pct", type=float, default=0.05)
    p_bt.add_argument("--fee-pct", type=float, default=0.25)
    p_bt.set_defaults(func=_cmd_backtest)

    p_cmp = sub.add_parser("compare", help="Compare EMA lengths (9 vs 13) and timeframes")
    _add_common_args(p_cmp)
    p_cmp.add_argument("--lengths", type=int, nargs="+", default=[9, 13])
    p_cmp.add_argument("--entry-tfs", nargs="+", choices=["1h", "2h", "either"], default=["1h", "2h", "either"])
    p_cmp.add_argument("--exit-tfs", nargs="+", choices=["1d", "2h", "1h", "entry"], default=["1d", "entry"])
    p_cmp.add_argument("--slippage-pct", type=float, default=0.05)
    p_cmp.add_argument("--fee-pct", type=float, default=0.25)
    p_cmp.set_defaults(func=_cmd_compare)

    p_vis = sub.add_parser("visualize", help="Export chart JSON + interactive HTML with AI confirmation")
    _add_common_args(p_vis)
    p_vis.add_argument("--top", type=int, default=10, help="Number of top candidates to visualize")
    p_vis.add_argument("--max-bars", type=int, default=60, help="Bars per timeframe in chart bundle")
    p_vis.add_argument("--no-sdk", action="store_true", help="Skip Antigravity SDK and use checklist only")
    p_vis.set_defaults(func=_cmd_visualize)

    p_desk = sub.add_parser("desk", help="Run 6-subagent Antigravity SDK trading desk for top entries")
    _add_common_args(p_desk)
    p_desk.add_argument("--top", type=int, default=10, help="Number of final ranked entries")
    p_desk.add_argument("--pool", type=int, default=25, help="Pre-filtered shortlist size sent to subagents")
    p_desk.add_argument("--capital", type=float, default=100000.0, help="Account capital in INR for sizing")
    p_desk.add_argument("--risk-pct", type=float, default=1.0, help="Max risk per trade (%% of capital)")
    p_desk.add_argument("--max-per-sector", type=int, default=2, help="Max picks per industry sector")
    p_desk.add_argument("--reward-r1", type=float, default=2.0, help="R-multiple for Target 1")
    p_desk.add_argument("--reward-r2", type=float, default=3.0, help="R-multiple for Target 2")
    p_desk.add_argument("--max-bars", type=int, default=60, help="Bars per timeframe in chart bundle")
    p_desk.add_argument("--no-news", action="store_true", help="Disable news lookup on news_catalyst_agent")
    p_desk.add_argument(
        "--news-source",
        choices=["upstox", "rss", "auto"],
        default="upstox",
        help="News source for Command Code news_catalyst_agent (default: upstox)",
    )
    p_desk.add_argument(
        "--no-enrichment",
        action="store_true",
        help="Skip Upstox FII/DII/PCR, fundamentals, corporate actions, and brokerage calls",
    )
    p_desk.add_argument("--no-sdk", action="store_true", help="Use deterministic offline desk ranker")
    p_desk.add_argument(
        "--provider",
        choices=["auto", "commandcode", "gemini", "rule"],
        default="auto",
        help="AI provider for multi-agent desk (default: auto)",
    )
    p_desk.add_argument(
        "--model",
        default=None,
        help="Model ID override (e.g. deepseek/deepseek-v4.1-flash for commandcode)",
    )
    p_desk.set_defaults(func=_cmd_desk)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )
    try:
        args.func(args)
    except UpstoxAuthError as exc:
        console.print(f"[bold red]Authentication error:[/] {exc}")
        raise SystemExit(1) from exc
