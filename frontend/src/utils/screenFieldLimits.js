import setting from "@/../settings";

const APPLIED_FLAG = "__nqlScreenMaxLengthInterceptorInstalled";

function applyMaxLengthToField(field) {
  if (!field || typeof field !== "object") return;
  if (Array.isArray(field.fields)) {
    field.fields.forEach(applyMaxLengthToField);
    return;
  }
  if (field.type !== "CharField" || field.name_list || field.items) return;
  const max = Number(field.max_length);
  if (!Number.isInteger(max) || max <= 0) return;
  if (field.maxLength == null) field.maxLength = max;
  if (field.maxlength == null) field.maxlength = max;
  if (field.counter == null) field.counter = max;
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
      if (list) list.forEach(applyMaxLengthToField);
      return response;
    },
    (error) => Promise.reject(error)
  );
}
