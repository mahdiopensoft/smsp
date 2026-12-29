"""
Authentic 1:1 Official Yemeni Ministry A3 Landscape Envelope Cover HTML & CSS.

Matches `EnvelopeOfficialDocsDialog.vue` (SUB-TYPE 2A: A3_COVER) millimeter-for-millimeter:
  - 420mm x 297mm A3 Landscape with 8mm outer margin (404mm x 281mm inner frame)
  - Ministry calligraphy, full-color official Republic eagle, vector QR + Code-128B barcode
  - Dark navy «مظروف» banner, center/envelope numbers, subject, governorate/center/track row
  - Official stage & academic year banner, day/date/time/period row, seat/serial/total sheets
  - Watermark ("المادة - رقم المركز"), 5 numbered ministerial instructions, committee signatures
"""
from __future__ import annotations

import html
import re

from exams.services.printing.vector_codes_svg import (
    build_code128_svg_data_uri,
    build_qr_svg_data_uri,
)

_BASIC_TRACK_RE = re.compile(r"تاسع|أساسي|اساسي")
_SEC_TRACK_RE = re.compile(r"ثانو|علمي|أدبي|ادبي")
_HIJRI_YEAR_RE = re.compile(r"(14\d{2})")


def get_official_envelope_cover_css() -> str:
    """Exact print CSS matching `EnvelopeOfficialDocsDialog.vue` A3_COVER."""
    return """
@font-face { font-family: 'MinistryArabic'; src: url('/fonts/MinistryArabic-Regular.ttf') format('truetype'); font-weight: 400; font-style: normal; }
@font-face { font-family: 'MinistryArabic'; src: url('/fonts/MinistryArabic-Bold.ttf') format('truetype'); font-weight: 700 900; font-style: normal; }
* { box-sizing: border-box; }
html, body { margin: 0 !important; padding: 0 !important; background: #fff !important; font-family: 'MinistryArabic', 'Traditional Arabic', 'Simplified Arabic', serif !important; -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
.a3-cover-page { width: 420mm; height: 297mm; padding: 8mm; display: flex; flex-direction: column; background: #fff; overflow: hidden; page-break-after: auto; }
.a3-qcover-frame { position: relative; flex: 1; display: flex; flex-direction: column; border: 2.2px solid #000; padding: 0; background: #fff; overflow: hidden; color: #000; }
.a3-qcover-stack { position: relative; z-index: 1; flex: 1; display: flex; flex-direction: column; background: #fff; }
.a3-qcover-watermark { position: absolute; top: 49%; left: 50%; transform: translate(-50%, -50%) scaleX(1.12); font-size: 132px !important; font-weight: 900 !important; color: rgba(15, 23, 42, 0.12); white-space: nowrap; pointer-events: none; z-index: 10; letter-spacing: 6px; line-height: 1.4; }
.a3-subtable { width: 100%; border-collapse: collapse; table-layout: fixed; margin-top: -1.3px; background: transparent; }
.a3-subtable.is-first { margin-top: 0; }
.a3-subtable.is-grow { flex: 1 1 auto; }
.a3-subtable.is-last { flex: 0 0 auto; }
.a3-subtable th, .a3-subtable td { border: 1.3px solid #000; padding: 5px 8px; text-align: center; vertical-align: middle; background: transparent; }
.a3-gov-calligraphy-cell { background: #fff !important; padding: 4px 6px !important; }
.a3-calligraphy { height: 34px; max-width: 165px; display: block; margin: 0 auto; }
.a3-gov-row { background: #fff !important; color: #000; font-size: 16.5px !important; font-weight: 700 !important; white-space: nowrap; padding: 4px 8px !important; }
.a3-env-banner-th { background: #1e3a5f !important; color: #fff !important; font-size: 21px !important; font-weight: 700 !important; padding: 5px 8px !important; }
.a3-th-gray { background: #fff !important; color: #0f2942; font-weight: 700 !important; font-size: 16.5px !important; white-space: nowrap; }
.a3-td-big { font-size: 25px !important; font-weight: 700 !important; color: #000; font-family: 'Arial', 'MinistryArabic', sans-serif !important; }
.a3-td-big.is-serial { font-size: 22px !important; color: #000; }
.a3-td-subject { font-size: 20px !important; font-weight: 700 !important; color: #000; }
.a3-td-bold { font-size: 17px !important; font-weight: 700 !important; color: #000; }
.a3-td-date { font-size: 15px !important; font-weight: 700 !important; color: #000; line-height: 1.3; }
.a3-td-huge { font-size: 30px !important; font-weight: 700 !important; color: #b91c1c; background: #fff !important; font-family: 'Arial', 'MinistryArabic', sans-serif !important; }
.a3-top-qr-cell { padding: 6px !important; background: #fff !important; }
.a3-qr-img { width: 82px; height: 82px; display: block; margin: 0 auto 5px auto; }
.a3-1d-barcode { height: 24px; width: 94%; object-fit: contain; display: block; margin: 0 auto; }
.a3-top-eagle-cell { background: #fff !important; padding: 6px !important; }
.a3-eagle-img { height: 98px; width: auto; display: block; margin: 0 auto; }
.a3-stage-strip-cell { background: #fff !important; color: #000; font-size: 31px !important; font-weight: 900 !important; padding: 10px 14px !important; border-top: 1.8px solid #000 !important; border-bottom: 1.8px solid #000 !important; -webkit-text-stroke: 0.45px #000; }
.a3-instructions-title-cell { background: #fff !important; color: #991b1b; font-size: 19px !important; font-weight: 700 !important; padding: 5px 10px !important; height: 34px; }
.a3-inst-num { background: #fff !important; color: #000; font-weight: 700 !important; font-size: 16.5px !important; }
.a3-inst-txt { text-align: right !important; font-size: 15.5px !important; line-height: 1.55; font-weight: 700 !important; color: #000; padding: 6px 12px !important; background: transparent !important; }
.a3-sign-hdr-row th { height: 36px !important; padding: 6px 8px !important; }
.a3-sign-blank { height: 44px !important; background: #fff !important; }
.a3-stamp-blank { height: 88px !important; background: #fff !important; }
"""


