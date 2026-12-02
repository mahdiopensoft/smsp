#!/usr/bin/env python3
"""
Generates the official, print-ready, self-contained HTML version of:
  plan/exam_committee_requirements_and_plan.md
  -> plan/exam_committee_requirements_and_plan.html

Single Source of Truth:
Always edit exam_committee_requirements_and_plan.md, then run this script
so both .md and .html remain 100% identical with embedded fonts, images, and diagrams.
"""

from __future__ import annotations

import base64
import html
import mimetypes
import re
from datetime import datetime
from pathlib import Path
import markdown

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
MD_PATH = BASE_DIR / "exam_committee_requirements_and_plan.md"
HTML_PATH = BASE_DIR / "exam_committee_requirements_and_plan.html"
EAGLE_PATH = PROJECT_ROOT / "frontend" / "public" / "yemen_eagle_official.png"
FONTS_DIR = PROJECT_ROOT / "frontend" / "src" / "assets" / "font"


def encode_file_data_uri(path: Path, explicit_mime: str | None = None) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    mime = explicit_mime
    if not mime:
        mime, _ = mimetypes.guess_type(str(path))
    if not mime:
        ext = path.suffix.lower()
        mime = {
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
            ".ttf": "font/ttf",
            ".woff2": "font/woff2",
        }.get(ext, "application/octet-stream")
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def build_embedded_fonts_css() -> str:
    """Embeds local Almarai (المراعي) and Cairo (كايرو) fonts so HTML is 100% offline & crisp."""
    rules: list[str] = []
    font_specs = [
        ("Almarai", 400, FONTS_DIR / "Almarai-Regular.ttf"),
        ("Almarai", 700, FONTS_DIR / "Almarai-Bold.ttf"),
        ("Almarai", 800, FONTS_DIR / "Almarai-ExtraBold.ttf"),
        ("Cairo", "200 900", FONTS_DIR / "Cairo-VariableFont_slnt,wght.ttf"),
    ]
    for family, weight, fpath in font_specs:
        uri = encode_file_data_uri(fpath, "font/ttf")
        if uri:
            rules.append(
                f"@font-face {{\n"
                f"  font-family: '{family}';\n"
                f"  src: url('{uri}') format('truetype');\n"
                f"  font-weight: {weight};\n"
                f"  font-style: normal;\n"
                f"  font-display: swap;\n"
                f"}}"
            )
    return "\n".join(rules)


def build_quran_html_mockup(caption: str) -> str:
    return f"""
<figure class="ref-figure quran-mockup-figure">
  <div class="qm-card" dir="rtl">
    <div class="qm-header">
      <div class="qm-title">مُدرِج الآيات القرآنية بالرسم العثماني — مصحف المدينة النبوية (رواية حفص KFGQPC v22)</div>
      <span class="qm-offline-badge">يعمل 100% بدون إنترنت</span>
    </div>
    <div class="qm-body">
      <div class="qm-filters">
        <div class="qm-field">
          <div class="qm-label">الجزء (1–30)</div>
          <div class="qm-input"><span>الجزء الثاني (2)</span><span class="qm-caret">▾</span></div>
        </div>
        <div class="qm-field qm-field-wide">
          <div class="qm-label">السورة (1–114)</div>
          <div class="qm-input"><span>2 — سورة البقرة (286 آية)</span><span class="qm-caret">▾</span></div>
        </div>
        <div class="qm-field qm-field-sm">
          <div class="qm-label">من آية</div>
          <div class="qm-input qm-center">197</div>
        </div>
        <div class="qm-field qm-field-sm">
          <div class="qm-label">إلى آية</div>
          <div class="qm-input qm-center">197</div>
        </div>
        <div class="qm-field qm-field-search">
          <div class="qm-label">بحث فوري (بدون تشكيل)</div>
          <div class="qm-input qm-search-box">وتزودوا فان خير الزاد التقوى...</div>
        </div>
      </div>

      <div class="qm-preview-box">
        <div class="qm-preview-top">
          <span class="qm-preview-tag">معاينة الرسم العثماني للطباعة</span>
          <span class="qm-preview-meta">الجزء 2 &bull; صفحة 31 &bull; سورة البقرة : آية 197</span>
        </div>
        <div class="qm-verse-highlight">
          ﴿ وَتَزَوَّدُوا۟ فَإِنَّ خَیۡرَ ٱلزَّادِ ٱلتَّقۡوَىٰ ﴾
        </div>
        <div class="qm-preview-note">
          ميزة اقتطاع مقطع محدد من الآية بالكلمات مع الحفاظ التام على الرسم العثماني والتشكيل وعلامات الوقف
        </div>
      </div>

      <div class="qm-options">
        <span class="qm-opt qm-opt-on">☑ إضافة الأقواس المزخرفة ﴿ ... ﴾</span>
        <span class="qm-opt">☐ إظهار رقم الآية المزخرف ۝</span>
        <span class="qm-opt">☐ إظهار مرجع [السورة: الآية]</span>
        <span class="qm-opt qm-opt-on">☑ إدراج مضمّن في نفس السطر</span>
      </div>

      <div class="qm-footer">
        <div class="qm-actions">
          <span class="qm-btn-primary">إدراج في نص السؤال</span>
          <span class="qm-btn-secondary">إدراج في الخيار المحدد</span>
        </div>
        <div class="qm-source">المصدر الرسمي: مجمع الملك فهد لطباعة المصحف الشريف (qurancomplex.gov.sa) &bull; بديل: Tanzil.net</div>
      </div>
    </div>
  </div>
  <figcaption>{html.escape(caption)}</figcaption>
</figure>
"""


DIAGRAM_TITLES = [
    "مخطط 1 — الصورة الشاملة للمسار الهجين: التوليد من بنك الأسئلة مقابل النماذج الجاهزة (Excel)",
    "مخطط 2 — المخطط العلائقي الدقيق لقاعدة البيانات (ER Diagram — الجداول الستة والعلاقات)",
    "مخطط 3 — مخطط التتابع التنفيذي الكامل للعملية (End-to-End Sequence Diagram)",
    "مخطط 4 — مخطط دورة حياة الاختبار والنماذج وضوابط الصلاحيات (State Lifecycle Diagram)",
    "مخطط 5 — المراحل السبع لمحرك قراءة Excel واستخراج الصور والتدقيق الصارم",
]


def render_mermaid_visual(mermaid_code: str, block_idx: int) -> str:
    """
    Embeds the REAL high-DPI Mermaid diagram rendered by official Mermaid.js + Chromium
    (plan/assets/mermaid_diagram_{block_idx}.png) as a self-contained Base64 figure.
    """
    png_path = BASE_DIR / "assets" / f"mermaid_diagram_{block_idx}.png"
    title = (
        DIAGRAM_TITLES[block_idx - 1]
        if 1 <= block_idx <= len(DIAGRAM_TITLES)
        else f"مخطط معماري {block_idx}"
    )
    data_uri = encode_file_data_uri(png_path, "image/png")
    if data_uri:
        extra_cls = " mmd-tall" if block_idx in (2, 5) else ""
        return (
            f'<figure class="ref-figure mermaid-figure{extra_cls}">'
            f'<div class="mermaid-fig-title">{html.escape(title)}</div>'
            f'<img src="{data_uri}" alt="{html.escape(title)}" class="mermaid-img" />'
            f"</figure>"
        )
    return f'<pre class="mermaid-fallback"><code>{html.escape(mermaid_code.strip())}</code></pre>'


