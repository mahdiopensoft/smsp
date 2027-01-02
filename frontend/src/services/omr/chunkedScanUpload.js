/**
 * Production chunked streaming uploader for OMR scan-archive batches.
 * Keeps server memory constant regardless of folder size (500 or 500,000 sheets)
 * by sending bounded chunks (<= 50 files or <= 25 MB per HTTP request).
 */

export function buildUploadChunks(files, maxFiles = 50, maxBytes = 25 * 1024 * 1024) {
  const chunks = []
  let current = []
  let currentBytes = 0
  for (const file of files) {
    const fSize = Number(file?.size || 0)
    if (current.length > 0 && (current.length >= maxFiles || currentBytes + fSize > maxBytes)) {
      chunks.push({ files: current, bytes: currentBytes })
      current = []
      currentBytes = 0
    }
    current.push(file)
    currentBytes += fSize
  }
  if (current.length > 0) chunks.push({ files: current, bytes: currentBytes })
  return chunks
}

async function postChunkWithRetry(api, batchId, chunkFiles, startIndex, onProgress, retries = 2) {
  let lastErr = null
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    try {
      const fd = new FormData()
      fd.append('batch_id', String(batchId))
      fd.append('start_index', String(startIndex))
      chunkFiles.forEach((f) => fd.append('files', f))
      return await api.post('/api/omr/scan-archive/upload-chunk/', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: onProgress,
      })
    } catch (err) {
      lastErr = err
      const status = err?.response?.status
      if (status && status >= 400 && status < 500 && status !== 408 && status !== 429) throw err
      if (attempt < retries) await new Promise((r) => setTimeout(r, 600 * (attempt + 1)))
    }
  }
  throw lastErr
}

export async function runChunkedScanUpload({
  api,
  examId,
  intakeMode,
  dpi,
  token,
  replaceExisting = false,
  centerId = null,
  envelopeId = null,
  files,
  onProgress,
}) {
  const totalFiles = files.length
  const totalBytes = files.reduce((acc, f) => acc + Number(f?.size || 0), 0)

  const initResp = await api.post('/api/omr/scan-archive/init-upload/', {
    exam_id: examId,
    intake_mode: intakeMode,
    dpi,
    progress_token: token,
    total_files: totalFiles,
    total_bytes: totalBytes,
    replace_existing: Boolean(replaceExisting),
    center_id: centerId || null,
    envelope_id: envelopeId || null,
  })
  const batchId = initResp.data?.batch_id
  if (!batchId) throw new Error('تعذر إنشاء جلسة الرفع على السيرفر.')

  const maxFiles = Number(initResp.data?.chunk_max_files) || 50
  const maxBytes = Number(initResp.data?.chunk_max_bytes) || 25 * 1024 * 1024
  const chunks = buildUploadChunks(files, maxFiles, maxBytes)

  let uploadedBytes = 0
  let startIndex = 0
  try {
    for (let i = 0; i < chunks.length; i += 1) {
      const ch = chunks[i]
      const baseBytes = uploadedBytes
      await postChunkWithRetry(api, batchId, ch.files, startIndex, (ev) => {
        if (!totalBytes) return
        const pct = Math.min(99, Math.round(((baseBytes + Number(ev.loaded || 0)) / totalBytes) * 100))
        onProgress?.({ percent: pct, sentFiles: startIndex, totalFiles, chunkIndex: i + 1, totalChunks: chunks.length })
      })
      uploadedBytes += ch.bytes
      startIndex += ch.files.length
      const pct = totalBytes > 0 ? Math.min(99, Math.round((uploadedBytes / totalBytes) * 100)) : Math.round(((i + 1) / chunks.length) * 99)
      onProgress?.({ percent: pct, sentFiles: startIndex, totalFiles, chunkIndex: i + 1, totalChunks: chunks.length })
    }
    await api.post('/api/omr/scan-archive/finalize-upload/', { batch_id: batchId })
    onProgress?.({ percent: 100, sentFiles: totalFiles, totalFiles, chunkIndex: chunks.length, totalChunks: chunks.length })
    return { batchId, totalFiles }
  } catch (err) {
    try { await api.post('/api/omr/scan-archive/cancel-upload/', { batch_id: batchId }) } catch (cleanErr) { console.warn('cancel-upload cleanup warning:', cleanErr?.message) }
    throw err
  }
}