def _resolve_exam_cover_meta(env, exam) -> dict[str, str]:
    inst = getattr(exam, "institution_type", "school") or "school"
    default_ministry = (
        "وزارة التعليم العالي والبحث العلمي" if inst == "university"
        else ("وزارة التعليم الفني والتدريب المهني" if inst == "institute" else "وزارة التربية والتعليم والبحث العلمي")
    )
    profile = getattr(env, "settings_profile", None)
    header_line_2 = (getattr(profile, "header_line_2", "") or "").strip() or default_ministry

    subject = ""
    if getattr(exam, "subject_id", None) and exam.subject:
        subject = getattr(exam.subject, "name_ar", "") or ""
    elif getattr(exam, "school_subject_id", None) and exam.school_subject:
        subject = getattr(exam.school_subject, "name_ar", "") or ""
    elif getattr(exam, "class_subject_id", None) and exam.class_subject and getattr(exam.class_subject, "school_subject", None):
        subject = getattr(exam.class_subject.school_subject, "name_ar", "") or ""
    subject = subject.strip() or (exam.title or "—")

    ct = getattr(exam, "class_track", None) or (
        getattr(exam.class_subject, "class_track", None) if getattr(exam, "class_subject_id", None) and exam.class_subject else None
    )
    track = (getattr(ct, "full_name", "") or getattr(ct, "name_ar", "") or (str(ct) if ct else "")).strip()
    year_obj = getattr(exam, "year", None)
    year = (getattr(year_obj, "name", "") or getattr(year_obj, "name_ar", "") or (str(year_obj) if year_obj else "")).strip()

    if _BASIC_TRACK_RE.search(track):
        stage = f"اختبار الشهادة الأساسية ({track})"
    elif _SEC_TRACK_RE.search(track):
        stage = f"اختبار الشهادة الثانوية العامة ({track})"
    elif track:
        stage = f"اختبار ({track})"
    else:
        stage = (exam.title or subject or "اختبار وزاري").strip()
    stage_banner = f"{stage} للعام الدراسي {year}" if year else stage

    hijri_match = _HIJRI_YEAR_RE.search(year)
    hijri_str = hijri_match.group(1) if hijri_match else "1447"

    center_name = (
        env.exam_center.name_ar if env.exam_center_id and env.exam_center
        else (env.organization.name_ar if env.organization_id and env.organization else "—")
    )
    center_code = (
        env.exam_center.code if env.exam_center_id and env.exam_center and env.exam_center.code
        else ""
    )
    gov_name = env.governorate.name_ar if env.governorate_id and env.governorate else "—"
    return {
        "header_line_2": header_line_2,
        "subject": subject,
        "track": track or "عام",
        "stage_banner": stage_banner,
        "hijri_year": hijri_str,
        "center_name": center_name,
        "center_code": center_code,
        "gov_name": gov_name,
    }


