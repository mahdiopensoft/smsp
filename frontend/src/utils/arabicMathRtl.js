/**
 * Authentic Yemeni / Arabic RTL Mathematics Rendering Engine (100% Offline)
 *
 * Automatically renders Arabic mathematics formulas from Right-to-Left (RTL):
 *   - Equation flows naturally Right-to-Left (e.g. س = (-ب ± √(ب² - 4أجـ)) / 2أ)
 *   - Radicals (√), integrals (∫), braces ({), arrows (→ becomes ←), and inequalities
 *     mirror authentically to match Yemeni Ministry of Education textbooks!
 *   - Multi-digit numbers (12, 25, 100) and Arabic words (جا، جتا، نها، لو، جـ، هـ)
 *     remain 100% upright and connected.
 *   - Latin / English math & mhchem chemical equations (\ce{...}) stay classic LTR.
 */
import katex from 'katex'
import 'katex/contrib/mhchem'

const ARABIC_REGEX = /[\u0600-\u06FF]/

// Symbols that SHOULD stay horizontally mirrored in Arabic RTL math so they point/open right-to-left:
const KEEP_MIRRORED_SYMBOLS = new Set([
  '→', '←', '⇒', '⇐', '↦', '⟶', '⟵',
  '<', '>', '≤', '≥', '≪', '≫', '≮', '≯',
  '∈', '∉', '∋', '⊂', '⊃', '⊆', '⊇',
  '√', '∫', '∬', '∭', '∮', '∑', '∏',
  '(', ')', '[', ']', '{', '}', '⟨', '⟩',
  '∠', '△',
])