def replace_mermaid_blocks_with_placeholders(md_text: str) -> tuple[str, list[str]]:
    rendered_blocks: list[str] = []

    def _sub(match: re.Match) -> str:
        code = match.group(1)
        block_num = len(rendered_blocks) + 1
        rendered_blocks.append(render_mermaid_visual(code, block_num))
        return f"\n\n@@MERMAID_BLOCK_{block_num - 1}@@\n\n"

    updated = re.sub(r"```mermaid\s*\n([\s\S]*?)```", _sub, md_text)
    return updated, rendered_blocks


def prettify_inline_math(text: str) -> str:
    code_placeholders: list[str] = []

    def _hold_code(match: re.Match) -> str:
        code_placeholders.append(match.group(0))
        return f"@@CODE_{len(code_placeholders) - 1}@@"

    protected = re.sub(r"```[\s\S]*?```", _hold_code, text)
    protected = re.sub(r"`[^`\n]+`", _hold_code, protected)

    def _render_math(match: re.Match) -> str:
        expr = match.group(1).strip()
        expr = re.sub(r"\\text\{([^}]+)\}", r"\1", expr)
        expr = re.sub(r"\\vec\{([^}]+)\}", r"\1⃗", expr)
        expr = re.sub(r"\\xrightarrow\{\\Delta\}", " —Δ→ ", expr)
        expr = re.sub(r"\\xrightarrow\[([^\]]+)\]\{([^}]+)\}", r" —(\2/\1)→ ", expr)
        expr = re.sub(r"\\xrightarrow\{([^}]+)\}", r" —(\1)→ ", expr)
        expr = re.sub(r"\\frac\{([^}]+)\}\{([^}]+)\}", r"(\1 / \2)", expr)
        expr = re.sub(r"\\int_\{?([^}\s]+)\}?\^\{?([^}\s]+)\}?", r"∫<sub>\1</sub><sup>\2</sup>", expr)
        expr = re.sub(r"\\lim_\{([^}]+)\}", r"lim<sub>\1</sub>", expr)
        expr = re.sub(r"\\sqrt\[([^\]]+)\]\{([^}]+)\}", r"<sup>\1</sup>√(\2)", expr)
        expr = re.sub(r"\\sqrt\{([^}]+)\}", r"√(\1)", expr)

        replacements = [
            (r"\times", "×"),
            (r"\cdot", "·"),
            (r"\ge", "≥"),
            (r"\le", "≤"),
            (r"\to", "→"),
            (r"\rightarrow", "→"),
            (r"\rightleftharpoons", "⇌"),
            (r"\uparrow", "↑"),
            (r"\downarrow", "↓"),
            (r"\lceil", "⌈"),
            (r"\rceil", "⌉"),
            (r"\sum", "∑"),
            (r"\theta", "θ"),
            (r"\omega", "ω"),
            (r"\alpha", "α"),
            (r"\lambda", "λ"),
            (r"\nu", "ν"),
            (r"\Phi", "Φ"),
            (r"\rho", "ρ"),
            (r"\mu", "μ"),
            (r"\varepsilon", "ε"),
            (r"\Omega", "Ω"),
            (r"\Delta", "Δ"),
        ]
        for k, v in replacements:
            expr = expr.replace(k, v)

        expr = re.sub(r"\^\{([^}]+)\}", r"<sup>\1</sup>", expr)
        expr = re.sub(r"\^([0-9a-zA-Z+-]+)", r"<sup>\1</sup>", expr)
        expr = re.sub(r"_\{([^}]+)\}", r"<sub>\1</sub>", expr)
        expr = re.sub(r"_([0-9a-zA-Z]+)", r"<sub>\1</sub>", expr)
        expr = expr.replace("{", "").replace("}", "")
        return f'<span class="math-inline-html" dir="ltr">{expr}</span>'

    converted = re.sub(r"\$\$([^$]+?)\$\$", _render_math, protected)
    converted = re.sub(r"(?<!\\)\$([^$\n]+?)(?<!\\)\$", _render_math, converted)

    for idx, original in enumerate(code_placeholders):
        converted = converted.replace(f"@@CODE_{idx}@@", original)

    return converted


def extract_stats(md_text: str) -> dict:
    req_rows = re.findall(r"^\|\s*\*\*(REQ-\d+)\*\*.*$", md_text, flags=re.MULTILINE)
    p0 = len(re.findall(r"^\|\s*\*\*REQ-\d+\*\*\s*\|\s*\*\*P0\b", md_text, flags=re.MULTILINE))
    p1 = len(re.findall(r"^\|\s*\*\*REQ-\d+\*\*\s*\|\s*\*\*P1\b", md_text, flags=re.MULTILINE))
    p2 = len(re.findall(r"^\|\s*\*\*REQ-\d+\*\*\s*\|\s*\*\*P2\b", md_text, flags=re.MULTILINE))

    batch_match = re.search(r"حالة الوثيقة:\*\*\s*(.+)", md_text)
    doc_status = batch_match.group(1).strip() if batch_match else "مسودة حيّة"

    date_match = re.search(r"تاريخ الإنشاء:\*\*\s*(.+)", md_text)
    doc_date = date_match.group(1).strip() if date_match else datetime.now().strftime("%Y-%m-%d")

    return {
        "total": len(req_rows),
        "p0": p0,
        "p1": p1,
        "p2": p2,
        "status": doc_status,
        "date": doc_date,
    }


