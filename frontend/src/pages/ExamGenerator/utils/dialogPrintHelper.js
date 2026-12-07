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

  const iframe = document.createElement('iframe')
  iframe.style.position = 'fixed'
  iframe.style.right = '0'
  iframe.style.bottom = '0'
  iframe.style.width = '0'
  iframe.style.height = '0'
  iframe.style.border = '0'
  iframe.style.visibility = 'hidden'
  document.body.appendChild(iframe)

  const cleanup = () => {
    setTimeout(() => {
      if (iframe.parentNode) {
        iframe.parentNode.removeChild(iframe)
      }
    }, 500)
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

    // Clone and strip non-printable elements (measurement sandboxes, preview toolbars) before serializing
    const clonedEl = element.cloneNode(true)
    clonedEl.querySelectorAll('.d-print-none, .measure-sandbox-hidden, .student-preview-strip').forEach((n) => n.remove())

    doc.open()
    doc.write(`<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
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

    const win = iframe.contentWindow
    if (win) {
      win.focus()
      win.onafterprint = cleanup
      win.print()
      // Fallback cleanup in case onafterprint doesn't fire
      setTimeout(cleanup, 3000)
    } else {
      cleanup()
    }
  } catch (err) {
    console.error('Dialog iframe print error:', err)
    cleanup()
    window.print()
  }
}
