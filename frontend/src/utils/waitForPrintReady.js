/**
 * Real DOM readiness helper for print & Vector PDF exports.
 * Replaces arbitrary hardcoded setTimeout sleeps with real font, image,
 * and animation-frame paint completion checks.
 */

export function nextAnimationFrames(count = 2) {
  return new Promise((resolve) => {
    let remaining = Math.max(1, count)
    const tick = () => {
      remaining -= 1
      if (remaining <= 0) {
        resolve()
      } else {
        window.requestAnimationFrame(tick)
      }
    }
    window.requestAnimationFrame(tick)
  })
}

export async function waitForPrintReady(containerEl, { maxFontWaitMs = 1500, maxImageWaitMs = 8000 } = {}) {
  if (!containerEl) return

  if (document.fonts && document.fonts.ready) {
    await Promise.race([
      document.fonts.ready.catch(() => {}),
      new Promise((resolve) => setTimeout(resolve, maxFontWaitMs)),
    ])
  }

  // Wait one frame for newly mounted v-for / Vue child components to attach <img> src values
  await nextAnimationFrames(1)

  const pendingImgs = Array.from(containerEl.querySelectorAll('img')).filter((img) => !img.complete)
  if (pendingImgs.length > 0) {
    const imgPromises = pendingImgs.map(
      (img) => new Promise((resolve) => {
        const done = () => {
          img.removeEventListener('load', done)
          img.removeEventListener('error', done)
          resolve()
        }
        img.addEventListener('load', done, { once: true })
        img.addEventListener('error', done, { once: true })
      })
    )
    await Promise.race([
      Promise.all(imgPromises),
      new Promise((resolve) => setTimeout(resolve, maxImageWaitMs)),
    ])
  }

  // Allow measurement observers (e.g. YemeniOfficialQuestionPaper auto-fit) to settle
  await nextAnimationFrames(2)
}