def postprocess_html(body_html: str, mermaid_blocks: list[str]) -> str:
    # 0. Restore rendered Mermaid architectural diagrams
    for idx, diagram_html in enumerate(mermaid_blocks):
        body_html = body_html.replace(f"<p>@@MERMAID_BLOCK_{idx}@@</p>", diagram_html)
        body_html = body_html.replace(f"@@MERMAID_BLOCK_{idx}@@", diagram_html)

    # 0.5 Style GitHub alerts ([!IMPORTANT], [!TIP], [!NOTE]) cleanly
    body_html = re.sub(
        r"<blockquote>\s*<p>\[!IMPORTANT\](?:<br\s*/?>|\s)*",
        '<blockquote class="callout callout-important"><div class="callout-label">مهم — قرار معماري</div><p>',
        body_html,
    )
    body_html = re.sub(
        r"<blockquote>\s*<p>\[!TIP\](?:<br\s*/?>|\s)*",
        '<blockquote class="callout callout-tip"><div class="callout-label">خلاصة تنفيذية</div><p>',
        body_html,
    )
    body_html = re.sub(
        r"<blockquote>\s*<p>\[!NOTE\](?:<br\s*/?>|\s)*",
        '<blockquote class="callout callout-note"><div class="callout-label">ملاحظة فنية</div><p>',
        body_html,
    )

    # 1. Replace asset images (use pure HTML mockup for quran_editor_preview.svg)
    def _embed_img(match: re.Match) -> str:
        alt = match.group(1) or ""
        src = match.group(2) or ""
        if src.endswith("quran_editor_preview.svg"):
            return build_quran_html_mockup(alt or "تصور واجهة محرر ومُدرِج الآيات القرآنية بالرسم العثماني")
        img_path = (BASE_DIR / src).resolve()
        data_uri = encode_file_data_uri(img_path)
        final_src = data_uri if data_uri else src
        caption_html = f"<figcaption>{html.escape(alt)}</figcaption>" if alt else ""
        return (
            f'<figure class="ref-figure">'
            f'<img src="{final_src}" alt="{html.escape(alt)}" />'
            f"{caption_html}"
            f"</figure>"
        )

    body_html = re.sub(
        r'<p><img\s+alt="([^"]*)"\s+src="([^"]+)"\s*/?></p>',
        _embed_img,
        body_html,
    )
    body_html = re.sub(
        r'<img\s+alt="([^"]*)"\s+src="([^"]+)"\s*/?>',
        _embed_img,
        body_html,
    )

    # 2. Style REQ-XX links cleanly (plain bold text — NO heavy boxes!)
    body_html = re.sub(
        r"<td><strong>(REQ-\d+)</strong></td>",
        lambda m: f'<td class="col-id"><a href="#{m.group(1).lower()}" class="req-link">{m.group(1)}</a></td>',
        body_html,
    )

    # 3. Style Priority cells as clean plain bold colored text (NO rounded boxes/borders!)
    body_html = re.sub(
        r"<td><strong>(P0[^<]*)</strong></td>",
        r'<td class="col-prio prio-text-p0">\1</td>',
        body_html,
    )
    body_html = re.sub(
        r"<td><strong>(P1[^<]*)</strong></td>",
        r'<td class="col-prio prio-text-p1">\1</td>',
        body_html,
    )
    body_html = re.sub(
        r"<td><strong>(P2[^<]*)</strong></td>",
        r'<td class="col-prio prio-text-p2">\1</td>',
        body_html,
    )

    # 4. Style Stage cells as clean plain bold text (NO boxes/pills!)
    body_html = re.sub(
        r"<td>(المرحلة \d+)</td>",
        r'<td class="col-stage">\1</td>',
        body_html,
    )

    # 5. Convert task list checkboxes [ ] / [x] into crisp styled checkboxes
    body_html = body_html.replace("<li>[ ] ", '<li class="chk-item"><span class="chk-box">☐</span> ')
    body_html = body_html.replace("<li>[x] ", '<li class="chk-item"><span class="chk-box chk-done">☑</span> ')
    body_html = body_html.replace("<li>[X] ", '<li class="chk-item"><span class="chk-box chk-done">☑</span> ')

    # 6. Mark major sections
    body_html = body_html.replace(
        "<h2>القسم الأول: الجدول الشامل للمتطلبات (Master Requirements Matrix)</h2>",
        '<section id="sec-matrix" class="doc-section sec-matrix"><h2 class="section-heading"><span class="sec-num">1</span>القسم الأول: الجدول الشامل للمتطلبات (Master Requirements Matrix)</h2>',
    )
    body_html = body_html.replace(
        "<h2>القسم الثاني: بطاقات الشرح والتفاصيل الهندسية الكاملة</h2>",
        '</section><section id="sec-cards" class="doc-section sec-cards page-break"><h2 class="section-heading"><span class="sec-num">2</span>القسم الثاني: بطاقات الشرح والتفاصيل الهندسية الكاملة</h2>',
    )
    body_html = body_html.replace(
        "<h2>القسم الثالث: مسودة خطة التنفيذ الأولية (مرتّبة حسب الأولوية التشغيلية والاعتمادية)</h2>",
        '</section><section id="sec-plan" class="doc-section sec-plan page-break"><h2 class="section-heading"><span class="sec-num">3</span>القسم الثالث: مسودة خطة التنفيذ الأولية (مرتّبة حسب الأولوية التشغيلية والاعتمادية)</h2>',
    )
    body_html += "</section>"

    # 7. Wrap each requirement detail card cleanly + reorder REQ-07 first to match row #1 of Master Table
    def _wrap_cards(section_html: str) -> str:
        parts = re.split(r'(<h3>بطاقة \[(REQ-\d+)\]:.*?</h3>)', section_html, flags=re.DOTALL)
        if len(parts) <= 1:
            return section_html
        preamble = parts[0]
        cards: list[tuple[str, str]] = []
        i = 1
        while i < len(parts):
            header_html = parts[i]
            req_id = parts[i + 1]
            content_html = parts[i + 2] if (i + 2) < len(parts) else ""
            content_html = re.sub(r"<hr\s*/?>\s*$", "", content_html.strip())
            card_html = (
                f'<article id="{req_id.lower()}" class="req-card">'
                f'<div class="req-card-header">'
                f'{header_html}'
                f'<a href="#sec-matrix" class="back-top-link no-print">↑ العودة للجدول</a>'
                f'</div>'
                f'<div class="req-card-body">{content_html}</div>'
                f"</article>"
            )
            cards.append((req_id, card_html))
            i += 3

        # Put REQ-07 (Row #1, full Hybrid Architecture) first in Section 2 too
        priority_first = [c for c in cards if c[0] == "REQ-07"]
        rest = [c for c in cards if c[0] != "REQ-07"]
        ordered_cards = priority_first + rest
        return preamble + "".join(c[1] for c in ordered_cards)

    cards_match = re.search(
        r'(<section id="sec-cards"[^>]*>)(.*?)(</section><section id="sec-plan")',
        body_html,
        flags=re.DOTALL,
    )
    if cards_match:
        wrapped = _wrap_cards(cards_match.group(2))
        body_html = (
            body_html[: cards_match.start(2)]
            + wrapped
            + body_html[cards_match.end(2) :]
        )

    # 8. Add master-table class
    body_html = re.sub(
        r'(<section id="sec-matrix"[^>]*>.*?)(<table>)',
        r'\1<div class="table-wrap"><table class="master-table">',
        body_html,
        count=1,
        flags=re.DOTALL,
    )
    body_html = re.sub(
        r'(<table class="master-table">.*?</table>)',
        r"\1</div>",
        body_html,
        count=1,
        flags=re.DOTALL,
    )

    # 9. Open external links in new tab safely
    body_html = re.sub(
        r'<a href="(https?://[^"]+)"',
        r'<a href="\1" target="_blank" rel="noopener noreferrer"',
        body_html,
    )

    return body_html


