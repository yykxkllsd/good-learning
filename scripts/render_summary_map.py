"""Render a daily review mind map as a self-contained KaTeX HTML page (default),
with backward-compatible optional SVG/PNG export.
"""

from __future__ import annotations

import argparse
import html
import os
import json
from pathlib import Path
from xml.sax.saxutils import escape

WIDTH = 2048
HEIGHT = 1180
CARD_W = 596
CARD_H = 252
ROWS = {3: [196, 494, 792], 2: [270, 718], 1: [494]}
PALETTE = [
    ("#0F5C6E", "#E6F1F3"),
    ("#2F6F5E", "#EAF4F0"),
    ("#9B6B43", "#F6EEE6"),
    ("#5B5F8D", "#ECEDF5"),
    ("#A05A5A", "#F6EBEB"),
    ("#4E6E5D", "#EBF2ED"),
]


def category_colors(data: dict) -> dict[str, tuple[str, str]]:
    categories = list(dict.fromkeys(str(item.get("category", "模块")) for item in data["branches"]))
    return {name: PALETTE[i % len(PALETTE)] for i, name in enumerate(categories)}


def esc_html(value: object) -> str:
    """Escape HTML special chars while keeping LaTeX markers ($, \\, ^, _) intact."""
    return html.escape(str(value or ""), quote=True)


def split_sides(branches: list[dict]) -> tuple[list[dict], list[dict]]:
    left = [b for b in branches if b.get("side") == "left"]
    right = [b for b in branches if b.get("side") == "right"]
    unassigned = [b for b in branches if b.get("side") not in ("left", "right")]
    for item in unassigned:
        if len(left) <= len(right):
            left.append(item)
        else:
            right.append(item)
    if not left and len(right) > 1:
        half = len(right) // 2
        left, right = right[:half], right[half:]
    elif not right and len(left) > 1:
        half = (len(left) + 1) // 2
        left, right = left[:half], left[half:]
    return left, right


def render_storyline(storyline: object) -> str:
    if not storyline:
        return ""
    if isinstance(storyline, str):
        steps = [s.strip() for s in storyline.split("→") if s.strip()]
        if not steps:
            steps = [storyline]
    elif isinstance(storyline, list):
        steps = [str(s).strip() for s in storyline if str(s).strip()]
    else:
        return ""
    if not steps:
        return ""

    parts: list[str] = []
    for idx, step in enumerate(steps):
        parts.append(
            f'<div class="story-step"><span class="story-idx">{idx + 1:02d}</span>'
            f'<span class="story-text">{esc_html(step)}</span></div>'
        )
        if idx < len(steps) - 1:
            parts.append('<span class="story-arrow" aria-hidden="true">→</span>')
    return (
        '<section class="storyline-bar" aria-label="今日知识逻辑脉络">'
        '<span class="story-badge">逻辑主线</span>'
        f'<div class="story-track">{"".join(parts)}</div>'
        '</section>'
    )


def render_html_card(item: dict, index: int, accent: str, tint: str) -> str:
    error = item.get("error")
    has_error = bool(error)
    category = str(item.get("category", "模块"))
    title = item.get("title", "")
    rule = item.get("rule", "")
    detail = item.get("detail", "")

    if has_error:
        err_label = esc_html(error.get("label", "错题"))
        err_num = error.get("number")
        num_str = f" {int(err_num):02d}" if isinstance(err_num, (int, float)) else (f" {esc_html(err_num)}" if err_num else "")
        badge_text = f"{err_label}{num_str}"
        note_text = esc_html(error.get("mistake", ""))
        fix_text = esc_html(error.get("fix", ""))
        footer_cls = "card-footer is-error"
    else:
        badge_text = "方法自检"
        note_text = esc_html(item.get("check", ""))
        fix_text = esc_html(item.get("check_fix", ""))
        footer_cls = "card-footer is-check"

    return (
        f'<article class="branch-card" data-category="{esc_html(category)}" '
        f'data-has-error="{"true" if has_error else "false"}" '
        f'style="--accent: {accent}; --tint: {tint};">'
        '<div class="card-top">'
        f'<span class="card-index">{index:02d}</span>'
        f'<span class="card-cat">{esc_html(category)}</span>'
        '</div>'
        f'<h2 class="card-title">{esc_html(title)}</h2>'
        f'<div class="card-rule">{esc_html(rule)}</div>'
        f'<div class="card-detail">{esc_html(detail)}</div>'
        f'<div class="{footer_cls}">'
        '<div class="footer-head">'
        '<span class="dot" aria-hidden="true"></span>'
        f'<span class="footer-label">{badge_text}</span>'
        f'<span class="footer-note">{note_text}</span>'
        '</div>'
        f'<div class="footer-fix">{fix_text}</div>'
        '</div>'
        '</article>'
    )


