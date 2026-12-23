/**
 * Print a specific DOM element (e.g., .print-paper-sheet inside a Vuetify dialog)
 * using an isolated hidden iframe so modal overlays/scroll containers never clip or
 * bleed into the printed output, and popup blockers are never triggered.
 */
export async function printElementInIframe(element, { title = 'طباعة', extraCss = '', includeHostStyles = true } = {}) {
  if (!element) {
    window.print()
    return
  }

  const FRAME_ID = 'omr-dialog-print-frame'
  const existingFrame = document.getElementById(FRAME_ID)
  if (existingFrame && existingFrame.parentNode) {
    existingFrame.parentNode.removeChild(existingFrame)
  }

  // Use an off-screen non-zero frame instead of 0x0 visibility:hidden so Windows/Chromium
  // print preview compositors never stall on "Loading preview...".
  const iframe = document.createElement('iframe')
  iframe.id = FRAME_ID
  iframe.setAttribute('aria-hidden', 'true')
  iframe.style.position = 'fixed'
  iframe.style.left = '-10000px'
  iframe.style.top = '-10000px'
  iframe.style.width = '1024px'
  iframe.style.height = '768px'
  iframe.style.border = '0'
  iframe.style.opacity = '0.01'
  iframe.style.pointerEvents = 'none'
  iframe.style.zIndex = '-9999'
  document.body.appendChild(iframe)

  let cleaned = false
  let fallbackTimer = null
  const cleanup = () => {
    if (cleaned) return
    cleaned = true
    if (fallbackTimer) {
      clearTimeout(fallbackTimer)
      fallbackTimer = null
    }
    setTimeout(() => {
      if (iframe.parentNode) {
        iframe.parentNode.removeChild(iframe)
      }
    }, 1000)
  }

  try {
    const doc = iframe.contentDocument || iframe.contentWindow?.document
    if (!doc) {
      cleanup()
      window.print()
      return
    }

    // Collect stylesheets only when needed, stripping any rogue global @page rules (e.g. style.css margin: 10px !important)
    let stylesHtml = ''
    if (includeHostStyles) {
      const styleNodes = Array.from(document.querySelectorAll('link[rel="stylesheet"], style'))
      stylesHtml = styleNodes
        .map((node) => {
          if (node.tagName === 'STYLE') {
            const cleaned = (node.textContent || '').replace(/@page\s*\{[^}]*\}/gi, '')
            return `<style>${cleaned}</style>`
          }
          return node.outerHTML
        })
        .join('\n')
    }

    const safeTitle = String(title || 'طباعة').replace(/[<>]/g, '')
    const baseHref = `${window.location.origin}/`

    // Clone and strip non-printable elements (measurement sandboxes, preview toolbars) before serializing
    const clonedEl = element.cloneNode(true)
    clonedEl.querySelectorAll('.d-print-none, .measure-sandbox-hidden, .student-preview-strip').forEach((n) => n.remove())

    doc.open()
    doc.write(`<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <base href="${baseHref}" />
  <title>${safeTitle}</title>
  ${stylesHtml}
  <style>
    @page {
      size: A4 portrait;
      margin: 10mm;
    }
    html, body {
      margin: 0 !important;
      padding: 0 !important;
      background: #ffffff !important;
      color: #000000 !important;
      direction: rtl;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }
    .d-print-none {
      display: none !important;
    }
    .print-paper-sheet {
      box-shadow: none !important;
      border: none !important;
      background: #ffffff !important;
      color: #000000 !important;
      max-width: 100% !important;
      width: 100% !important;
      margin: 0 !important;
      padding: 0 !important;
    }
    .bubble-filled {
      background-color: #000000 !important;
      color: #ffffff !important;
      border-color: #000000 !important;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }
    .bubble-circle {
      border-color: #000000 !important;
    }
    .box-border, .id-box, .border-subtle {
      border-color: #000000 !important;
      background: #ffffff !important;
    }
    .th-styled {
      background: #f1f5f9 !important;
      color: #000000 !important;
    }
    .signature-line {
      border-bottom: 2px dotted #000000 !important;
    }
    ${extraCss}
  </style>
</head>
<body>
  <div id="print-root">${clonedEl.outerHTML}</div>
</body>
</html>`)
    doc.close()

    // Wait for stylesheets and images inside the iframe to finish loading
    await new Promise((resolve) => {
      const imgs = Array.from(doc.querySelectorAll('img'))
      if (!imgs.length) {
        setTimeout(resolve, 250)
        return
      }
      let remaining = imgs.length
      const done = () => {
        remaining -= 1
        if (remaining <= 0) setTimeout(resolve, 150)
      }
      imgs.forEach((img) => {
        if (img.complete) {
          done()
        } else {
          img.addEventListener('load', done, { once: true })
          img.addEventListener('error', done, { once: true })
        }
      })
      setTimeout(resolve, 2500)
    })

    // Wait briefly for embedded fonts (with safe timeout so slow/offline fonts never hang)
    if (doc.fonts && doc.fonts.ready) {
      await Promise.race([
        doc.fonts.ready.catch((err) => console.warn('Print iframe fonts wait skipped:', err)),
        new Promise((resolve) => setTimeout(resolve, 1500)),
      ])
    }

    const win = iframe.contentWindow
    if (win) {
      win.addEventListener('afterprint', cleanup, { once: true })
      win.focus()
      win.print()
      // Keep the iframe alive while print preview is open (5 min fallback instead of 3s,
      // which prematurely destroyed the iframe on slower machines / Windows Chrome).
      fallbackTimer = setTimeout(cleanup, 300000)
    } else {
      cleanup()
    }
  } catch (err) {
    console.error('Dialog iframe print error:', err)
    cleanup()
    window.print()
  }
}
