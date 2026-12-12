#!/usr/bin/env python3
"""Generate dark & light self-hosted SVG assets for SunchhayK's GitHub profile:
  - assets/hero-{dark,light}.svg       : Animated Labyrinth / Terminal hero banner (680x190)
  - assets/card-*-{dark,light}.svg     : Clickable 2x2 project showcase cards (334x156)
"""

import json
from html import escape
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
ASSETS_DIR = SCRIPTS_DIR.parent / "assets"
ICONS_PATH = SCRIPTS_DIR / "stack_icons.json"

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "card_bg": "#161b22",
        "border": "#30363d",
        "grid": "#1c2330",
        "maze": "#243044",
        "thread": "#58a6ff",
        "thread_gold": "#f59e0b",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "subtle": "#6e7681",
        "chip_bg": "#21262d",
        "chip_text": "#c9d1d9",
        "green": "#3fb950",
        "amber_bg": "#2b2111",
        "amber_border": "#9e6a03",
        "amber_text": "#f59e0b",
        "blue_bg": "#122138",
        "blue_border": "#1f6feb",
        "blue_text": "#58a6ff",
        "purple_bg": "#211936",
        "purple_border": "#8957e5",
        "purple_text": "#bc8cff",
        "green_bg": "#12261e",
        "green_border": "#238636",
        "green_text": "#3fb950",
        "cyan_bg": "#102830",
        "cyan_border": "#1b7c83",
        "cyan_text": "#39c5cf",
        "term_bg": "#090d13",
    },
    "light": {
        "bg": "#ffffff",
        "card_bg": "#f6f8fa",
        "border": "#d0d7de",
        "grid": "#eaeef2",
        "maze": "#dce3ec",
        "thread": "#0969da",
        "thread_gold": "#d97706",
        "text": "#1f2328",
        "muted": "#57606a",
        "subtle": "#6e7781",
        "chip_bg": "#eaeef2",
        "chip_text": "#24292f",
        "green": "#1a7f37",
        "amber_bg": "#fff8c5",
        "amber_border": "#d4a72c",
        "amber_text": "#9a6700",
        "blue_bg": "#ddf4ff",
        "blue_border": "#54aeff",
        "blue_text": "#0969da",
        "purple_bg": "#fbefff",
        "purple_border": "#c297ff",
        "purple_text": "#8250df",
        "green_bg": "#dafbe1",
        "green_border": "#4ac26b",
        "green_text": "#1a7f37",
        "cyan_bg": "#dff7fa",
        "cyan_border": "#56c2cf",
        "cyan_text": "#0e7490",
        "term_bg": "#f6f8fa",
    },
}


