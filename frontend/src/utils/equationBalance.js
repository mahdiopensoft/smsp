/**
 * Exact Chemical Formula Parser & Reaction Balance Checker (100% Offline).
 * Handles coefficients, subscripts, and nested parentheses like Ca(OH)2 or Fe2(SO4)3.
 */

export function parseFormulaAtoms(rawFormula) {
  const clean = String(rawFormula || '')
    .replace(/\s+/g, '')
    .replace(/\((s|l|g|aq)\)$/i, '')
    .replace(/[↑↓^v]+$/g, '')
    .replace(/[+-]+$/, '')
  if (!clean) return {}

  const stack = [{}]
  let i = 0
  while (i < clean.length) {
    const ch = clean[i]
    if (ch === '(' || ch === '[') {
      stack.push({})
      i++
    } else if (ch === ')' || ch === ']') {
      i++
      let numStr = ''
      while (i < clean.length && /\d/.test(clean[i])) {
        numStr += clean[i++]
      }
      const mult = numStr ? Number(numStr) : 1
      const group = stack.pop() || {}
      const top = stack[stack.length - 1]
      for (const [el, cnt] of Object.entries(group)) {
        top[el] = (top[el] || 0) + cnt * mult
      }
    } else if (/[A-Z]/.test(ch)) {
      let sym = ch
      i++
      while (i < clean.length && /[a-z]/.test(clean[i])) {
        sym += clean[i++]
      }
      let numStr = ''
      while (i < clean.length && /\d/.test(clean[i])) {
        numStr += clean[i++]
      }
      const cnt = numStr ? Number(numStr) : 1
      const top = stack[stack.length - 1]
      top[sym] = (top[sym] || 0) + cnt
    } else {
      i++
    }
  }
  return stack[0] || {}
}

function sumSideAtoms(terms) {
  const totals = {}
  for (const t of terms || []) {
    const formula = String(t.formula || '').trim()
    if (!formula) continue
    const coeff = Math.max(1, Number(t.coeff) || 1)
    const atoms = parseFormulaAtoms(formula)
    for (const [el, cnt] of Object.entries(atoms)) {
      totals[el] = (totals[el] || 0) + cnt * coeff
    }
  }
  return totals
}

export function checkReactionBalance(reactants, products) {
  const left = sumSideAtoms(reactants)
  const right = sumSideAtoms(products)
  const elements = Array.from(new Set([...Object.keys(left), ...Object.keys(right)])).sort()
  if (!elements.length) {
    return { ready: false, balanced: false, rows: [], summary: 'أضف متفاعلات ونواتج لفحص الاتزان.' }
  }
  const rows = elements.map((el) => {
    const l = left[el] || 0
    const r = right[el] || 0
    return { element: el, left: l, right: r, ok: l === r }
  })
  const unbalanced = rows.filter((x) => !x.ok)
  return {
    ready: true,
    balanced: unbalanced.length === 0,
    rows,
    summary: unbalanced.length === 0
      ? 'المعادلة موزونة ذرّياً بالكامل'
      : `غير موزونة: ${unbalanced.map((x) => `${x.element} (${x.left} ≠ ${x.right})`).join(' • ')}`,
  }
}

const KNOWN_STANDARD_STATES = {
  H2: 'g', O2: 'g', N2: 'g', Cl2: 'g', F2: 'g', CO2: 'g', CH4: 'g', NH3: 'g',
  H2O: 'l', Br2: 'l', Hg: 'l',
  Na: 's', Fe: 's', Mg: 's', Zn: 's', Cu: 's', Al: 's', Ca: 's', C: 's', CaCO3: 's', NaCl: 's',
}

const STATE_LABEL_AR = { s: 'صلب (s)', l: 'سائل (l)', g: 'غاز (g)', aq: 'محلول مائي (aq)' }

function gcd(a, b) {
  let x = Math.abs(a)
  let y = Math.abs(b)
  while (y) {
    const t = y
    y = x % y
    x = t
  }
  return x || 1
}

/**
 * Returns non-blocking scientific warnings (allowing teachers to still insert intentionally flawed equations for exams).
 */
