/**
 * Shared helpers for managing per-option images, archive media assets,
 * and scientific studio snippets inside QuestionNewView.
 */
export function ensureOptionMediaArrays(q) {
  const len = Array.isArray(q?.options) ? q.options.length : 0;
  if (!Array.isArray(q.optionImages)) q.optionImages = Array(len).fill("");
  while (q.optionImages.length < len) q.optionImages.push("");
  if (!Array.isArray(q.optionMediaAssetIds)) q.optionMediaAssetIds = Array(len).fill(null);
  while (q.optionMediaAssetIds.length < len) q.optionMediaAssetIds.push(null);
}

export function applyImageUploadResult(targetQ, optIdx, dataUrl) {
  if (optIdx !== null && optIdx !== undefined) {
    ensureOptionMediaArrays(targetQ);
    targetQ.optionImages[optIdx] = dataUrl;
    targetQ.optionMediaAssetIds[optIdx] = null;
    return `تم إرفاق الصورة للخيار (${String.fromCharCode(65 + optIdx)}) بنجاح`;
  }
  targetQ.image = dataUrl;
  targetQ.mediaAssetId = null;
  return "تم إرفاق الصورة المساعدة بنجاح";
}

export function applyMediaAssetResult(targetQ, optIdx, asset) {
  if (optIdx !== null && optIdx !== undefined && targetQ.options && optIdx < targetQ.options.length) {
    ensureOptionMediaArrays(targetQ);
    targetQ.optionImages[optIdx] = asset.file_url || "";
    targetQ.optionMediaAssetIds[optIdx] = asset.id || null;
    return `تم إرفاق «${asset.title}» للخيار (${String.fromCharCode(65 + optIdx)}) بنجاح`;
  }
  targetQ.image = asset.file_url || "";
  targetQ.mediaAssetId = asset.id || null;
  return `تم إدراج الصورة «${asset.title}» من أرشيف الوسائط الأكاديمي`;
}

export function applyStudioSnippetResult(targetQ, optIdx, snippet) {
  if (optIdx !== null && optIdx !== undefined && targetQ.options && optIdx < targetQ.options.length) {
    const cur = targetQ.options[optIdx] || "";
    targetQ.options[optIdx] = cur ? `${cur} ${snippet}` : snippet;
    return `تم إدراج المحتوى العلمي في الخيار (${String.fromCharCode(65 + optIdx)}) بنجاح`;
  }
  const cur = targetQ.text || "";
  const isBlock = snippet.trimStart().startsWith("$$");
  const sep = !cur ? "" : isBlock ? (cur.endsWith("\n") ? "" : "\n") : /\s$/.test(cur) ? "" : " ";
  targetQ.text = `${cur}${sep}${snippet}`;
  return "تم إدراج المحتوى العلمي في نص السؤال بنجاح";
}

export function mapChoiceOptionsPayload(q) {
  return q.options.map((text, i) => ({
    text,
    image: q.optionMediaAssetIds?.[i] ? null : (q.optionImages?.[i] || null),
    media_asset: q.optionMediaAssetIds?.[i] || null,
    isTrue: q.type === "single_choice" ? i === q.correctAnswerIndex : q.correctAnswerIndices.includes(i),
    order: i + 1,
    order_index: i,
  }));
}
