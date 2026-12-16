# -*- coding: utf-8 -*-
import base64
import os
import re
import subprocess
import tempfile
import markdown

HANDOVER_DIR = "/home/mahdi/Desktop/QA_Handover_QuestionBank_2026-12-15"
SCENARIOS_MD_DIR = os.path.join(HANDOVER_DIR, "02_شرح_الشاشات_والسيناريوهات")
SCENARIOS_PDF_DIR = os.path.join(HANDOVER_DIR, "02_شرح_الشاشات_والسيناريوهات_PDF")
DOCS_DIR = os.path.join(HANDOVER_DIR, "03_خطة_الاختبار_ووثيقة_المتطلبات")
LOGO_PATH = "/home/mahdi/Downloads/06_Media_Files/logo opensot orginal.png"

os.makedirs(SCENARIOS_PDF_DIR, exist_ok=True)

logo_data_uri = ""
if os.path.exists(LOGO_PATH):
    with open(LOGO_PATH, "rb") as img_f:
        logo_b64 = base64.b64encode(img_f.read()).decode("ascii")
        logo_data_uri = f"data:image/png;base64,{logo_b64}"

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');

@page {
    size: A4 portrait;
    margin: 12mm 11mm 12mm 11mm;
}

* {
    box-sizing: border-box;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
}

body {
    font-family: 'Cairo', 'Segoe UI', Tahoma, Arial, sans-serif;
    direction: rtl;
    text-align: right;
    color: #111827;
    background: #ffffff;
    font-size: 10.5px;
    line-height: 1.55;
    margin: 0;
    padding: 0;
}

.official-header {
    border: 1.5px solid #334155;
    border-radius: 4px;
    padding: 10px 14px;
    margin-bottom: 14px;
    background: #ffffff;
}

.header-table {
    width: 100%;
    border-collapse: collapse;
    border: none;
}

.header-table td {
    border: none !important;
    padding: 2px 4px;
    vertical-align: middle;
}

