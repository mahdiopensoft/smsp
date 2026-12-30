import setting from "@/../settings";

const APPLIED_FLAG = "__nqlScreenMaxLengthInterceptorInstalled";
const ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩";
const PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹";
const ARABIC_LETTERS_RE = /[\u0621-\u064A\u0671-\u06D3]/g;
const ARABIC_PERSON_NAME_RE = /^[\u0621-\u064A\u0671-\u06D3\s\-']+$/;
const ARABIC_MARKS_RE = /[\u064B-\u0652\u0640]/g;
const ENGLISH_TEXT_RE = /^[A-Za-z0-9\s\-_.,'"()/&+:;!?#%@]+$/;
const CODE_FORMAT_RE = /^[A-Za-z0-9\-_./]+$/;
const PHONE_RE = /^\+?\d{7,15}$/;
const PERSON_SCREEN_MARKERS = ["students", "guardians", "teachers", "authors"];
const PERSON_FIELD_NAMES = new Set([
  "parent_name",
  "parent_relation",
  "religion",
  "manager_name",
  "first_name",
  "last_name",
  "full_name",
]);
const CODE_FIELD_NAMES = new Set(["code", "subject_code"]);
const INTEGER_FIELD_TYPES = new Set([
  "IntegerField",
  "PositiveIntegerField",
  "PositiveSmallIntegerField",
  "PositiveBigIntegerField",
  "BigIntegerField",
]);
// Tight natural input caps for inherently short fields (in addition to backend max_length)
const SHORT_FIELD_CAPS = {
  hijri_year: 11,
  gregorian_year: 11,
  code: 20,
  subject_code: 20,
  phone_number: 15,
  home_number: 15,
};

export function normalizeDigitsText(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/[٠-٩]/g, (d) => String(ARABIC_DIGITS.indexOf(d)))
    .replace(/[۰-۹]/g, (d) => String(PERSIAN_DIGITS.indexOf(d)))
    .trim();
}

export function nonBlankRule(value) {
  if (value === null || value === undefined) return true;
  if (typeof value === "string" && !value.trim()) {
    return "هذا الحقل مطلوب ولا يمكن أن يحتوي على مسافات فقط";
  }
  return true;
}

export function arPersonNameRule(value) {
  if (value === null || value === undefined || value === "") return true;
  const text = String(value).replace(ARABIC_MARKS_RE, "").trim();
  if (!text) return true;
  if (!ARABIC_PERSON_NAME_RE.test(text)) {
    return "يجب إدخال أحرف عربية فقط بدون أرقام أو رموز";
  }
  return true;
}

export function arTextRule(value) {
  if (value === null || value === undefined || value === "") return true;
  const text = String(value).trim();
  if (!text) return true;
  const arMatches = text.match(ARABIC_LETTERS_RE) || [];
  if (arMatches.length < 2) {
    return "يجب أن يحتوي الحقل على نص عربي صحيح (ليس أرقاماً أو رموزاً فقط)";
  }
  return true;
}

export function enTextRule(value) {
  if (value === null || value === undefined || value === "") return true;
  const text = String(value).trim();
  if (!text) return true;
  if (ARABIC_LETTERS_RE.test(text) || !ENGLISH_TEXT_RE.test(text) || !/[A-Za-z]/.test(text)) {
    return "يجب إدخال نص إنجليزي صحيح بدون أحرف عربية";
  }
  return true;
}

export function codeFormatRule(value) {
  if (value === null || value === undefined || value === "") return true;
  const text = normalizeDigitsText(value);
  if (!text) return true;
  if (!CODE_FORMAT_RE.test(text)) {
    return "الرمز يقبل أحرفاً إنجليزية وأرقاماً و(- _ .) فقط بدون مسافات";
  }
  return true;
}

export function digitsOnlyRule(value) {
  if (value === null || value === undefined || value === "") return true;
  const text = normalizeDigitsText(value);
  return /^\d+$/.test(text) || "يجب إدخال أرقام صحيحة فقط بدون حروف أو رموز";
}

export function phoneRule(value) {
  if (value === null || value === undefined || value === "") return true;
  const compact = normalizeDigitsText(value).replace(/[\s\-()]/g, "");
  return PHONE_RE.test(compact) || "رقم الهاتف غير صحيح (7 إلى 15 رقماً فقط)";
}

export function strictIntRangeRule({ min = null, max = null, required = false } = {}) {
  return (value) => {
    if (value === null || value === undefined || value === "") {
      return required ? "هذا الحقل مطلوب" : true;
    }
    const text = normalizeDigitsText(value);
    if (!/^-?\d+$/.test(text)) {
      return "يجب إدخال عدد صحيح بدون حروف أو كسور";
    }
    const num = Number(text);
    if (!Number.isSafeInteger(num)) return "الرقم المدخل غير صالح";
    if (min !== null && num < min) return `أقل قيمة مسموحة هي ${min}`;
    if (max !== null && num > max) return `أقصى قيمة مسموحة هي ${max}`;
    return true;
  };
}

function appendRule(field, rule) {
  if (!rule) return;
  const existing = Array.isArray(field.rules) ? field.rules : [];
  if (!existing.includes(rule)) field.rules = [...existing, rule];
}

function applyMaxLengthToField(field, reqUrl = "") {
  if (!field || typeof field !== "object") return;
  if (Array.isArray(field.fields)) {
    field.fields.forEach((child) => applyMaxLengthToField(child, reqUrl));
    return;
  }

  const name = String(field.name || "");
  const isDropdown = Boolean(field.name_list || field.items);

  // 1. Text inputs (CharField & TextField): hard maxLength + counter + nonBlank + semantic rules
  if ((field.type === "CharField" || field.type === "TextField") && !isDropdown) {
    const backendMax = Number(field.max_length);
    const shortCap = SHORT_FIELD_CAPS[name];
    const effectiveMax =
      Number.isInteger(backendMax) && backendMax > 0
        ? (shortCap ? Math.min(backendMax, shortCap) : backendMax)
        : (shortCap || null);

    if (effectiveMax) {
      if (field.maxLength == null) field.maxLength = effectiveMax;
      if (field.maxlength == null) field.maxlength = effectiveMax;
      if (field.counter == null) field.counter = effectiveMax;
    }
    if (field.null === false) {
      appendRule(field, nonBlankRule);
    }

    if (field.type === "CharField") {
      const isPersonScreen = PERSON_SCREEN_MARKERS.some((slug) => reqUrl.includes(`/${slug}`));
      if (PERSON_FIELD_NAMES.has(name) || (isPersonScreen && (name === "name_ar" || name.endsWith("_name_ar")))) {
        appendRule(field, arPersonNameRule);
      } else if (name === "name_ar" || name.endsWith("_name_ar")) {
        appendRule(field, arTextRule);
      } else if (name === "name_en" || name.endsWith("_name_en")) {
        appendRule(field, enTextRule);
      } else if (CODE_FIELD_NAMES.has(name)) {
        appendRule(field, codeFormatRule);
      } else if (name === "phone_number" || name === "home_number") {
        appendRule(field, phoneRule);
      }
    }
  }

  // 2. Integer fields (fixes Field.vue PositiveIntegerField -> text bug & $min_value(1)(0) falsy-0 bug)
  if (INTEGER_FIELD_TYPES.has(field.type) && !isDropdown) {
    const isPositiveType = field.type.startsWith("Positive");
    const minVal = field.min_value !== null && field.min_value !== undefined
      ? Number(field.min_value)
      : (isPositiveType ? 0 : null);
    const maxVal = field.max_value !== null && field.max_value !== undefined
      ? Number(field.max_value)
      : null;

    if (field.type === "PositiveIntegerField" || field.type === "BigIntegerField") {
      field.type = "number";
    }
    if (field.step == null) field.step = 1;
    if (minVal !== null && field.min == null) field.min = minVal;
    if (maxVal !== null && field.max == null) field.max = maxVal;
    if (maxVal !== null && maxVal > 0 && field.maxLength == null) {
      field.maxLength = String(maxVal).length;
      field.maxlength = String(maxVal).length;
    }
    appendRule(field, strictIntRangeRule({ min: minVal, max: maxVal, required: field.null === false }));
  }
}

export function installScreenFieldLimitsInterceptor(axiosInstance) {
  if (!axiosInstance?.interceptors?.response || axiosInstance[APPLIED_FLAG]) return;
  axiosInstance[APPLIED_FLAG] = true;

  const urlFieldMarker = setting.url_field || "screens/screen/";
  axiosInstance.interceptors.response.use(
    (response) => {
      const reqUrl = String(response?.config?.url || "");
      if (!reqUrl.includes(urlFieldMarker)) return response;
      const payload = response?.data;
      const list = Array.isArray(payload?.data)
        ? payload.data
        : Array.isArray(payload)
          ? payload
          : null;
      if (list) list.forEach((item) => applyMaxLengthToField(item, reqUrl));
      return response;
    },
    (error) => Promise.reject(error)
  );
}