def render_hero(theme_name: str) -> str:
    t = THEMES[theme_name]
    W, H = 680, 194

    # Subtle geometric labyrinth lines on the right side (nod to labyrinth.buzz / Ariadne's Thread)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="KHOUN Sovansunchhay — AI and Data Engineer">
  <defs>
    <linearGradient id="threadGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t["thread"]}"/>
      <stop offset="100%" stop-color="{t["thread_gold"]}"/>
    </linearGradient>
  </defs>
  <style>
    .name {{ font: 700 26px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["text"]}; letter-spacing: -0.4px; }}
    .role {{ font: 500 13px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["muted"]}; }}
    .status {{ font: 600 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["green_text"]}; }}
    .mono {{ font: 500 11.5px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: {t["text"]}; }}
    .prompt {{ font: 600 11.5px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: {t["thread"]}; }}
    .cursor {{ fill: {t["thread_gold"]}; animation: blink 1.1s steps(2, start) infinite; }}
    .pulse-ring {{ transform-origin: 36px 32px; animation: pulse 2.2s ease-out infinite; }}
    .thread-path {{ stroke-dasharray: 420; stroke-dashoffset: 420; animation: drawThread 3.2s cubic-bezier(0.22, 1, 0.36, 1) forwards; }}
    .node-dot {{ opacity: 0; animation: fadeNode 0.6s ease-out 2.4s forwards; }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    @keyframes pulse {{
      0% {{ transform: scale(1); opacity: 0.7; }}
      100% {{ transform: scale(2.4); opacity: 0; }}
    }}
    @keyframes drawThread {{ to {{ stroke-dashoffset: 0; }} }}
    @keyframes fadeNode {{ to {{ opacity: 1; }} }}
  </style>

  <!-- Outer Card -->
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>

  <!-- Right-side Labyrinth Geometric Motif -->
  <g fill="none" stroke="{t["maze"]}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" opacity="0.9">
    <path d="M510 24 H652 V166 H510 V52 H624 V138 H538 V80 H596 V110 H566"/>
    <path d="M510 110 H526 M596 52 V36 M624 110 H640 M566 138 V154"/>
  </g>
  <!-- Animated Ariadne's Thread tracing through the labyrinth -->
  <path class="thread-path" fill="none" stroke="url(#threadGrad)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
        d="M510 38 H638 V152 H524 V66 H610 V124 H552 V95 H581"/>
  <circle class="node-dot" cx="581" cy="95" r="4" fill="{t["thread_gold"]}"/>

  <!-- Live Status Pill -->
  <rect x="24" y="20" width="166" height="24" rx="12" fill="{t["green_bg"]}" stroke="{t["green_border"]}" stroke-width="1"/>
  <circle class="pulse-ring" cx="36" cy="32" r="4" fill="{t["green"]}"/>
  <circle cx="36" cy="32" r="3.5" fill="{t["green"]}"/>
  <text x="48" y="36" class="status">Open to Opportunities</text>

  <!-- Identity -->
  <text x="24" y="82" class="name">KHOUN Sovansunchhay</text>
  <text x="24" y="105" class="role">AI &amp; Data Engineer  ·  Concordia University (Montreal)  ·  CADT</text>

  <!-- Terminal Bar -->
  <rect x="24" y="128" width="462" height="40" rx="8" fill="{t["term_bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="38" y="152" class="prompt">❯</text>
  <text x="54" y="152" class="mono">focus: Document Intelligence · OCR/VLM · Multi-Agent AI</text>
  <rect class="cursor" x="444" y="141" width="7" height="14" rx="1"/>
</svg>
'''


CARDS = [
    {
        "slug": "mekongpulse",
        "title": "MekongPulse",
        "badge": "Most Impactful Solution Award",
        "badge_tone": "amber",
        "desc1": "Real-time flood risk engine scoring 1,661",
        "desc2": "communes every 15m + Gemini TTS alerts.",
        "metric": "Top 50 AI Builder Cup · 488 tests",
        "tags": ["FastAPI", "Google ADK", "Next.js", "Docker"],
    },
    {
        "slug": "khmer-ocr",
        "title": "Khmer OCR Synth Engine",
        "badge": "Document Intelligence",
        "badge_tone": "blue",
        "desc1": "Synthetic degraded Khmer doc &amp; ID generator",
        "desc2": "with FastAPI batch exports &amp; local llama.cpp.",
        "metric": "Augraphy · Albumentations · OpenCV",
        "tags": ["Python", "FastAPI", "React", "llama.cpp"],
    },
    {
        "slug": "khmer-rag",
        "title": "Khmer RAG Engine",
        "badge": "Hybrid Retrieval",
        "badge_tone": "purple",
        "desc1": "Non-whitespace Khmer segmentation, BGE-M3",
        "desc2": "dense/sparse search &amp; FlashRank reranking.",
        "metric": "1024-dim BGE-M3 · Qdrant RRF",
        "tags": ["Python", "Qdrant", "BGE-M3", "Next.js"],
    },
    {
        "slug": "data-masking",
        "title": "Chrome Local Data Masking",
        "badge": "Edge Privacy · 0 B Egress",
        "badge_tone": "green",
        "desc1": "Offline Manifest V3 extension masking PII",
        "desc2": "&amp; Romanized Khmer names in LLM prompts.",
        "metric": "28.7 MB INT8 ONNX · &lt;12 ms WASM",
        "tags": ["TypeScript", "ONNX", "WASM", "PyTorch"],
    },
]


def render_card(card: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    W, H = 334, 158
    tone = card["badge_tone"]
    b_bg = t[f"{tone}_bg"]
    b_border = t[f"{tone}_border"]
    b_text = t[f"{tone}_text"]

    # Estimate badge width cleanly
    badge_w = min(210, max(108, len(card["badge"]) * 6.5 + 22))

    # Render stack chips
    chips = []
    cx = 16
    cy = 124
    for tag in card["tags"]:
        tw = len(tag) * 6.3 + 16
        chips.append(
            f'<rect x="{cx:.0f}" y="{cy}" width="{tw:.0f}" height="20" rx="5" fill="{t["chip_bg"]}"/>'
            f'<text x="{cx + tw / 2:.1f}" y="{cy + 13.5}" text-anchor="middle" class="chip">{escape(tag)}</text>'
        )
        cx += tw + 6

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(card["title"])}">
  <style>
    .title {{ font: 700 14.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["text"]}; }}
    .badge {{ font: 600 10px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {b_text}; }}
    .desc {{ font: 400 11.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["muted"]}; }}
    .metric {{ font: 500 10.5px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: {t["subtle"]}; }}
    .chip {{ font: 500 10px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: {t["chip_text"]}; }}
    .arrow {{ font: 600 13px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["muted"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" fill="{t["card_bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <!-- Top accent line -->
  <rect x="16" y="0.5" width="44" height="2.5" rx="1.25" fill="{b_text}"/>

  <!-- Title + external link arrow -->
  <text x="16" y="26" class="title">{escape(card["title"])}</text>
  <text x="{W - 16}" y="26" text-anchor="end" class="arrow">↗</text>

  <!-- Highlight Pill -->
  <rect x="16" y="35" width="{badge_w:.0f}" height="20" rx="10" fill="{b_bg}" stroke="{b_border}" stroke-width="1"/>
  <text x="{16 + badge_w / 2:.1f}" y="48.5" text-anchor="middle" class="badge">{escape(card["badge"])}</text>

  <!-- Description -->
  <text x="16" y="75" class="desc">{card["desc1"]}</text>
  <text x="16" y="91" class="desc">{card["desc2"]}</text>

  <!-- Metric line -->
  <text x="16" y="111" class="metric">{card["metric"]}</text>

  <!-- Stack Chips -->
  {"".join(chips)}
</svg>
'''


STACK_GROUPS = [
    {
        "title": "AI, Vision & Agents",
        "tone": "blue",
        "primary": ["PyTorch", "PaddleOCR", "ONNX", "Google ADK"],
        "secondary": ["Qdrant", "Gemini", "MCP", "LangChain"],
    },
    {
        "title": "Backend & Data Pipelines",
        "tone": "green",
        "primary": ["Python", "FastAPI", "NestJS", "PostgreSQL"],
        "secondary": ["PySpark", "MongoDB", "Supabase", "Grafana"],
    },
    {
        "title": "Frontend & Mobile",
        "tone": "purple",
        "primary": ["TypeScript", "Next.js", "React", "Flutter"],
        "secondary": ["React Native", "Astro", "Dart", "C++"],
    },
    {
        "title": "Cloud, DevOps & QA",
        "tone": "cyan",
        "primary": ["Docker", "AWS", "GCP", "GitHub Actions"],
        "secondary": ["Nginx", "Caddy", "Cloudflare", "Cypress"],
    },
]


def render_stack(theme_name: str) -> str:
    t = THEMES[theme_name]
    icons = json.loads(ICONS_PATH.read_text(encoding="utf-8")) if ICONS_PATH.exists() else {}
    W, H = 680, 326
    box_w = 314
    box_h = 128
    gap_x = 12
    gap_y = 12
    origin_x = 20
    origin_y = 40

    panels = []
    for idx, grp in enumerate(STACK_GROUPS):
        col = idx % 2
        row = idx // 2
        bx = origin_x + col * (box_w + gap_x)
        by = origin_y + row * (box_h + gap_y)
        tone = grp["tone"]
        accent = t[f"{tone}_text"]
        p_bg = t[f"{tone}_bg"]
        p_border = t[f"{tone}_border"]

        chips = []
        cx = bx + 12
        cy = by + 35
        max_x = bx + box_w - 12
        all_items = [(name, True) for name in grp["primary"]] + [
            (name, False) for name in grp["secondary"]
        ]
        for name, is_primary in all_items:
            ic = icons.get(name)
            cw = len(name) * 5.9 + (28 if ic else 14)
            if cx + cw > max_x:
                cx = bx + 12
                cy += 28
            if cy + 22 > by + box_h - 4:
                break
            fill = p_bg if is_primary else t["chip_bg"]
            stroke = f' stroke="{p_border}" stroke-width="0.8"' if is_primary else ""
            tx_color = accent if is_primary else t["chip_text"]
            chips.append(
                f'<rect x="{cx:.0f}" y="{cy}" width="{cw:.0f}" height="22" rx="6" fill="{fill}"{stroke}/>'
            )
            if ic:
                ic_color = ic["color"]
                if theme_name == "dark" and ic_color.lower() in ("#1c3c3c", "#000000"):
                    ic_color = "#e6edf3"
                elif theme_name == "light" and ic_color.lower() in ("#e6edf3", "#ffffff"):
                    ic_color = "#1f2328"
                elif theme_name == "light" and ic_color.lower() == "#61dafb":
                    ic_color = "#087ea4"
                chips.append(
                    f'<svg x="{cx + 6:.0f}" y="{cy + 5}" width="12" height="12" viewBox="0 0 24 24">'
                    f'<path d="{ic["d"]}" fill="{ic_color}"/></svg>'
                )
                tx = cx + 22
            else:
                tx = cx + 7
            chips.append(
                f'<text x="{tx:.0f}" y="{cy + 14.5}" class="chip" style="fill:{tx_color}">{escape(name)}</text>'
            )
            cx += cw + 5

        panels.append(
            f'<rect x="{bx}" y="{by}" width="{box_w}" height="{box_h}" rx="8" '
            f'fill="{t["card_bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
            f'<circle cx="{bx + 18}" cy="{by + 19}" r="3.5" fill="{accent}"/>'
            f'<text x="{bx + 28}" y="{by + 23}" class="grp">{escape(grp["title"])}</text>'
            + "".join(chips)
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Technical Stack Matrix">
  <style>
    .hdr {{ font: 600 13px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["text"]}; }}
    .sub {{ font: 400 10.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["muted"]}; }}
    .grp {{ font: 600 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["text"]}; }}
    .chip {{ font: 500 9.8px ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; fill: {t["chip_text"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="20" y="25" class="hdr">Technical Stack</text>
  <text x="{W - 20}" y="25" text-anchor="end" class="sub">highlighted = daily drivers</text>
  {"".join(panels)}
</svg>
'''


def main():
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        (ASSETS_DIR / f"hero-{theme}.svg").write_text(render_hero(theme), encoding="utf-8")
        (ASSETS_DIR / f"stack-{theme}.svg").write_text(render_stack(theme), encoding="utf-8")
        for card in CARDS:
            out = ASSETS_DIR / f"card-{card['slug']}-{theme}.svg"
            out.write_text(render_card(card, theme), encoding="utf-8")
    print(f"Generated {4 + len(CARDS) * 2} SVGs in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
