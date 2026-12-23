import * as XLSX from "xlsx";

export function parseQuestionImportSheet(rawJson) {
  const headers = (rawJson[0] || []).map((h) => String(h || "").trim().toLowerCase());
  let typeIdx = -1;
  let qIdx = -1;
  let sectionIdx = -1;
  let opt1Idx = -1;
  let opt2Idx = -1;
  let opt3Idx = -1;
  let opt4Idx = -1;
  let ansIdx = -1;
  let markIdx = -1;
  let diffIdx = -1;
  let bloomIdx = -1;
  let timeIdx = -1;
  let unitIdx = -1;
  let lessonIdx = -1;
  let objectiveIdx = -1;

  const optIndices = [];
  headers.forEach((h, idx) => {
    if (h.includes("فقرة") || h.includes("section")) sectionIdx = idx;
    else if (h.includes("نوع") || h.includes("type")) typeIdx = idx;
    else if (h.includes("نص") || h.includes("سؤال") || h.includes("content") || h.includes("question")) qIdx = idx;

    const isBareOpt = ["1", "2", "3", "4", "أ", "ب", "ج", "د", "a", "b", "c", "d"].includes(h);
    const isOpt = isBareOpt || h.includes("خيار") || h.includes("بديل") || h.includes("option") || h.includes("opt");
    if (isOpt) {
      optIndices.push(idx);
      if (h === "1" || h === "أ" || h === "a" || h.includes("1") || h.includes("اول") || h.includes("أول") || h.includes("first")) opt1Idx = idx;
      else if (h === "2" || h === "ب" || h === "b" || h.includes("2") || h.includes("ثاني") || h.includes("ثان") || h.includes("second")) opt2Idx = idx;
      else if (h === "3" || h === "ج" || h === "c" || h.includes("3") || h.includes("ثالث") || h.includes("third")) opt3Idx = idx;
      else if (h === "4" || h === "د" || h === "d" || h.includes("4") || h.includes("رابع") || h.includes("fourth")) opt4Idx = idx;
    }

    if (h.includes("صحيحة") || h.includes("إجابة") || h.includes("مرجعية") || h.includes("answer") || h.includes("correct")) ansIdx = idx;
    else if (h.includes("درجة") || h.includes("mark") || h.includes("score")) markIdx = idx;
    else if (h.includes("صعوبة") || h.includes("difficulty")) diffIdx = idx;
    else if (h.includes("بلوم") || h.includes("bloom")) bloomIdx = idx;
    else if (h.includes("زمن") || h.includes("وقت") || h.includes("time") || h.includes("دقيقة")) timeIdx = idx;
    else if (h.includes("هدف") || h.includes("مخرج") || h.includes("objective") || h.includes("outcome")) objectiveIdx = idx;
    else if (h.includes("وحدة") || h.includes("unit")) unitIdx = idx;
    else if (h.includes("درس") || h.includes("lesson")) lessonIdx = idx;
  });

  if (opt1Idx === -1 && optIndices.length >= 1) opt1Idx = optIndices[0];
  if (opt2Idx === -1 && optIndices.length >= 2) opt2Idx = optIndices[1];
  if (opt3Idx === -1 && optIndices.length >= 3) opt3Idx = optIndices[2];
  if (opt4Idx === -1 && optIndices.length >= 4) opt4Idx = optIndices[3];

  if (typeIdx === -1 && qIdx === -1) {
    typeIdx = 0;
    qIdx = 1;
  } else if (qIdx === -1 && typeIdx === 0) {
    qIdx = 1;
  } else if (qIdx === -1) {
    qIdx = 0;
  }

  if (opt1Idx === -1) opt1Idx = qIdx + 1;
  if (opt2Idx === -1) opt2Idx = qIdx + 2;
  if (opt3Idx === -1) opt3Idx = qIdx + 3;
  if (opt4Idx === -1) opt4Idx = qIdx + 4;
  if (ansIdx === -1) ansIdx = opt4Idx + 1;
  if (markIdx === -1) markIdx = ansIdx + 1;

  const previewRows = [];
  let counter = 1;

  for (let i = 1; i < rawJson.length; i++) {
    const row = rawJson[i];
    if (!row || row.length === 0) continue;

    const isAllEmpty = row.every((c) => c === undefined || c === null || String(c).trim() === "");
    if (isAllEmpty) continue;

    const rawText = qIdx >= 0 && qIdx < row.length ? String(row[qIdx] || "").trim() : "";
    if (rawText.startsWith("نص السؤال") || rawText.startsWith("نوع السؤال")) continue;

    const rawType = typeIdx >= 0 && typeIdx < row.length ? String(row[typeIdx] || "").trim().toLowerCase() : "";
    const rawSection = sectionIdx >= 0 && sectionIdx < row.length ? String(row[sectionIdx] || "").trim().toLowerCase() : "";
    const opt1 = opt1Idx >= 0 && opt1Idx < row.length ? String(row[opt1Idx] || "").trim() : "";
    const opt2 = opt2Idx >= 0 && opt2Idx < row.length ? String(row[opt2Idx] || "").trim() : "";
    const opt3 = opt3Idx >= 0 && opt3Idx < row.length ? String(row[opt3Idx] || "").trim() : "";
    const opt4 = opt4Idx >= 0 && opt4Idx < row.length ? String(row[opt4Idx] || "").trim() : "";
    const rawAns = ansIdx >= 0 && ansIdx < row.length ? String(row[ansIdx] || "").trim() : "";
    const rawMarkVal = markIdx >= 0 && markIdx < row.length ? row[markIdx] : "";
    const rawMarkParsed = parseFloat(rawMarkVal);
    const rawMark = rawMarkVal !== "" && rawMarkVal !== null && rawMarkVal !== undefined ? (isNaN(rawMarkParsed) ? rawMarkVal : rawMarkParsed) : 1;
    const rawDiff = diffIdx >= 0 && diffIdx < row.length ? String(row[diffIdx] || "").trim() : "متوسط";
    const rawBloom = bloomIdx >= 0 && bloomIdx < row.length ? String(row[bloomIdx] || "").trim() : "تطبيق";
    const rawTime = timeIdx >= 0 && timeIdx < row.length ? (parseInt(row[timeIdx], 10) || 1) : 1;
    const rawUnit = unitIdx >= 0 && unitIdx < row.length ? String(row[unitIdx] || "").trim() : "";
    const rawLesson = lessonIdx >= 0 && lessonIdx < row.length ? String(row[lessonIdx] || "").trim() : "";
    const rawObjective = objectiveIdx >= 0 && objectiveIdx < row.length ? String(row[objectiveIdx] || "").trim() : "";

    const hasAnyOptions = Boolean(opt1 || opt2 || opt3 || opt4);
    const ansLower = rawAns.toLowerCase();
    const sectionIndicatesTF = rawSection.includes("(ص)") || rawSection.includes("صح") || rawSection.includes("الخطأ") || rawSection.includes("صواب");

    let determinedType = "Single Choice";
    let normalizedAns = rawAns;
    if (rawType.includes("صح") || rawType.includes("true") || rawType.includes("صواب") || rawType === "tf" || rawType === "t/f") {
      determinedType = "True/False";
    } else if (rawType.includes("متعدد") || rawType.includes("multiple")) {
      determinedType = "Multiple Choice";
    } else if (rawType.includes("مقال") || rawType.includes("essay")) {
      determinedType = "Essay";
    } else if (rawType.includes("واحد") || rawType.includes("single")) {
      determinedType = "Single Choice";
    } else if (["صح", "صواب", "نعم", "true", "خطأ", "خطا", "لا", "false", "ص", "خ"].includes(ansLower)) {
      determinedType = "True/False";
    } else if (!hasAnyOptions && (sectionIndicatesTF || ["1", "2", "0", "t", "f"].includes(ansLower))) {
      determinedType = "True/False";
    } else if (ansLower.includes(",") || ansLower.includes("،") || ansLower.includes(";")) {
      determinedType = "Multiple Choice";
    } else if (ansLower.length > 3 && isNaN(Number(ansLower)) && !opt1 && !opt2) {
      determinedType = "Essay";
    }

    if (determinedType === "True/False") {
      if (["1", "صح", "صواب", "نعم", "true", "ص", "t"].includes(ansLower)) normalizedAns = "صح";
      else if (["2", "0", "خطأ", "خطا", "لا", "false", "خ", "f"].includes(ansLower)) normalizedAns = "خطأ";
    }

    const clearOpts = determinedType === "True/False" || determinedType === "Essay";
    previewRows.push({
      uid: `row_${Date.now()}_${counter}_${Math.random().toString(36).substring(2, 6)}`,
      rowNum: counter++,
      text: rawText,
      type: determinedType,
      opt1: clearOpts ? "" : opt1,
      opt2: clearOpts ? "" : opt2,
      opt3: clearOpts ? "" : opt3,
      opt4: clearOpts ? "" : opt4,
      answer: normalizedAns,
      mark: rawMark,
      difficulty: rawDiff || "متوسط",
      bloom: rawBloom || "تطبيق",
      time: rawTime,
      unit: rawUnit,
      lesson: rawLesson,
      objective: rawObjective,
      resolvedUnitName: "",
      resolvedLessonName: "",
      resolvedObjectiveLabel: "",
      curriculumErrors: [],
      errors: [],
    });
  }
  return previewRows;
}

