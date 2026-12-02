#!/usr/bin/env python3
"""
Standalone generator for the Executive Supervisor Summary HTML:
  Reads (read-only): plan/exam_committee_requirements_and_plan.md
  Writes ONLY:       plan/exam_committee_requirements_summary.html

Does NOT touch the main Markdown or main HTML document in any way.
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
OUT_HTML_PATH = BASE_DIR / "exam_committee_requirements_summary.html"
EAGLE_PATH = PROJECT_ROOT / "frontend" / "public" / "yemen_eagle_official.png"
FONTS_DIR = PROJECT_ROOT / "frontend" / "src" / "assets" / "font"


def encode_file_data_uri(path: Path, explicit_mime: str | None = None) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    mime = explicit_mime or mimetypes.guess_type(str(path))[0] or "application/octet-stream"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def build_embedded_fonts_css() -> str:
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


def prettify_inline_math(text: str) -> str:
    def _clean(expr: str) -> str:
        s = expr.strip()
        s = s.replace(r"\sqrt[n]{x}", "ⁿ√x").replace(r"\sqrt{x}", "√x")
        s = s.replace(r"x^{2}", "x²").replace(r"\times", "×")
        s = re.sub(r"\\text\{([^{}]+)\}", r"\1", s)
        s = s.replace("{", "").replace("}", "")
        return f'<span class="math-inline" dir="ltr">{html.escape(s)}</span>'

    # Avoid transforming $...$ inside <code>...</code> tags
    parts = re.split(r"(<code>.*?</code>)", text, flags=re.DOTALL)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"\$([^$\n]+?)\$", lambda m: _clean(m.group(1)), parts[i])
    return "".join(parts)


def md_inline_to_html(text: str) -> str:
    rendered = markdown.markdown(text.strip(), extensions=["sane_lists"])
    # Strip outer <p>...</p> for clean table cell inline HTML
    rendered = re.sub(r"^<p>(.*)</p>$", r"\1", rendered.strip(), flags=re.DOTALL)
    rendered = prettify_inline_math(rendered)
    return rendered


def parse_master_table_rows(raw_md: str) -> list[dict[str, str]]:
    """
    Extracts rows from Section 1 Master Requirements Matrix in exam_committee_requirements_and_plan.md.
    Columns in MD:
      0: الرمز
      1: الأولوية
      2: المرحلة
      3: عنوان المتطلب
      4: النص الخام (طلب اللجنة)
      5..9: الشاشة / الوضع الحالي / نوع التغيير / نطاق التعديل / الحل المقترح
    """
    rows: list[dict[str, str]] = []
    sec1_start = raw_md.find("## القسم الأول:")
    sec2_start = raw_md.find("## القسم الثاني:")
    if sec1_start == -1:
        return rows
    section = raw_md[sec1_start : sec2_start if sec2_start != -1 else len(raw_md)]

    for line in section.splitlines():
        s = line.strip()
        if not s.startswith("|") or not s.endswith("|"):
            continue
        # Skip separator row |---|---|...
        if re.match(r"^\|[\s\-:|]+\|$", s):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 5:
            continue
        # Skip header row
        if "عنوان المتطلب" in cells[3] or "الرمز" in cells[0]:
            continue
        code = re.sub(r"\*+", "", cells[0]).strip()
        if not re.match(r"^REQ-\d+$", code):
            continue
        rows.append(
            {
                "code": code,
                "priority_raw": re.sub(r"\*+", "", cells[1]).strip(),
                "stage_raw": re.sub(r"\*+", "", cells[2]).strip(),
                "title_raw": cells[3].strip(),
                "request_raw": cells[4].strip(),
            }
        )
    return rows


def extract_batch_status(raw_md: str) -> str:
    m = re.search(r">\s*\*\*حالة الوثيقة:\*\*\s*(.+)", raw_md)
    return m.group(1).strip() if m else "مسودة حيّة"


def priority_class(priority_text: str) -> str:
    if "P0" in priority_text:
        return "prio-p0"
    if "P1" in priority_text:
        return "prio-p1"
    return "prio-p2"


def format_priority_label(priority_text: str) -> str:
    """Clean, non-redundant executive priority label for the supervisor."""
    txt = priority_text.strip()
    m = re.match(r"^(P[012])\s*[—-]\s*(.+)$", txt)
    if not m:
        return html.escape(txt)
    code, desc = m.group(1), m.group(2).strip()
    if desc in ("حرج", "مهم"):
        return f"{html.escape(desc)} ({code})"
    if desc == "مهم جداً":
        return f"مهم جداً ({code})"
    if desc.startswith("حرج وعاجل"):
        sub = desc.replace("حرج وعاجل", "").strip()
        return f'حرج وعاجل ({code})' + (f'<br><span class="prio-sub">{html.escape(sub)}</span>' if sub else "")
    paren_m = re.match(r"^(حرج|مهم)\s*\((.+)\)$", desc)
    if paren_m:
        base, sub = paren_m.group(1), paren_m.group(2)
        return f'{html.escape(base)} ({code})<br><span class="prio-sub">({html.escape(sub)})</span>'
    return f'{html.escape(desc)} ({code})'


def stage_class(stage_text: str) -> str:
    if "1" in stage_text:
        return "stage-1"
    if "2" in stage_text:
        return "stage-2"
    if "3" in stage_text:
        return "stage-3"
    return "stage-4"


def build() -> None:
    raw_md = MD_PATH.read_text(encoding="utf-8")
    rows = parse_master_table_rows(raw_md)
    batch_status = extract_batch_status(raw_md)

    total = len(rows)
    p0_count = sum(1 for r in rows if "P0" in r["priority_raw"])
    p1_count = sum(1 for r in rows if "P1" in r["priority_raw"])
    p2_count = sum(1 for r in rows if "P2" in r["priority_raw"])

    eagle_uri = encode_file_data_uri(EAGLE_PATH)
    eagle_html = (
        f'<img src="{eagle_uri}" alt="الشعار الرسمي" class="official-emblem" />'
        if eagle_uri
        else ""
    )
    embedded_fonts_css = build_embedded_fonts_css()
    now_date = datetime.now().strftime("%Y-%m-%d")
    now_stamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    table_rows_html: list[str] = []
    for idx, r in enumerate(rows, start=1):
        p_cls = priority_class(r["priority_raw"])
        s_cls = stage_class(r["stage_raw"])
        prio_html = format_priority_label(r["priority_raw"])
        stage_html = html.escape(r["stage_raw"])
        title_html = md_inline_to_html(r["title_raw"])
        req_html = md_inline_to_html(r["request_raw"])

        table_rows_html.append(
            f"""        <tr>
          <td class="col-num">{idx}</td>
          <td class="col-prio"><span class="prio-txt {p_cls}">{prio_html}</span></td>
          <td class="col-stage"><span class="stage-txt {s_cls}">{stage_html}</span></td>
          <td class="col-title">{title_html}</td>
          <td class="col-req">{req_html}</td>
          <td class="col-notes" contenteditable="true" spellcheck="false"></td>
        </tr>"""
        )

    rows_joined = "\n".join(table_rows_html)

    full_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ملخص متطلبات لجنة الاختبارات — نسخة المشرف</title>
  <style>
    {embedded_fonts_css}

    :root {{
      --font-main: 'Almarai', 'Cairo', 'Segoe UI', Tahoma, Arial, sans-serif;
      --primary: #1e3a8a;
      --primary-tint: #eff6ff;
      --header-bg: #dbeafe;
      --ink: #0f172a;
      --text: #1e293b;
      --muted: #475569;
      --border: #cbd5e1;
      --border-strong: #94a3b8;
      --surface: #f8fafc;
    }}

    body.font-cairo {{
      --font-main: 'Cairo', 'Almarai', 'Segoe UI', Tahoma, Arial, sans-serif;
    }}

    @page {{
      size: A4 portrait;
      margin: 8mm 7mm 10mm 7mm;
      @top-left {{ content: ""; }}
      @top-center {{ content: ""; }}
      @top-right {{ content: ""; }}
      @bottom-left {{
        content: "صفحة " counter(page) " من " counter(pages);
        font-family: 'Almarai', 'Cairo', Arial, sans-serif;
        font-size: 8.5px;
        color: #475569;
      }}
      @bottom-center {{ content: ""; }}
      @bottom-right {{
        content: "ملخص متطلبات لجنة الاختبارات (نسخة العرض والاعتماد للمشرف) — نظام بنك الأسئلة والتصحيح الآلي (OMR)";
        font-family: 'Almarai', 'Cairo', Arial, sans-serif;
        font-size: 8.5px;
        color: #475569;
      }}
    }}

    * {{ box-sizing: border-box; }}

    html, body {{
      margin: 0;
      padding: 0;
      direction: rtl;
      font-family: var(--font-main);
      color: var(--text);
      background: #e2e8f0;
      font-size: 12.5px;
      line-height: 1.65;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }}

    /* ── Floating Action Toolbar (hidden on print) ── */
    .toolbar {{
      position: sticky;
      top: 0;
      z-index: 100;
      background: #ffffff;
      border-bottom: 1.5px solid var(--border);
      padding: 9px 18px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
    }}
    .toolbar-title {{
      font-weight: 800;
      font-size: 13.5px;
      color: var(--primary);
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .toolbar-note {{
      font-size: 11px;
      font-weight: 400;
      color: var(--muted);
    }}
    .toolbar-actions {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }}
    .btn {{
      font-family: var(--font-main);
      font-size: 12px;
      font-weight: 700;
      padding: 6px 13px;
      border-radius: 6px;
      border: 1px solid var(--border-strong);
      background: #ffffff;
      color: var(--ink);
      cursor: pointer;
      transition: background 0.15s ease;
    }}
    .btn:hover {{ background: var(--primary-tint); border-color: var(--primary); }}
    .btn-primary {{
      background: var(--primary);
      color: #ffffff;
      border-color: var(--primary);
    }}
    .btn-primary:hover {{ background: #1d4ed8; }}

    /* ── Page Container ── */
    .sheet {{
      max-width: 210mm;
      margin: 16px auto 28px auto;
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 12mm 10mm 12mm 10mm;
      box-shadow: 0 8px 28px rgba(15, 23, 42, 0.08);
    }}

    /* ── Official Ministry Header ── */
    .doc-header {{
      display: grid;
      grid-template-columns: 1fr auto 1fr;
      align-items: center;
      gap: 12px;
      padding-bottom: 10px;
      margin-bottom: 10px;
      border-bottom: 2px solid var(--primary);
    }}
    .header-right {{
      text-align: right;
      font-size: 11px;
      line-height: 1.65;
      color: var(--ink);
    }}
    .header-right .ministry {{
      font-weight: 800;
      font-size: 12px;
      color: var(--primary);
    }}
    .header-center {{
      text-align: center;
    }}
    .official-emblem {{
      height: 54px;
      width: auto;
      display: block;
      margin: 0 auto 4px auto;
    }}
    .doc-title {{
      margin: 0;
      font-size: 16px;
      font-weight: 800;
      color: var(--primary);
      line-height: 1.35;
    }}
    .doc-subtitle {{
      margin: 2px 0 0 0;
      font-size: 11px;
      font-weight: 700;
      color: var(--muted);
    }}
    .header-left {{
      text-align: left;
      font-size: 10.5px;
      color: var(--muted);
      line-height: 1.7;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 5px;
      padding: 6px 9px;
      justify-self: end;
    }}
    .header-left strong {{ color: var(--ink); }}

    /* ── Compact Neutral Summary Strip ── */
    .stats-table {{
      width: 100%;
      border-collapse: collapse;
      margin: 0 0 11px 0;
      table-layout: fixed;
    }}
    .stats-table td {{
      border: 1px solid var(--border);
      background: var(--surface);
      padding: 5px 8px;
      text-align: center;
    }}
    .stat-num {{
      display: inline-block;
      font-size: 14px;
      font-weight: 800;
      color: var(--primary);
      margin-left: 5px;
    }}
    .stat-lbl {{
      font-size: 11px;
      font-weight: 700;
      color: var(--muted);
    }}

    /* ── Summary Table ── */
    .summary-table {{
      width: 100%;
      border-collapse: collapse;
      table-layout: fixed;
      font-size: 11.2px;
      line-height: 1.55;
    }}
    .summary-table thead {{
      display: table-header-group;
    }}
    .summary-table th {{
      background: var(--header-bg);
      color: var(--primary);
      font-weight: 800;
      font-size: 11.2px;
      text-align: right;
      padding: 7px 6px;
      border: 1px solid var(--border-strong);
      vertical-align: middle;
    }}
    .summary-table th.th-center {{
      text-align: center;
    }}
    .summary-table td {{
      padding: 7px 6px;
      border: 1px solid var(--border);
      vertical-align: top;
      word-wrap: break-word;
      overflow-wrap: break-word;
    }}
    .summary-table tbody tr:nth-child(even) td {{
      background: #f8fafc;
    }}
    .summary-table tbody tr {{
      page-break-inside: avoid;
      break-inside: avoid;
    }}

    /* Column Widths */
    col.w-num   {{ width: 4.5%; }}
    col.w-prio  {{ width: 11.5%; }}
    col.w-stage {{ width: 8.5%; }}
    col.w-title {{ width: 21.5%; }}
    col.w-req   {{ width: 35%; }}
    col.w-notes {{ width: 19%; }}

    .col-num {{
      text-align: center;
      font-weight: 800;
      color: var(--primary);
    }}
    .col-prio, .col-stage {{
      text-align: center;
    }}
    .col-title {{
      font-weight: 800;
      color: var(--ink);
    }}
    .col-req {{
      color: var(--text);
    }}
    .col-req strong {{
      color: var(--ink);
    }}
    .col-notes {{
      background: #ffffff !important;
      min-height: 32px;
    }}
    .col-notes:focus {{
      outline: 1.5px dashed var(--primary);
      background: #eff6ff !important;
    }}

    /* Plain colored bold text (NO boxes/pills) */
    .prio-txt {{
      font-weight: 800;
      font-size: 10.6px;
      line-height: 1.35;
      display: inline-block;
    }}
    .prio-sub {{
      font-weight: 700;
      font-size: 9.4px;
      opacity: 0.92;
    }}
    .prio-p0 {{ color: #b91c1c; }}
    .prio-p1 {{ color: #b45309; }}
    .prio-p2 {{ color: #0369a1; }}

    .stage-txt {{
      font-weight: 800;
      font-size: 10.6px;
      white-space: nowrap;
    }}
    .stage-1 {{ color: #1e3a8a; }}
    .stage-2 {{ color: #0f766e; }}
    .stage-3 {{ color: #6d28d9; }}
    .stage-4 {{ color: #475569; }}

    code {{
      font-family: 'Courier New', monospace;
      font-size: 10px;
      background: #f1f5f9;
      padding: 0 3px;
      border-radius: 3px;
      direction: ltr;
      unicode-bidi: embed;
    }}
    .math-inline {{
      font-family: 'Times New Roman', serif;
      font-weight: 700;
      padding: 0 2px;
    }}

    /* ── Print Styles ── */
    @media print {{
      html, body {{
        background: #ffffff !important;
        font-size: 10.5px;
      }}
      .toolbar {{ display: none !important; }}
      .sheet {{
        max-width: none !important;
        width: 100% !important;
        margin: 0 !important;
        padding: 0 !important;
        border: none !important;
        border-radius: 0 !important;
        box-shadow: none !important;
      }}
      .doc-header {{
        padding-bottom: 6px;
        margin-bottom: 7px;
      }}
      .official-emblem {{ height: 42px; }}
      .doc-title {{ font-size: 14px; }}
      .stats-table {{ margin-bottom: 7px; }}
      .stats-table td {{ padding: 3px 6px; }}
      .stat-num {{ font-size: 12px; }}
      .stat-lbl {{ font-size: 9.8px; }}
      .summary-table {{
        font-size: 9.8px;
        line-height: 1.48;
      }}
      .summary-table th {{
        font-size: 10px;
        padding: 5px 5px;
      }}
      .summary-table td {{
        padding: 5px 5px;
      }}
      .prio-txt, .stage-txt {{ font-size: 9.3px; }}
      .prio-sub {{ font-size: 8.3px; }}
      .col-notes {{ outline: none !important; }}
    }}
  </style>
</head>
<body>

  <div class="toolbar">
    <div class="toolbar-title">
      <span>ملخص متطلبات لجنة الاختبارات — نسخة المشرف</span>
      <span class="toolbar-note">(يمكنك الكتابة داخل عمود «ملاحظات المشرف» قبل الطباعة أو تركه فارغاً للكتابة بالقلم)</span>
    </div>
    <div class="toolbar-actions">
      <button class="btn" id="fontToggleBtn" type="button" onclick="toggleFont()">الخط: المراعي (التبديل لكايرو)</button>
      <button class="btn btn-primary" type="button" onclick="window.print()">طباعة / حفظ PDF للمشرف</button>
    </div>
  </div>

  <main class="sheet">
    <header class="doc-header">
      <div class="header-right">
        <div class="ministry">الجمهورية اليمنية — وزارة التربية والتعليم</div>
        <div>اللجنة العليا للاختبارات — فريق هندسة النظم</div>
        <div>نظام بنك الأسئلة وتوليد الاختبارات والتصحيح الآلي (OMR)</div>
      </div>

      <div class="header-center">
        {eagle_html}
        <h1 class="doc-title">ملخص متطلبات لجنة الاختبارات</h1>
        <p class="doc-subtitle">نسخة مختصرة للعرض والمراجعة وإبداء الملاحظات</p>
      </div>

      <div class="header-left">
        <div><strong>الحالة:</strong> {html.escape(batch_status)}</div>
        <div><strong>تاريخ الإصدار:</strong> {now_date}</div>
        <div><strong>إجمالي المتطلبات:</strong> {total} متطلباً</div>
      </div>
    </header>

    <table class="stats-table" aria-label="ملخص الأعداد">
      <tr>
        <td><span class="stat-num">{total}</span><span class="stat-lbl">إجمالي المتطلبات</span></td>
        <td><span class="stat-num" style="color:#b91c1c">{p0_count}</span><span class="stat-lbl">أولوية حرجة (P0)</span></td>
        <td><span class="stat-num" style="color:#b45309">{p1_count}</span><span class="stat-lbl">أولوية مهمة (P1)</span></td>
        <td><span class="stat-num" style="color:#0369a1">{p2_count}</span><span class="stat-lbl">متطلبات متقدمة (P2)</span></td>
      </tr>
    </table>

    <table class="summary-table">
      <colgroup>
        <col class="w-num" />
        <col class="w-prio" />
        <col class="w-stage" />
        <col class="w-title" />
        <col class="w-req" />
        <col class="w-notes" />
      </colgroup>
      <thead>
        <tr>
          <th class="th-center">م</th>
          <th class="th-center">الأولوية</th>
          <th class="th-center">المرحلة</th>
          <th>عنوان المتطلب</th>
          <th>المطلوب (طلب اللجنة)</th>
          <th class="th-center">ملاحظات المشرف</th>
        </tr>
      </thead>
      <tbody>
{rows_joined}
      </tbody>
    </table>
  </main>

  <script>
    function toggleFont() {{
      const isCairo = document.body.classList.toggle('font-cairo');
      const btn = document.getElementById('fontToggleBtn');
      if (btn) {{
        btn.textContent = isCairo ? 'الخط: كايرو (التبديل للمراعي)' : 'الخط: المراعي (التبديل لكايرو)';
      }}
    }}
  </script>
</body>
</html>
"""

    OUT_HTML_PATH.write_text(full_html, encoding="utf-8")
    print(
        f"Generated {OUT_HTML_PATH} ({OUT_HTML_PATH.stat().st_size:,} bytes) | "
        f"Requirements: {total} (P0={p0_count}, P1={p1_count}, P2={p2_count}) | "
        f"Generated at {now_stamp}"
    )


if __name__ == "__main__":
    build()
