/**
 * Scientific, Mathematical & Quranic Markup Renderer (100% Offline — REQ-12 / REQ-13 / REQ-15)
 * Uses locally bundled KaTeX + mhchem (zero CDN dependency), official Uthmani Hafs Quran styling,
 * Markdown tables, and Syntax-highlighted code blocks.
 */
import katex from 'katex'
import 'katex/dist/katex.min.css'
import 'katex/contrib/mhchem'
import { sanitizeHtml } from '@/utils/sanitizeHtml'
import { renderKatexSmart } from '@/utils/arabicMathRtl'

export function ensureKaTeXLoaded() {
  // KaTeX + mhchem are now bundled locally offline; keep helper for backwards compatibility
  if (typeof window !== 'undefined' && !window.katex) {
    window.katex = katex
  }
}

// Display-only safeguard for pasted external Tanzil verses so KFGQPC UthmanicHafs v0.18
// never shows uni0600 dotted circles or double ayah medallions.
const normalizeForUthmanicHafs = (text) =>
  String(text || '')
    .replace(/\u06DD(?=\s*[\u0660-\u0669])/g, '')
    .replace(/\u06DF/g, '\u0652')
    .replace(/\u06E3/g, '\u06DC')
    .replace(/\u06EB/g, '\u06EC')

