"""
Server-side HTML builders for Official Ministry Envelope Start/End Report Sheets,
A3 Envelope Covers, and Calibration Test Pages (used in full-center direct print jobs).
"""
from __future__ import annotations

import html
from django.utils import timezone

from exams.services.printing.vector_codes_svg import build_qr_inline_svg


def _ministry_title_for_exam(exam) -> str:
    inst = getattr(exam, "institution_type", "school") or "school"
    if inst == "university":
        return "وزارة التعليم العالي والبحث العلمي"
    if inst == "institute":
        return "وزارة التعليم الفني والتدريب المهني"
    return "وزارة التربية والتعليم والبحث العلمي"


def build_envelope_report_sheet_html(
    env,
    *,
    exam,
    document_track: str,
    paper_layout: str,
    sheet_order: str,
    position_label: str = "نهاية",
) -> str:
    """Build official full-page Ministry start/end envelope report sheet HTML."""
    is_questions = document_track == "questions"
    is_a3 = is_questions and paper_layout == "a3"
    is_omr_a4 = (not is_questions) and paper_layout == "full_a4"
    card_h = "286mm" if is_a3 else ("284mm" if is_questions else ("198mm" if is_omr_a4 else "138mm"))
    pad = "7mm 9mm" if is_questions else "5mm 7mm"
    base_fs = "16px" if is_questions else "13px"
    big_fs = "22px" if is_questions else "17px"
    sign_h = "78px" if is_questions else "48px"

    ministry = html.escape(_ministry_title_for_exam(exam))
    raw_title = (exam.title or "").strip()
    raw_subj = ""
    if getattr(exam, "subject_id", None) and exam.subject:
        raw_subj = getattr(exam.subject, "name_ar", "") or ""
    elif getattr(exam, "school_subject_id", None) and exam.school_subject:
        raw_subj = getattr(exam.school_subject, "name_ar", "") or ""
    elif getattr(exam, "class_subject_id", None) and exam.class_subject and getattr(exam.class_subject, "school_subject", None):
        raw_subj = getattr(exam.class_subject.school_subject, "name_ar", "") or ""
    raw_subj = raw_subj.strip()
    banner_title = (
        f"{raw_title} — {raw_subj}" if (raw_title and raw_subj and raw_subj not in raw_title)
        else (raw_title or raw_subj or "عام")
    )
    year_name = html.escape(getattr(exam.year, "name_ar", "") if getattr(exam, "year_id", None) and exam.year else "")
    center_name = html.escape(env.exam_center.name_ar if env.exam_center_id and env.exam_center else (env.organization.name_ar if env.organization_id and env.organization else "—"))
    center_code = html.escape(env.exam_center.code if env.exam_center_id and env.exam_center and env.exam_center.code else "—")
    gov_name = html.escape(env.governorate.name_ar if env.governorate_id and env.governorate else "—")
    dir_name = html.escape(env.directorate.name_ar if env.directorate_id and env.directorate else "—")
    env_code = html.escape(env.envelope_code or "")
    now_str = timezone.localtime().strftime("%Y/%m/%d — %H:%M")

    track_title = "أوراق الأسئلة" if is_questions else "أوراق الإجابة (OMR)"
    badge = f"تقرير {position_label} مظروف — {track_title}"
    order_txt = "عكسي (نهاية المظروف ← 1)" if sheet_order == "descending" else "تصاعدي (1 ← نهاية المظروف)"
    size_txt = ("A3 أفقي (عمودان)" if is_a3 else "A4 عمودي") if is_questions else ("A4 أفقي" if is_omr_a4 else "A5 أفقي")

    ms = env.models_summary or {}
    models_txt = html.escape("  |  ".join(f"{k}:{v}" for k, v in ms.items())) if isinstance(ms, dict) and ms else "—"
    models_row = f"<tr><th>توزيع النماذج</th><td colspan=\"5\">{models_txt}</td></tr>" if is_questions else ""

    qr_svg = build_qr_inline_svg(f"ENV|{env.envelope_code}|CENTER|{center_code}|SHEETS|{env.total_sheets}")

    return (
        f'<div class="srv-rep-page" dir="rtl" style="width:100%;height:{card_h};padding:4mm;box-sizing:border-box;page-break-after:always;break-after:page;">'
        f'<div style="width:100%;height:100%;border:2.3px solid #000;padding:{pad};display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box;background:#fff;font-family:\'MinistryArabic\',\'Traditional Arabic\',Arial,sans-serif;">'
        '<div style="display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:12px;border-bottom:2px solid #000;padding-bottom:8px;">'
        '<div style="text-align:center;">'
        '<img src="/yemen_calligraphy.svg" style="height:30px;display:block;margin:0 auto 3px;" />'
        f'<div style="font-size:{base_fs};font-weight:800;">{ministry}</div>'
        '<div style="font-size:13px;font-weight:700;color:#1e293b;">اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية</div>'
        '</div>'
        '<div><img src="/yemen_eagle_official.png" style="height:70px;display:block;margin:0 auto;" /></div>'
        '<div style="display:flex;align-items:center;justify-content:flex-end;gap:10px;text-align:left;">'
        '<div>'
        f'<div style="display:inline-block;background:#1e3a5f;color:#fff;padding:5px 12px;font-size:{base_fs};font-weight:800;border-radius:4px;margin-bottom:4px;">{badge}</div>'
        f'<div style="font-size:13px;font-weight:700;">رمز المظروف: {env_code}</div>'
        f'<div style="font-size:12px;font-weight:700;">تاريخ الطباعة: {now_str}</div>'
        '</div>'
        f'<div style="width:56px;height:56px;border:1px solid #000;padding:2px;">{qr_svg}</div>'
        '</div></div>'
        f'<div style="text-align:center;font-size:{big_fs};font-weight:900;padding:6px;border-top:1.5px solid #000;border-bottom:1.5px solid #000;">'
        f'{html.escape(banner_title)} {f"({year_name})" if year_name else ""}'
        '</div>'
        f'<table style="width:100%;border-collapse:collapse;font-size:{base_fs};">'
        '<tbody>'
        f'<tr><th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">المحافظة</th><td style="border:1.3px solid #000;padding:6px;text-align:center;">{gov_name}</td>'
        f'<th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">المديرية</th><td style="border:1.3px solid #000;padding:6px;text-align:center;">{dir_name}</td>'
        f'<th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">رقم المظروف</th><td style="border:1.3px solid #000;padding:6px;text-align:center;font-weight:900;font-size:{big_fs};">{env.envelope_number} / {env.total_envelopes_in_center}</td></tr>'
        f'<tr><th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">المركز الامتحاني</th><td colspan="3" style="border:1.3px solid #000;padding:6px;text-align:center;font-weight:800;">{center_name}</td>'
        f'<th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">رمز المركز</th><td style="border:1.3px solid #000;padding:6px;text-align:center;font-weight:900;">{center_code}</td></tr>'
        f'<tr><th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">من رقم جلوس</th><td style="border:1.3px solid #000;padding:6px;text-align:center;font-weight:900;font-size:{big_fs};">{html.escape(str(env.seat_from or "—"))}</td>'
        f'<th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">إلى رقم جلوس</th><td style="border:1.3px solid #000;padding:6px;text-align:center;font-weight:900;font-size:{big_fs};">{html.escape(str(env.seat_to or "—"))}</td>'
        f'<th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">إجمالي الأوراق</th><td style="border:1.3px solid #000;padding:6px;text-align:center;font-weight:900;font-size:{big_fs};color:#b91c1c;">{env.total_sheets} (أساسي {env.students_count} + احتياط {env.reserve_count})</td></tr>'
        f'<tr><th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">ترتيب الخروج</th><td colspan="2" style="border:1.3px solid #000;padding:6px;text-align:center;">{order_txt}</td>'
        f'<th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">مقاس الورقة</th><td colspan="2" style="border:1.3px solid #000;padding:6px;text-align:center;">{size_txt}</td></tr>'
        f'{models_row}'
        '</tbody></table>'
        f'<table style="width:100%;border-collapse:collapse;font-size:{base_fs};">'
        '<thead><tr>'
        '<th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">مسؤول الطباعة السرية</th>'
        '<th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">المراجع والفاحص</th>'
        '<th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">مسؤول التغليف والفرز</th>'
        '<th style="border:1.3px solid #000;padding:6px;background:#f1f5f9;">ختم المطبعة السرية</th>'
        '</tr></thead><tbody><tr>'
        f'<td style="border:1.3px solid #000;padding:6px;height:{sign_h};vertical-align:top;font-weight:700;">الاسم:<br/><br/>التوقيع:</td>'
        f'<td style="border:1.3px solid #000;padding:6px;height:{sign_h};vertical-align:top;font-weight:700;">الاسم:<br/><br/>التوقيع:</td>'
        f'<td style="border:1.3px solid #000;padding:6px;height:{sign_h};vertical-align:top;font-weight:700;">الاسم:<br/><br/>التوقيع:</td>'
        f'<td style="border:1.3px solid #000;padding:6px;height:{sign_h};"></td>'
        '</tr></tbody></table></div></div>'
    )