def build() -> None:
    raw_md = MD_PATH.read_text(encoding="utf-8")
    stats = extract_stats(raw_md)

    cleaned_md = re.sub(r"^\s*<div dir=\"rtl\">\s*", "", raw_md)
    cleaned_md = re.sub(r"\s*</div>\s*$", "", cleaned_md)
    sec1_idx = cleaned_md.find("## القسم الأول:")
    if sec1_idx != -1:
        cleaned_md = cleaned_md[sec1_idx:]

    cleaned_md, mermaid_blocks = replace_mermaid_blocks_with_placeholders(cleaned_md)
    cleaned_md = prettify_inline_math(cleaned_md)

    md_converter = markdown.Markdown(
        extensions=["tables", "fenced_code", "sane_lists", "nl2br"],
        output_format="html5",
    )
    body_html = md_converter.convert(cleaned_md)
    body_html = postprocess_html(body_html, mermaid_blocks)

    eagle_uri = encode_file_data_uri(EAGLE_PATH)
    eagle_html = (
        f'<img src="{eagle_uri}" alt="الشعار الرسمي" class="official-emblem" />'
        if eagle_uri
        else ""
    )

    embedded_fonts_css = build_embedded_fonts_css()
    now_stamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    full_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>وثيقة متطلبات لجنة الاختبارات وخطة التنفيذ الهندسية — نظام بنك الأسئلة والتصحيح الآلي (OMR)</title>
  <style>
    {embedded_fonts_css}

    :root {{
      --font-main: 'Almarai', 'Cairo', 'Segoe UI', Tahoma, Arial, sans-serif;
      --primary: #1e3a8a;
      --primary-mid: #1d4ed8;
      --primary-soft: #e0e7ff;
      --primary-tint: #eff6ff;
      --teal: #0f766e;
      --teal-soft: #ccfbf1;
      --ink: #1e293b;
      --muted: #475569;
      --border: #cbd5e1;
      --border-strong: #64748b;
      --surface: #f8fafc;
    }}

    body.font-cairo {{
      --font-main: 'Cairo', 'Almarai', 'Segoe UI', Tahoma, Arial, sans-serif;
    }}

    @page {{
      size: A4 landscape;
      margin: 5mm 5mm 7mm 5mm;
      @top-left {{ content: ""; }}
      @top-center {{ content: ""; }}
      @top-right {{ content: ""; }}
      @bottom-left {{
        content: "صفحة " counter(page) " من " counter(pages);
        font-family: 'Almarai', 'Cairo', Arial, sans-serif;
        font-size: 8px;
        color: #475569;
      }}
      @bottom-center {{ content: ""; }}
      @bottom-right {{
        content: "وثيقة متطلبات لجنة الاختبارات وخطة التنفيذ — نظام بنك الأسئلة والتصحيح الآلي (OMR)";
        font-family: 'Almarai', 'Cairo', Arial, sans-serif;
        font-size: 8px;
        color: #475569;
      }}
    }}

    * {{
      box-sizing: border-box;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }}

    html {{ scroll-behavior: smooth; }}

    body {{
      font-family: var(--font-main);
      margin: 0;
      padding: 16px 20px 40px;
      background: #eef2f6;
      color: var(--ink);
      font-size: 12.5px;
      line-height: 1.65;
      direction: rtl;
    }}

    .document-shell {{
      max-width: 1480px;
      margin: 0 auto;
      background: #ffffff;
      border: 1px solid #cbd5e1;
      border-radius: 10px;
      padding: 20px 24px 32px;
      box-shadow: 0 8px 28px rgba(30, 58, 138, 0.08);
    }}

    /* Floating Toolbar */
    .toolbar-bar {{
      position: sticky;
      top: 10px;
      z-index: 999;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
      background: linear-gradient(90deg, #1e3a8a 0%, #1d4ed8 100%);
      color: #ffffff;
      padding: 10px 16px;
      border-radius: 10px;
      margin-bottom: 16px;
      box-shadow: 0 6px 20px rgba(30, 58, 138, 0.22);
    }}
    .toolbar-group {{
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .tb-btn {{
      background: #ffffff;
      color: #1e3a8a;
      border: 1px solid rgba(255,255,255,0.4);
      padding: 6px 14px;
      border-radius: 7px;
      font-family: inherit;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      text-decoration: none;
    }}
    .tb-btn:hover {{ background: #eff6ff; }}
    .tb-btn.secondary {{
      background: rgba(255,255,255,0.14);
      color: #ffffff;
      border-color: rgba(255,255,255,0.28);
    }}
    .tb-btn.secondary:hover {{ background: rgba(255,255,255,0.24); }}
    .tb-btn.active-toggle {{ background: #0f766e; color: #ffffff; border-color: #5eead4; }}
    .tb-nav-link {{
      color: #ffffff;
      text-decoration: none;
      font-size: 12px;
      font-weight: 700;
      padding: 5px 10px;
      border-radius: 6px;
      background: rgba(255,255,255,0.12);
    }}
    .tb-nav-link:hover {{ background: rgba(255,255,255,0.24); }}

    /* Official Header */
    .official-header {{
      border: 1.5px solid #93c5fd;
      border-top: 4px solid var(--primary);
      border-radius: 8px;
      padding: 14px 18px;
      margin-bottom: 16px;
      background: #ffffff;
    }}
    .header-grid {{
      width: 100%;
      border-collapse: collapse;
      border: none;
    }}
    .header-grid td {{
      border: none;
      vertical-align: middle;
      padding: 2px 6px;
    }}
    .official-emblem {{
      height: 60px;
      width: auto;
      display: block;
      margin: 0 auto 4px;
    }}
    .inst-line-1 {{ font-size: 13.5px; font-weight: 800; color: var(--primary); }}
    .inst-line-2 {{ font-size: 11.5px; font-weight: 700; color: #1e293b; }}
    .inst-line-3 {{ font-size: 10.5px; font-weight: 400; color: #475569; }}
    .doc-main-title {{
      font-size: 18px;
      font-weight: 800;
      color: var(--primary);
      text-align: center;
      margin: 0;
    }}
    .doc-sub-title {{
      font-size: 11.5px;
      font-weight: 700;
      color: #475569;
      text-align: center;
      margin-top: 3px;
    }}
    .meta-box {{
      font-size: 10.5px;
      line-height: 1.6;
      color: #1e293b;
      text-align: right;
      direction: rtl;
      background: var(--primary-tint);
      border: 1px solid #bfdbfe;
      border-radius: 6px;
      padding: 7px 11px;
    }}

    /* Stats Summary Bar — Formal & Neutral */
    .stats-table {{
      width: 100%;
      border-collapse: collapse;
      margin: 10px 0 0;
      border: 1px solid #cbd5e1;
      background: #ffffff;
    }}
    .stats-table td {{
      width: 25%;
      border: 1px solid #cbd5e1;
      padding: 6px 10px;
      text-align: center;
      vertical-align: middle;
      background: #f8fafc;
    }}
    .stats-table .val {{
      font-size: 15px;
      font-weight: 800;
      color: #1e293b;
      margin-left: 6px;
    }}
    .stats-table .lbl {{
      font-size: 11px;
      font-weight: 700;
      color: #475569;
    }}

    /* Section Headings */
    .section-heading {{
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 15px;
      font-weight: 800;
      color: var(--primary);
      background: linear-gradient(90deg, #eff6ff 0%, #dbeafe 100%);
      border: 1px solid #93c5fd;
      border-right: 5px solid var(--primary);
      padding: 9px 14px;
      border-radius: 8px;
      margin: 20px 0 12px;
    }}
    .sec-num {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 24px;
      height: 24px;
      border-radius: 50%;
      background: var(--primary);
      color: #ffffff;
      font-size: 12.5px;
      font-weight: 800;
      flex-shrink: 0;
    }}

    /* Tables */
    .table-wrap {{ width: 100%; overflow-x: auto; }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 10px 0 16px;
      font-size: 11px;
      direction: rtl;
    }}
    thead {{ display: table-header-group; }}
    th, td {{
      border: 1px solid #cbd5e1;
      padding: 6px 7px;
      vertical-align: top;
      text-align: right;
    }}
    thead th {{
      background: #dbeafe;
      color: #1e3a8a;
      font-weight: 800;
      text-align: center;
      font-size: 10.8px;
      border-bottom: 2px solid #1e40af;
      border-top: 1.5px solid #93c5fd;
      white-space: normal;
      line-height: 1.35;
    }}
    tbody tr:nth-child(even) {{ background: #f8fafc; }}
    tbody tr:hover {{ background: #f0f7ff; }}

    .master-table {{
      table-layout: fixed;
      font-size: 10px;
      line-height: 1.5;
    }}
    .master-table th:nth-child(1) {{ width: 5%; }}
    .master-table th:nth-child(2) {{ width: 7.5%; }}
    .master-table th:nth-child(3) {{ width: 5%; }}
    .master-table th:nth-child(4) {{ width: 9.5%; }}
    .master-table th:nth-child(5) {{ width: 14%; }}
    .master-table th:nth-child(6) {{ width: 11.5%; }}
    .master-table th:nth-child(7) {{ width: 14.5%; }}
    .master-table th:nth-child(8) {{ width: 6.5%; }}
    .master-table th:nth-child(9) {{ width: 6.5%; }}
    .master-table th:nth-child(10) {{ width: 20%; }}

    .master-table td {{
      word-wrap: break-word;
      overflow-wrap: break-word;
      direction: rtl;
      text-align: right;
    }}

    .req-link {{
      color: #1e3a8a;
      font-weight: 800;
      font-size: 10px;
      text-decoration: none;
      white-space: nowrap;
      direction: ltr;
      unicode-bidi: isolate;
    }}
    .req-link:hover {{ text-decoration: underline; }}

    .col-id, .col-prio, .col-stage {{
      text-align: right !important;
      vertical-align: top !important;
      font-weight: 700;
      direction: rtl;
    }}
    .col-stage {{
      color: #0369a1;
      white-space: nowrap;
    }}
    .prio-text-p0 {{ color: #b91c1c; }}
    .prio-text-p1 {{ color: #b45309; }}
    .prio-text-p2 {{ color: #1d4ed8; }}

    /* Requirement Detail Cards */
    .req-card {{
      border: 1.5px solid #cbd5e1;
      border-radius: 10px;
      margin-bottom: 18px;
      overflow: hidden;
      background: #ffffff;
    }}
    .req-card-header {{
      background: linear-gradient(90deg, #f8fafc 0%, #eff6ff 100%);
      border-bottom: 1.5px solid #bfdbfe;
      padding: 10px 16px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }}
    .req-card-header h3 {{
      margin: 0;
      font-size: 14px;
      font-weight: 800;
      color: var(--primary);
    }}
    .back-top-link {{
      font-size: 11px;
      font-weight: 700;
      color: #1e40af;
      text-decoration: none;
      white-space: nowrap;
      padding: 3px 9px;
      border-radius: 6px;
      background: #ffffff;
      border: 1px solid #bfdbfe;
    }}
    .back-top-link:hover {{ background: #dbeafe; }}

    .req-card-body {{ padding: 12px 18px 16px; }}
    .req-card-body h4 {{
      font-size: 12.8px;
      font-weight: 800;
      color: var(--primary);
      margin: 14px 0 6px;
      padding-bottom: 4px;
      border-bottom: 1.5px solid #dbeafe;
    }}
    .req-card-body h5 {{
      font-size: 11.8px;
      font-weight: 800;
      color: var(--teal);
      margin: 10px 0 5px;
    }}
    .req-card-body p {{ margin: 5px 0 8px; }}
    .req-card-body ul, .req-card-body ol {{
      margin: 4px 0 8px;
      padding-right: 20px;
    }}
    .req-card-body li {{ margin-bottom: 4px; }}

    /* Official Callouts */
    blockquote {{
      margin: 10px 0;
      padding: 9px 14px;
      background: #f0fdf4;
      border-right: 4px solid #16a34a;
      border-radius: 6px;
      color: #14532d;
      font-weight: 600;
    }}
    blockquote.callout {{ font-weight: 400; color: #1e293b; border: 1px solid #cbd5e1; border-right-width: 4px; }}
    blockquote.callout .callout-label {{ font-size: 11.5px; font-weight: 800; margin-bottom: 4px; }}
    blockquote.callout-important {{ background: #eff6ff; border-color: #bfdbfe; border-right-color: #1e40af; }}
    blockquote.callout-important .callout-label {{ color: #1e3a8a; }}
    blockquote.callout-tip {{ background: #f0fdf4; border-color: #bbf7d0; border-right-color: #15803d; }}
    blockquote.callout-tip .callout-label {{ color: #166534; }}
    blockquote.callout-note {{ background: #f8fafc; border-color: #cbd5e1; border-right-color: #0f766e; }}
    blockquote.callout-note .callout-label {{ color: #0f766e; }}

    code {{
      font-family: 'Cascadia Code', Consolas, monospace;
      background: #f1f5f9;
      color: #1e3a8a;
      padding: 1px 5px;
      border-radius: 4px;
      font-size: 0.88em;
      direction: ltr;
      unicode-bidi: embed;
    }}
    pre {{
      background: #f8fafc;
      color: #1e293b;
      border: 1px solid #cbd5e1;
      border-right: 4px solid #3b82f6;
      padding: 10px 14px;
      border-radius: 7px;
      overflow-x: auto;
      direction: ltr;
      text-align: left;
      font-size: 11px;
    }}
    pre code {{ background: transparent; color: inherit; padding: 0; }}

    .math-inline-html {{
      display: inline-block;
      font-family: 'Cambria Math', 'Times New Roman', serif;
      font-weight: 700;
      color: #1e3a8a;
      background: #eff6ff;
      padding: 0 4px;
      border-radius: 4px;
      unicode-bidi: isolate;
    }}

    .chk-item {{ list-style: none; margin-right: -18px; }}
    .chk-box {{ font-size: 13px; color: #1e3a8a; margin-left: 4px; font-weight: 700; }}
    .chk-box.chk-done {{ color: #16a34a; }}

    /* Executive Architectural Visual Diagrams v2 (100% Offline & Print-Safe) */
    .arch-diagram {{
      margin: 16px 0;
      padding: 14px 16px;
      background: #ffffff;
      border: 1.5px solid #cbd5e1;
      border-radius: 12px;
      box-shadow: 0 3px 12px rgba(30, 58, 138, 0.05);
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    .arch-v2-head {{
      display: flex;
      align-items: center;
      gap: 10px;
      padding-bottom: 10px;
      margin-bottom: 12px;
      border-bottom: 1.5px solid #e2e8f0;
    }}
    .arch-v2-badge {{
      background: #1e3a8a;
      color: #ffffff;
      font-size: 10.5px;
      font-weight: 800;
      padding: 3px 10px;
      border-radius: 6px;
      white-space: nowrap;
    }}
    .arch-v2-title {{
      font-size: 12.5px;
      font-weight: 800;
      color: #1e293b;
    }}

    /* Diagram 1: Hybrid Architecture Canvas */
    .hd-canvas {{
      background: radial-gradient(#e2e8f0 0.8px, #f8fafc 0.8px);
      background-size: 16px 16px;
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      padding: 14px;
    }}
    .hd-lanes {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
    }}
    .hd-lane {{
      background: #ffffff;
      border: 1.5px solid #cbd5e1;
      border-radius: 10px;
      padding: 10px 12px;
    }}
    .hd-lane-blue {{ border-top: 4px solid #1e40af; }}
    .hd-lane-teal {{ border-top: 4px solid #0f766e; }}
    .hd-lane-cap {{
      display: flex;
      align-items: center;
      gap: 7px;
      font-size: 11.5px;
      font-weight: 800;
      color: #0f172a;
      margin-bottom: 9px;
    }}
    .hd-dot {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; }}
    .hd-dot-blue {{ background: #1e40af; }}
    .hd-dot-teal {{ background: #0f766e; }}
    .hd-lane-flow {{
      display: flex;
      align-items: center;
      gap: 6px;
    }}
    .hd-node {{
      flex: 1;
      background: #f8fafc;
      border: 1px solid #94a3b8;
      border-radius: 8px;
      padding: 8px 9px;
      text-align: center;
    }}
    .hd-node-title {{ font-size: 11px; font-weight: 800; color: #0f172a; }}
    .hd-node-route {{
      font-family: 'Cascadia Code', Consolas, monospace;
      font-size: 9.2px;
      color: #1e40af;
      margin-top: 2px;
      direction: ltr;
      unicode-bidi: embed;
    }}
    .hd-node-sub {{ font-size: 9.2px; color: #475569; margin-top: 3px; line-height: 1.35; }}
    .v-arrow-h, .v-arrow-d {{ flex-shrink: 0; display: block; }}
    .hd-tag-row {{ text-align: center; margin-top: 8px; }}
    .hd-code-tag {{
      font-family: 'Cascadia Code', Consolas, monospace;
      font-size: 9.5px;
      font-weight: 700;
      padding: 2px 9px;
      border-radius: 5px;
      direction: ltr;
      display: inline-block;
    }}
    .hd-tag-blue {{ background: #eff6ff; color: #1e3a8a; border: 1px solid #bfdbfe; }}
    .hd-tag-teal {{ background: #f0fdfa; color: #115e59; border: 1px solid #99f6e4; }}

    .hd-merge-svg-wrap {{ position: relative; text-align: center; margin: 2px 0; }}
    .hd-merge-caption {{
      font-size: 10px;
      font-weight: 800;
      color: #1e3a8a;
      margin-top: -6px;
      margin-bottom: 4px;
    }}
    .hd-db-hub {{
      max-width: 560px;
      margin: 0 auto;
      background: #eff6ff;
      border: 2px solid #1e3a8a;
      border-radius: 10px;
      padding: 9px 16px;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      font-size: 11.5px;
      color: #1e3a8a;
    }}
    .hd-center-arrow {{ display: flex; justify-content: center; margin: 4px 0; }}
    .hd-downstream {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 4px;
    }}
    .hd-ds-node {{
      flex: 1;
      background: #ffffff;
      border: 1.5px solid #94a3b8;
      border-radius: 9px;
      padding: 9px 10px;
      text-align: center;
    }}
    .hd-ds-archive {{ border-color: #1e40af; background: #eff6ff; }}
    .hd-ds-models {{ border-color: #0f766e; background: #ffffff; }}
    .hd-ds-part2 {{ border: 1.5px dashed #d97706; background: #fffbeb; }}
    .hd-ds-omr {{ border-color: #15803d; background: #f0fdf4; }}
    .hd-ds-middle {{ flex: 1.35; display: flex; flex-direction: column; gap: 8px; }}
    .hd-fork-svg, .hd-join-svg {{ flex-shrink: 0; display: flex; align-items: center; }}

    /* Diagram 2: Structured ER v2 */
    .er-v2-top {{
      display: grid;
      grid-template-columns: 1fr auto 1fr;
      align-items: center;
      gap: 10px;
    }}
    .er-conn-h {{
      text-align: center;
      font-size: 10px;
      font-weight: 800;
      color: #1e40af;
      padding: 0 4px;
    }}
    .er-conn-h small {{ display: block; color: #475569; font-size: 9px; }}
    .er-conn-v {{
      text-align: center;
      font-size: 10.5px;
      font-weight: 800;
      color: #1e3a8a;
      margin: 7px 0;
    }}
    .er-v2-bottom {{
      display: grid;
      grid-template-columns: 1.15fr auto 0.9fr auto 1.15fr auto 0.95fr;
      align-items: stretch;
      gap: 5px;
    }}
    .er-mini-arrow {{
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      font-size: 14px;
      font-weight: 900;
      color: #1e40af;
    }}
    .er-mini-arrow span {{ font-size: 8.5px; color: #475569; font-weight: 700; }}
    .er-card {{
      background: #ffffff;
      border: 1.5px solid #cbd5e1;
      border-radius: 8px;
      overflow: hidden;
      font-size: 9.4px;
    }}
    .er-card-blue {{ border-top: 3px solid #1e40af; }}
    .er-card-teal {{ border-top: 3px solid #0f766e; }}
    .er-card-green {{ border-top: 3px solid #15803d; }}
    .er-card-amber {{ border-top: 3px solid #b45309; }}
    .er-card-h {{
      background: #f1f5f9;
      padding: 5px 8px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid #cbd5e1;
      font-weight: 800;
      color: #0f172a;
      direction: ltr;
      font-size: 9.5px;
    }}
    .er-card-h em {{
      font-style: normal;
      font-size: 8.2px;
      padding: 1px 6px;
      border-radius: 4px;
      font-family: var(--font-main);
      direction: rtl;
    }}
    .er-chip-new {{ background: #ccfbf1; color: #115e59; }}
    .er-chip-mod {{ background: #dbeafe; color: #1e3a8a; }}
    .er-chip-ok {{ background: #dcfce7; color: #166534; }}
    .er-chip-amber {{ background: #fef3c7; color: #92400e; }}
    .er-card-b {{ padding: 6px 8px; line-height: 1.5; }}
    .er-card-b > div {{ border-bottom: 1px dashed #e2e8f0; padding: 2px 0; }}
    .er-card-b > div:last-child {{ border-bottom: none; }}
    .er-k {{ font-size: 8px; color: #475569; background: #e2e8f0; padding: 0 3px; border-radius: 3px; }}
    .er-k-new {{ font-size: 8px; color: #ffffff; background: #0f766e; padding: 0 4px; border-radius: 3px; }}
    .er-k-mod {{ font-size: 8px; color: #ffffff; background: #b45309; padding: 0 4px; border-radius: 3px; }}
    .er-row-new {{ color: #0f766e; }}
    .er-row-mod {{ color: #92400e; }}

    /* Diagram 3: Sequence Flow v2 */
    .seq-v2-actors {{
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      gap: 6px;
      margin-bottom: 10px;
    }}
    .sq-act {{
      background: #eff6ff;
      border: 1px solid #93c5fd;
      border-radius: 7px;
      padding: 5px 6px;
      text-align: center;
      font-size: 10px;
      font-weight: 800;
      color: #1e3a8a;
    }}
    .seq-v2-row {{
      display: flex;
      align-items: flex-start;
      gap: 10px;
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-right: 4px solid #1e40af;
      border-radius: 8px;
      padding: 8px 12px;
      margin-bottom: 7px;
    }}
    .sq-row-loop {{ background: #fffbeb; border-color: #fde68a; border-right-color: #d97706; }}
    .sq-row-atomic {{ background: #f0fdf4; border-color: #bbf7d0; border-right-color: #15803d; }}
    .sq-row-final {{ background: #eff6ff; border-color: #bfdbfe; border-right-color: #1e3a8a; }}
    .sq-step-badge {{
      width: 24px;
      height: 24px;
      border-radius: 50%;
      background: #1e40af;
      color: #ffffff;
      font-weight: 800;
      font-size: 11.5px;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      margin-top: 2px;
    }}
    .sq-b-amber {{ background: #d97706; }}
    .sq-b-green {{ background: #15803d; }}
    .sq-b-navy {{ background: #1e3a8a; }}
    .sq-route {{ font-size: 10.8px; color: #0f172a; margin-bottom: 2px; }}
    .sq-txt {{ font-size: 10.2px; color: #334155; }}
    .sq-pill {{
      font-size: 9px;
      font-weight: 700;
      padding: 1px 7px;
      border-radius: 4px;
      margin-right: 6px;
    }}
    .sq-pill-amber {{ background: #fef3c7; color: #92400e; }}
    .sq-pill-green {{ background: #15803d; color: #ffffff; }}
    .sq-pill-navy {{ background: #1e3a8a; color: #ffffff; }}

    /* Diagram 4: State Lifecycle v2 */
    .st-v2-row {{
      display: grid;
      grid-template-columns: 1fr auto 1fr;
      align-items: center;
      gap: 8px;
    }}
    .st-v2-node {{
      background: #ffffff;
      border: 1.5px solid #cbd5e1;
      border-radius: 9px;
      padding: 8px 12px;
    }}
    .st-n-blue {{ border-right: 4px solid #1e40af; }}
    .st-n-red {{ border-right: 4px solid #dc2626; background: #fef2f2; }}
    .st-n-teal {{ border-right: 4px solid #0f766e; }}
    .st-n-amber {{ border-right: 4px solid #d97706; background: #fffbeb; }}
    .st-n-navy {{ border-right: 4px solid #1e3a8a; background: #eff6ff; }}
    .st-n-green {{ border-right: 4px solid #15803d; background: #f0fdf4; }}
    .st-n-code {{
      font-family: 'Cascadia Code', Consolas, monospace;
      font-size: 9px;
      color: #64748b;
      direction: ltr;
      text-align: right;
    }}
    .st-n-title {{ font-size: 11px; font-weight: 800; color: #0f172a; }}
    .st-n-desc {{ font-size: 9.8px; color: #475569; margin-top: 2px; }}
    .st-v2-bi {{
      text-align: center;
      font-size: 9.2px;
      font-weight: 800;
      color: #475569;
      display: flex;
      flex-direction: column;
      gap: 2px;
      padding: 0 4px;
    }}
    .st-v2-down {{
      text-align: center;
      font-size: 10.2px;
      font-weight: 800;
      color: #1e40af;
      margin: 6px 0;
    }}

    /* Diagram 5: 7-Stage Pipeline v2 */
    .pipe-v2 {{
      display: grid;
      grid-template-columns: repeat(7, 1fr);
      gap: 7px;
    }}
    .pv-item {{
      background: #f8fafc;
      border: 1px solid #bfdbfe;
      border-top: 3px solid #1e40af;
      border-radius: 8px;
      padding: 8px 6px;
      text-align: center;
    }}
    .pv-num {{
      width: 22px;
      height: 22px;
      margin: 0 auto 5px;
      border-radius: 50%;
      background: #1e40af;
      color: #ffffff;
      font-size: 11px;
      font-weight: 800;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .pv-item strong {{ display: block; font-size: 9.8px; color: #0f172a; margin-bottom: 3px; }}
    .pv-item small {{ display: block; font-size: 8.8px; color: #475569; line-height: 1.35; }}
    .pv-last {{ border-color: #86efac; border-top-color: #15803d; background: #f0fdf4; }}
    .pv-last .pv-num {{ background: #15803d; }}

    /* Real Rendered Mermaid Diagrams */
    .mermaid-figure {{
      max-width: 100% !important;
      padding: 12px 14px !important;
      background: #ffffff !important;
      border: 1.5px solid #cbd5e1 !important;
    }}
    .mermaid-fig-title {{
      font-size: 12px;
      font-weight: 800;
      color: #1e3a8a;
      background: #eff6ff;
      border: 1px solid #bfdbfe;
      padding: 5px 12px;
      border-radius: 6px;
      margin-bottom: 10px;
      text-align: center;
    }}
    .mermaid-figure img.mermaid-img {{
      max-width: 100% !important;
      max-height: none !important;
      width: auto !important;
      height: auto !important;
      border: none !important;
    }}
    .mermaid-figure.mmd-tall img.mermaid-img {{
      max-height: 760px !important;
    }}

    /* Reference Images & Figures */
    .ref-figure {{
      margin: 14px auto;
      padding: 12px;
      background: #f8fafc;
      border: 1.5px solid #cbd5e1;
      border-radius: 10px;
      text-align: center;
      max-width: 860px;
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    .ref-figure img {{
      max-width: 100%;
      max-height: 360px;
      height: auto;
      border-radius: 6px;
      border: 1px solid #e2e8f0;
      background: #ffffff;
      display: block;
      margin: 0 auto;
    }}
    .ref-figure figcaption {{
      margin-top: 9px;
      font-size: 11px;
      font-weight: 700;
      color: #1e3a8a;
      background: #eff6ff;
      border: 1px solid #bfdbfe;
      padding: 4px 12px;
      border-radius: 6px;
      display: inline-block;
    }}

    /* Native Responsive Quran Editor Prototype */
    .qm-card {{
      background: #ffffff;
      border: 1.5px solid #cbd5e1;
      border-radius: 12px;
      overflow: hidden;
      text-align: right;
    }}
    .qm-header {{
      background: linear-gradient(90deg, #0f766e 0%, #14532d 100%);
      color: #ffffff;
      padding: 10px 16px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }}
    .qm-title {{ font-size: 13px; font-weight: 800; }}
    .qm-offline-badge {{
      background: #16a34a;
      color: #ffffff;
      font-size: 10.5px;
      font-weight: 700;
      padding: 3px 10px;
      border-radius: 999px;
      white-space: nowrap;
    }}
    .qm-body {{ padding: 14px 16px; }}
    .qm-filters {{
      display: grid;
      grid-template-columns: 1.1fr 1.6fr 0.7fr 0.7fr 2fr;
      gap: 10px;
      margin-bottom: 14px;
    }}
    .qm-label {{ font-size: 10.5px; font-weight: 700; color: #334155; margin-bottom: 4px; }}
    .qm-input {{
      background: #f8fafc;
      border: 1px solid #94a3b8;
      border-radius: 7px;
      padding: 6px 10px;
      font-size: 11.5px;
      font-weight: 700;
      color: #0f172a;
      display: flex;
      align-items: center;
      justify-content: space-between;
      min-height: 33px;
    }}
    .qm-center {{ justify-content: center; }}
    .qm-caret {{ color: #64748b; font-size: 10px; }}
    .qm-search-box {{ background: #eff6ff; border-color: #3b82f6; color: #1e40af; }}
    .qm-preview-box {{
      background: #fffdf7;
      border: 1.5px solid #d97706;
      border-radius: 10px;
      padding: 10px 14px;
      margin-bottom: 12px;
    }}
    .qm-preview-top {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 8px;
    }}
    .qm-preview-tag {{
      background: #fef3c7;
      color: #92400e;
      font-size: 10.5px;
      font-weight: 700;
      padding: 2px 9px;
      border-radius: 5px;
    }}
    .qm-preview-meta {{ font-size: 10.5px; font-weight: 700; color: #475569; }}
    .qm-verse-highlight {{
      background: #ecfdf5;
      border: 1.5px dashed #10b981;
      border-radius: 8px;
      padding: 12px 16px;
      text-align: center;
      font-family: 'Amiri', 'Traditional Arabic', serif;
      font-size: 25px;
      font-weight: 700;
      line-height: 1.9;
      color: #064e3b;
      margin-bottom: 6px;
    }}
    .qm-preview-note {{ text-align: center; font-size: 10.5px; font-weight: 700; color: #047857; }}
    .qm-options {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 8px;
      margin-bottom: 12px;
    }}
    .qm-opt {{
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      padding: 5px 8px;
      font-size: 10.5px;
      font-weight: 700;
      color: #334155;
      text-align: center;
    }}
    .qm-opt-on {{ background: #ecfdf5; border-color: #10b981; color: #065f46; }}
    .qm-footer {{
      border-top: 1px solid #e2e8f0;
      padding-top: 10px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
    }}
    .qm-actions {{ display: flex; gap: 8px; }}
    .qm-btn-primary {{ background: #14532d; color: #ffffff; padding: 6px 14px; border-radius: 7px; font-size: 11.5px; font-weight: 700; }}
    .qm-btn-secondary {{ background: #0f766e; color: #ffffff; padding: 6px 14px; border-radius: 7px; font-size: 11.5px; font-weight: 700; }}
    .qm-source {{ font-size: 10px; font-weight: 700; color: #475569; }}

    .doc-footer {{
      margin-top: 24px;
      padding-top: 10px;
      border-top: 1.5px solid var(--border);
      display: flex;
      justify-content: space-between;
      font-size: 10.5px;
      color: var(--muted);
    }}

    body.matrix-only #sec-cards {{ display: none !important; }}

    @media print {{
      body {{
        background: #ffffff !important;
        padding: 0 !important;
        margin: 0 !important;
        font-size: 9.2px;
        line-height: 1.38;
      }}
      .no-print {{ display: none !important; }}
      .document-shell {{
        max-width: 100% !important;
        width: 100% !important;
        border: none !important;
        box-shadow: none !important;
        padding: 0 !important;
        margin: 0 !important;
      }}
      .official-header {{
        padding: 6px 10px !important;
        margin-bottom: 6px !important;
        border-width: 1.2px !important;
        border-top-width: 3px !important;
      }}
      .official-emblem {{ height: 34px !important; margin-bottom: 2px !important; }}
      .inst-line-1 {{ font-size: 10.5px !important; }}
      .inst-line-2 {{ font-size: 9.2px !important; }}
      .inst-line-3 {{ font-size: 8.2px !important; }}
      .doc-main-title {{ font-size: 13.5px !important; }}
      .doc-sub-title {{ font-size: 9px !important; margin-top: 1px !important; }}
      .meta-box {{ font-size: 8.2px !important; line-height: 1.35 !important; padding: 4px 7px !important; }}
      .stats-table {{ margin-top: 5px !important; }}
      .stats-table td {{ padding: 3px 6px !important; }}
      .stats-table .val {{ font-size: 11px !important; }}
      .stats-table .lbl {{ font-size: 8.5px !important; }}

      .section-heading {{
        font-size: 11.5px !important;
        padding: 5px 10px !important;
        margin: 8px 0 6px !important;
      }}
      .sec-num {{ width: 18px !important; height: 18px !important; font-size: 10px !important; }}

      .page-break {{ page-break-before: always; break-before: page; }}
      tr, .ref-figure, .arch-diagram, .req-card-header {{ page-break-inside: avoid; break-inside: avoid; }}
      table {{ margin: 4px 0 8px !important; }}
      .master-table {{ font-size: 7.9px !important; line-height: 1.32 !important; }}
      .master-table th {{ font-size: 8.2px !important; padding: 4px 3px !important; }}
      .master-table td {{ padding: 3.5px 4px !important; }}
      .master-table code {{ font-size: 7.2px !important; padding: 0 2px !important; }}
      .req-link {{ font-size: 8.2px !important; }}
      .req-card {{ margin-bottom: 10px !important; }}
      .req-card-header {{ padding: 6px 12px !important; }}
      .req-card-header h3 {{ font-size: 11.5px !important; }}
      .req-card-body {{ padding: 8px 12px 10px !important; }}
      .req-card-body h4 {{ font-size: 10.2px !important; margin: 8px 0 3px !important; }}
      .req-card-body h5 {{ font-size: 9.5px !important; margin: 6px 0 3px !important; }}
      .arch-diagram {{ padding: 8px 10px !important; margin: 8px 0 !important; }}
      .ref-figure {{ padding: 6px !important; margin: 8px auto !important; }}
      .ref-figure img {{ max-height: 250px !important; }}
      .mermaid-figure img.mermaid-img {{ max-height: 165mm !important; max-width: 100% !important; }}
      .mermaid-figure.mmd-tall img.mermaid-img {{ max-height: 172mm !important; }}
      .doc-footer {{ margin-top: 10px !important; font-size: 8px !important; }}
      a {{ color: inherit; text-decoration: none; }}
    }}
  </style>
</head>
<body>

  <!-- Floating Controls (Hidden when printing) -->
  <div class="toolbar-bar no-print">
    <div class="toolbar-group">
      <button class="tb-btn" onclick="window.print()">🖨️ طباعة / حفظ PDF</button>
      <button id="toggleMatrixBtn" class="tb-btn secondary" onclick="toggleMatrixOnly()">📋 وضع الجدول وخطة التنفيذ فقط</button>
      <button id="toggleFontBtn" class="tb-btn secondary" onclick="toggleFont()">🔤 الخط: المراعي (التبديل إلى كايرو)</button>
    </div>
    <div class="toolbar-group">
      <a class="tb-nav-link" href="#sec-matrix">الجدول الشامل ({stats['total']})</a>
      <a class="tb-nav-link" href="#req-07">خطة الاستيراد الهجين (REQ-07)</a>
      <a class="tb-nav-link" href="#sec-cards">كل البطاقات</a>
      <a class="tb-nav-link" href="#sec-plan">خطة التنفيذ</a>
    </div>
  </div>

  <div class="document-shell">
    <header class="official-header">
      <table class="header-grid">
        <tr>
          <td style="width: 31%;">
            <div class="inst-line-1">الجمهورية اليمنية — وزارة التربية والتعليم</div>
            <div class="inst-line-2">اللجنة العليا للاختبارات — فريق هندسة النظم</div>
            <div class="inst-line-3">منظومة بنك الأسئلة وتوليد الاختبارات والتصحيح الآلي (OMR)</div>
          </td>
          <td style="width: 38%; text-align: center;">
            {eagle_html}
            <h1 class="doc-main-title">وثيقة متطلبات لجنة الاختبارات وخطة التنفيذ الهندسية</h1>
            <div class="doc-sub-title">تحليل الفجوة الفعلي من الكود • الجدول الموحّد • المعمارية الهجينة • النماذج التوضيحية • خطة المراحل</div>
          </td>
          <td style="width: 31%;">
            <div class="meta-box">
              <div><strong>رمز الوثيقة:</strong> REQ-OMR-2026-LIVE</div>
              <div><strong>الحالة:</strong> {html.escape(stats['status'])}</div>
              <div><strong>تاريخ التوليد:</strong> {now_stamp}</div>
              <div><strong>المصدر الموحّد:</strong> <code>exam_committee_requirements_and_plan.md</code></div>
            </div>
          </td>
        </tr>
      </table>

      <table class="stats-table">
        <tr>
          <td><span class="lbl">إجمالي المتطلبات الموثّقة:</span> <span class="val">{stats['total']}</span></td>
          <td><span class="lbl">أولوية حرجة (P0):</span> <span class="val">{stats['p0']}</span></td>
          <td><span class="lbl">أولوية مهمة (P1):</span> <span class="val">{stats['p1']}</span></td>
          <td><span class="lbl">متطلبات متقدمة (P2):</span> <span class="val">{stats['p2']}</span></td>
        </tr>
      </table>
    </header>

    <main>
      {body_html}
    </main>

    <footer class="doc-footer">
      <div>وثيقة رسمية مولّدة آلياً من المصدر الموحّد <code>plan/exam_committee_requirements_and_plan.md</code> — جميع الصور والمخططات والخطوط العربية (المراعي / كايرو) مدمجة للطباعة بدون إنترنت.</div>
      <div>تاريخ آخر تحديث ومزامنة: {now_stamp}</div>
    </footer>
  </div>

  <script>
    function toggleMatrixOnly() {{
      const isOnly = document.body.classList.toggle('matrix-only');
      const btn = document.getElementById('toggleMatrixBtn');
      btn.classList.toggle('active-toggle', isOnly);
      btn.textContent = isOnly ? '📄 إظهار الوثيقة الكاملة مع البطاقات والصور' : '📋 وضع الجدول وخطة التنفيذ فقط';
    }}
    function toggleFont() {{
      const isCairo = document.body.classList.toggle('font-cairo');
      const btn = document.getElementById('toggleFontBtn');
      btn.textContent = isCairo ? '🔤 الخط: كايرو (التبديل إلى المراعي)' : '🔤 الخط: المراعي (التبديل إلى كايرو)';
    }}
  </script>
</body>
</html>
"""

    HTML_PATH.write_text(full_html, encoding="utf-8")
    print(f"Generated {HTML_PATH} ({len(full_html):,} bytes) | Requirements: {stats['total']} (P0={stats['p0']}, P1={stats['p1']}, P2={stats['p2']}) | Diagrams rendered: {len(mermaid_blocks)}")


if __name__ == "__main__":
    build()