export function parseScientificMarkup(raw) {
  if (!raw || typeof raw !== 'string') return ''

  let html = raw

  // 0. Extract Quran Uthmani tokens into placeholders first so math/markdown never corrupts them (REQ-12)
  const quranPlaceholders = []
  const stashQuran = (renderedHtml) => {
    const token = `@@QURAN_BLOCK_${quranPlaceholders.length}@@`
    quranPlaceholders.push(renderedHtml)
    return token
  }

  // Block Quran verse: [[quran-block:ref]]...[[/quran-block]] or [[quran-block]]...[[/quran-block]]
  html = html.replace(/\[\[quran-block(?::([^\]]*))?\]\]([\s\S]*?)\[\[\/quran-block\]\]/g, (_, refLabel, verseText) => {
    const cleanRef = refLabel && refLabel.trim() ? `<span class="quran-ref-badge">[${escapeHtml(refLabel.trim())}]</span>` : ''
    return stashQuran(`<div class="quran-verse-block" dir="rtl"><span class="quran-uthmani-text">${escapeHtml(normalizeForUthmanicHafs(verseText.trim()))}</span>${cleanRef}</div>`)
  })

  // Inline Quran verse: [[quran:ref]]...[[/quran]] or [[quran]]...[[/quran]]
  html = html.replace(/\[\[quran(?::([^\]]*))?\]\]([\s\S]*?)\[\[\/quran\]\]/g, (_, refLabel, verseText) => {
    const cleanRef = refLabel && refLabel.trim() ? `<span class="quran-ref-badge">[${escapeHtml(refLabel.trim())}]</span>` : ''
    return stashQuran(`<span class="quran-verse-inline" dir="rtl"><span class="quran-uthmani-text">${escapeHtml(normalizeForUthmanicHafs(verseText.trim()))}</span>${cleanRef}</span>`)
  })

  // Standalone-line Uthmani verse (inserted in block mode: own line ﴿...﴾ [ref]) -> Majestic Mushaf block frame
  html = html.replace(/(?:^|\n)[ \t]*﴿([^﴾]+)﴾(?:[ \t]*\[([^\]]+)\])?[ \t]*(?=\n|$)/g, (match, verseInner, refText) => {
    const cleanRef = refText && refText.trim() ? `<span class="quran-ref-badge">[${escapeHtml(refText.trim())}]</span>` : ''
    return stashQuran(`<div class="quran-verse-block" dir="rtl"><span class="quran-uthmani-text">﴿${escapeHtml(normalizeForUthmanicHafs(verseInner))}﴾</span>${cleanRef}</div>`)
  })

  // Inline Uthmani verses wrapped in ornate Quranic parentheses ﴿...﴾ with optional [سورة: آية] reference
  html = html.replace(/﴿([^﴾]+)﴾(?:\s*\[([^\]]+)\])?/g, (_, verseInner, refText) => {
    const cleanRef = refText && refText.trim() ? `<span class="quran-ref-badge">[${escapeHtml(refText.trim())}]</span>` : ''
    return stashQuran(`<span class="quran-verse-inline quran-uthmani-text" dir="rtl">﴿${escapeHtml(normalizeForUthmanicHafs(verseInner))}﴾</span>${cleanRef}`)
  })

  // Stash rendered HTML blocks (code, tables, math) so newline-to-<br> never corrupts SVG paths or <pre> blocks.
  const sciPlaceholders = []
  const stashBlock = (renderedHtml) => {
    const token = `@@SCI_BLOCK_${sciPlaceholders.length}@@`
    sciPlaceholders.push(renderedHtml)
    return token
  }

  // 1. Parse Code Blocks ```lang ... ```
  html = html.replace(/```([a-zA-Z0-9_]*)\n([\s\S]*?)```/g, (match, lang, code) => {
    return stashBlock(`<div class="code-block-wrapper my-3 rounded-lg overflow-hidden border-subtle">
      <div class="code-block-header px-3 py-1 bg-surface-variant d-flex justify-space-between align-center font-mono text-caption">
        <span class="text-uppercase font-weight-bold text-primary">${lang || 'code'}</span>
        <span>كود برمجي</span>
      </div>
      <pre class="pa-3 ma-0 text-ltr font-mono" style="background: rgba(0,0,0,0.85); color: #e2e8f0; overflow-x: auto; font-size: 0.88rem; direction: ltr; text-align: left;"><code>${escapeHtml(code.trim())}</code></pre>
    </div>`)
  })

  // 2. Parse Inline Code `...`
  html = html.replace(/`([^`]+)`/g, (match, code) => {
    return stashBlock(`<code class="px-1 py-0.5 rounded font-mono text-primary bg-surface-variant font-weight-bold" style="direction: ltr; display: inline-block;">${escapeHtml(code)}</code>`)
  })

  // 3. Parse Markdown Tables (match full rows ending with | so multi-column rows never split)
  html = html.replace(/(?:^|\n)(\|[^\n]+\|\r?\n\|[\s:\-|]+\|\r?\n(?:\|[^\n]+\|(?:\r?\n|$))+)/g, (match, tableText) => {
    const prefix = match.startsWith('\n') ? '\n' : ''
    return `${prefix}${stashBlock(renderMarkdownTable(tableText))}`
  })

  // 4. Render Math & Chemistry Formulas ($$...$$ and $...$)
  // Display Math ($$...$$)
  html = html.replace(/\$\$([\s\S]+?)\$\$/g, (match, tex) => {
    return stashBlock(renderTex(tex.trim(), true))
  })

  // Inline Math ($...$)
  html = html.replace(/\$([^\$\n]+?)\$/g, (match, tex) => {
    return stashBlock(renderTex(tex.trim(), false))
  })

  // 5. Line Breaks (only in plain text outside stashed blocks)
  html = html.replace(/\n/g, '<br>')

  // 6. Restore stashed HTML blocks (use callback so special '$' sequences inside KaTeX are never interpreted)
  for (let i = sciPlaceholders.length - 1; i >= 0; i--) {
    html = html.replace(`@@SCI_BLOCK_${i}@@`, () => sciPlaceholders[i])
  }

  // 7. Restore Quran Uthmani blocks
  for (let i = 0; i < quranPlaceholders.length; i++) {
    html = html.replace(`@@QURAN_BLOCK_${i}@@`, () => quranPlaceholders[i])
  }

  return sanitizeHtml(html)
}

function renderTex(tex, displayMode) {
  // Option A: Local Offline Bundled KaTeX (+ mhchem) with automatic Yemeni Arabic RTL support
  try {
    const rendered = renderKatexSmart(tex, { displayMode })
    const modeTag = displayMode ? 'block' : 'inline'
    return `<span class="math-formula-rendered math-mode-${modeTag}" data-latex="${escapeHtml(tex)}" data-display="${modeTag}" dir="ltr">${rendered}</span>`
  } catch (e) {
    // Fallback
  }

  // Option B: Built-in Resilient Fallback Math Engine (Pure HTML + CSS)
  return fallbackMathRenderer(tex, displayMode)
}

function fallbackMathRenderer(tex, displayMode) {
  let res = tex

  // Chemistry arrows
  res = res.replace(/\\rightarrow/g, ' &rarr; ')
  res = res.replace(/\\rightleftharpoons/g, ' &#8652; ')
  res = res.replace(/\\xrightarrow\{\\Delta\}/g, ' <span class="math-arrow-cond">&Delta;&rarr;</span> ')
  res = res.replace(/\\xrightarrow\{([^}]+)\}/g, ' <span class="math-arrow-cond"><sup>$1</sup>&rarr;</span> ')
  res = res.replace(/\\uparrow/g, ' &uarr; ')
  res = res.replace(/\\downarrow/g, ' &darr; ')

  // Fractions: \frac{num}{den}
  res = res.replace(/\\frac\{([^}]+)\}\{([^}]+)\}/g, '<span class="inline-fraction"><span class="numerator">$1</span><span class="fraction-bar"></span><span class="denominator">$2</span></span>')

  // Roots: \sqrt[n]{x} and \sqrt{x}
  res = res.replace(/\\sqrt\[([^\]]+)\]\{([^}]+)\}/g, '<span class="math-root"><sup>$1</sup>&radic;<span class="root-overbar">$2</span></span>')
  res = res.replace(/\\sqrt\{([^}]+)\}/g, '<span class="math-root">&radic;<span class="root-overbar">$1</span></span>')

  // Superscript & Subscript: x^{2} and x_{1}
  res = res.replace(/\^{([^}]+)\}/g, '<sup>$1</sup>')
  res = res.replace(/\^([0-9a-zA-Z+-]+)/g, '<sup>$1</sup>')
  res = res.replace(/_\{([^}]+)\}/g, '<sub>$1</sub>')
  res = res.replace(/_([0-9a-zA-Z+-]+)/g, '<sub>$1</sub>')

  // Integrals & Summations
  res = res.replace(/\\int/g, '<span class="math-big-symbol">&int;</span>')
  res = res.replace(/\\iint/g, '<span class="math-big-symbol">&int;&int;</span>')
  res = res.replace(/\\oint/g, '<span class="math-big-symbol">&#8750;</span>')
  res = res.replace(/\\sum/g, '<span class="math-big-symbol">&sum;</span>')
  res = res.replace(/\\prod/g, '<span class="math-big-symbol">&prod;</span>')
  res = res.replace(/\\lim/g, '<span class="math-op">lim</span>')

  // Greek letters
  const greekMap = {
    '\\alpha': '&alpha;', '\\beta': '&beta;', '\\gamma': '&gamma;', '\\delta': '&delta;',
    '\\epsilon': '&epsilon;', '\\theta': '&theta;', '\\lambda': '&lambda;', '\\mu': '&mu;',
    '\\nu': '&nu;', '\\pi': '&pi;', '\\rho': '&rho;', '\\sigma': '&sigma;', '\\tau': '&tau;',
    '\\phi': '&phi;', '\\omega': '&omega;', '\\Delta': '&Delta;', '\\Theta': '&Theta;',
    '\\Lambda': '&Lambda;', '\\Sigma': '&Sigma;', '\\Omega': '&Omega;', '\\infty': '&infin;',
    '\\pm': '&plusmn;', '\\times': '&times;', '\\div': '&divide;', '\\ne': '&ne;',
    '\\le': '&le;', '\\ge': '&ge;', '\\approx': '&asymp;', '\\in': '&isin;', '\\notin': '&notin;',
    '\\subset': '&sub;', '\\cup': '&cup;', '\\cap': '&cap;', '\\emptyset': '&empty;',
    '\\land': '&and;', '\\lor': '&or;', '\\neg': '&not;', '\\oplus': '&oplus;',
    '\\implies': '&rArr;', '\\iff': '&hArr;', '\\forall': '&forall;', '\\exists': '&exist;',
    '\\nabla': '&nabla;', '\\circ': '&deg;'
  }
  for (const [key, val] of Object.entries(greekMap)) {
    res = res.replaceAll(key, val)
  }

  // Text inside math \text{...}
  res = res.replace(/\\text\{([^}]+)\}/g, '<span class="math-text">$1</span>')
  res = res.replace(/\\mathbb\{R\}/g, '<span class="font-weight-bold font-serif">&#8477;</span>')
  res = res.replace(/\\mathbb\{Z\}/g, '<span class="font-weight-bold font-serif">&#8484;</span>')
  res = res.replace(/\\mathbb\{N\}/g, '<span class="font-weight-bold font-serif">&#8469;</span>')
  res = res.replace(/\\mathbb\{C\}/g, '<span class="font-weight-bold font-serif">&#8450;</span>')

  // Vectors: \vec{v}
  res = res.replace(/\\vec\{([^}]+)\}/g, '<span class="math-vec">$1&#8407;</span>')

  // Matrices: \begin{pmatrix} ... \end{pmatrix}
  res = res.replace(/\\begin\{pmatrix\}([\s\S]+?)\\end\{pmatrix\}/g, (match, inner) => {
    const rows = inner.split('\\\\').map(r => r.split('&').map(c => c.trim()))
    let matrixHtml = '<span class="inline-matrix pmatrix"><span class="matrix-bracket left">(</span><table class="matrix-table">'
    rows.forEach(r => {
      matrixHtml += '<tr>'
      r.forEach(c => { matrixHtml += `<td>${fallbackMathRenderer(c, false)}</td>` })
      matrixHtml += '</tr>'
    })
    matrixHtml += '</table><span class="matrix-bracket right">)</span></span>'
    return matrixHtml
  })

  // Determinants: \begin{vmatrix} ... \end{vmatrix}
  res = res.replace(/\\begin\{vmatrix\}([\s\S]+?)\\end\{vmatrix\}/g, (match, inner) => {
    const rows = inner.split('\\\\').map(r => r.split('&').map(c => c.trim()))
    let matrixHtml = '<span class="inline-matrix vmatrix"><span class="matrix-bracket bar">|</span><table class="matrix-table">'
    rows.forEach(r => {
      matrixHtml += '<tr>'
      r.forEach(c => { matrixHtml += `<td>${fallbackMathRenderer(c, false)}</td>` })
      matrixHtml += '</tr>'
    })
    matrixHtml += '</table><span class="matrix-bracket bar">|</span></span>'
    return matrixHtml
  })

  // Clean remaining braces
  res = res.replace(/\\left\(/g, '(').replace(/\\right\)/g, ')')
  res = res.replace(/\\left\[/g, '[').replace(/\\right\]/g, ']')
  res = res.replace(/\\left\|/g, '|').replace(/\\right\|/g, '|')
  res = res.replace(/\\\,/g, ' ')

  const wrapClass = displayMode ? 'math-display-block my-2 text-center' : 'math-inline'
  return `<span class="${wrapClass} text-ltr" style="direction: ltr; display: ${displayMode ? 'block' : 'inline-flex'}; align-items: center;">${res}</span>`
}

function renderMarkdownTable(tableText) {
  const lines = tableText.trim().split(/\r?\n/).filter(l => l.trim().length > 0)
  if (lines.length < 2) return tableText

  const splitRow = (line) => line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map(c => c.trim())
  const headerCells = splitRow(lines[0])
  const rows = lines.slice(2).map(splitRow)
  const isPunnett = (headerCells[0] || '').includes('♂') || (headerCells[0] || '').includes('♀')
  const tableDir = isPunnett ? ' dir="ltr"' : ''
  const tableStyle = isPunnett
    ? 'border-collapse: collapse; margin: 6px auto; min-width: 240px; border: 1.5px solid #334155;'
    : 'border-collapse: collapse; width: 100%; margin: 6px 0; border: 1px solid #94a3b8;'
  const thStyle = 'background: #f1f5f9; color: #0f172a; border: 1px solid #64748b; padding: 6px 14px; text-align: center; font-weight: 700;'
  const tdStyle = 'background: #ffffff; color: #0f172a; border: 1px solid #64748b; padding: 6px 14px; text-align: center; font-weight: 600;'

  let html = `<div class="my-3 overflow-x-auto"><table class="scientific-table"${tableDir} style="${tableStyle}"><thead><tr>`
  headerCells.forEach(h => {
    html += `<th style="${thStyle}">${parseScientificMarkup(h)}</th>`
  })
  html += `</tr></thead><tbody>`

  rows.forEach(r => {
    html += `<tr>`
    r.forEach((c, idx) => {
      const cellTag = isPunnett && idx === 0 ? 'th' : 'td'
      const cellStyle = isPunnett && idx === 0 ? thStyle : tdStyle
      html += `<${cellTag} style="${cellStyle}">${parseScientificMarkup(c)}</${cellTag}>`
    })
    html += `</tr>`
  })

  html += `</tbody></table></div>`
  return html
}

function escapeHtml(text) {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;')
}
