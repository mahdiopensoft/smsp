import setting from "@/../settings";

const APPLIED_FLAG = "__nqlScreenMaxLengthInterceptorInstalled";
const ARABIC_LETTERS_RE = /[\u0621-\u064A\u0671-\u06D3]/g;
const ARABIC_PERSON_NAME_RE = /^[\u0621-\u064A\u0671-\u06D3\s\-']+$/;
const ARABIC_MARKS_RE = /[\u064B\u064C\u064D\u064E\u064F\u0650\u0651\u0652\u0640]/g;
const PERSON_SCREEN_MARKERS = ["students", "guardians", "teachers", "authors"];
const PERSON_FIELD_NAMES = new Set([
  "parent_name",
  "parent_relation",
  "religion",
  "first_name",
  "last_name",
  "full_name",
]);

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

function applyMaxLengthToField(field, reqUrl = "") {
  if (!field || typeof field !== "object") return;
  if (Array.isArray(field.fields)) {
    field.fields.forEach((child) => applyMaxLengthToField(child, reqUrl));
    return;
  }
  if (field.type === "CharField" && !field.name_list && !field.items) {
    const max = Number(field.max_length);
    if (Number.isInteger(max) && max > 0) {
      if (field.maxLength == null) field.maxLength = max;
      if (field.maxlength == null) field.maxlength = max;
      if (field.counter == null) field.counter = max;
    }
    const name = String(field.name || "");
    const isPersonScreen = PERSON_SCREEN_MARKERS.some((slug) => reqUrl.includes(`/${slug}`));
    const extraRule =
      PERSON_FIELD_NAMES.has(name) || (isPersonScreen && (name === "name_ar" || name.endsWith("_name_ar")))
        ? arPersonNameRule
        : name === "name_ar" || name.endsWith("_name_ar")
          ? arTextRule
          : null;
    if (extraRule) {
      const existing = Array.isArray(field.rules) ? field.rules : [];
      if (!existing.includes(extraRule)) field.rules = [...existing, extraRule];
    }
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
