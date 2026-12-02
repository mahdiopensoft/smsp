#!/usr/bin/env python3
"""
Renders all ```mermaid``` blocks inside plan/exam_committee_requirements_and_plan.md
using the REAL official Mermaid.js engine inside headless Chromium (Playwright)
with the local Almarai Arabic font at 2.5x Retina DPI (print-grade PNGs).
Saves them into plan/assets/mermaid_diagram_{idx}.png.
"""

from __future__ import annotations

import base64
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
MD_PATH = BASE_DIR / "exam_committee_requirements_and_plan.md"
ASSETS_DIR = BASE_DIR / "assets"
FONTS_DIR = PROJECT_ROOT / "frontend" / "src" / "assets" / "font"


def font_data_uri(fname: str) -> str:
    p = FONTS_DIR / fname
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:font/ttf;base64,{b64}"


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    md_text = MD_PATH.read_text(encoding="utf-8")
    blocks = re.findall(r"```mermaid\s*\n([\s\S]*?)```", md_text)
    print(f"Found {len(blocks)} mermaid blocks in {MD_PATH.name}")
    if not blocks:
        return

    almarai_reg = font_data_uri("Almarai-Regular.ttf")
    almarai_bold = font_data_uri("Almarai-Bold.ttf")

    # NOTE: Use dir="ltr" on root so Mermaid's SVG coordinate math never shifts off-canvas,
    # while Arabic text naturally shapes RTL via Unicode bidi!
    html_template = f"""<!DOCTYPE html>
<html lang="ar" dir="ltr">
<head>
  <meta charset="UTF-8" />
  <style>
    @font-face {{
      font-family: 'Almarai';
      src: url('{almarai_reg}') format('truetype');
      font-weight: 400;
    }}
    @font-face {{
      font-family: 'Almarai';
      src: url('{almarai_bold}') format('truetype');
      font-weight: 700;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 20px;
      background: #ffffff;
      font-family: 'Almarai', 'Segoe UI', Tahoma, Arial, sans-serif;
    }}
    #diagram-stage {{
      display: inline-block;
      background: #ffffff;
      padding: 18px 24px;
    }}
    #diagram-stage svg {{
      font-family: 'Almarai', 'Segoe UI', Tahoma, Arial, sans-serif !important;
      max-width: none !important;
      overflow: visible !important;
    }}
    #diagram-stage .nodeLabel, #diagram-stage .edgeLabel {{
      direction: rtl;
      unicode-bidi: plaintext;
    }}
    #diagram-stage svg text.messageText,
    #diagram-stage svg text.noteText,
    #diagram-stage svg text.loopText,
    #diagram-stage svg tspan {{
      direction: rtl;
      unicode-bidi: plaintext;
    }}
  </style>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
</head>
<body>
  <div id="diagram-stage"></div>
  <script>
    mermaid.initialize({{
      startOnLoad: false,
      theme: 'base',
      securityLevel: 'loose',
      fontFamily: 'Almarai, Tahoma, Arial, sans-serif',
      themeVariables: {{
        fontFamily: 'Almarai, Tahoma, Arial, sans-serif',
        fontSize: '14px',
        primaryColor: '#eff6ff',
        primaryTextColor: '#0f172a',
        primaryBorderColor: '#1e40af',
        lineColor: '#1e3a8a',
        secondaryColor: '#f0fdfa',
        secondaryBorderColor: '#0f766e',
        tertiaryColor: '#fffbeb',
        tertiaryBorderColor: '#d97706',
        clusterBkg: '#f8fafc',
        clusterBorder: '#94a3b8',
        actorBkg: '#dbeafe',
        actorBorder: '#1e3a8a',
        actorTextColor: '#0f172a',
        actorLineColor: '#64748b',
        signalColor: '#1e3a8a',
        signalTextColor: '#0f172a',
        labelBoxBkgColor: '#fef3c7',
        labelBoxBorderColor: '#d97706',
        noteBkgColor: '#dcfce7',
        noteBorderColor: '#15803d',
        noteTextColor: '#14532d',
        attributeBackgroundColorOdd: '#ffffff',
        attributeBackgroundColorEven: '#f8fafc'
      }},
      flowchart: {{ useMaxWidth: false, htmlLabels: true, curve: 'basis', padding: 16, nodeSpacing: 55, rankSpacing: 65 }},
      sequence: {{ useMaxWidth: false, actorMargin: 75, width: 210, messageMargin: 42, boxMargin: 12, mirrorActors: false }},
      er: {{ useMaxWidth: false, layoutDirection: 'TB', entityPadding: 14 }},
      state: {{ useMaxWidth: false, nodeSpacing: 110, rankSpacing: 90, padding: 16 }}
    }});

    window.renderMermaid = async function(code, idx) {{
      const stage = document.getElementById('diagram-stage');
      stage.innerHTML = '';
      const {{ svg }} = await mermaid.render('mmd_' + idx + '_' + Date.now(), code);
      stage.innerHTML = svg;
      await document.fonts.ready;
      return true;
    }};
  </script>
</body>
</html>
"""

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/usr/bin/google-chrome",
            headless=True,
            args=["--no-sandbox", "--disable-gpu"],
        )
        context = browser.new_context(
            viewport={"width": 2400, "height": 2000},
            device_scale_factor=2.2,
        )
        page = context.new_page()
        page.set_content(html_template, wait_until="networkidle")
        page.wait_for_function("() => typeof window.mermaid !== 'undefined'", timeout=20000)

        for idx, code in enumerate(blocks, start=1):
            out_png = ASSETS_DIR / f"mermaid_diagram_{idx}.png"
            render_code = code.strip()
            # Keep every single word identical; only wrap LTR URL paths in Diagram 1 so '/' stays on the left
            if idx == 1:
                render_code = re.sub(
                    r"(/[a-zA-Z0-9_\-?=&]+)",
                    r"<span dir='ltr' style='display:inline-block'>\1</span>",
                    render_code,
                )
                render_code = render_code.replace(
                    "جدول موحّد: exams_exam<br/>+ exams_examversion",
                    "جدول موحّد:<br/><span dir='ltr'>exams_exam + exams_examversion</span>",
                )
            elif render_code.startswith("stateDiagram-v2"):
                render_code = render_code.replace("stateDiagram-v2", "stateDiagram-v2\n    direction LR", 1)
            page.evaluate("async ([c, i]) => await window.renderMermaid(c, i)", [render_code, idx])
            page.wait_for_timeout(350)
            stage_el = page.locator("#diagram-stage")
            stage_el.screenshot(path=str(out_png))
            print(f"Rendered {out_png.name} ({out_png.stat().st_size:,} bytes)")

        browser.close()


if __name__ == "__main__":
    main()
