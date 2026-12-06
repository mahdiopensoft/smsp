import QRCode from 'qrcode'

export interface EnvelopePrintMeta {
  examTitle: string
  subjectName: string
  classTrackName: string
  yearName: string
  headerLine1?: string
  headerLine2?: string
  headerLine3?: string
}

function escapeHtml(val: unknown): string {
  return String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

async function generateQrDataUrl(text: string): Promise<string> {
  try {
    return await QRCode.toDataURL(text, {
      errorCorrectionLevel: 'M',
      margin: 1,
      width: 180,
      color: { dark: '#000000', light: '#ffffff' },
    })
  } catch {
    return ''
  }
}

function openPrintHtmlWindow(title: string, bodyHtml: string, pageCss = '@page { size: A4 portrait; margin: 10mm; }') {
  const win = window.open('', '_blank', 'width=980,height=780')
  if (!win) {
    throw new Error('يرجى السماح بالنوافذ المنبثقة (Pop-ups) لفتح معاينة الطباعة الرسمية.')
  }
  win.document.open()
  win.document.write(`<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <title>${escapeHtml(title)}</title>
  <style>
    ${pageCss}
    * { box-sizing: border-box; font-family: 'Tajawal', 'Cairo', 'Segoe UI', Tahoma, Arial, sans-serif; }
    body { margin: 0; padding: 12px; color: #000; background: #fff; }
    .no-print { display: flex; justify-content: flex-end; gap: 8px; margin-bottom: 12px; padding-bottom: 8px; border-bottom: 1px dashed #cbd5e1; }
    .no-print button { padding: 7px 16px; border-radius: 8px; border: 1px solid #0f172a; background: #0f172a; color: #fff; font-weight: 700; cursor: pointer; }
    .sheet-page { page-break-after: always; border: 2px solid #000; border-radius: 6px; padding: 14px 18px; margin-bottom: 14px; }
    .sheet-page:last-child { page-break-after: auto; }
    .hdr { display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #000; padding-bottom: 10px; margin-bottom: 12px; }
    .hdr-right { line-height: 1.55; font-weight: 800; font-size: 13px; }
    .hdr-center { text-align: center; }
    .hdr-center .title { font-size: 18px; font-weight: 900; border: 1.5px solid #000; padding: 4px 16px; border-radius: 4px; display: inline-block; }
    .hdr-center .sub { font-size: 12px; font-weight: 700; margin-top: 4px; }
    .qr-box { text-align: center; }
    .qr-box img { width: 92px; height: 92px; border: 1px solid #000; padding: 2px; }
    .qr-code-txt { font-family: monospace; font-size: 10px; font-weight: 800; margin-top: 2px; }
    table.spec { width: 100%; border-collapse: collapse; margin-bottom: 12px; font-size: 13px; }
    table.spec th, table.spec td { border: 1px solid #000; padding: 6px 9px; text-align: right; }
    table.spec th { background: #f1f5f9; font-weight: 800; width: 18%; white-space: nowrap; }
    table.spec td { font-weight: 700; }
    .big-num { font-size: 19px; font-weight: 900; font-family: monospace; }
    .models-box { border: 1px solid #000; padding: 8px 10px; margin-bottom: 12px; font-size: 12px; }
    .models-pills { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 5px; }
    .m-pill { border: 1px solid #000; padding: 2px 7px; font-family: monospace; font-weight: 800; font-size: 11px; border-radius: 3px; }
    .sign-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 14px; }
    .sign-box { border: 1px solid #000; padding: 8px; text-align: center; min-height: 66px; font-size: 12px; font-weight: 800; }
    .sep-banner { border: 4px double #000; padding: 36px 24px; text-align: center; margin-top: 24px; }
    .sep-tag { display: inline-block; background: #000; color: #fff; padding: 6px 22px; font-size: 16px; font-weight: 900; margin-bottom: 16px; }
    .sep-title { font-size: 28px; font-weight: 900; margin: 10px 0; }
    .sep-sub { font-size: 17px; font-weight: 700; margin: 6px 0; }
    .reprint-stamp { display: inline-block; border: 2px solid #b91c1c; color: #b91c1c; padding: 2px 10px; font-size: 11px; font-weight: 900; margin-top: 4px; }
    @media print { .no-print { display: none !important; } body { padding: 0; } }
  </style>
</head>
<body>
  <div class="no-print">
    <button onclick="window.print()">طباعة الآن (Print)</button>
    <button onclick="window.close()" style="background:#fff;color:#0f172a;">إغلاق</button>
  </div>
  ${bodyHtml}
</body>
</html>`)
  win.document.close()
}

export async function printEnvelopeLabels(
  envelopes: any[],
  meta: EnvelopePrintMeta,
  options: { labelSize?: string; isReprint?: boolean; includeSeparators?: boolean } = {}
) {
  const isA5 = (options.labelSize || 'A5').toUpperCase() === 'A5'
  const pageCss = isA5
    ? '@page { size: A5 landscape; margin: 7mm; }'
    : '@page { size: A4 portrait; margin: 10mm; }'

  const pages: string[] = []
  let lastCenterKey = ''

  for (const env of envelopes) {
    const centerKey = `${env.examCenterCode || ''}-${env.examCenterName || ''}`
    if (options.includeSeparators && centerKey !== lastCenterKey) {
      lastCenterKey = centerKey
      pages.push(`
        <div class="sheet-page">
          <div class="sep-banner">
            <div class="sep-tag">ورقة فاصلة — بداية مركز امتحاني جديد</div>
            <div class="sep-title">${escapeHtml(env.examCenterName)} ${env.examCenterCode ? `(${escapeHtml(env.examCenterCode)})` : ''}</div>
            <div class="sep-sub">${escapeHtml(env.governorateName)} — مديرية ${escapeHtml(env.directorateName)}</div>
            <div class="sep-sub">الاختبار: ${escapeHtml(meta.examTitle)} | المادة: ${escapeHtml(meta.subjectName)}</div>
            <div class="sep-sub" style="margin-top:16px;font-family:monospace;">إجمالي مظاريف المركز: ${escapeHtml(env.total_envelopes_in_center)}</div>
          </div>
        </div>
      `)
    }

    const qrPayload = `${env.envelope_code}|C:${env.examCenterCode || '-'}|E:${env.envelope_number}/${env.total_envelopes_in_center}|S:${env.seat_from}-${env.seat_to}|N:${env.total_sheets}`
    const qrImg = await generateQrDataUrl(qrPayload)
    const modelsEntries = Object.entries(env.models_summary || {})
    const modelsHtml = modelsEntries
      .map(([code, cnt]) => `<span class="m-pill">${escapeHtml(code)}: ${escapeHtml(cnt)}</span>`)
      .join('')

    pages.push(`
      <div class="sheet-page">
        <div class="hdr">
          <div class="hdr-right">
            <div>${escapeHtml(meta.headerLine1 || 'الجمهورية اليمنية')}</div>
            <div>${escapeHtml(meta.headerLine2 || 'وزارة التربية والتعليم والبحث العلمي')}</div>
            <div>${escapeHtml(meta.headerLine3 || 'اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية')}</div>
          </div>
          <div class="hdr-center">
            <div class="title">ملصق مظروف اختبار سري</div>
            <div class="sub">${escapeHtml(meta.examTitle)} — ${escapeHtml(meta.subjectName)}</div>
            <div class="sub">${escapeHtml(meta.classTrackName || '')} ${meta.yearName ? `• ${escapeHtml(meta.yearName)}` : ''}</div>
            ${options.isReprint ? '<div class="reprint-stamp">نسخة بديلة / معاد طباعتها</div>' : ''}
          </div>
          <div class="qr-box">
            ${qrImg ? `<img src="${qrImg}" alt="QR" />` : ''}
            <div class="qr-code-txt">${escapeHtml(env.envelope_code)}</div>
          </div>
        </div>

        <table class="spec">
          <tr>
            <th>المحافظة</th>
            <td>${escapeHtml(env.governorateName)}</td>
            <th>المديرية</th>
            <td>${escapeHtml(env.directorateName)}</td>
          </tr>
          <tr>
            <th>المركز الامتحاني</th>
            <td>${escapeHtml(env.examCenterName)} ${env.examCenterCode ? `(${escapeHtml(env.examCenterCode)})` : ''}</td>
            <th>رقم المظروف</th>
            <td class="big-num">${escapeHtml(env.envelope_number)} / ${escapeHtml(env.total_envelopes_in_center)}</td>
          </tr>
          <tr>
            <th>نطاق أرقام الجلوس</th>
            <td class="big-num">${escapeHtml(env.seat_from)} ← ${escapeHtml(env.seat_to)}</td>
            <th>التسلسلي العام</th>
            <td style="font-family:monospace;">${escapeHtml(env.serial_from)} ← ${escapeHtml(env.serial_to)}</td>
          </tr>
          <tr>
            <th>عدد الأوراق</th>
            <td>أساسي: <span class="big-num">${escapeHtml(env.students_count)}</span> &nbsp;|&nbsp; احتياط: <span class="big-num">${escapeHtml(env.reserve_count)}</span> &nbsp;|&nbsp; الإجمالي: <span class="big-num">${escapeHtml(env.total_sheets)}</span></td>
            <th>اللجان المشمولة</th>
            <td>${escapeHtml((env.committees_summary || []).join('، ') || 'كافة لجان النطاق')}</td>
          </tr>
          <tr>
            <th>المدارس المضمومة</th>
            <td colspan="3">${escapeHtml((env.schools_summary || []).join(' • ') || '—')}</td>
          </tr>
        </table>

        <div class="models-box">
          <strong>توزيع النماذج داخل المظروف (${modelsEntries.length} نموذجاً):</strong>
          <div class="models-pills">${modelsHtml || '—'}</div>
        </div>

        <div class="sign-grid">
          <div class="sign-box">مسؤول الطباعة والعدّ<br /><br />الاسم / التوقيع: ....................</div>
          <div class="sign-box">لجنة التغليف والختم<br /><br />الاسم / التوقيع: ....................</div>
          <div class="sign-box">استلام رئيس المركز<br /><br />الاسم / التوقيع: ....................</div>
        </div>
      </div>
    `)
  }

  openPrintHtmlWindow(`ملصقات المظاريف — ${meta.examTitle}`, pages.join(''), pageCss)
}

export async function printCenterDeliveryManifest(
  centerName: string,
  centerCode: string,
  envelopes: any[],
  meta: EnvelopePrintMeta
) {
  const first = envelopes[0] || {}
  const totalStudents = envelopes.reduce((s, e) => s + (e.students_count || 0), 0)
  const totalReserve = envelopes.reduce((s, e) => s + (e.reserve_count || 0), 0)
  const totalSheets = envelopes.reduce((s, e) => s + (e.total_sheets || 0), 0)
  const qrImg = await generateQrDataUrl(`MANIFEST|EXAM:${meta.examTitle}|CENTER:${centerCode || centerName}|ENVS:${envelopes.length}|SHEETS:${totalSheets}`)

  const rowsHtml = envelopes.map((e, i) => `
    <tr>
      <td style="text-align:center;font-family:monospace;">${i + 1}</td>
      <td style="font-family:monospace;font-weight:800;">${escapeHtml(e.envelope_code)}</td>
      <td style="text-align:center;font-family:monospace;">${escapeHtml(e.envelope_number)} / ${escapeHtml(e.total_envelopes_in_center)}</td>
      <td style="text-align:center;font-family:monospace;">${escapeHtml(e.seat_from)} ← ${escapeHtml(e.seat_to)}</td>
      <td>${escapeHtml((e.committees_summary || []).join('، ') || '—')}</td>
      <td style="text-align:center;font-family:monospace;">${escapeHtml(e.students_count)}</td>
      <td style="text-align:center;font-family:monospace;">${escapeHtml(e.reserve_count)}</td>
      <td style="text-align:center;font-family:monospace;font-weight:900;">${escapeHtml(e.total_sheets)}</td>
      <td style="text-align:center;">☐ سليم</td>
    </tr>
  `).join('')

  const html = `
    <div class="sheet-page">
      <div class="hdr">
        <div class="hdr-right">
          <div>${escapeHtml(meta.headerLine1 || 'الجمهورية اليمنية')}</div>
          <div>${escapeHtml(meta.headerLine2 || 'وزارة التربية والتعليم والبحث العلمي')}</div>
          <div>${escapeHtml(meta.headerLine3 || 'اللجنة العليا للاختبارات — لجنة المطبعة السرية المركزية')}</div>
        </div>
        <div class="hdr-center">
          <div class="title">كشف استلام وتسليم مظاريف مركز امتحاني</div>
          <div class="sub">${escapeHtml(meta.examTitle)} — ${escapeHtml(meta.subjectName)}</div>
          <div class="sub">${escapeHtml(meta.classTrackName || '')} ${meta.yearName ? `• ${escapeHtml(meta.yearName)}` : ''}</div>
        </div>
        <div class="qr-box">
          ${qrImg ? `<img src="${qrImg}" alt="QR" />` : ''}
          <div class="qr-code-txt">مركز ${escapeHtml(centerCode || '—')}</div>
        </div>
      </div>

      <table class="spec">
        <tr>
          <th>المحافظة</th><td>${escapeHtml(first.governorateName || '—')}</td>
          <th>المديرية</th><td>${escapeHtml(first.directorateName || '—')}</td>
        </tr>
        <tr>
          <th>المركز الامتحاني</th><td>${escapeHtml(centerName)} ${centerCode ? `(${escapeHtml(centerCode)})` : ''}</td>
          <th>إجمالي المظاريف والأوراق</th><td>${envelopes.length} مظروف • ${totalStudents} أساسي + ${totalReserve} احتياط = <strong>${totalSheets}</strong> ورقة</td>
        </tr>
      </table>

      <table class="spec">
        <thead>
          <tr>
            <th style="width:40px;text-align:center;">م</th>
            <th>رمز المظروف</th>
            <th style="text-align:center;">رقم المظروف</th>
            <th style="text-align:center;">نطاق أرقام الجلوس</th>
            <th>اللجان</th>
            <th style="text-align:center;">أساسي</th>
            <th style="text-align:center;">احتياط</th>
            <th style="text-align:center;">الإجمالي</th>
            <th style="text-align:center;">مطابقة الختم</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>

      <div class="sign-grid">
        <div class="sign-box">مسؤول التسليم بالمطبعة السرية<br /><br />الاسم / التوقيع: ....................</div>
        <div class="sign-box">المندوب / اللجنة الأمنية<br /><br />الاسم / التوقيع: ....................</div>
        <div class="sign-box">رئيس المركز الامتحاني (المستلم)<br /><br />الاسم / التوقيع والختم: .............</div>
      </div>
    </div>
  `
  openPrintHtmlWindow(`كشف تسليم مركز ${centerName}`, html, '@page { size: A4 landscape; margin: 10mm; }')
}