export function validateEquationWarnings(reactants, products) {
  const warnings = []
  const checkSide = (list, sideKey, sideLabel) => {
    const seen = new Map()
    ;(list || []).forEach((t) => {
      const f = String(t.formula || '').trim()
      if (!f) return
      seen.set(f, (seen.get(f) || 0) + 1)

      if (sideKey === 'reactants' && (t.mark === 'up' || t.mark === 'down')) {
        warnings.push(`علامة ${t.mark === 'up' ? 'تصاعد الغاز (↑)' : 'تكون الراسب (↓)'} مع «${f}» تُستخدم علمياً في النواتج فقط وليس في المتفاعلات.`)
      }
      if (t.mark === 'up' && t.state && t.state !== 'g') {
        warnings.push(`تضارب في «${f}»: علامة الغاز (↑) لا تتوافق مع الحالة (${t.state}).`)
      }
      if (t.mark === 'down' && t.state && t.state !== 's') {
        warnings.push(`تضارب في «${f}»: علامة الراسب (↓) لا تتوافق مع الحالة (${t.state}).`)
      }
      const std = KNOWN_STANDARD_STATES[f]
      if (std && t.state && t.state !== std && !(f === 'H2O' && t.state === 'g')) {
        warnings.push(`تنبيه حالة المادة لـ «${f}» (${sideLabel}): حالتها القياسية ${STATE_LABEL_AR[std]} وليست (${t.state}).`)
      }
    })
    seen.forEach((cnt, f) => {
      if (cnt > 1) {
        warnings.push(`المادة «${f}» مكررة ${cnt} مرات في ${sideLabel} — يُفضّل دمجها في حد واحد بجمع معاملاتها.`)
      }
    })
  }

  checkSide(reactants, 'reactants', 'المتفاعلات')
  checkSide(products, 'products', 'النواتج')

  const bal = checkReactionBalance(reactants, products)
  if (bal.ready && bal.balanced) {
    const coeffs = [...(reactants || []), ...(products || [])]
      .filter((t) => String(t.formula || '').trim())
      .map((t) => Math.max(1, Number(t.coeff) || 1))
    const factor = coeffs.reduce((acc, c) => gcd(acc, c), coeffs[0] || 1)
    if (factor > 1) {
      warnings.push(`المعادلة موزونة، لكن يمكن تبسيط جميع المعاملات بالقسمة على ${factor}.`)
    }
  }
  return warnings
}

/**
 * Matches entered reactant formulas against the verified local reaction library (exact set match).
 */
export function matchLocalReactionByReactants(reactants, localReactions = []) {
  const userSet = new Set((reactants || []).map((t) => String(t.formula || '').trim()).filter(Boolean))
  if (!userSet.size) return null
  for (const r of localReactions) {
    const lhs = String(r.ce || '').split(/->|<=>/)[0] || ''
    const formulas = lhs
      .split('+')
      .map((s) => s.trim().replace(/^\d+/, '').replace(/\((s|l|g|aq)\)$/i, '').trim())
      .filter(Boolean)
    const rSet = new Set(formulas)
    if (rSet.size === userSet.size && [...userSet].every((f) => rSet.has(f))) {
      return r
    }
  }
  return null
}

export function formatTermCe(term) {
  const f = String(term.formula || '').trim()
  if (!f) return ''
  const c = Number(term.coeff) || 1
  const coeffStr = c > 1 ? `${c}` : ''
  const stateStr = term.state ? `(${term.state})` : ''
  const markStr = term.mark === 'up' ? ' ^' : term.mark === 'down' ? ' v' : ''
  return `${coeffStr}${f}${stateStr}${markStr}`
}

export function buildReactionCe({ reactants, products, arrowType = 'forward', condTop = '', condBottom = '', displayMode = 'block' }) {
  const lhs = (reactants || []).map(formatTermCe).filter(Boolean).join(' + ')
  const rhs = (products || []).map(formatTermCe).filter(Boolean).join(' + ')
  if (!lhs && !rhs) return ''

  let arrow = '->'
  if (arrowType === 'eq') arrow = '<=>'
  else if (arrowType === 'heat') arrow = '->[\\Delta]'
  else if (arrowType === 'custom') {
    const top = String(condTop || '').trim()
    const bot = String(condBottom || '').trim()
    const wrap = (s) => (/[\u0600-\u06FF\s]/.test(s) ? `\\text{${s}}` : s)
    if (top && bot) arrow = `->[${wrap(top)}][${wrap(bot)}]`
    else if (top) arrow = `->[${wrap(top)}]`
    else arrow = '->'
  }

  const expr = `\\ce{${lhs || '?'} ${arrow} ${rhs || '?'}}`
  return displayMode === 'block' ? `$$${expr}$$` : `$${expr}$`
}
