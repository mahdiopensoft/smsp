/**
 * Picks a directory using the native File System Access API when available
 * (guaranteed OS folder picker in Chrome/Edge on localhost/HTTPS), returning
 * an array of `{ file, relativePath }`, or `null` when unsupported so callers
 * can fall back to `<input type="file" webkitdirectory>`.
 *
 * Returns `[]` when the user cancels the picker dialog.
 * Also reports `skipped` entries via the optional `onSkipped(list)` callback
 * when the browser refuses a subdirectory/file (e.g. Windows BiDi \u200f marks).
 */
const BIDI_CONTROL_RE = /[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]/g

function cleanSegment(seg) {
  return String(seg || '').replace(BIDI_CONTROL_RE, '').trim()
}

export function cleanRelativePath(relPath) {
  return String(relPath || '')
    .replace(/\\/g, '/')
    .split('/')
    .map(cleanSegment)
    .filter(Boolean)
    .join('/')
}

async function collectDirectoryEntries(dirHandle, prefix, out, skipped) {
  for await (const [name, handle] of dirHandle.entries()) {
    const cleanName = cleanSegment(name)
    if (!cleanName || cleanName.startsWith('~$') || cleanName.startsWith('.')) continue
    const relPath = prefix ? `${prefix}/${cleanName}` : cleanName
    try {
      if (handle.kind === 'directory') {
        await collectDirectoryEntries(handle, relPath, out, skipped)
      } else if (handle.kind === 'file') {
        const file = await handle.getFile()
        out.push({ file, relativePath: relPath })
      }
    } catch (err) {
      skipped.push({ path: relPath, rawName: name, reason: err?.name || String(err) })
    }
  }
}

export async function pickDirectoryFiles(onSkipped = null) {
  if (typeof window === 'undefined' || typeof window.showDirectoryPicker !== 'function') {
    return null
  }
  try {
    const dirHandle = await window.showDirectoryPicker({ mode: 'read' })
    const out = []
    const skipped = []
    await collectDirectoryEntries(dirHandle, cleanSegment(dirHandle.name) || 'root', out, skipped)
    if (skipped.length && typeof onSkipped === 'function') {
      onSkipped(skipped)
    }
    // Chromium's File System Access API silently omits subdirectories whose names
    // contain invisible BiDi marks (\u200f) common on Windows Arabic Explorer.
    // Signal callers to fall back if nothing was readable.
    return out.length ? out : null
  } catch (err) {
    if (err && err.name === 'AbortError') {
      return []
    }
    return null
  }
}

async function collectDataTransferEntry(entry, prefix, out, skipped) {
  if (!entry) return
  const cleanName = cleanSegment(entry.name)
  if (!cleanName || cleanName.startsWith('~$') || cleanName.startsWith('.')) return
  const relPath = prefix ? `${prefix}/${cleanName}` : cleanName
  if (entry.isFile) {
    await new Promise((resolve) => {
      entry.file(
        (file) => {
          out.push({ file, relativePath: relPath })
          resolve()
        },
        (err) => {
          skipped.push({ path: relPath, rawName: entry.name, reason: err?.name || String(err) })
          resolve()
        }
      )
    })
  } else if (entry.isDirectory) {
    const reader = entry.createReader()
    const readBatch = () => new Promise((resolve) => {
      reader.readEntries(
        (entries) => resolve(entries || []),
        (err) => {
          skipped.push({ path: relPath, rawName: entry.name, reason: err?.name || String(err) })
          resolve([])
        }
      )
    })
    let batch = await readBatch()
    while (batch.length > 0) {
      for (const child of batch) {
        await collectDataTransferEntry(child, relPath, out, skipped)
      }
      batch = await readBatch()
    }
  }
}

export async function readDroppedEntries(dataTransfer, onSkipped = null) {
  const items = Array.from(dataTransfer?.items || [])
  const entries = items
    .map((it) => (typeof it.webkitGetAsEntry === 'function' ? it.webkitGetAsEntry() : null))
    .filter(Boolean)
  if (!entries.length || !entries.some((e) => e.isDirectory)) return null
  const out = []
  const skipped = []
  for (const entry of entries) {
    await collectDataTransferEntry(entry, '', out, skipped)
  }
  if (skipped.length && typeof onSkipped === 'function') {
    onSkipped(skipped)
  }
  return out
}

export function triggerWebkitDirectoryInput(inputEl) {
  if (!inputEl) return
  inputEl.webkitdirectory = true
  inputEl.multiple = true
  inputEl.setAttribute('webkitdirectory', '')
  inputEl.removeAttribute('accept')
  inputEl.value = ''
  inputEl.click()
}