export function isArabicRtlFormula(latex) {
  if (!latex || typeof latex !== 'string') return false
  // Chemical equations (\ce{...}) always flow left-to-right even if catalyst caption is Arabic
  if (/\\ce\s*\{/.test(latex)) return false
  // DNA/RNA Latin biology strings (e.g. DNA -> mRNA) stay LTR
  if (/\\text\{\s*(DNA|RNA|mRNA|ATP|ADP|pH)\s*\}/i.test(latex)) return false
  return ARABIC_REGEX.test(latex)
}

function postProcessArabicRtlContainer(container) {
  // 1. Group consecutive standalone digit spans (.mord with 0-9 / .) into ONE un-mirrored span
  //    so multi-digit numbers like "12", "25", "100", "3.14" read properly (never "21" or "001")!
  const parents = new Set()
  container.querySelectorAll('.katex-html .mord').forEach((el) => {
    if (el.closest('.mord.text') || el.children.length > 0) return
    if (/^[0-9.]+$/.test(el.textContent.trim())) {
      parents.add(el.parentElement)
    }
  })

  parents.forEach((parent) => {
    if (!parent) return
    const children = Array.from(parent.childNodes)
    let i = 0
    while (i < children.length) {
      const c = children[i]
      const isDigit =
        c.nodeType === 1 &&
        c.classList.contains('mord') &&
        !c.classList.contains('text') &&
        c.children.length === 0 &&
        /^[0-9.]$/.test(c.textContent.trim())
      if (isDigit) {
        const run = [c]
        let j = i + 1
        while (j < children.length) {
          const nxt = children[j]
          if (
            nxt.nodeType === 1 &&
            nxt.classList.contains('mord') &&
            !nxt.classList.contains('text') &&
            nxt.children.length === 0 &&
            /^[0-9.]$/.test(nxt.textContent.trim())
          ) {
            run.push(nxt)
            j++
          } else {
            break
          }
        }
        const wrap = document.createElement('span')
        wrap.className = 'ar-unmirror'
        parent.insertBefore(wrap, run[0])
        run.forEach((node) => wrap.appendChild(node))
        i = j
      } else {
        i++
      }
    }
  })

  // 2. Un-mirror standalone leaf math symbols (Arabic operatorname words, Greek/Latin letters, +, -, =, ±, ×, ÷, !)
  //    while leaving directional glyphs (√, ∫, →, <, >, ≤, ≥, parens, braces) mirrored for authentic RTL!
  container
    .querySelectorAll(
      '.katex-html .mord, .katex-html .mbin, .katex-html .mrel, .katex-html .mclose, .katex-html .mopen, .katex-html .mpunct'
    )
    .forEach((el) => {
      if (el.closest('.mord.text') || el.closest('.ar-unmirror') || el.children.length > 0) return
      const txt = el.textContent.trim()
      if (!txt || KEEP_MIRRORED_SYMBOLS.has(txt)) return
      el.classList.add('ar-unmirror')
    })
}

export function renderKatexSmart(latex, { displayMode = false, forceRtl = null } = {}) {
  const clean = (latex || '').trim()
  if (!clean) return ''
  const rawHtml = katex.renderToString(clean, {
    displayMode,
    throwOnError: false,
    strict: 'ignore',
    trust: false,
  })
  const useRtl = forceRtl !== null ? Boolean(forceRtl) : isArabicRtlFormula(clean)
  if (!useRtl) {
    return rawHtml
  }
  if (typeof document === 'undefined') {
    return `<span class="katex-arabic-rtl">${rawHtml}</span>`
  }
  const host = document.createElement('span')
  host.innerHTML = rawHtml
  postProcessArabicRtlContainer(host)
  return `<span class="katex-arabic-rtl">${host.innerHTML}</span>`
}

/**
 * Shared CSS rules for KaTeX (both screen via style.css and official exam printing via questionPaperPrintStyles.ts).
 */
export const ARABIC_KATEX_RTL_CSS = `
  .katex,
  .katex .katex-html {
    direction: ltr !important;
    unicode-bidi: isolate !important;
  }
  .katex .mord.text,
  .katex .text,
  .katex .mtext {
    unicode-bidi: isolate !important;
    display: inline-block;
  }
  /* Authentic Yemeni / Arabic Right-to-Left (RTL) Mathematical Typesetting */
  .katex-arabic-rtl {
    display: inline-block;
    direction: ltr !important;
    unicode-bidi: isolate !important;
  }
  .katex-arabic-rtl .katex {
    display: inline-block;
  }
  .katex-arabic-rtl .katex-html {
    display: inline-block;
    transform: scaleX(-1);
  }
  .katex-arabic-rtl .katex-html .mord.text,
  .katex-arabic-rtl .katex-html .ar-unmirror {
    display: inline-block;
    transform: scaleX(-1);
    unicode-bidi: isolate !important;
  }
  .katex-arabic-rtl .katex-html .mord.text * {
    transform: none !important;
  }
`

/**
 * Injects or updates Shadow DOM CSS inside MathLive <math-field> so that:
 * - In Arabic Ministerial mode (isArabicRtl = true): formulas display authentically Right-to-Left (RTL)
 *   with connected Arabic words (\operatorname{جا}, \operatorname{جتا}, \operatorname{نها}, \operatorname{جـ}, \operatorname{هـ})
 *   and mirrored Arabic square roots / integrals!
 * - In Latin / International mode (isArabicRtl = false): classic clean Left-to-Right (LTR).
 */
export function syncMathFieldDirectionCss(mf, isArabicRtl = true) {
  if (!mf?.shadowRoot) return
  let style = mf.shadowRoot.querySelector('style[data-arabic-bidi-fix]')
  if (!style) {
    style = document.createElement('style')
    style.setAttribute('data-arabic-bidi-fix', 'true')
    mf.shadowRoot.appendChild(style)
  }

  const baseLtrCss = `
    .ML__mathlive,
    .ML__base,
    .ML__container,
    .ML__fieldcontainer {
      direction: ltr !important;
      unicode-bidi: isolate !important;
    }
    .ML__thinspace,
    .ML__medspace,
    .ML__thickspace,
    .ML__quad {
      display: inline !important;
      padding-inline-start: 0.17em;
    }
    .ML__thinspace::before,
    .ML__medspace::before,
    .ML__thickspace::before,
    .ML__quad::before,
    .ML__cmr::before,
    .ML__open::before,
    .ML__close::before,
    .ML__punct::before {
      content: "\\200E";
    }
    .ML__cmr::after,
    .ML__open::after,
    .ML__close::after,
    .ML__punct::after {
      content: "\\200E";
    }
  `

  const arabicRtlMirrorCss = isArabicRtl
    ? `
    /* Authentic Arabic Ministerial RTL Layout inside <math-field> — starts cleanly from the RIGHT! */
    .ML__container {
      flex-direction: row-reverse !important;
      text-align: right;
    }
    .ML__content {
      justify-content: flex-end !important;
    }
    .ML__base {
      display: inline-block;
      transform: scaleX(-1);
    }
    /* Connected multi-letter Arabic words via \\operatorname{...} stay 100% joined cursive Arabic,
       while big math operators (∫, ∑, ∏) stay mirrored in authentic Arabic RTL! */
    .ML__op-group:not(:has(.ML__large-op)):not(:has(.ML__small-op)) {
      display: inline-block;
      transform: scaleX(-1);
      direction: rtl !important;
      unicode-bidi: isolate !important;
    }
    .ML__op-group:not(:has(.ML__large-op)):not(:has(.ML__small-op)) .ML__cmr,
    .ML__op-group:not(:has(.ML__large-op)):not(:has(.ML__small-op)) .ML__text {
      display: inline !important;
      transform: none !important;
    }
    .ML__op-group:not(:has(.ML__large-op)):not(:has(.ML__small-op)) .ML__cmr::before,
    .ML__op-group:not(:has(.ML__large-op)):not(:has(.ML__small-op)) .ML__cmr::after {
      content: none !important;
    }
    /* Un-mirror upright single letters & numbers */
    .ML__text,
    .ML__cmr,
    .ML__mathit {
      display: inline-block;
      transform: scaleX(-1);
    }
    /* Keep directional delimiters, radicals, and big operators mirrored for authentic RTL! */
    .ML__open,
    .ML__close,
    .ML__delim-size1,
    .ML__delim-size2,
    .ML__delim-size3,
    .ML__delim-size4,
    .ML__sqrt-sign,
    .ML__large-op,
    .ML__small-op {
      transform: none !important;
    }
  `
    : ''

  style.textContent = baseLtrCss + arabicRtlMirrorCss
}