.inst-1 { font-size: 12.5px; font-weight: 800; color: #000000; }
.inst-2 { font-size: 10.5px; font-weight: 700; color: #1f2937; }
.inst-3 { font-size: 9px; font-weight: 600; color: #4b5563; }

.doc-title { font-size: 13.5px; font-weight: 800; color: #1e3a8a; text-align: center; margin-top: 2px; }
.doc-sub { font-size: 10px; font-weight: 700; color: #334155; text-align: center; }

.doc-meta {
    font-size: 8.5px;
    line-height: 1.45;
    direction: ltr;
    text-align: left;
    color: #334155;
}

h1 {
    font-size: 16px;
    font-weight: 800;
    color: #1e3a8a;
    border-bottom: 2px solid #1e3a8a;
    padding-bottom: 5px;
    margin: 14px 0 10px 0;
    page-break-after: avoid;
}

h2 {
    font-size: 13px;
    font-weight: 800;
    color: #1e3a8a;
    background: #f1f5f9;
    border-right: 4px solid #1e3a8a;
    padding: 5px 10px;
    margin: 14px 0 8px 0;
    page-break-after: avoid;
}

h3 {
    font-size: 11.5px;
    font-weight: 700;
    color: #0f172a;
    margin: 10px 0 5px 0;
    page-break-after: avoid;
}

h4 {
    font-size: 10.5px;
    font-weight: 700;
    color: #1e40af;
    margin: 8px 0 4px 0;
    page-break-after: avoid;
}

p {
    margin: 4px 0 7px 0;
}

ul, ol {
    margin: 4px 0 8px 0;
    padding-right: 18px;
}

li {
    margin-bottom: 3px;
}

hr {
    border: none;
    border-top: 1px solid #cbd5e1;
    margin: 10px 0;
}

blockquote {
    margin: 8px 0;
    padding: 7px 12px;
    background: #f8fafc;
    border-right: 3.5px solid #2563eb;
    border-top: 1px solid #e2e8f0;
    border-bottom: 1px solid #e2e8f0;
    border-left: 1px solid #e2e8f0;
    border-radius: 3px;
    color: #1e293b;
}

code {
    font-family: Consolas, ui-monospace, monospace;
    font-size: 9px;
    background: #f1f5f9;
    color: #0f172a;
    padding: 1px 4px;
    border-radius: 3px;
    border: 1px solid #e2e8f0;
    direction: ltr;
    unicode-bidi: embed;
}

pre {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 4px;
    padding: 8px 10px;
    overflow-x: auto;
    direction: ltr;
    text-align: left;
    font-size: 8.8px;
    page-break-inside: avoid;
}

pre code {
    background: transparent;
    border: none;
    padding: 0;
}

table {
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px 0;
    font-size: 9.2px;
    border: 1px solid #334155;
    background: #ffffff;
}

thead {
    display: table-header-group;
}

tr {
    page-break-inside: avoid;
}

th {
    background: #f1f5f9;
    color: #000000;
    font-weight: 800;
    padding: 5px 6px;
    border: 1px solid #475569;
    text-align: right;
}

td {
    padding: 4.5px 6px;
    border: 1px solid #64748b;
    vertical-align: top;
    color: #111827;
}

tbody tr:nth-child(even) {
    background: #fafbfc;
}

.chapter-break {
    page-break-before: always;
}

a {
    color: #1d4ed8;
    text-decoration: none;
}
"""

def clean_md(md_text: str) -> str:
    # Strip outer <div dir="rtl"> wrappers so markdown parser parses cleanly
    md_text = re.sub(r'^\s*<div dir="rtl">\s*', '', md_text)
    md_text = re.sub(r'\s*</div>\s*$', '', md_text)
    # Clean GitHub alert markers [!NOTE] / [!IMPORTANT] / [!WARNING]
    md_text = re.sub(r'>\s*\[!IMPORTANT\]\s*\n', '> **مهم:**\n', md_text)
    md_text = re.sub(r'>\s*\[!NOTE\]\s*\n', '> **ملاحظة:**\n', md_text)
    md_text = re.sub(r'>\s*\[!WARNING\]\s*\n', '> **تنبيه:**\n', md_text)
    return md_text

def md_to_html_body(md_text: str) -> str:
    md_text = clean_md(md_text)
    return markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "nl2br", "sane_lists"],
    )

def build_header(doc_title: str, doc_code: str) -> str:
    logo_html = (
        f'<img src="{logo_data_uri}" alt="Logo" style="height: 54px; width: auto; display: block; margin: 0 auto 4px auto;" />'
        if logo_data_uri else ""
    )
    return f"""
    <div class="official-header">
        <table class="header-table">
            <tr>
                <td style="width: 33%; text-align: right;">
                    <div class="inst-1">الجمهورية اليمنية</div>
                    <div class="inst-2">وزارة التربية والتعليم والبحث العلمي</div>
                    <div class="inst-3">قطاع المناهج والتوجيه والتقويم — الاختبارات المركزية</div>
                </td>
                <td style="width: 36%; text-align: center;">
                    {logo_html}
                    <div class="doc-title">{doc_title}</div>
                    <div class="doc-sub">مشروع بنك الأسئلة الموحد وإدارة الامتحانات والتصحيح الآلي</div>
                </td>
                <td style="width: 31%; text-align: left;">
                    <div class="doc-meta">
                        <strong>Doc ID:</strong> {doc_code}<br>
                        <strong>Date:</strong> 15 December 2026<br>
                        <strong>Audience:</strong> QA Testing Team
                    </div>
                </td>
            </tr>
        </table>
    </div>
    """

def render_pdf(html_content: str, output_pdf: str) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as tf:
        tf.write(html_content)
        tmp_html = tf.name
    try:
        subprocess.run(
            [
                "google-chrome",
                "--headless",
                "--disable-gpu",
                "--no-sandbox",
                "--no-pdf-header-footer",
                f"--print-to-pdf={output_pdf}",
                tmp_html,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        if os.path.exists(tmp_html):
            os.remove(tmp_html)

def wrap_html(title: str, doc_code: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<title>{title}</title>
<style>{CSS}</style>
</head>
<body>
{build_header(title, doc_code)}
{body_html}
</body>
</html>
"""

# 1. Individual Scenario PDFs + Merged Complete Book
scenario_order = [
    ("OPERATIONAL_SCENARIOS_MANUAL.md", "الدليل التشغيلي الجامع ومصفوفة الشاشات", "QA-SCN-00"),
    ("02_geographical_and_organizational_setup.md", "سيناريوهات الهيكل الجغرافي والمؤسسات والطلاب", "QA-SCN-02"),
    ("03_schools_academic_setup.md", "سيناريوهات تهيئة المدارس والمراكز الامتحانية", "QA-SCN-03"),
    ("04_universities_academic_setup.md", "سيناريوهات تهيئة التعليم الجامعي", "QA-SCN-04"),
    ("05_institutes_academic_setup.md", "سيناريوهات تهيئة المعاهد الفنية والمهنية", "QA-SCN-05"),
    ("06_question_bank_and_authoring.md", "سيناريوهات بنك الأسئلة ومسارات الاعتماد", "QA-SCN-06"),
    ("07_exam_generation_and_dispatch.md", "سيناريوهات توليد الاختبارات والمظاريف والطباعة", "QA-SCN-07"),
    ("08_omr_scanning_and_evaluation.md", "سيناريوهات التصحيح الآلي OMR والذكاء الاصطناعي", "QA-SCN-08"),
    ("09_reports_analytics_and_audit.md", "سيناريوهات التقارير الـ 14 وسجل التدقيق", "QA-SCN-09"),
    ("10_end_to_end_operational_scenarios.md", "الرحلات التشغيلية المتكاملة (End-to-End)", "QA-SCN-10"),
]

merged_parts = []
for idx, (fname, title, code) in enumerate(scenario_order):
    src = os.path.join(SCENARIOS_MD_DIR, fname)
    with open(src, "r", encoding="utf-8") as f:
        body = md_to_html_body(f.read())
    pdf_name = fname.replace(".md", ".pdf")
    out_pdf = os.path.join(SCENARIOS_PDF_DIR, pdf_name)
    render_pdf(wrap_html(title, code, body), out_pdf)
    print(f"Generated: {pdf_name} ({os.path.getsize(out_pdf):,} bytes)")
    if idx > 0:
        merged_parts.append('<div class="chapter-break"></div>')
    merged_parts.append(body)

# Merged complete scenarios book
merged_pdf = os.path.join(SCENARIOS_PDF_DIR, "ALL_SCENARIOS_COMPLETE_BOOK.pdf")
render_pdf(
    wrap_html("الكتاب التشغيلي الشامل لجميع شاشات وسيناريوهات المنظومة", "QA-BOOK-2026", "\n".join(merged_parts)),
    merged_pdf,
)
print(f"Generated: ALL_SCENARIOS_COMPLETE_BOOK.pdf ({os.path.getsize(merged_pdf):,} bytes)")

# 2. TEST_PLAN.pdf & SYSTEM_REQUIREMENTS_SPECIFICATION.pdf & Start-Here PDF
extra_docs = [
    (os.path.join(DOCS_DIR, "TEST_PLAN.md"), os.path.join(DOCS_DIR, "TEST_PLAN.pdf"), "خطة الاختبار التفصيلية (118 حالة اختبار)", "QA-PLAN-2026"),
    (os.path.join(DOCS_DIR, "SYSTEM_REQUIREMENTS_SPECIFICATION.md"), os.path.join(DOCS_DIR, "SYSTEM_REQUIREMENTS_SPECIFICATION.pdf"), "وثيقة متطلبات النظام الشاملة (SRS)", "QA-SRS-2026"),
    (os.path.join(HANDOVER_DIR, "00_ابدأ_هنا_دليل_فريق_الاختبار.md"), os.path.join(HANDOVER_DIR, "00_ابدأ_هنا_دليل_فريق_الاختبار.pdf"), "دليل بدء العمل لفريق الاختبار (QA)", "QA-GUIDE-2026"),
]
for src, out_pdf, title, code in extra_docs:
    with open(src, "r", encoding="utf-8") as f:
        body = md_to_html_body(f.read())
    render_pdf(wrap_html(title, code, body), out_pdf)
    print(f"Generated: {os.path.basename(out_pdf)} ({os.path.getsize(out_pdf):,} bytes)")

print("ALL PDFs GENERATED SUCCESSFULLY!")
