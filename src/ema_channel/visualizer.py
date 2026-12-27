"""Chart-ready JSON exporter and standalone interactive HTML visual confirmation report."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ema_channel.ai_confirm import ConfirmationVerdict
from ema_channel.config import StrategyConfig
from ema_channel.indicators import add_atr, add_ema_channel
from ema_channel.screener import ScanResult


def _safe_float(val: object, digits: int = 2) -> float | None:
    try:
        f = float(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if not np.isfinite(f):
        return None
    return round(f, digits)


def _df_to_bars(df: pd.DataFrame, max_bars: int = 60) -> list[dict]:
    if df is None or df.empty:
        return []

    d = df.copy()
    d = add_ema_channel(d, length=9, prefix="e9_")
    d = add_ema_channel(d, length=13, prefix="e13_")
    d = add_atr(d, length=14, col_name="atr")
    d = d.tail(max_bars)

    bars: list[dict] = []
    for ts, row in d.iterrows():
        label = ts.strftime("%m-%d %H:%M") if hasattr(ts, "strftime") else str(ts)
        bars.append(
            {
                "t": label,
                "o": _safe_float(row["Open"]),
                "h": _safe_float(row["High"]),
                "l": _safe_float(row["Low"]),
                "c": _safe_float(row["Close"]),
                "v": _safe_float(row.get("Volume", 0.0), 0),
                "e9h": _safe_float(row["e9_ema_high"]),
                "e9l": _safe_float(row["e9_ema_low"]),
                "e13h": _safe_float(row["e13_ema_high"]),
                "e13l": _safe_float(row["e13_ema_low"]),
                "bo9": bool(row.get("e9_breakout_up", False)),
                "bo13": bool(row.get("e13_breakout_up", False)),
                "bd9": bool(row.get("e9_breakdown_down", False)),
                "bd13": bool(row.get("e13_breakdown_down", False)),
            }
        )
    return bars


def build_chart_bundle(
    candidates: list[ScanResult],
    market_data: dict[str, dict[str, pd.DataFrame]],
    verdicts: list[ConfirmationVerdict],
    config: StrategyConfig,
    max_bars: int = 60,
) -> dict:
    """Build JSON-serializable bundle containing 1H/2H/1D bars and AI verdicts."""
    verdict_map = {v.symbol: v.to_dict() for v in verdicts}
    items: list[dict] = []

    for res in candidates:
        tfs = market_data.get(res.symbol, {})
        items.append(
            {
                "scan": res.to_dict(),
                "confirmation": verdict_map.get(res.symbol),
                "timeframes": {
                    "1d": _df_to_bars(tfs.get("1d", pd.DataFrame()), max_bars=max_bars),
                    "2h": _df_to_bars(tfs.get("2h", pd.DataFrame()), max_bars=max_bars),
                    "1h": _df_to_bars(tfs.get("1h", pd.DataFrame()), max_bars=max_bars),
                },
            }
        )

    return {
        "config": {
            "ema_length": config.ema_length,
            "entry_tf": config.entry_tf,
            "exit_tf": config.exit_tf,
            "stop_loss_type": config.stop_loss_type,
            "atr_multiplier": config.atr_multiplier,
            "stop_loss_pct": config.stop_loss_pct,
        },
        "count": len(items),
        "items": items,
    }


def render_html_report(bundle: dict) -> str:
    """Render a self-contained theme-aware interactive HTML visual confirmation dashboard."""
    data_json = json.dumps(bundle, separators=(",", ":"))
    default_len = bundle.get("config", {}).get("ema_length", 9)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Nifty Midcap 100 — EMA Channel Visual Confirmation</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased p-4 m-0">
  <div class="max-w-6xl mx-auto space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] pb-3">
      <div>
        <h1 class="text-lg font-semibold">Nifty Midcap 100 — EMA High/Low Channel Visual Confirmation</h1>
        <p class="text-xs text-[var(--muted-foreground)]">1D trend filter + 1H/2H breakout • Length 9 / 13 toggle • SDK AI confirmation checklist</p>
      </div>
      <div class="flex items-center gap-2 text-xs">
        <span class="text-[var(--muted-foreground)]">EMA Length:</span>
        <button id="len9" class="px-2.5 py-1 rounded border border-[var(--border)] bg-[var(--card)] hover:opacity-90">9</button>
        <button id="len13" class="px-2.5 py-1 rounded border border-[var(--border)] bg-[var(--card)] hover:opacity-90">13</button>
      </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
      <div class="lg:col-span-4 space-y-2" id="candidateList"></div>
      <div class="lg:col-span-8 bg-[var(--card)] border border-[var(--border)] rounded-lg p-4 space-y-3" id="detailPane">
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--card-border)] pb-2">
          <div>
            <div class="flex items-center gap-2">
              <h2 id="symTitle" class="text-base font-semibold">—</h2>
              <span id="verdictBadge" class="text-xs px-2 py-0.5 rounded font-medium">—</span>
              <span id="engineBadge" class="text-xs text-[var(--muted-foreground)]"></span>
            </div>
            <p id="symMeta" class="text-xs text-[var(--muted-foreground)]"></p>
          </div>
          <div class="flex items-center gap-1 text-xs">
            <button data-tf="1d" class="tf-btn px-2.5 py-1 rounded border border-[var(--border)]">1D</button>
            <button data-tf="2h" class="tf-btn px-2.5 py-1 rounded border border-[var(--border)]">2H</button>
            <button data-tf="1h" class="tf-btn px-2.5 py-1 rounded border border-[var(--border)]">1H</button>
          </div>
        </div>

        <div class="w-full overflow-x-auto">
          <svg id="chartSvg" viewBox="0 0 760 320" class="w-full h-auto block"></svg>
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs" id="metricGrid"></div>

        <div class="border-t border-[var(--card-border)] pt-2 space-y-2">
          <p id="aiSummary" class="text-xs leading-relaxed"></p>
          <div id="checklistGrid" class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs"></div>
        </div>
      </div>
    </div>
  </div>

  <script>
    const BUNDLE = {data_json};
    let selectedIdx = 0;
    let activeTf = "1h";
    let activeLen = {13 if default_len == 13 else 9};

    function badgeClasses(verdict) {{
      if (verdict === "CONFIRMED") return "bg-[var(--success)]/15 text-[var(--success)] border border-[var(--success)]/40";
      if (verdict === "WAIT_PULLBACK") return "bg-[var(--warning)]/15 text-[var(--warning)] border border-[var(--warning)]/40";
      return "bg-[var(--error)]/15 text-[var(--error)] border border-[var(--error)]/40";
    }}

    function statusColor(status) {{
      if (status === "PASS") return "text-[var(--success)]";
      if (status === "WARN") return "text-[var(--warning)]";
      return "text-[var(--error)]";
    }}

    function drawChart(item) {{
      const svg = document.getElementById("chartSvg");
      const bars = (item.timeframes && item.timeframes[activeTf]) || [];
      if (!bars.length) {{
        svg.innerHTML = `<text x="380" y="160" text-anchor="middle" fill="var(--muted-foreground)" font-size="13">No ${{activeTf.toUpperCase()}} data available</text>`;
        return;
      }}

      const W = 760, H = 320, padL = 58, padR = 14, padT = 18, padB = 34;
      const plotW = W - padL - padR, plotH = H - padT - padB;
      const hk = activeLen === 13 ? "e13h" : "e9h";
      const lk = activeLen === 13 ? "e13l" : "e9l";
      const bok = activeLen === 13 ? "bo13" : "bo9";

      const vals = [];
      bars.forEach(b => {{
        [b.h, b.l, b[hk], b[lk]].forEach(v => {{ if (v !== null && v !== undefined) vals.push(v); }});
      }});
      const sl = item.scan.suggested_sl;
      if (sl !== null && sl !== undefined && activeTf === "1h") vals.push(sl);

      let minP = Math.min(...vals), maxP = Math.max(...vals);
      const margin = (maxP - minP) * 0.08 || 1;
      minP -= margin; maxP += margin;

      const xFor = i => padL + (i + 0.5) * (plotW / bars.length);
      const yFor = p => padT + (1 - (p - minP) / (maxP - minP)) * plotH;
      const cw = Math.max(2, (plotW / bars.length) * 0.62);

      let out = "";
      // Grid lines
      for (let g = 0; g <= 4; g++) {{
        const p = minP + (g / 4) * (maxP - minP);
        const y = yFor(p);
        out += `<line x1="${{padL}}" y1="${{y}}" x2="${{W-padR}}" y2="${{y}}" stroke="var(--card-border)" stroke-dasharray="3 3" />`;
        out += `<text x="${{padL-6}}" y="${{y+4}}" text-anchor="end" fill="var(--muted-foreground)" font-size="11">${{p.toFixed(1)}}</text>`;
      }}

      // Shaded EMA High/Low channel band
      const upperPts = [], lowerPts = [];
      bars.forEach((b, i) => {{
        if (b[hk] !== null && b[lk] !== null) {{
          upperPts.push(`${{xFor(i).toFixed(1)}},${{yFor(b[hk]).toFixed(1)}}`);
          lowerPts.push(`${{xFor(i).toFixed(1)}},${{yFor(b[lk]).toFixed(1)}}`);
        }}
      }});
      if (upperPts.length > 1) {{
        const poly = upperPts.concat(lowerPts.slice().reverse()).join(" ");
        out += `<polygon points="${{poly}}" fill="var(--chart-1)" fill-opacity="0.16" />`;
        out += `<polyline points="${{upperPts.join(" ")}}" fill="none" stroke="var(--chart-1)" stroke-width="1.6" />`;
        out += `<polyline points="${{lowerPts.join(" ")}}" fill="none" stroke="var(--chart-3)" stroke-width="1.6" />`;
      }}

      // Suggested stop-loss line on intraday view
      if (sl !== null && sl !== undefined && activeTf !== "1d") {{
        const sy = yFor(sl);
        if (sy >= padT && sy <= H - padB) {{
          out += `<line x1="${{padL}}" y1="${{sy}}" x2="${{W-padR}}" y2="${{sy}}" stroke="var(--error)" stroke-width="1" stroke-dasharray="4 3" />`;
          out += `<text x="${{W-padR-4}}" y="${{sy-4}}" text-anchor="end" fill="var(--error)" font-size="11">SL ${{sl}}</text>`;
        }}
      }}

      // Candlesticks + fresh breakout markers
      bars.forEach((b, i) => {{
        const x = xFor(i);
        const up = b.c >= b.o;
        const col = up ? "var(--success)" : "var(--error)";
        const yO = yFor(b.o), yC = yFor(b.c), yH = yFor(b.h), yL = yFor(b.l);
        out += `<line x1="${{x}}" y1="${{yH}}" x2="${{x}}" y2="${{yL}}" stroke="${{col}}" stroke-width="1.2" />`;
        const top = Math.min(yO, yC), bh = Math.max(1.5, Math.abs(yC - yO));
        out += `<rect x="${{x - cw/2}}" y="${{top}}" width="${{cw}}" height="${{bh}}" fill="${{col}}" rx="0.5" />`;
        if (b[bok]) {{
          out += `<circle cx="${{x}}" cy="${{yL + 9}}" r="3.2" fill="var(--primary)" />`;
        }}
      }});

      // X-axis labels
      const step = Math.max(1, Math.floor(bars.length / 6));
      for (let i = 0; i < bars.length; i += step) {{
        out += `<text x="${{xFor(i)}}" y="${{H-10}}" text-anchor="middle" fill="var(--muted-foreground)" font-size="11">${{bars[i].t}}</text>`;
      }}
      svg.innerHTML = out;
    }}

    function render() {{
      const list = document.getElementById("candidateList");
      const items = BUNDLE.items || [];
      if (!items.length) {{
        list.innerHTML = `<div class="text-xs text-[var(--muted-foreground)] p-3 border border-[var(--border)] rounded">No candidates to display.</div>`;
        return;
      }}

      list.innerHTML = items.map((it, idx) => {{
        const s = it.scan;
        const c = it.confirmation || {{ verdict: "WAIT_PULLBACK", confidence: 50 }};
        const active = idx === selectedIdx ? "ring-1 ring-[var(--primary)] border-[var(--primary)]" : "border-[var(--border)]";
        return `<button onclick="selectItem(${{idx}})" class="w-full text-left p-2.5 rounded-lg bg-[var(--card)] border ${{active}} space-y-1 hover:opacity-95">
          <div class="flex items-center justify-between gap-2">
            <span class="font-semibold text-sm">${{s.symbol}}</span>
            <span class="text-xs px-1.5 py-0.5 rounded ${{badgeClasses(c.verdict)}}">${{c.verdict}} ${{c.confidence}}%</span>
          </div>
          <div class="flex items-center justify-between text-xs text-[var(--muted-foreground)]">
            <span>₹${{s.close}} • 1D:${{s.d1_status}}</span>
            <span>2H:${{s.h2_status}} • 1H:${{s.h1_status}}</span>
          </div>
        </button>`;
      }}).join("");

      const cur = items[selectedIdx];
      const s = cur.scan;
      const c = cur.confirmation || {{ verdict: "WAIT_PULLBACK", confidence: 0, engine: "none", summary: "", checklist: [] }};

      document.getElementById("symTitle").textContent = `${{s.symbol}} — ₹${{s.close}}`;
      const vb = document.getElementById("verdictBadge");
      vb.textContent = `${{c.verdict}} (${{c.confidence}}%)`;
      vb.className = `text-xs px-2 py-0.5 rounded font-medium ${{badgeClasses(c.verdict)}}`;
      document.getElementById("engineBadge").textContent = `via ${{c.engine}}`;
      document.getElementById("symMeta").textContent = `${{s.company_name}} • ${{s.industry}} • ${{s.category}}`;

      document.getElementById("metricGrid").innerHTML = [
        ["1D vs EMA High", `${{s.d1_dist_high_pct >= 0 ? "+" : ""}}${{s.d1_dist_high_pct}}%`],
        ["EMA Low Exit", `₹${{s.ema_low_exit}}`],
        ["Suggested SL", s.suggested_sl ? `₹${{s.suggested_sl}} (${{s.risk_to_sl_pct}}%)` : "—"],
        ["LTF Vol Ratio", `${{s.ltf_vol_ratio}}x`]
      ].map(([k, v]) => `<div class="p-2 rounded border border-[var(--card-border)]"><div class="text-[var(--muted-foreground)]">${{k}}</div><div class="font-mono font-medium mt-0.5">${{v}}</div></div>`).join("");

      document.getElementById("aiSummary").textContent = c.summary;
      document.getElementById("checklistGrid").innerHTML = (c.checklist || []).map(ch =>
        `<div class="p-2 rounded border border-[var(--card-border)] flex items-start justify-between gap-2">
          <div><div class="font-medium">${{ch.name}}</div><div class="text-[var(--muted-foreground)]">${{ch.detail}}</div></div>
          <span class="font-mono font-semibold ${{statusColor(ch.status)}}">${{ch.status}}</span>
        </div>`
      ).join("");

      document.querySelectorAll(".tf-btn").forEach(btn => {{
        const on = btn.dataset.tf === activeTf;
        btn.className = `tf-btn px-2.5 py-1 rounded border ${{on ? "border-[var(--primary)] bg-[var(--primary)] text-[var(--primary-foreground)]" : "border-[var(--border)] bg-[var(--card)]"}}`;
      }});
      ["9", "13"].forEach(l => {{
        const el = document.getElementById("len" + l);
        const on = Number(l) === activeLen;
        el.className = `px-2.5 py-1 rounded border ${{on ? "border-[var(--primary)] bg-[var(--primary)] text-[var(--primary-foreground)]" : "border-[var(--border)] bg-[var(--card)]"}}`;
      }});

      drawChart(cur);
    }}

    window.selectItem = idx => {{ selectedIdx = idx; render(); }};
    document.querySelectorAll(".tf-btn").forEach(b => b.addEventListener("click", () => {{ activeTf = b.dataset.tf; render(); }}));
    document.getElementById("len9").addEventListener("click", () => {{ activeLen = 9; render(); }});
    document.getElementById("len13").addEventListener("click", () => {{ activeLen = 13; render(); }});
    render();
  </script>
</body>
</html>
"""


def write_visual_outputs(
    bundle: dict,
    output_dir: Path,
    json_name: str = "chart_data.json",
    html_name: str = "visual_confirmation.html",
) -> tuple[Path, Path]:
    """Write chart JSON bundle and standalone interactive HTML dashboard to disk."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / json_name
    html_path = output_dir / html_name
    json_path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    html_path.write_text(render_html_report(bundle), encoding="utf-8")
    return json_path, html_path
