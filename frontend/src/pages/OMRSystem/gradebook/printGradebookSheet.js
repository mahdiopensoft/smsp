/** Escaped RTL printable official Gradebook sheet (full or blind secret-number mode). */

const esc = (v) => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

export function openPrintableGradebook({ examTitle, centerName, mode = 'full', maxScore, stats, records = [] }) {
  const isBlind = mode === 'blind_secret'
  const rowsHtml = records.map((r, i) => {
    const score = r.status === 'absent' ? 'غ' : `${r.score ?? 0}`
    const seal = r.tamper_seal_ok === true ? 'سليم' : r.tamper_seal_ok === false ? 'تحذير!' : '—'
    if (isBlind) {
      return `<tr><td>${i + 1}</td><td>${esc(r.secret_number)}</td><td>${esc(r.model_code)}</td><td>${esc(r.envelope_code)}</td><td>${esc(r.status_label)}</td><td>${esc(score)} / ${esc(r.max_score)}</td><td>${esc(r.grade?.name_ar)}</td><td>${esc(r.control_receipt_code || '—')}</td><td>${esc(seal)}</td></tr>`
    }
    return `<tr><td>${i + 1}</td><td>${esc(r.seat_number)}</td><td>${esc(r.secret_number)}</td><td style="text-align:right">${esc(r.student_name)}</td><td>${esc(r.center_name)}</td><td>${esc(r.model_code)}</td><td>${esc(r.status_label)}</td><td>${esc(score)} / ${esc(r.max_score)}</td><td>${esc(r.grade?.name_ar)}</td><td>${esc(r.control_receipt_code || '—')}</td></tr>`
  }).join('')

  const headers = isBlind
    ? '<tr><th>م</th><th>الرقم السري</th><th>النموذج</th><th>المظروف</th><th>الحالة</th><th>الدرجة</th><th>التقدير</th><th>الإيصال</th><th>الختم</th></tr>'
    : '<tr><th>م</th><th>الجلوس</th><th>السري</th><th>اسم الطالب</th><th>المركز</th><th>النموذج</th><th>الحالة</th><th>الدرجة</th><th>التقدير</th><th>الإيصال</th></tr>'

  const html = `<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>كشف الدرجات — ${esc(examTitle)}</title>
  <style>
    body{font-family:Tajawal,Arial,sans-serif;padding:20px;color:#111827}
    h2,p{margin:4px 0;text-align:center}
    table{width:100%;border-collapse:collapse;margin-top:14px;font-size:12px}
    th,td{border:1px solid #cbd5e1;padding:6px 8px;text-align:center}
    th{background:#f1f5f9}
    .meta{display:flex;justify-content:center;gap:18px;margin-top:10px;font-size:12px}
    .sigs{display:flex;justify-content:space-between;margin-top:36px;font-size:13px}
    @media print{body{padding:0}}
  </style></head><body>
  <h2>الجمهورية اليمنية — وزارة التربية والتعليم</h2>
  <p>الإدارة العامة للامتحانات والكنترول المركزي</p>
  <p><strong>كشف رصد الدرجات الرسمي (${isBlind ? 'سري أعمى بدون أسماء' : 'كامل'}): ${esc(examTitle)}</strong></p>
  ${centerName ? `<p>المركز الامتحاني: ${esc(centerName)}</p>` : ''}
  <div class="meta">
    <span>الدرجة العظمى: <strong>${esc(maxScore)}</strong></span>
    <span>الحاضرون: <strong>${esc(stats?.present_count ?? 0)}</strong></span>
    <span>الغائبون: <strong>${esc(stats?.absent_count ?? 0)}</strong></span>
    <span>نسبة النجاح: <strong>${esc(stats?.pass_rate ?? 0)}%</strong></span>
    <span>تاريخ الطباعة: <strong>${esc(new Date().toLocaleDateString('ar-YE'))}</strong></span>
  </div>
  <table><thead>${headers}</thead><tbody>${rowsHtml}</tbody></table>
  <div class="sigs">
    <div>مسؤول الرصد والكنترول<br><br>التوقيع: ...................</div>
    <div>مسؤول المراجعة والتدقيق<br><br>التوقيع: ...................</div>
    <div>رئيس اللجنة / المعتمد<br><br>التوقيع والختم: ...................</div>
  </div>
  <script>window.onload=()=>{window.print();}</script></body></html>`

  const win = window.open('', '_blank', 'width=1050,height=780')
  if (!win) return false
  win.document.open()
  win.document.write(html)
  win.document.close()
  return true
}

/** Print ONLY the official Control handoff receipt metadata (NO student names or individual grades). */
export function openPrintableDispatchReceipt({ examTitle, batch }) {
  if (!batch) return false
  const html = `<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>إيصال تسليم — ${esc(batch.receipt_code)}</title>
  <style>
    body{font-family:Tajawal,Arial,sans-serif;padding:28px;color:#111827;max-width:780px;margin:0 auto}
    h2,p{margin:4px 0;text-align:center}
    table{width:100%;border-collapse:collapse;margin-top:18px;font-size:13px}
    th,td{border:1px solid #cbd5e1;padding:10px 12px;text-align:right}
    th{background:#f1f5f9;width:32%}
    .mono{font-family:monospace;direction:ltr;display:inline-block;word-break:break-all}
    .note{margin-top:14px;padding:10px;background:#f8fafc;border:1px solid #cbd5e1;font-size:12px;text-align:center}
    .sigs{display:flex;justify-content:space-between;margin-top:46px;font-size:13px}
    @media print{body{padding:0}}
  </style></head><body>
  <h2>الجمهورية اليمنية — وزارة التربية والتعليم</h2>
  <p>محضر تسليم واستلام حزمة درجات مختومة (إلى نظام الرصد الرسمي)</p>
  <p><strong>${esc(examTitle)}</strong></p>
  <table>
    <tr><th>رقم إيصال التسليم</th><td><span class="mono">${esc(batch.receipt_code)}</span></td></tr>
    <tr><th>بصمة السلامة (SHA-256)</th><td><span class="mono">${esc(batch.batch_checksum || '—')}</span></td></tr>
    <tr><th>المراكز الامتحانية</th><td>${esc((batch.center_names || []).join('، ') || '—')}</td></tr>
    <tr><th>رموز المظاريف</th><td><span class="mono">${esc((batch.envelope_codes || []).join('، ') || '—')}</span></td></tr>
    <tr><th>إجمالي الأوراق</th><td>حاضر: <strong>${esc(batch.present_count ?? 0)}</strong> · غائب: <strong>${esc(batch.absent_count ?? 0)}</strong></td></tr>
    <tr><th>المسلِّم وتاريخ التسليم</th><td>${esc(batch.dispatched_by || '—')} — <span class="mono">${esc(batch.dispatched_at || '—')}</span></td></tr>
  </table>
  <div class="note">هذا الإيصال يوثّق تسليم الحزمة فقط ولا يحتوي على أسماء الطلاب أو درجاتهم الفردية. تُصدَر الكشوف والنتائج حصراً من نظام الرصد الرسمي والكنترول.</div>
  <div class="sigs">
    <div>مسؤول التصحيح (المسلِّم)<br><br>التوقيع: ...................</div>
    <div>مسؤول المراجعة والتدقيق<br><br>التوقيع: ...................</div>
    <div>مسؤول الرصد (المستلِم)<br><br>التوقيع والختم: ...................</div>
  </div>
  <script>window.onload=()=>{window.print();}</script></body></html>`

  const win = window.open('', '_blank', 'width=860,height=680')
  if (!win) return false
  win.document.open()
  win.document.write(html)
  win.document.close()
  return true
}