def build_envelope_cover_sheet_html(env, *, exam) -> str:
    """Build official A3 Landscape outer envelope cover HTML with vector QR."""
    return build_envelope_report_sheet_html(
        env,
        exam=exam,
        document_track="questions",
        paper_layout="a3",
        sheet_order="ascending",
        position_label="غلاف خارجي رسمي —",
    )


def build_printer_calibration_html(printer) -> str:
    """Build a crisp 1-page Arabic A4 direct-print test & calibration page."""
    now_str = timezone.localtime().strftime("%Y/%m/%d — %H:%M:%S")
    name = html.escape(printer.name or "طابعة")
    conn = html.escape(printer.get_connection_type_display())
    target = html.escape(printer.os_printer_name if printer.connection_type == "os_spooler" else f"{printer.host}:{printer.port}")
    qr_svg = build_qr_inline_svg(f"SMSP_PRINTER_TEST|{printer.id}|{now_str}")
    return (
        '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"/>'
        '<style>@page { size: 210mm 297mm; margin: 12mm; } '
        'body { font-family: "MinistryArabic", "Traditional Arabic", Arial, sans-serif; color: #0f172a; }</style></head>'
        '<body><div style="border:3px solid #0f172a;padding:12mm;height:245mm;display:flex;flex-direction:column;justify-content:space-between;">'
        '<div style="text-align:center;border-bottom:2px solid #0f172a;padding-bottom:8mm;">'
        '<h1 style="margin:0 0 6px;font-size:24px;">صفحة اختبار الاتصال والطباعة المباشرة</h1>'
        '<div style="font-size:15px;font-weight:700;">نظام بنك الأسئلة والمطبعة السرية المركزية</div></div>'
        '<table style="width:100%;border-collapse:collapse;font-size:16px;">'
        f'<tr><th style="border:1.5px solid #000;padding:10px;background:#f1f5f9;width:32%;">اسم الطابعة</th><td style="border:1.5px solid #000;padding:10px;font-weight:800;">{name}</td></tr>'
        f'<tr><th style="border:1.5px solid #000;padding:10px;background:#f1f5f9;">قناة الاتصال</th><td style="border:1.5px solid #000;padding:10px;">{conn}</td></tr>'
        f'<tr><th style="border:1.5px solid #000;padding:10px;background:#f1f5f9;">العنوان / الطابور</th><td style="border:1.5px solid #000;padding:10px;direction:ltr;text-align:right;font-family:monospace;">{target}</td></tr>'
        f'<tr><th style="border:1.5px solid #000;padding:10px;background:#f1f5f9;">وقت الفحص</th><td style="border:1.5px solid #000;padding:10px;">{now_str}</td></tr>'
        '</table>'
        f'<div style="display:flex;align-items:center;justify-content:space-between;border-top:2px solid #0f172a;padding-top:8mm;">'
        '<div style="font-size:14px;font-weight:700;">✓ تم استلام ملف Vector PDF الخام وتفسيره بنجاح من الخادم مباشرةً.</div>'
        f'<div style="width:90px;height:90px;border:1.5px solid #000;padding:4px;">{qr_svg}</div>'
        '</div></div></body></html>'
    )
