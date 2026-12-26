/**
 * Picks a directory using the native File System Access API when available
 * (guaranteed OS folder picker in Chrome/Edge on localhost/HTTPS), returning
 * an array of `{ file, relativePath }`, or `null` when unsupported so callers
 * can fall back to `<input type="file" webkitdirectory>`.
 *
 * Returns `[]` when the user cancels the picker dialog.
 */
async function collectDirectoryEntries(dirHandle, prefix, out) {
  for await (const [name, handle] of dirHandle.entries()) {
    if (!name || name.startsWith('~$') || name.startsWith('.')) continue
    const relPath = prefix ? `${prefix}/${name}` : name
    if (handle.kind === 'directory') {
      await collectDirectoryEntries(handle, relPath, out)
    } else if (handle.kind === 'file') {
      const file = await handle.getFile()
      out.push({ file, relativePath: relPath })
    }
  }
}

export async function pickDirectoryFiles() {
  if (typeof window === 'undefined' || typeof window.showDirectoryPicker !== 'function') {
    return null
  }
  try {
    const dirHandle = await window.showDirectoryPicker({ mode: 'read' })
    const out = []
    await collectDirectoryEntries(dirHandle, dirHandle.name, out)
    return out
  } catch (err) {
    if (err && (err.name === 'AbortError' || err.name === 'SecurityError')) {
      return []
    }
    return null
  }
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