export function downloadUniversalQuestionsTemplate() {
  const wb = XLSX.utils.book_new();
  const wsData = [
    [
      "نوع السؤال", "نص السؤال", "الخيار 1", "الخيار 2", "الخيار 3", "الخيار 4",
      "الإجابة الصحيحة", "الدرجة", "مستوى الصعوبة", "مستوى بلوم",
      "الوحدة (اختياري)", "الدرس (اختياري)", "الزمن (دقيقة)", "هدف الدرس (اختياري)",
    ],
    ["اختيار واحد", "ما هي عاصمة الجمهورية اليمنية؟", "صنعاء", "عدن", "تعز", "مأرب", "1", 1, "سهل", "تذكر", "", "", 1, ""],
    ["خيارات متعددة", "أي من المدن التالية تعتبر مدناً ساحلية يمنية؟", "عدن", "صنعاء", "المكلا", "ذمار", "1, 3", 2, "متوسط", "فهم", "", "", 2, ""],
    ["صح وخطأ", "تقع مدينة صنعاء التاريخية في قارة آسيا.", "", "", "", "", "صح", 1, "سهل", "تذكر", "", "", 1, ""],
    ["مقالي", "اشرح الأهمية الاستراتيجية لموقع مضيق باب المندب للتجارة الدولية.", "", "", "", "", "ممر مائي استراتيجي يربط البحر الأحمر بالمحيط الهندي...", 3, "صعب", "تحليل", "", "", 4, ""],
  ];
  const ws = XLSX.utils.aoa_to_sheet(wsData);
  ws["!cols"] = [
    { wch: 16 }, { wch: 45 }, { wch: 18 }, { wch: 18 }, { wch: 18 }, { wch: 18 },
    { wch: 20 }, { wch: 10 }, { wch: 14 }, { wch: 14 }, { wch: 24 }, { wch: 24 }, { wch: 14 }, { wch: 28 },
  ];
  XLSX.utils.book_append_sheet(wb, ws, "الأسئلة");
  XLSX.writeFile(wb, "Universal_Questions_Template.xlsx");
}

export function getImportErrorLabel(code) {
  const map = {
    no_text: "نص السؤال غير مكتوب",
    missing_options: "الخيارات 1 و 2 مطلوبة",
    no_answer: "الإجابة الصحيحة غير محددة",
    invalid_mark: "الدرجة يجب أن تكون رقماً أكبر من صفر",
    unit_not_found: "الوحدة غير موجودة لهذه المادة",
    lesson_not_found: "الدرس غير موجود ضمن الوحدة/المادة",
    lesson_ambiguous: "الدرس مكرر بأكثر من وحدة — حدد الوحدة",
    lesson_required: "يجب تحديد الدرس (في القائمة أو الإكسل)",
    objective_not_found: "هدف الدرس غير موجود لهذه المادة",
  };
  return map[code] || "بيانات ناقصة";
}

export function getImportTypeText(type) {
  const map = {
    "Single Choice": "اختيار واحد",
    "Multiple Choice": "خيارات متعددة",
    "True/False": "صح وخطأ",
    Essay: "مقالي",
  };
  return map[type] || type || "-";
}