def build_official_a3_envelope_cover_html(env, *, exam) -> str:
    """Build exact 1:1 authentic A3 Ministry Question Envelope Cover HTML (matching EnvelopeOfficialDocsDialog)."""
    m = _resolve_exam_cover_meta(env, exam)
    ccode = m["center_code"]
    qr_payload = f"{env.envelope_code}|C:{ccode or '-'}|E:{env.envelope_number}/{env.total_envelopes_in_center}|S:{env.seat_from}-{env.seat_to}|N:{env.total_sheets}"
    qr_uri = build_qr_svg_data_uri(qr_payload)
    bc_uri = build_code128_svg_data_uri(str(env.envelope_code or env.envelope_number or "ENV"))
    watermark_txt = f"{m['subject']} - {ccode}" if ccode else m["subject"]

    qr_img = f'<img src="{qr_uri}" alt="QR" class="a3-qr-img" />' if qr_uri else ""
    bc_img = f'<img src="{bc_uri}" alt="Barcode" class="a3-1d-barcode" />' if bc_uri else ""
    esc = html.escape

    return f"""
<div class="a3-cover-page" dir="rtl">
  <div class="a3-qcover-frame">
    <div class="a3-qcover-watermark" aria-hidden="true">{esc(watermark_txt)}</div>
    <div class="a3-qcover-stack">
      <table class="a3-subtable is-first">
        <colgroup>
          <col style="width:25%;" /><col style="width:15%;" /><col style="width:20%;" /><col style="width:21%;" /><col style="width:19%;" />
        </colgroup>
        <tbody>
          <tr>
            <td class="a3-gov-calligraphy-cell"><img src="/yemen_calligraphy.svg" alt="الجمهورية اليمنية" class="a3-calligraphy" /></td>
            <th colspan="2" class="a3-env-banner-th">مظروف</th>
            <td class="a3-top-qr-cell" rowspan="4">{qr_img}{bc_img}</td>
            <td class="a3-top-eagle-cell" rowspan="4"><img src="/yemen_eagle_official.png" alt="شعار الجمهورية اليمنية" class="a3-eagle-img" /></td>
          </tr>
          <tr>
            <td class="a3-gov-row">{esc(m['header_line_2'])}</td>
            <th class="a3-th-gray">رقم المركز</th>
            <th class="a3-th-gray">رقم المظروف</th>
          </tr>
          <tr>
            <td class="a3-gov-row">اللجنة العليا للاختبارات</td>
            <td class="a3-td-big">{esc(ccode or '—')}</td>
            <td class="a3-td-big">{env.envelope_number}</td>
          </tr>
          <tr>
            <td class="a3-gov-row">لجنة المطبعة السرية المركزية</td>
            <th class="a3-th-gray">اسم المادة</th>
            <td class="a3-td-subject">{esc(m['subject'])}</td>
          </tr>
        </tbody>
      </table>

      <table class="a3-subtable">
        <colgroup>
          <col style="width:8%;" /><col style="width:17%;" /><col style="width:15%;" /><col style="width:26%;" /><col style="width:9%;" /><col style="width:25%;" />
        </colgroup>
        <tbody>
          <tr>
            <th class="a3-th-gray">المحافظة</th>
            <td class="a3-td-bold">{esc(m['gov_name'])}</td>
            <th class="a3-th-gray">اسم المركز</th>
            <td class="a3-td-bold">{esc(m['center_name'])}</td>
            <th class="a3-th-gray">القسم</th>
            <td class="a3-td-bold">{esc(m['track'])}</td>
          </tr>
        </tbody>
      </table>

      <table class="a3-subtable">
        <tbody>
          <tr><td class="a3-stage-strip-cell">{esc(m['stage_banner'])}</td></tr>
        </tbody>
      </table>

      <table class="a3-subtable">
        <colgroup>
          <col style="width:6%;" /><col style="width:13%;" /><col style="width:8%;" /><col style="width:13%;" />
          <col style="width:8%;" /><col style="width:34%;" /><col style="width:7%;" /><col style="width:11%;" />
        </colgroup>
        <tbody>
          <tr>
            <th class="a3-th-gray">اليوم</th>
            <td class="a3-td-bold">................</td>
            <th class="a3-th-gray">التاريخ</th>
            <td class="a3-td-date">.... / .... / {esc(m['hijri_year'])}هـ</td>
            <th class="a3-th-gray">الزمن</th>
            <td class="a3-td-bold">ثلاث ساعات من الساعة 8:30 صباحاً وحتى 11:30</td>
            <th class="a3-th-gray">الفترة</th>
            <td class="a3-td-bold">واحدة</td>
          </tr>
        </tbody>
      </table>

      <table class="a3-subtable">
        <colgroup>
          <col style="width:22%;" /><col style="width:20%;" /><col style="width:8%;" /><col style="width:20%;" /><col style="width:15%;" /><col style="width:15%;" />
        </colgroup>
        <tbody>
          <tr>
            <th class="a3-th-gray">من رقم جلوس</th>
            <td class="a3-td-big">{esc(str(env.seat_from or '—'))}</td>
            <th class="a3-th-gray" rowspan="2">إلى رقم</th>
            <td class="a3-td-big">{esc(str(env.seat_to or '—'))}</td>
            <th class="a3-th-gray" rowspan="2">إجمالي الأوراق في<br />المظروف</th>
            <td class="a3-td-huge" rowspan="2">{env.total_sheets}</td>
          </tr>
          <tr>
            <th class="a3-th-gray">من رقم تسلسلي</th>
            <td class="a3-td-big is-serial">{env.serial_from}</td>
            <td class="a3-td-big is-serial">{env.serial_to}</td>
          </tr>
        </tbody>
      </table>

      <table class="a3-subtable is-grow">
        <colgroup><col style="width:4%;" /><col style="width:96%;" /></colgroup>
        <tbody>
          <tr><td colspan="2" class="a3-instructions-title-cell">تعليمات مهمة جداً</td></tr>
          <tr>
            <td class="a3-inst-num">1</td>
            <td class="a3-inst-txt">يتم إعادة جميع أوراق الأسئلة في المظروف نفسه، كما توضع أوراق الإجابة في المظروف الملحق المختوم بختم المطبعة السرية، ثم يختم بختم رئيس المركز الاختباري ويُلصق بإحكام، وبعد ذلك يُدرج داخل مظروف الأسئلة ويتم ختمه ولصقه بشكل نهائي، وذلك نهاية فترة الاختبار، وفي حالة الإخلال في التعليمات سيتم اتخاذ إجراءات صارمة.</td>
          </tr>
          <tr>
            <td class="a3-inst-num">2</td>
            <td class="a3-inst-txt">تشكل لجنة من رئيس المركز الاختباري ومساعده، وعضو آخر قبل توزيع المظاريف على القاعات وذلك للتأكد<br />من مطابقة البيانات على كل مظروف لما هو محدد في جدول سير الاختبار، ويتم توقيع محضر بذلك.</td>
          </tr>
          <tr>
            <td class="a3-inst-num">3</td>
            <td class="a3-inst-txt">يجب أن يبقى هذا المظروف مختوماً حتى قبل موعد الاختبار بـ (15) دقيقة ويتم توزيع أوراق الإجابة بعد مرور (30) دقيقة من الوقت.</td>
          </tr>
          <tr>
            <td class="a3-inst-num">4</td>
            <td class="a3-inst-txt">يجب الرجوع إلى تعليمات اللجنة العليا للاختبارات المعتمدة الخاصة بفتح مظروف الأسئلة والإجابة .</td>
          </tr>
          <tr>
            <td class="a3-inst-num">5</td>
            <td class="a3-inst-txt">يجب على مدير المركز وضع الختم في أعلى يمين ورقة الإجابة، بجانب الطير الجمهوري، مع الحرص التام على تجنب وضعه في منطقة إجابات الطالب.</td>
          </tr>
        </tbody>
      </table>

      <table class="a3-subtable is-last">
        <colgroup>
          <col style="width:18%;" /><col style="width:21%;" /><col style="width:21%;" /><col style="width:21%;" /><col style="width:19%;" />
        </colgroup>
        <tbody>
          <tr class="a3-sign-hdr-row">
            <th class="a3-th-gray">اللجنة</th>
            <th class="a3-th-gray">عضو المركز</th>
            <th class="a3-th-gray">مساعد رئيس المركز</th>
            <th class="a3-th-gray">رئيس المركز</th>
            <th class="a3-th-gray">ختم المركز</th>
          </tr>
          <tr>
            <th class="a3-th-gray">الاسم</th>
            <td class="a3-sign-blank"></td>
            <td class="a3-sign-blank"></td>
            <td class="a3-sign-blank"></td>
            <td class="a3-stamp-blank" rowspan="2"></td>
          </tr>
          <tr>
            <th class="a3-th-gray">التوقيع</th>
            <td class="a3-sign-blank"></td>
            <td class="a3-sign-blank"></td>
            <td class="a3-sign-blank"></td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</div>
"""
