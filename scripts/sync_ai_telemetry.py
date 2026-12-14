#!/usr/bin/env python3
"""Unified local AI agent telemetry collector and dark/light SVG card generator.

Reads strictly numeric usage metadata (timestamps, model IDs, token counts,
session/step counts) from local AI coding agent stores. Never reads or exports
prompts, code, file paths, or credentials.

Sources:
  - OpenCode      : ~/.local/share/opencode/opencode.db (session_v2)
  - Claude Code   : ~/.claude/projects/**/*.jsonl
  - Codex         : ~/.codex/sessions/**/*.jsonl
  - Antigravity   : ~/.gemini/antigravity-cli/conversation_summaries.db
  - Historical    : ~/Library/Application Support/Token Monitor/daily-history-archive.json
                    (backfill only for dates prior to native OpenCode logs)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
from collections import defaultdict
from html import escape
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = REPO_DIR / "dist" / "telemetry"

OPENCODE_DB = Path.home() / ".local/share/opencode/opencode.db"
CLAUDE_DIR = Path.home() / ".claude/projects"
CODEX_DIR = Path.home() / ".codex/sessions"
ANTIGRAVITY_DB = Path.home() / ".gemini/antigravity-cli/conversation_summaries.db"
TOKEN_MONITOR_ARCHIVE = (
    Path.home() / "Library/Application Support/Token Monitor/daily-history-archive.json"
)

UTC_PLUS_7 = dt.timezone(dt.timedelta(hours=7))


def classify_family(model_id: str) -> str:
    m = (model_id or "").lower()
    if "gemini" in m:
        return "Gemini"
    if "deepseek" in m:
        return "DeepSeek"
    if "claude" in m:
        return "Claude"
    if "minimax" in m:
        return "MiniMax"
    if "glm" in m:
        return "GLM"
    if any(k in m for k in ("gpt", "o1", "o3", "o4", "codex")):
        return "OpenAI"
    return "Other"


def fmt_tokens(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(n)


def fmt_count(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 10_000:
        return f"{n / 1_000:.1f}k"
    return f"{n:,}"


def connect_ro(path: Path) -> sqlite3.Connection:
    """Open a SQLite DB read-only.

    A WAL-mode DB whose owning app has exited cleanly has no -wal/-shm files,
    and mode=ro cannot create them, so the open fails. With no -wal file every
    committed row is in the main file, so immutable=1 reads it exactly.
    """
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        conn.execute("SELECT 1 FROM sqlite_master LIMIT 1")
        return conn
    except sqlite3.OperationalError:
        if Path(f"{path}-wal").exists():
            raise
        return sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)


def ms_to_local_date(ms: int) -> str | None:
    if not ms or ms <= 0:
        return None
    try:
        return dt.datetime.fromtimestamp(ms / 1000.0, tz=UTC_PLUS_7).strftime("%Y-%m-%d")
    except Exception:
        return None


def iso_to_local_date(ts: str) -> str | None:
    if not ts:
        return None
    try:
        parsed = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if parsed.year < 2020:
            return None
        return parsed.astimezone(UTC_PLUS_7).strftime("%Y-%m-%d")
    except Exception:
        return ts[:10] if len(ts) >= 10 and ts[:4].isdigit() and int(ts[:4]) >= 2020 else None


def collect_opencode():
    stats = {
        "sessions": 0,
        "tokens": 0,
        "cache_read": 0,
        "daily_tokens": defaultdict(int),
        "family_tokens": defaultdict(int),
        "dates": set(),
    }
    if not OPENCODE_DB.exists():
        return stats
    try:
        conn = connect_ro(OPENCODE_DB)
        rows = conn.execute(
            """
            SELECT model, time_created, time_updated,
                   coalesce(tokens_input, 0),
                   coalesce(tokens_output, 0),
                   coalesce(tokens_reasoning, 0),
                   coalesce(tokens_cache_read, 0),
                   coalesce(tokens_cache_write, 0)
            FROM session_v2
            """
        ).fetchall()
        conn.close()
    except Exception as e:
        print(f"Warning: OpenCode read failed: {e}")
        return stats

    for model_raw, t_created, t_updated, t_in, t_out, t_reas, t_cr, t_cw in rows:
        stats["sessions"] += 1
        total = t_in + t_out + t_reas + t_cr + t_cw
        day = ms_to_local_date(t_updated or t_created)
        if day:
            stats["dates"].add(day)
        if total <= 0:
            continue
        model_id = ""
        if model_raw:
            try:
                parsed = json.loads(model_raw)
                model_id = parsed.get("id", "") if isinstance(parsed, dict) else str(model_raw)
            except Exception:
                model_id = str(model_raw)
        stats["tokens"] += total
        stats["cache_read"] += t_cr
        stats["family_tokens"][classify_family(model_id)] += total
        if day:
            stats["daily_tokens"][day] += total

    return stats


def collect_claude():
    stats = {
        "sessions": 0,
        "tokens": 0,
        "cache_read": 0,
        "daily_tokens": defaultdict(int),
        "family_tokens": defaultdict(int),
        "dates": set(),
    }
    if not CLAUDE_DIR.exists():
        return stats

    seen_ids = set()
    for f in CLAUDE_DIR.rglob("*.jsonl"):
        stats["sessions"] += 1
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    msg = obj.get("message")
                    if not isinstance(msg, dict) or not msg.get("usage"):
                        continue
                    model = msg.get("model") or ""
                    if model == "<synthetic>":
                        continue
                    mid = msg.get("id") or obj.get("requestId")
                    if mid and mid in seen_ids:
                        continue
                    if mid:
                        seen_ids.add(mid)
                    u = msg["usage"]
                    t_in = u.get("input_tokens") or 0
                    t_out = u.get("output_tokens") or 0
                    t_cr = u.get("cache_read_input_tokens") or 0
                    t_cw = u.get("cache_creation_input_tokens") or 0
                    total = t_in + t_out + t_cr + t_cw
                    if total <= 0:
                        continue
                    day = iso_to_local_date(obj.get("timestamp", ""))
                    stats["tokens"] += total
                    stats["cache_read"] += t_cr
                    stats["family_tokens"][classify_family(model)] += total
                    if day:
                        stats["dates"].add(day)
                        stats["daily_tokens"][day] += total
        except Exception:
            continue
    return stats


def collect_codex():
    stats = {
        "sessions": 0,
        "tokens": 0,
        "cache_read": 0,
        "daily_tokens": defaultdict(int),
        "family_tokens": defaultdict(int),
        "dates": set(),
    }
    if not CODEX_DIR.exists():
        return stats

    for f in CODEX_DIR.rglob("*.jsonl"):
        stats["sessions"] += 1
        last_total = 0
        last_cached = 0
        session_day = None
        session_model = "codex"
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    day = iso_to_local_date(obj.get("timestamp", ""))
                    if day:
                        session_day = day
                        stats["dates"].add(day)
                    payload = obj.get("payload")
                    if not isinstance(payload, dict):
                        continue
                    if payload.get("model"):
                        session_model = payload["model"]
                    if payload.get("type") == "token_count" and isinstance(payload.get("info"), dict):
                        tu = payload["info"].get("total_token_usage") or {}
                        total = tu.get("total_tokens") or (
                            (tu.get("input_tokens") or 0) + (tu.get("output_tokens") or 0)
                        )
                        cached = tu.get("cached_input_tokens") or 0
                        if total > last_total:
                            last_total = total
                            last_cached = cached
        except Exception:
            continue
        if last_total > 0:
            stats["tokens"] += last_total
            stats["cache_read"] += last_cached
            stats["family_tokens"][classify_family(session_model)] += last_total
            if session_day:
                stats["daily_tokens"][session_day] += last_total
    return stats


def collect_antigravity():
    stats = {"sessions": 0, "steps": 0, "dates": set()}
    if not ANTIGRAVITY_DB.exists():
        return stats
    try:
        conn = connect_ro(ANTIGRAVITY_DB)
        rows = conn.execute(
            "SELECT step_count, last_modified_time FROM conversation_summaries"
        ).fetchall()
        conn.close()
    except Exception as e:
        print(f"Warning: Antigravity DB read failed: {e}")
        return stats

    for steps, lmt in rows:
        stats["sessions"] += 1
        stats["steps"] += int(steps or 0)
        day = iso_to_local_date(str(lmt or ""))
        if day:
            stats["dates"].add(day)
    return stats


def collect_historical_backfill(cutoff_date: str | None):
    """Read historical Token Monitor archive strictly before cutoff_date to avoid double-counting."""
    stats = {
        "tokens": 0,
        "cache_read": 0,
        "daily_tokens": defaultdict(int),
        "family_tokens": defaultdict(int),
        "dates": set(),
    }
    if not TOKEN_MONITOR_ARCHIVE.exists():
        return stats
    try:
        with open(TOKEN_MONITOR_ARCHIVE, encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:
        return stats

    all_days = {}
    all_days.update(data.get("days", {}))
    all_days.update(data.get("liveDays", {}))

    for d, info in all_days.items():
        if cutoff_date and d >= cutoff_date:
            continue
        day_tok = 0
        for obs in info.get("observations", {}).values():
            t = int(obs.get("tokens") or 0)
            cr = int(obs.get("cacheReadTokens") or 0)
            model = obs.get("modelId", "")
            if t <= 0:
                continue
            day_tok += t
            stats["tokens"] += t
            stats["cache_read"] += cr
            stats["family_tokens"][classify_family(model)] += t
        if day_tok > 0:
            stats["dates"].add(d)
            stats["daily_tokens"][d] += day_tok
    return stats


def collect_all():
    oc = collect_opencode()
    cc = collect_claude()
    cx = collect_codex()
    ag = collect_antigravity()

    oc_start = min(oc["dates"]) if oc["dates"] else None
    hist = collect_historical_backfill(cutoff_date=oc_start)

    daily_tokens = defaultdict(int)
    family_tokens = defaultdict(int)
    all_dates = set()

    for src in (hist, oc, cc, cx):
        for d, t in src["daily_tokens"].items():
            daily_tokens[d] += t
        for fam, t in src["family_tokens"].items():
            family_tokens[fam] += t
        all_dates.update(src["dates"])
    all_dates.update(ag["dates"])

    total_tokens = hist["tokens"] + oc["tokens"] + cc["tokens"] + cx["tokens"]
    total_cache = hist["cache_read"] + oc["cache_read"] + cc["cache_read"] + cx["cache_read"]
    cache_pct = (total_cache / total_tokens * 100.0) if total_tokens else 0.0

    total_sessions = oc["sessions"] + cc["sessions"] + cx["sessions"] + ag["sessions"]

    today = dt.datetime.now(UTC_PLUS_7).date()
    series_60d = []
    tokens_30d = 0
    for offset in range(59, -1, -1):
        day = (today - dt.timedelta(days=offset)).strftime("%Y-%m-%d")
        val = daily_tokens.get(day, 0)
        series_60d.append({"date": day, "tokens": val})
        if offset < 30:
            tokens_30d += val

    harnesses = []
    if ag["sessions"] > 0:
        harnesses.append("Antigravity")
    if oc["sessions"] > 0:
        harnesses.append("OpenCode")
    if cc["sessions"] > 0:
        harnesses.append("Claude Code")
    if cx["sessions"] > 0:
        harnesses.append("Codex")

    ranked_families = sorted(family_tokens.items(), key=lambda x: -x[1])
    top_families = []
    other_sum = 0
    for idx, (fam, tok) in enumerate(ranked_families):
        if idx < 4 and fam != "Other":
            top_families.append(
                {
                    "name": fam,
                    "tokens": tok,
                    "pct": round(tok / total_tokens * 100.0, 1) if total_tokens else 0.0,
                }
            )
        else:
            other_sum += tok
    if other_sum > 0:
        top_families.append(
            {
                "name": "Other",
                "tokens": other_sum,
                "pct": round(other_sum / total_tokens * 100.0, 1) if total_tokens else 0.0,
            }
        )

    return {
        "updated_at": today.strftime("%Y-%m-%d"),
        "active_days": len(all_dates),
        "total_tokens": total_tokens,
        "tokens_30d": tokens_30d,
        "cache_hit_pct": round(cache_pct, 1),
        "total_sessions": total_sessions,
        "autonomous_steps": ag["steps"],
        "harnesses": harnesses,
        "by_harness": {
            "antigravity": {"sessions": ag["sessions"], "steps": ag["steps"]},
            "opencode": {"sessions": oc["sessions"], "tokens": oc["tokens"]},
            "claude_code": {"sessions": cc["sessions"], "tokens": cc["tokens"]},
            "codex": {"sessions": cx["sessions"], "tokens": cx["tokens"]},
        },
        "models": top_families,
        "daily_60d": series_60d,
    }


THEMES = {
    "dark": {
        "bg": "#0d1117",
        "card_bg": "#161b22",
        "border": "#30363d",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "subtle": "#6e7681",
        "track": "#21262d",
        "grid": "#21262d",
        "accent": "#58a6ff",
        "accent_soft": "#1f6feb",
        "pill_bg": "#161b22",
        "colors": {
            "Gemini": "#58a6ff",
            "DeepSeek": "#3fb950",
            "Claude": "#d29922",
            "MiniMax": "#a371f7",
            "GLM": "#f778ba",
            "OpenAI": "#39c5cf",
            "Other": "#8b949e",
        },
    },
    "light": {
        "bg": "#ffffff",
        "card_bg": "#f6f8fa",
        "border": "#d0d7de",
        "text": "#1f2328",
        "muted": "#656d76",
        "subtle": "#8c959f",
        "track": "#eaeef2",
        "grid": "#eaeef2",
        "accent": "#0969da",
        "accent_soft": "#218bff",
        "pill_bg": "#f6f8fa",
        "colors": {
            "Gemini": "#0969da",
            "DeepSeek": "#1a7f37",
            "Claude": "#bf8700",
            "MiniMax": "#8250df",
            "GLM": "#bf3989",
            "OpenAI": "#0e7490",
            "Other": "#656d76",
        },
    },
}


def render_svg(data: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    W, H = 680, 326

    # KPI tiles
    kpis = [
        ("TOTAL TOKENS", fmt_tokens(data["total_tokens"]), f"30d: {fmt_tokens(data['tokens_30d'])}"),
        ("CACHE HIT RATE", f"{data['cache_hit_pct']:.1f}%", "prompt reuse"),
        ("AGENT SESSIONS", fmt_count(data["total_sessions"]), f"{len(data['harnesses'])} harnesses"),
        ("AUTONOMOUS STEPS", fmt_count(data["autonomous_steps"]), "Antigravity CLI"),
    ]

    kpi_svg = []
    tile_w = 152
    gap = 12
    start_x = 20
    tile_y = 54
    tile_h = 66
    for idx, (label, val, sub) in enumerate(kpis):
        x = start_x + idx * (tile_w + gap)
        kpi_svg.append(
            f'<rect x="{x}" y="{tile_y}" width="{tile_w}" height="{tile_h}" rx="8" '
            f'fill="{t["card_bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="{x + 12}" y="{tile_y + 18}" class="label">{escape(label)}</text>'
            f'<text x="{x + 12}" y="{tile_y + 42}" class="kpi">{escape(val)}</text>'
            f'<text x="{x + 12}" y="{tile_y + 57}" class="sub">{escape(sub)}</text>'
        )

    # Left panel: 60-day daily token activity bar chart
    chart_x, chart_y, chart_w, chart_h = 20, 140, 344, 144
    series = data["daily_60d"]
    max_val = max((d["tokens"] for d in series), default=1) or 1

    plot_x = chart_x + 14
    plot_y = chart_y + 34
    plot_w = chart_w - 28
    plot_h = 84

    bars = []
    # Subtle gridlines
    for frac in (0.0, 0.5, 1.0):
        gy = plot_y + plot_h - frac * plot_h
        bars.append(
            f'<line x1="{plot_x}" y1="{gy:.1f}" x2="{plot_x + plot_w}" y2="{gy:.1f}" '
            f'stroke="{t["grid"]}" stroke-width="1"/>'
        )

    n = len(series)
    slot = plot_w / n
    bar_w = max(2.0, slot - 1.5)
    for i, item in enumerate(series):
        v = item["tokens"]
        if v <= 0:
            bh = 2.0
            fill = t["track"]
        else:
            bh = max(4.0, (v / max_val) * plot_h)
            fill = t["accent"] if i >= n - 14 else t["accent_soft"]
        bx = plot_x + i * slot
        by = plot_y + plot_h - bh
        delay = round(0.08 + i * 0.012, 3)
        bars.append(
            f'<rect class="bar" style="animation-delay:{delay}s;transform-origin:{bx:.1f}px {plot_y + plot_h:.1f}px" '
            f'x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" '
            f'rx="1.2" fill="{fill}"/>'
        )

    d_start = dt.date.fromisoformat(series[0]["date"]).strftime("%b %d")
    d_mid = dt.date.fromisoformat(series[len(series) // 2]["date"]).strftime("%b %d")
    d_end = dt.date.fromisoformat(series[-1]["date"]).strftime("%b %d")
    peak_label = f"peak {fmt_tokens(max_val)}/d"

    left_panel = (
        f'<rect x="{chart_x}" y="{chart_y}" width="{chart_w}" height="{chart_h}" rx="8" '
        f'fill="{t["card_bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
        f'<text x="{chart_x + 14}" y="{chart_y + 20}" class="section">60-Day Token Activity</text>'
        f'<text x="{chart_x + chart_w - 14}" y="{chart_y + 20}" text-anchor="end" class="sub">{escape(peak_label)}</text>'
        + "".join(bars)
        + f'<text x="{plot_x}" y="{chart_y + chart_h - 10}" class="axis">{d_start}</text>'
        + f'<text x="{plot_x + plot_w / 2:.1f}" y="{chart_y + chart_h - 10}" text-anchor="middle" class="axis">{d_mid}</text>'
        + f'<text x="{plot_x + plot_w}" y="{chart_y + chart_h - 10}" text-anchor="end" class="axis">{d_end}</text>'
    )

    # Right panel: Model family distribution
    mod_x, mod_y, mod_w, mod_h = 376, 140, 284, 144
    model_rows = []
    bar_track_w = mod_w - 28
    for idx, m in enumerate(data["models"][:4]):
        ry = mod_y + 38 + idx * 25
        color = t["colors"].get(m["name"], t["accent"])
        fill_w = max(4.0, (m["pct"] / 100.0) * bar_track_w)
        delay = round(0.2 + idx * 0.12, 2)
        model_rows.append(
            f'<text x="{mod_x + 14}" y="{ry}" class="modname">{escape(m["name"])}</text>'
            f'<text x="{mod_x + mod_w - 14}" y="{ry}" text-anchor="end" class="modval">'
            f'{fmt_tokens(m["tokens"])} · {m["pct"]:.1f}%</text>'
            f'<rect x="{mod_x + 14}" y="{ry + 5}" width="{bar_track_w}" height="6" rx="3" fill="{t["track"]}"/>'
            f'<rect class="mbar" style="animation-delay:{delay}s;transform-origin:{mod_x + 14}px {ry + 8}px" '
            f'x="{mod_x + 14}" y="{ry + 5}" width="{fill_w:.1f}" height="6" rx="3" fill="{color}"/>'
        )

    right_panel = (
        f'<rect x="{mod_x}" y="{mod_y}" width="{mod_w}" height="{mod_h}" rx="8" '
        f'fill="{t["card_bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
        f'<text x="{mod_x + 14}" y="{mod_y + 20}" class="section">Model Mix</text>'
        + "".join(model_rows)
    )

    harnesses_str = " · ".join(data["harnesses"]) if data["harnesses"] else "Local Agents"
    footer_right = f"{data['active_days']} active days · synced {data['updated_at']}"

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="AI Agent Engineering Telemetry">
  <style>
    .title {{ font: 600 15px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["text"]}; }}
    .section {{ font: 600 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["text"]}; }}
    .label {{ font: 600 9.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; letter-spacing: 0.4px; fill: {t["muted"]}; }}
    .kpi {{ font: 700 20px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["text"]}; }}
    .sub {{ font: 400 10.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["muted"]}; }}
    .axis {{ font: 400 10px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["subtle"]}; }}
    .modname {{ font: 600 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["text"]}; }}
    .modval {{ font: 400 10.5px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: {t["muted"]}; }}
    .foot {{ font: 400 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["muted"]}; }}
    .pulse {{ transform-origin: 26px 28px; animation: pulse 2.4s ease-out infinite; }}
    .bar {{ transform: scaleY(0); animation: growY 0.55s cubic-bezier(0.22, 1, 0.36, 1) forwards; }}
    .mbar {{ transform: scaleX(0); animation: growX 0.7s cubic-bezier(0.22, 1, 0.36, 1) forwards; }}
    @keyframes pulse {{ 0% {{ transform: scale(1); opacity: 0.75; }} 100% {{ transform: scale(2.5); opacity: 0; }} }}
    @keyframes growY {{ to {{ transform: scaleY(1); }} }}
    @keyframes growX {{ to {{ transform: scaleX(1); }} }}
  </style>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <circle class="pulse" cx="26" cy="28" r="4" fill="{t["accent"]}"/>
  <circle cx="26" cy="28" r="4" fill="{t["accent"]}"/>
  <text x="38" y="33" class="title">AI Agent Engineering Telemetry</text>
  <text x="{W - 20}" y="32" text-anchor="end" class="sub">Multi-Agent Native Logs</text>
  {"".join(kpi_svg)}
  {left_panel}
  {right_panel}
  <text x="20" y="{H - 16}" class="foot">{escape(harnesses_str)}</text>
  <text x="{W - 20}" y="{H - 16}" text-anchor="end" class="foot">{escape(footer_right)}</text>
</svg>
'''


def publish_to_branch(out_dir: Path, branch: str = "telemetry"):
    """Force-publish only generated telemetry assets to a clean orphan branch."""
    remote_url = subprocess.check_output(
        ["git", "remote", "get-url", "origin"], cwd=REPO_DIR, text=True
    ).strip()

    with tempfile.TemporaryDirectory(prefix="ai-telemetry-publish-") as tmp:
        tmp_path = Path(tmp)
        for name in ("ai-usage-dark.svg", "ai-usage-light.svg", "ai-stats.json"):
            shutil.copy2(out_dir / name, tmp_path / name)

        subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
        subprocess.run(["git", "checkout", "-q", "-b", branch], cwd=tmp_path, check=True)
        subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "chore: update AI agent telemetry"],
            cwd=tmp_path,
            check=True,
        )
        subprocess.run(
            ["git", "push", "--force", remote_url, f"HEAD:refs/heads/{branch}"],
            cwd=tmp_path,
            check=True,
        )
    print(f"Published telemetry assets to origin/{branch}.")


def main():
    parser = argparse.ArgumentParser(description="Collect AI agent telemetry and render SVG cards.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--publish", action="store_true", help="Push generated assets to origin/telemetry")
    parser.add_argument("--branch", default="telemetry", help="Target branch for --publish")
    args = parser.parse_args()

    data = collect_all()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    (args.out_dir / "ai-stats.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    (args.out_dir / "ai-usage-dark.svg").write_text(render_svg(data, "dark"), encoding="utf-8")
    (args.out_dir / "ai-usage-light.svg").write_text(render_svg(data, "light"), encoding="utf-8")

    print(
        f"Collected: {fmt_tokens(data['total_tokens'])} tokens "
        f"(30d: {fmt_tokens(data['tokens_30d'])}), "
        f"{data['cache_hit_pct']:.1f}% cache hit, "
        f"{data['total_sessions']:,} sessions, "
        f"{data['autonomous_steps']:,} steps across {data['active_days']} active days."
    )
    print(f"Wrote SVGs and JSON to {args.out_dir}")

    if args.publish:
        publish_to_branch(args.out_dir, branch=args.branch)


if __name__ == "__main__":
    main()