def make_html(data: dict) -> str:
    branches = data.get("branches", [])
    if not branches:
        raise ValueError("branches must contain at least 1 item")
    colors = category_colors(data)
    left, right = split_sides(branches)
    error_count = sum(1 for b in branches if b.get("error"))

    left_html = "\n".join(
        render_html_card(item, i + 1, *colors[str(item.get("category", "模块"))])
        for i, item in enumerate(left)
    )
    right_html = "\n".join(
        render_html_card(item, len(left) + i + 1, *colors[str(item.get("category", "模块"))])
        for i, item in enumerate(right)
    )
    storyline_html = render_storyline(data.get("storyline"))

    title = esc_html(data.get("title", "每日总结思维导图"))
    eyebrow = esc_html(data.get("eyebrow", "GOOD LEARNING · REVIEW MAP"))
    subtitle = esc_html(data.get("subtitle", ""))
    status = esc_html(data.get("status", ""))
    core_label = esc_html(data.get("core_label", "核心主线"))
    core_title = esc_html(data.get("core_title", ""))
    core_subtitle = esc_html(data.get("core_subtitle", ""))
    workload = esc_html(data.get("workload", ""))
    core_foot = esc_html(data.get("core_foot", ""))
    legend = esc_html(data.get("legend", ""))
    note_legend = esc_html(data.get("note_legend", ""))
    footer = esc_html(data.get("footer", ""))

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>
  <style>
    :root {{
      --bg: #FAF9F5;
      --surface: #FFFFFF;
      --ink: #1F2933;
      --muted: #52606D;
      --line: #DDE3DC;
      --primary: #0F5C6E;
      --core-bg: #1F3439;
      --error: #B85D19;
      --error-bg: #FDF3EC;
      --check: #2F6F5E;
      --check-bg: #EFF7F3;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 28px 24px 42px;
      background: var(--bg);
      color: var(--ink);
      font-family: "PingFang SC", "Microsoft YaHei", "Noto Sans SC", system-ui, -apple-system, sans-serif;
      line-height: 1.65;
    }}
    .page {{
      max-width: 1480px;
      margin: 0 auto;
    }}
    .offline-banner {{
      display: none;
      margin-bottom: 14px;
      padding: 10px 14px;
      border-radius: 10px;
      background: #FFF7E6;
      border: 1px solid #F2D29B;
      color: #8A5300;
      font-size: 13px;
    }}
    .header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-end;
      gap: 16px;
      padding-bottom: 18px;
      border-bottom: 1.5px solid var(--line);
    }}
    .eyebrow {{
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 1.6px;
      text-transform: uppercase;
      color: var(--primary);
      margin-bottom: 6px;
    }}
    h1.main-title {{
      margin: 0;
      font-size: clamp(24px, 3vw, 34px);
      line-height: 1.25;
      color: var(--ink);
    }}
    .subtitle {{
      margin: 6px 0 0;
      color: var(--muted);
      font-size: 15px;
    }}
    .header-actions {{
      display: flex;
      flex-direction: column;
      align-items: flex-end;
      gap: 10px;
    }}
    .status-pill {{
      background: #F4EAE2;
      color: #87471C;
      padding: 7px 15px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 700;
    }}
    .toolbar {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .btn {{
      border: 1px solid var(--line);
      background: var(--surface);
      color: var(--ink);
      padding: 6px 13px;
      border-radius: 9px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      transition: all .15s ease;
    }}
    .btn:hover {{ border-color: var(--primary); color: var(--primary); }}
    .btn.active {{
      background: var(--primary);
      border-color: var(--primary);
      color: #FFFFFF;
    }}
    .storyline-bar {{
      margin-top: 18px;
      padding: 13px 16px;
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 14px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 12px;
      box-shadow: 0 4px 14px rgba(15, 92, 110, 0.04);
    }}
    .story-badge {{
      background: #E6F1F3;
      color: var(--primary);
      font-size: 12px;
      font-weight: 700;
      padding: 4px 10px;
      border-radius: 999px;
      white-space: nowrap;
    }}
    .story-track {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      flex: 1;
    }}
    .story-step {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: #F7F8F6;
      border: 1px solid #E5E9E4;
      padding: 4px 10px;
      border-radius: 8px;
      font-size: 13.5px;
    }}
    .story-idx {{
      font-weight: 700;
      color: var(--primary);
      font-size: 12px;
    }}
    .story-arrow {{
      color: #8A9891;
      font-weight: 700;
    }}
    .map-stage {{
      position: relative;
      margin-top: 24px;
      display: grid;
      grid-template-columns: minmax(290px, 1fr) minmax(260px, 320px) minmax(290px, 1fr);
      gap: 36px;
      align-items: center;
    }}
    svg.connectors {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      pointer-events: none;
      z-index: 0;
    }}
    .col {{
      display: flex;
      flex-direction: column;
      gap: 18px;
      position: relative;
      z-index: 1;
    }}
    .center-col {{
      position: relative;
      z-index: 1;
      display: flex;
      justify-content: center;
    }}
    .core-card {{
      width: 100%;
      background: linear-gradient(155deg, #213A40 0%, #172A2E 100%);
      color: #FFFFFF;
      border-radius: 22px;
      padding: 26px 22px;
      text-align: center;
      box-shadow: 0 18px 40px rgba(23, 42, 46, 0.18);
      border: 1px solid rgba(255, 255, 255, 0.08);
    }}
    .core-label {{
      font-size: 12px;
      letter-spacing: 1.5px;
      font-weight: 700;
      color: #9EC7CF;
      text-transform: uppercase;
    }}
    .core-title {{
      margin: 10px 0 6px;
      font-size: 26px;
      line-height: 1.3;
      font-weight: 700;
    }}
    .core-subtitle {{
      font-size: 14.5px;
      color: #D7E5E7;
    }}
    .core-divider {{
      height: 1px;
      background: rgba(255, 255, 255, 0.18);
      margin: 16px auto;
      width: 82%;
    }}
    .core-workload {{
      font-size: 15px;
      font-weight: 700;
      color: #FFFFFF;
    }}
    .core-foot {{
      margin-top: 6px;
      font-size: 13px;
      color: #B4CCD0;
    }}
    .branch-card {{
      background: var(--surface);
      border: 1px solid var(--line);
      border-left: 5px solid var(--accent);
      border-radius: 16px;
      padding: 16px 18px;
      box-shadow: 0 8px 22px rgba(31, 41, 51, 0.05);
      transition: transform .15s ease, opacity .15s ease;
    }}
    .branch-card.is-dimmed {{
      opacity: 0.34;
    }}
    .card-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 6px;
      gap: 8px;
    }}
    .card-index {{
      font-size: 12.5px;
      font-weight: 700;
      color: #82908A;
    }}
    .card-cat {{
      background: var(--tint);
      color: var(--accent);
      font-size: 12px;
      font-weight: 700;
      padding: 3px 10px;
      border-radius: 999px;
      white-space: nowrap;
    }}
    h2.card-title {{
      margin: 0 0 8px;
      font-size: 18px;
      line-height: 1.35;
      color: var(--ink);
    }}
    .card-rule {{
      font-size: 14.5px;
      font-weight: 600;
      color: #24333C;
      margin-bottom: 5px;
      overflow-wrap: anywhere;
    }}
    .card-detail {{
      font-size: 13.5px;
      color: var(--muted);
      margin-bottom: 12px;
      overflow-wrap: anywhere;
    }}
    .card-footer {{
      border-radius: 11px;
      padding: 10px 12px;
      font-size: 13px;
      overflow-wrap: anywhere;
    }}
    .card-footer.is-error {{
      background: var(--error-bg);
      border: 1px solid #F1D3BE;
    }}
    .card-footer.is-check {{
      background: var(--check-bg);
      border: 1px solid #CBE3D8;
    }}
    .footer-head {{
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 7px;
      margin-bottom: 4px;
    }}
    .dot {{
      width: 7px;
      height: 7px;
      border-radius: 50%;
      flex-shrink: 0;
      align-self: center;
    }}
    .is-error .dot {{ background: var(--error); }}
    .is-check .dot {{ background: var(--check); }}
    .footer-label {{
      font-weight: 700;
      white-space: nowrap;
    }}
    .is-error .footer-label {{ color: var(--error); }}
    .is-check .footer-label {{ color: var(--check); }}
    .footer-note {{ color: #47535D; }}
    .footer-fix {{
      font-weight: 600;
      color: #273D35;
    }}
    .is-error .footer-fix {{ color: #7C3D12; }}
    .page-footer {{
      margin-top: 24px;
      padding-top: 14px;
      border-top: 1.5px solid var(--line);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 12px;
      font-size: 13.5px;
      color: var(--muted);
    }}
    .page-footer strong {{ color: var(--ink); }}
    .katex {{ font-size: 1.03em; }}

    @media (max-width: 1060px) {{
      .map-stage {{
        grid-template-columns: 1fr;
        gap: 18px;
      }}
      .center-col {{ order: -1; }}
      svg.connectors {{ display: none; }}
    }}
    @media print {{
      body {{ background: #FFFFFF; padding: 10px; }}
      .toolbar {{ display: none; }}
      .branch-card {{ break-inside: avoid; box-shadow: none; }}
    }}
  </style>
</head>
<body>
  <div class="page">
    <div class="offline-banner" id="offlineBanner">
      当前似乎处于离线状态，KaTeX 公式引擎未加载，公式暂以原始 LaTeX 源码显示；联网后刷新页面即可完整渲染。
    </div>

    <header class="header">
      <div>
        <div class="eyebrow">{eyebrow}</div>
        <h1 class="main-title">{title}</h1>
        <p class="subtitle">{subtitle}</p>
      </div>
      <div class="header-actions">
        <div class="status-pill">{status}</div>
        <div class="toolbar">
          <button class="btn active" id="btnAll" type="button">全部知识分支 ({len(branches)})</button>
          <button class="btn" id="btnErr" type="button">仅突出错题与避坑 ({error_count})</button>
          <button class="btn" id="btnPrint" type="button">打印 / 存为 PDF</button>
        </div>
      </div>
    </header>

    {storyline_html}

    <main class="map-stage" id="mapStage">
      <svg class="connectors" id="connectors" aria-hidden="true"></svg>
      <section class="col" id="leftCol" aria-label="左侧知识分支">
        {left_html}
      </section>
      <section class="center-col" aria-label="核心主题">
        <div class="core-card" id="coreCard">
          <div class="core-label">{core_label}</div>
          <div class="core-title">{core_title}</div>
          <div class="core-subtitle">{core_subtitle}</div>
          <div class="core-divider"></div>
          <div class="core-workload">{workload}</div>
          <div class="core-foot">{core_foot}</div>
        </div>
      </section>
      <section class="col" id="rightCol" aria-label="右侧知识分支">
        {right_html}
      </section>
    </main>

    <footer class="page-footer">
      <div><strong>{legend}</strong> · {note_legend}</div>
      <div>{footer}</div>
    </footer>
  </div>

  <script>
    function drawConnectors() {{
      const stage = document.getElementById('mapStage');
      const svg = document.getElementById('connectors');
      const core = document.getElementById('coreCard');
      if (!stage || !svg || !core) return;
      if (window.innerWidth <= 1060) {{
        svg.innerHTML = '';
        return;
      }}
      const sRect = stage.getBoundingClientRect();
      const cRect = core.getBoundingClientRect();
      svg.setAttribute('viewBox', `0 0 ${{sRect.width}} ${{sRect.height}}`);
      svg.innerHTML = '';

      function connectColumn(colId, isLeft) {{
        const cards = Array.from(document.querySelectorAll(`#${{colId}} .branch-card`));
        const total = cards.length || 1;
        cards.forEach((card, idx) => {{
          const r = card.getBoundingClientRect();
          const accent = getComputedStyle(card).getPropertyValue('--accent').trim() || '#0F5C6E';
          const dimmed = card.classList.contains('is-dimmed');
          const ratio = total === 1 ? 0.5 : 0.22 + (0.56 * idx) / (total - 1);
          const sx = (isLeft ? cRect.left : cRect.right) - sRect.left;
          const sy = (cRect.top + cRect.height * ratio) - sRect.top;
          const tx = (isLeft ? r.right : r.left) - sRect.left;
          const ty = (r.top + r.height / 2) - sRect.top;
          const dx = (tx - sx) * 0.52;

          const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
          path.setAttribute('d', `M ${{sx}} ${{sy}} C ${{sx + dx}} ${{sy}}, ${{tx - dx}} ${{ty}}, ${{tx}} ${{ty}}`);
          path.setAttribute('fill', 'none');
          path.setAttribute('stroke', accent);
          path.setAttribute('stroke-width', '2.8');
          path.setAttribute('stroke-linecap', 'round');
          path.setAttribute('opacity', dimmed ? '0.18' : '0.72');
          svg.appendChild(path);

          const dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
          dot.setAttribute('cx', tx);
          dot.setAttribute('cy', ty);
          dot.setAttribute('r', '4.5');
          dot.setAttribute('fill', accent);
          dot.setAttribute('opacity', dimmed ? '0.2' : '0.9');
          svg.appendChild(dot);
        }});
      }}
      connectColumn('leftCol', true);
      connectColumn('rightCol', false);
    }}

    function initPage() {{
      if (typeof renderMathInElement === 'function') {{
        renderMathInElement(document.body, {{
          delimiters: [
            {{left: '$$', right: '$$', display: true}},
            {{left: '\\\\[', right: '\\\\]', display: true}},
            {{left: '$', right: '$', display: false}},
            {{left: '\\\\(', right: '\\\\)', display: false}}
          ],
          throwOnError: false
        }});
      }} else {{
        const banner = document.getElementById('offlineBanner');
        if (banner) banner.style.display = 'block';
      }}

      const btnAll = document.getElementById('btnAll');
      const btnErr = document.getElementById('btnErr');
      const btnPrint = document.getElementById('btnPrint');
      const cards = document.querySelectorAll('.branch-card');

      btnAll.addEventListener('click', () => {{
        btnAll.classList.add('active');
        btnErr.classList.remove('active');
        cards.forEach(c => c.classList.remove('is-dimmed'));
        requestAnimationFrame(drawConnectors);
      }});
      btnErr.addEventListener('click', () => {{
        btnErr.classList.add('active');
        btnAll.classList.remove('active');
        cards.forEach(c => {{
          if (c.dataset.hasError !== 'true') c.classList.add('is-dimmed');
          else c.classList.remove('is-dimmed');
        }});
        requestAnimationFrame(drawConnectors);
      }});
      btnPrint.addEventListener('click', () => window.print());

      requestAnimationFrame(() => {{
        drawConnectors();
        setTimeout(drawConnectors, 250);
      }});
      window.addEventListener('resize', drawConnectors);
    }}

    window.addEventListener('load', initPage);
  </script>
</body>
</html>
"""


def safe(value: object) -> str:
    return escape(str(value), {'"': "&quot;", "'": "&apos;"})


def text(x: int, y: int, value: object, css: str) -> str:
    return f'<text x="{x}" y="{y}" class="{css}">{safe(value)}</text>'


def card(item: dict, x: int, y: int, index: int,
         colors: dict[str, tuple[str, str]]) -> str:
    category = item["category"]
    accent, tint = colors[category]
    error = item.get("error")
    label = f"{error.get('label', '错题')} {error['number']:02d}" if error else "方法自检"
    note = error["mistake"] if error else item["check"]
    fix = error["fix"] if error else item["check_fix"]
    out = [
        f'<g aria-label="{safe(item["title"])}">',
        f'<rect x="{x}" y="{y}" width="{CARD_W}" height="{CARD_H}" rx="21" fill="#FFFFFF" stroke="#DDE3DD" stroke-width="1.5" filter="url(#soft-shadow)"/>',
        f'<rect x="{x}" y="{y + 26}" width="5" height="54" rx="2.5" fill="{accent}"/>',
        text(x + 31, y + 46, f"{index:02d}", "number"),
        f'<rect x="{x + CARD_W - 91}" y="{y + 25}" width="62" height="31" rx="15.5" fill="{tint}"/>',
        f'<text x="{x + CARD_W - 60}" y="{y + 46}" text-anchor="middle" class="category" fill="{accent}">{safe(category)}</text>',
        text(x + 31, y + 88, item["title"], "card-title"),
        text(x + 31, y + 126, item["rule"], "card-rule"),
        text(x + 31, y + 157, item["detail"], "card-detail"),
        f'<line x1="{x + 30}" y1="{y + 177}" x2="{x + CARD_W - 30}" y2="{y + 177}" stroke="#E6E8E3" stroke-width="1"/>',
        f'<circle cx="{x + 39}" cy="{y + 198}" r="4" fill="{("#B4775D" if error else accent)}"/>',
        text(x + 53, y + 204, label, "note-label error" if error else "note-label"),
        text(x + 198, y + 204, note, "note-text"),
        text(x + 31, y + 229, fix, "fix-text"),
        "</g>",
    ]
    return "\n".join(out)


def make_svg(data: dict) -> str:
    branches = data["branches"]
    if not 4 <= len(branches) <= 6:
        raise ValueError("SVG legacy mode supports 4 to 6 main branches; use .html output for dynamic branch counts")
    sides = {side: [item for item in branches if item["side"] == side] for side in ("left", "right")}
    if any(len(items) not in ROWS for items in sides.values()):
        raise ValueError("Each side must contain 1 to 3 branches in SVG legacy mode")
    if sum(1 for item in branches if item.get("error")) != data.get("error_count", sum(1 for item in branches if item.get("error"))):
        raise ValueError("error_count does not match branch data")
    colors = category_colors(data)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-labelledby="map-title map-desc">',
           f'<title id="map-title">{safe(data["title"])}</title>',
           f'<desc id="map-desc">{safe(data["description"])}</desc>',
           '''<defs>
  <filter id="soft-shadow" x="-20%" y="-20%" width="140%" height="150%">
    <feDropShadow dx="0" dy="8" stdDeviation="12" flood-color="#4D6253" flood-opacity=".065"/>
  </filter>
  <style>
    text { font-family: "Noto Sans CJK SC", "Noto Sans SC", "Microsoft YaHei", "PingFang SC", sans-serif; fill: #27332D; }
    .eyebrow { font-size: 17px; font-weight: 700; letter-spacing: 2px; fill: #65746B; }
    .main-title { font-size: 50px; font-weight: 700; letter-spacing: 1px; }
    .subtitle { font-size: 22px; fill: #69776E; }
    .status { font-size: 18px; font-weight: 700; fill: #805A48; }
    .number { font-size: 19px; font-weight: 700; fill: #8B9890; }
    .category { font-size: 16px; font-weight: 700; }
    .card-title { font-size: 30px; font-weight: 700; }
    .card-rule { font-size: 22px; font-weight: 500; }
    .card-detail { font-size: 20px; fill: #67746B; }
    .note-label { font-size: 18px; font-weight: 700; fill: #607D6B; }
    .note-label.error { fill: #A36A52; }
    .note-text { font-size: 19px; fill: #5E6961; }
    .fix-text { font-size: 19px; font-weight: 600; fill: #4C6755; }
    .core-small { font-size: 18px; font-weight: 700; letter-spacing: 2px; fill: #BDD0C2; }
    .core-title { font-size: 48px; font-weight: 700; fill: #FFFFFF; }
    .core-subtitle { font-size: 25px; fill: #E0E8E0; }
    .core-count { font-size: 23px; font-weight: 600; fill: #FFFFFF; }
    .core-foot { font-size: 18px; fill: #C0CFC2; }
    .footer { font-size: 19px; fill: #66756A; }
    .footer-strong { font-size: 19px; font-weight: 700; fill: #344338; }
  </style>
</defs>''',
           f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#F6F5F0"/>',
           '<circle cx="1024" cy="630" r="297" fill="#EDEFE9" opacity=".55"/>',
           text(76, 76, data["eyebrow"], "eyebrow"),
           text(76, 137, data["title"], "main-title"),
           text(78, 170, data["subtitle"], "subtitle"),
           '<rect x="1553" y="87" width="414" height="45" rx="22.5" fill="#F3E7DF"/>',
           text(1581, 117, data["status"], "status"),
           '<line x1="76" y1="183" x2="1972" y2="183" stroke="#D8DFD7" stroke-width="1.5"/>']

    for side in ("left", "right"):
        items = sides[side]
        for j, (item, y) in enumerate(zip(items, ROWS[len(items)])):
            target_y = y + CARD_H // 2
            if side == "left":
                source_x, target_x = 772, 670
                source_y = [572, 630, 688][j] if len(items) == 3 else ([590, 670][j] if len(items) == 2 else 630)
                path = f'M {source_x} {source_y} C 704 {source_y}, 726 {target_y}, {target_x} {target_y}'
            else:
                source_x, target_x = 1276, 1378
                source_y = [572, 630, 688][j] if len(items) == 3 else ([590, 670][j] if len(items) == 2 else 630)
                path = f'M {source_x} {source_y} C 1344 {source_y}, 1322 {target_y}, {target_x} {target_y}'
            accent = colors[item["category"]][0]
            out.append(f'<path d="{path}" fill="none" stroke="{accent}" stroke-width="3.4" stroke-linecap="round" opacity=".8"/>')
            out.append(f'<circle cx="{target_x}" cy="{target_y}" r="5.5" fill="{accent}"/>')

    out.extend([
        '<rect x="772" y="473" width="504" height="314" rx="34" fill="#293A30" filter="url(#soft-shadow)"/>',
        '<circle cx="1024" cy="509" r="4" fill="#91B49B"/>',
        f'<text x="1024" y="520" text-anchor="middle" class="core-small">{safe(data["core_label"])}</text>',
        f'<text x="1024" y="601" text-anchor="middle" class="core-title">{safe(data["core_title"])}</text>',
        f'<text x="1024" y="646" text-anchor="middle" class="core-subtitle">{safe(data["core_subtitle"])}</text>',
        '<line x1="846" y1="682" x2="1202" y2="682" stroke="#799183" stroke-width="1.5"/>',
        f'<text x="1024" y="724" text-anchor="middle" class="core-count">{safe(data["workload"])}</text>',
        f'<text x="1024" y="755" text-anchor="middle" class="core-foot">{safe(data["core_foot"])}</text>',
    ])

    for side, x in (("left", 74), ("right", 1378)):
        items = sides[side]
        for j, (item, y) in enumerate(zip(items, ROWS[len(items)])):
            out.append(card(item, x, y, j + 1 if side == "left" else len(sides["left"]) + j + 1, colors))

    out.extend([
        '<line x1="76" y1="1095" x2="1972" y2="1095" stroke="#D8DFD7" stroke-width="1.5"/>',
        text(76, 1130, data["legend"], "footer-strong"),
        text(488, 1130, data["note_legend"], "footer"),
        text(1972, 1130, data["footer"], "footer").replace('x="1972"', 'x="1972" text-anchor="end"'),
        '</svg>',
    ])
    return "\n".join(out) + "\n"


def find_font(explicit: Path | None, bold: bool = False) -> Path:
    candidates = [
        explicit,
        Path(os.environ["GOOD_LEARNING_FONT"]) if os.environ.get("GOOD_LEARNING_FONT") else None,
        Path("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/NotoSansSC-VF.ttf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("/System/Library/Fonts/PingFang.ttc"),
    ]
    for path in candidates:
        if path and path.is_file():
            return path
    raise RuntimeError("No Chinese font found; supply --font and --bold-font for PNG output")


def make_png(data: dict, output: Path, regular_font: Path | None,
             bold_font: Path | None) -> None:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    scale = 2
    image = Image.new("RGB", (WIDTH * scale, HEIGHT * scale), "#F6F5F0")
    draw = ImageDraw.Draw(image)
    regular_path = find_font(regular_font)
    bold_path = find_font(bold_font or regular_font, bold=True)
    colors = category_colors(data)
    fonts: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}

    def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        key = (size, bold)
        if key not in fonts:
            fonts[key] = ImageFont.truetype(bold_path if bold else regular_path, size * scale)
        return fonts[key]

    def rect(box: tuple[int, int, int, int], radius: int, fill: str,
             outline: str | None = None, width: int = 1) -> None:
        draw.rounded_rectangle(tuple(v * scale for v in box), radius * scale,
                               fill=fill, outline=outline, width=width * scale)

    def line(points: list[tuple[float, float]], fill: str, width: int = 1) -> None:
        draw.line([(int(x * scale), int(y * scale)) for x, y in points],
                  fill=fill, width=width * scale, joint="curve")

    def circle(x: float, y: float, radius: float, fill: str) -> None:
        draw.ellipse(((x-radius)*scale, (y-radius)*scale,
                      (x+radius)*scale, (y+radius)*scale), fill=fill)

    def write(x: int, y: int, value: object, size: int, fill: str,
              bold: bool = False, anchor: str = "lt") -> None:
        draw.text((x*scale, y*scale), str(value), font=font(size, bold),
                  fill=fill, anchor=anchor)

    def shadow(box: tuple[int, int, int, int], radius: int) -> None:
        layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        offset = 7
        ld.rounded_rectangle(((box[0])*scale, (box[1]+offset)*scale,
                              box[2]*scale, (box[3]+offset)*scale),
                             radius*scale, fill=(55, 79, 61, 22))
        image.paste(Image.alpha_composite(image.convert("RGBA"),
                                          layer.filter(ImageFilter.GaussianBlur(10*scale))).convert("RGB"))

    def curve(p0: tuple[float, float], p1: tuple[float, float],
              p2: tuple[float, float], p3: tuple[float, float], color: str) -> None:
        points = []
        for n in range(41):
            t = n / 40
            u = 1 - t
            x = u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0]
            y = u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]
            points.append((x, y))
        line(points, color, 4)

    circle(1024, 630, 297, "#EDEFE9")
    write(76, 53, data["eyebrow"], 17, "#65746B", True)
    write(76, 92, data["title"], 50, "#27332D", True)
    write(78, 149, data["subtitle"], 22, "#69776E")
    rect((1553, 87, 1967, 132), 23, "#F3E7DF")
    write(1581, 100, data["status"], 18, "#805A48", True)
    line([(76, 183), (1972, 183)], "#D8DFD7", 2)

    sides = {side: [item for item in data["branches"] if item["side"] == side]
             for side in ("left", "right")}
    for side in ("left", "right"):
        items = sides[side]
        for j, (item, y) in enumerate(zip(items, ROWS[len(items)])):
            ty = y + CARD_H / 2
            sy = [572, 630, 688][j] if len(items) == 3 else ([590, 670][j] if len(items) == 2 else 630)
            color = colors[item["category"]][0]
            if side == "left":
                curve((772, sy), (704, sy), (726, ty), (670, ty), color)
                circle(670, ty, 5.5, color)
            else:
                curve((1276, sy), (1344, sy), (1322, ty), (1378, ty), color)
                circle(1378, ty, 5.5, color)

    shadow((772, 473, 1276, 787), 34)
    rect((772, 473, 1276, 787), 34, "#293A30")
    circle(1024, 509, 4, "#91B49B")
    write(1024, 505, data["core_label"], 18, "#BDD0C2", True, "mt")
    write(1024, 553, data["core_title"], 48, "#FFFFFF", True, "mt")
    write(1024, 621, data["core_subtitle"], 25, "#E0E8E0", False, "mt")
    line([(846, 682), (1202, 682)], "#799183", 2)
    write(1024, 705, data["workload"], 23, "#FFFFFF", True, "mt")
    write(1024, 745, data["core_foot"], 18, "#C0CFC2", False, "mt")

    for side, x in (("left", 74), ("right", 1378)):
        items = sides[side]
        for j, (item, y) in enumerate(zip(items, ROWS[len(items)])):
            category = item["category"]
            accent, tint = colors[category]
            shadow((x, y, x+CARD_W, y+CARD_H), 21)
            rect((x, y, x+CARD_W, y+CARD_H), 21, "#FFFFFF", "#DDE3DD", 2)
            rect((x, y+26, x+5, y+80), 2, accent)
            index = j+1 if side == "left" else len(sides["left"])+j+1
            write(x+31, y+27, f"{index:02d}", 19, "#8B9890", True)
            rect((x+CARD_W-91, y+25, x+CARD_W-29, y+56), 16, tint)
            write(x+CARD_W-60, y+30, category, 16, accent, True, "mt")
            write(x+31, y+62, item["title"], 30, "#27332D", True)
            write(x+31, y+108, item["rule"], 22, "#27332D")
            write(x+31, y+141, item["detail"], 20, "#67746B")
            line([(x+30, y+177), (x+CARD_W-30, y+177)], "#E6E8E3")
            error = item.get("error")
            circle(x+39, y+198, 4, "#B4775D" if error else accent)
            label = f"{error.get('label', '错题')} {error['number']:02d}" if error else "方法自检"
            write(x+53, y+187, label, 18, "#A36A52" if error else accent, True)
            write(x+198, y+187, error["mistake"] if error else item["check"], 19, "#5E6961")
            write(x+31, y+217, error["fix"] if error else item["check_fix"], 19, "#4C6755", True)

    line([(76, 1095), (1972, 1095)], "#D8DFD7", 2)
    write(76, 1114, data["legend"], 19, "#344338", True)
    write(488, 1114, data["note_legend"], 19, "#66756A")
    footer_width = draw.textlength(data["footer"], font=font(19)) / scale
    write(int(1972-footer_width), 1114, data["footer"], 19, "#66756A")

    output.parent.mkdir(parents=True, exist_ok=True)
    image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS).save(output, optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render daily review mind map (HTML + KaTeX by default, optional SVG/PNG).")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, help="Output file (.html recommended; .svg triggers legacy SVG export)")
    parser.add_argument("--svg", type=Path, help="Optional extra legacy SVG output path")
    parser.add_argument("--png", type=Path, help="Optional PNG output path (no LaTeX engine)")
    parser.add_argument("--font", type=Path)
    parser.add_argument("--bold-font", type=Path)
    args = parser.parse_args()

    data = json.loads(args.source.read_text(encoding="utf-8"))
    out_suffix = args.output.suffix.lower()

    if out_suffix == ".svg":
        svg = make_svg(data)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(svg, encoding="utf-8")
    else:
        html_doc = make_html(data)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(html_doc, encoding="utf-8")

    if args.svg:
        svg = make_svg(data)
        args.svg.parent.mkdir(parents=True, exist_ok=True)
        args.svg.write_text(svg, encoding="utf-8")

    if args.png:
        make_png(data, args.png, args.font, args.bold_font)


if __name__ == "__main__":
    main()
