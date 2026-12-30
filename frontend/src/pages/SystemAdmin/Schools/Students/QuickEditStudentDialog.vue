<template>
  <custom-dialog :model-value="modelValue" width="860px" height="auto" :title="dialogTitle" @update:model-value="onToggle">
    <template #default>
      <div v-if="loadingDetails" class="d-flex justify-center align-center py-12">
        <v-progress-circular indeterminate color="primary" />
      </div>
      <v-form v-else-if="localStudent" ref="quickFormRef" class="edit-body" @submit.prevent="submitQuickUpdate">
        <v-alert v-if="justBecameReady && canApproveNow" type="success" variant="tonal" density="compact" icon="mdi-check-circle-outline" class="text-body-2">
          تم استيفاء البيانات الأساسية — يمكنك اعتماد الطالب الآن.
        </v-alert>
        <v-alert v-else-if="!localStudent.is_approved && blockersList.length" color="blue-grey-darken-1" variant="tonal" density="compact" border="start" icon="mdi-information-outline" class="text-caption">
          نواقص قبل الاعتماد: {{ blockersList.join("، ") }}
        </v-alert>

        <!-- صف الملفات: الصورة الشخصية + استمارة التقدم -->
        <v-row dense>
          <v-col cols="12" md="6">
            <div class="media-card h-100">
              <div class="d-flex align-center ga-3">
                <input ref="photoInputRef" type="file" accept=".jpg,.jpeg,.png,image/jpeg,image/png" class="d-none" @change="onPhotoSelected" />
                <div class="avatar-frame" :class="{ 'avatar-frame--missing': !previewPhotoUrl }" @click="triggerPhotoInput">
                  <v-img v-if="previewPhotoUrl && !photoFailed" :src="previewPhotoUrl" cover class="w-100 h-100" @error="photoFailed = true" />
                  <v-icon v-else size="28" color="grey">mdi-account-outline</v-icon>
                </div>
                <div class="d-flex flex-column ga-1 flex-grow-1 min-w-0">
                  <span class="text-body-2 font-weight-bold">الصورة الشخصية</span>
                  <span class="text-caption text-medium-emphasis text-truncate">{{ photoStatusHint }}</span>
                  <div class="d-flex align-center flex-wrap ga-1 mt-1">
                    <custom-btn icon="camera-outline" color="primary" variant="outlined" label="رفع صورة" :click="triggerPhotoInput" />
                    <custom-btn v-if="hasAnyPhoto && !localStudent.is_approved" is-icon icon="delete-outline" color="error" variant="text" label="حذف الصورة" :click="markRemovePhoto" />
                  </div>
                </div>
              </div>
            </div>
          </v-col>

          <v-col cols="12" md="6">
            <div class="media-card h-100 d-flex flex-column justify-center">
              <div class="d-flex align-center ga-3">
                <v-avatar size="46" rounded="sm" color="grey-lighten-4" class="border flex-shrink-0">
                  <v-icon size="22" color="primary">mdi-file-document-outline</v-icon>
                </v-avatar>
                <div class="d-flex flex-column ga-1 flex-grow-1 min-w-0">
                  <span class="text-body-2 font-weight-bold">استمارة التقدم</span>
                  <span class="text-caption text-medium-emphasis text-truncate">{{ regFormStatusHint }}</span>
                  <div class="d-flex align-center flex-wrap ga-1 mt-1">
                    <input ref="regFormInputRef" type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" class="d-none" @change="onRegFormSelected" />
                    <custom-btn icon="file-upload-outline" color="primary" variant="outlined" label="رفع الاستمارة" :click="triggerRegFormInput" />
                    <custom-btn v-if="regFormSrc && !formState.remove_registration_form" is-icon icon="open-in-new" color="primary" variant="text" label="فتح المرفق" :click="() => openExternal(regFormSrc)" />
                    <custom-btn v-if="hasAnyRegForm" is-icon icon="delete-outline" color="error" variant="text" label="حذف الاستمارة" :click="markRemoveRegForm" />
                  </div>
                </div>
              </div>
            </div>
          </v-col>
        </v-row>

        <!-- حقول بيانات الطالب -->
        <div class="form-panel">
          <v-row dense>
            <custom-text-field :model-value="formState.name_ar" cols="6" label="اسم الطالب (عربي)" icon="account-outline" clearable hideDetails="auto" :max-length="150" :counter="150" :rules="[$required, arPersonNameRule, $wordCount(4), $max_length(150)]" @update:model-value="onNameArInput" />
            <custom-text-field v-model="formState.name_en" cols="6" label="اسم الطالب (إنجليزي)" icon="translate" dir="ltr" clearable hideDetails="auto" :max-length="150" :counter="150" :rules="[enTextRule, $max_length(150)]" />
          </v-row>
          <v-row dense>
            <auto-list v-model="formState.gender" name="LocalTextOption" :objects="genderChoices" cols="3" label="الجنس" :clearable="false" :add="false" :rules="[$required]" hide-details="auto" />
            <custom-date v-model="formState.birthdate" cols="3" label="تاريخ الميلاد" :language="$i18n.locale" hideDetails="auto" />
            <auto-list v-model="formState.nationality" name="Country" cols="3" label="الجنسية" clearable :add="false" hide-details="auto" />
            <custom-text-field v-model="formState.religion" cols="3" label="الديانة" icon="book-open-variant" clearable hideDetails="auto" :max-length="50" :counter="50" :rules="[arPersonNameRule, $max_length(50)]" />
          </v-row>
          <v-row dense>
            <auto-list :model-value="formState.fk_country" name="Country" cols="3" label="الدولة" clearable :add="false" hide-details="auto" @update:model-value="onCountryChanged" />
            <auto-list :model-value="birthGovernorateId" name="GovernorateByCountry" :param="formState.fk_country" :depend="true" cols="3" label="المحافظة" clearable :add="false" hide-details="auto" @update:model-value="onGovernorateChanged" />
            <auto-list v-model="formState.fk_directorate" name="Directorate" :param="birthGovernorateId" :depend="true" cols="3" label="مديرية الميلاد" clearable :add="false" hide-details="auto" />
            <custom-text-field v-model="formState.birth_place" cols="3" label="مكان الميلاد" icon="map-marker-outline" clearable hideDetails="auto" :max-length="100" :counter="100" :rules="[arTextRule, $max_length(100)]" />
          </v-row>
          <v-row dense>
            <custom-text-field v-model="formState.phone_number" cols="4" label="رقم الهاتف" icon="phone-outline" dir="ltr" clearable hideDetails="auto" :max-length="15" :counter="15" :rules="[phoneRule, $max_length(15)]" />
            <custom-text-field v-model="formState.home_number" cols="4" label="رقم المنزل" icon="phone-classic" dir="ltr" clearable hideDetails="auto" :max-length="15" :counter="15" :rules="[phoneRule, $max_length(15)]" />
            <custom-text-field v-model="formState.address" cols="4" label="العنوان" icon="home-outline" clearable hideDetails="auto" :max-length="255" :counter="255" :rules="[$max_length(255)]" />
          </v-row>
        </div>

        <!-- تحديث أو رفع وثيقة صفية (اختياري) -->
        <div v-if="studentDocuments.length" class="form-panel">
          <div class="doc-panel-title">
            <v-icon size="16" color="primary">mdi-file-document-edit-outline</v-icon>
            <span>تحديث أو رفع وثيقة صفية (اختياري)</span>
          </div>
          <v-row dense align="center">
            <v-col cols="12" md="5" class="py-2">
              <v-autocomplete :model-value="docForm.class_document_id" :items="documentSelectItems" item-value="class_document_id" item-title="title" label="اسم الوثيقة" prepend-inner-icon="mdi-file-document-outline" variant="outlined" density="compact" clearable hide-details="auto" class="compact-doc-select" @update:model-value="onSelectDocument" />
            </v-col>
            <template v-if="selectedDoc">
              <custom-check-box v-model="docForm.document_acquired" cols="2" label="مستلمة" hide-details />
              <custom-text-field v-model="docForm.document_issuer" cols="3" label="جهة الإصدار" icon="domain" clearable hideDetails="auto" :max-length="150" :counter="150" :rules="[$max_length(150)]" />
              <custom-date v-model="docForm.document_released_date" cols="2" label="تاريخ الإصدار" :language="$i18n.locale" hideDetails="auto" />
            </template>
          </v-row>
          <div v-if="selectedDoc" class="d-flex align-center flex-wrap ga-2 mt-1">
            <input ref="docFileInputRef" type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" class="d-none" @change="onDocFileSelected" />
            <custom-btn icon="file-upload-outline" color="primary" variant="outlined" label="رفع صورة الوثيقة" :click="() => docFileInputRef?.click()" />
            <span class="text-caption text-medium-emphasis text-truncate">{{ docFileHint }}</span>
            <custom-btn v-if="selectedDocUrl" is-icon icon="open-in-new" color="primary" variant="text" label="فتح المرفق" :click="() => openExternal(selectedDocUrl)" />
          </div>
        </div>
      </v-form>
    </template>

    <template #actions>
      <div class="d-flex align-center justify-space-between w-100 ga-2 flex-wrap">
        <div v-if="showApproveAction">
          <v-tooltip location="top" :disabled="!hasDirtyChanges" text="احفظ التعديلات أولاً قبل الاعتماد">
            <template #activator="{ props: tipProps }">
              <span v-bind="tipProps">
                <custom-btn color="success" variant="flat" icon="check-circle-outline" label="اعتماد الطالب" :loading="savingApproval" :disabled="saving || hasDirtyChanges" :click="approveStudent" />
              </span>
            </template>
          </v-tooltip>
        </div>
        <span v-else-if="localStudent?.is_approved" class="text-caption text-success font-weight-bold d-flex align-center ga-1">
          <v-icon size="16" color="success">mdi-check-decagram</v-icon> معتمد
        </span>
        <span v-else />
        <div class="d-flex align-center ga-2">
          <custom-btn type="cancel" variant="text" :label="justBecameReady ? 'إغلاق' : 'إلغاء'" :disabled="saving || savingApproval" :click="() => emit('update:modelValue', false)" />
          <custom-btn type="save" color="primary" variant="flat" label="حفظ التعديلات" :loading="saving" :disabled="savingApproval || !hasDirtyChanges" :click="submitQuickUpdate" />
        </div>
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, reactive, computed, watch, onBeforeUnmount, getCurrentInstance } from "vue";
import { normalizeHamze, translateArabicName } from "@/utils/arabicNameTranslator";
import { arPersonNameRule, arTextRule, enTextRule, phoneRule } from "@/utils/screenFieldLimits";

const MAX_PHOTO_BYTES = 2 * 1024 * 1024;
const MAX_FORM_BYTES = 5 * 1024 * 1024;
const SCALAR_FIELDS = [
  "name_ar", "name_en", "gender", "birthdate", "birth_place", "fk_governorate", "fk_directorate",
  "nationality", "fk_country", "religion", "phone_number", "home_number", "address",
];
const genderChoices = [
  { id: 1, text: "ذكر", value: 1 },
  { id: 2, text: "أنثى", value: 2 },
];

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  student: { type: Object, default: null },
  getData: { type: Function, default: null },
});
const emit = defineEmits(["update:modelValue", "updated", "approved"]);

const gp = getCurrentInstance()?.appContext?.config?.globalProperties;
const $axios = gp?.$axios;
const $snack = gp?.$snack;
const $alert = gp?.$alert;
const $fixImageUrl = gp?.$fix_image_url;

const loadingDetails = ref(false); const saving = ref(false); const savingApproval = ref(false)
const photoFailed = ref(false); const quickFormRef = ref(null)
const photoInputRef = ref(null); const regFormInputRef = ref(null); const docFileInputRef = ref(null)
const localPhotoObjectUrl = ref(""); const initialSnapshot = ref({}); const localStudent = ref(null)
const justBecameReady = ref(false); const birthGovernorateId = ref(null)
let nameDebounceTimer = null;

const docForm = reactive({ class_document_id: null, document_acquired: false, document_issuer: "", document_released_date: null, document_image: null });
const docInitialSnapshot = ref({ document_acquired: false, document_issuer: "", document_released_date: null });
const formState = reactive({
  student_image: null, remove_student_image: false, registration_form: null, remove_registration_form: false,
  name_ar: "", name_en: "", gender: null, birthdate: null, birth_place: "", fk_governorate: null, fk_directorate: null,
  nationality: null, fk_country: null, religion: "", phone_number: "", home_number: "", address: "",
});

const resolveUrl = (val) => (val && typeof val === "string" ? ($fixImageUrl ? $fixImageUrl(val) : val) : "");
const toId = (v) => (v && typeof v === "object" ? v.id ?? null : v ?? null);
const resetDocForm = () => {
  Object.assign(docForm, { class_document_id: null, document_acquired: false, document_issuer: "", document_released_date: null, document_image: null });
  docInitialSnapshot.value = { document_acquired: false, document_issuer: "", document_released_date: null };
};
const clearNameDebounce = () => { if (nameDebounceTimer) { clearTimeout(nameDebounceTimer); nameDebounceTimer = null; } };
const revokeLocalPhoto = () => { if (localPhotoObjectUrl.value) { URL.revokeObjectURL(localPhotoObjectUrl.value); localPhotoObjectUrl.value = ""; } };

const hydrateForm = (d) => {
  clearNameDebounce();
  revokeLocalPhoto();
  resetDocForm();
  photoFailed.value = false;
  const p = d?.student_profile || {};
  birthGovernorateId.value = p.birth_governorate_id ?? d?.birth_governorate_id ?? toId(d?.governorate) ?? null;
  const snap = {
    name_ar: d?.name_ar ?? "", name_en: d?.name_en ?? "", gender: d?.gender ?? null,
    birthdate: d?.birthdate ?? null, birth_place: d?.birth_place ?? "",
    fk_governorate: birthGovernorateId.value,
    fk_directorate: p.fk_directorate ?? d?.birth_directorate_id ?? toId(d?.directorate) ?? null,
    nationality: p.nationality_id ?? toId(d?.nationality) ?? null,
    fk_country: p.fk_country ?? toId(d?.country) ?? null,
    religion: p.religion ?? d?.religion ?? "",
    phone_number: p.phone_number ?? d?.phone_number ?? "",
    home_number: p.home_number ?? d?.home_number ?? "",
    address: p.address ?? d?.address ?? "",
  };
  Object.assign(formState, snap, { student_image: null, remove_student_image: false, registration_form: null, remove_registration_form: false });
  initialSnapshot.value = snap;
};

const fetchApprovalDetails = async (id) => {
  if (!id || !$axios) return;
  loadingDetails.value = true;
  try {
    const { data } = await $axios.get(`api/academic/students/${id}/approval-details/`);
    if (data?.data) { localStudent.value = data.data; hydrateForm(data.data); }
  } catch (err) {
    $alert?.("error", { title: "تعذر تحميل بيانات الطالب", message: err?.response?.data?.detail || "فشل جلب تفاصيل الطالب والوثائق." });
  } finally { loadingDetails.value = false; }
};

watch(() => [props.modelValue, props.student?.id], ([open, id]) => {
  if (!open) { clearNameDebounce(); revokeLocalPhoto(); justBecameReady.value = false; return; }
  justBecameReady.value = false;
  if (props.student) { localStudent.value = { ...props.student }; hydrateForm(props.student); }
  if (id) fetchApprovalDetails(id);
}, { immediate: true });
onBeforeUnmount(() => { clearNameDebounce(); revokeLocalPhoto(); });

const blockersList = computed(() => (Array.isArray(localStudent.value?.blockers) ? localStudent.value.blockers : []));
const isReadyForApproval = computed(() => (typeof localStudent.value?.is_ready_for_approval === "boolean" ? localStudent.value.is_ready_for_approval : blockersList.value.length === 0));
const showApproveAction = computed(() => Boolean(localStudent.value && !localStudent.value.is_approved && isReadyForApproval.value));
const canApproveNow = computed(() => showApproveAction.value && !hasDirtyChanges.value);
const dialogTitle = computed(() => ["تحديث سريع", localStudent.value?.name_ar, localStudent.value?.school_name || localStudent.value?.organization_name].filter(Boolean).join(" — "));
const photoSrc = computed(() => resolveUrl(localStudent.value?.photo_url || localStudent.value?.student_image));
const regFormSrc = computed(() => resolveUrl(localStudent.value?.registration_form_url || localStudent.value?.registration_form));
const previewPhotoUrl = computed(() => (formState.remove_student_image ? "" : localPhotoObjectUrl.value || photoSrc.value));
const hasAnyPhoto = computed(() => Boolean(localPhotoObjectUrl.value || (photoSrc.value && !formState.remove_student_image)));
const hasAnyRegForm = computed(() => Boolean(formState.registration_form || (regFormSrc.value && !formState.remove_registration_form)));
const photoStatusHint = computed(() => formState.student_image?.name || (formState.remove_student_image ? "سيتم حذف الصورة عند الحفظ" : "الحد الأقصى 2MB (JPG / PNG)"));
const regFormStatusHint = computed(() => formState.registration_form?.name || (formState.remove_registration_form ? "سيتم حذف الاستمارة عند الحفظ" : regFormSrc.value ? "مستلمة ومرفقة" : "الحد الأقصى 5MB (PDF / JPG / PNG)"));
const studentDocuments = computed(() => (Array.isArray(localStudent.value?.documents?.items) ? localStudent.value.documents.items : []));
const documentSelectItems = computed(() => studentDocuments.value.map((d) => ({ ...d, title: `${d.document_name || "—"} (${d.acquired ? "مستلمة" : "ناقصة"}${d.is_required ? " *" : ""})` })));
const selectedDoc = computed(() => studentDocuments.value.find((d) => d.class_document_id === docForm.class_document_id) || null);
const selectedDocUrl = computed(() => (selectedDoc.value?.image_url ? resolveUrl(selectedDoc.value.image_url) : ""));
const docFileHint = computed(() => docForm.document_image?.name || (selectedDocUrl.value ? "مستلمة ومرفقة" : "الحد الأقصى 5MB (PDF / JPG / PNG)"));

const hasDocumentChanges = computed(() => {
  if (!docForm.class_document_id) return false;
  if (docForm.document_image) return true;
  return Boolean(docForm.document_acquired) !== Boolean(docInitialSnapshot.value.document_acquired) ||
    (docForm.document_issuer ?? "") !== (docInitialSnapshot.value.document_issuer ?? "") ||
    (docForm.document_released_date ?? "") !== (docInitialSnapshot.value.document_released_date ?? "");
});
const hasDirtyChanges = computed(() =>
  Boolean(formState.student_image || formState.remove_student_image || formState.registration_form || formState.remove_registration_form || hasDocumentChanges.value) ||
  SCALAR_FIELDS.some((k) => (formState[k] ?? "") !== (initialSnapshot.value[k] ?? ""))
);

const onToggle = (val) => { if (!saving.value && !savingApproval.value) emit("update:modelValue", val); };
const onNameArInput = (val) => {
  const norm = val ? normalizeHamze(String(val)) : "";
  formState.name_ar = norm;
  clearNameDebounce();
  nameDebounceTimer = setTimeout(() => { nameDebounceTimer = null; formState.name_en = norm.trim() ? translateArabicName(norm) : ""; }, 350);
};
const onCountryChanged = (val) => { if (val !== formState.fk_country) { formState.fk_country = val ?? null; birthGovernorateId.value = null; formState.fk_governorate = null; formState.fk_directorate = null; } };
const onGovernorateChanged = (val) => { if (val !== birthGovernorateId.value) { birthGovernorateId.value = val ?? null; formState.fk_governorate = val ?? null; formState.fk_directorate = null; } };
const onSelectDocument = (docId) => {
  docForm.class_document_id = docId ?? null;
  docForm.document_image = null;
  const doc = studentDocuments.value.find((d) => d.class_document_id === docId);
  if (!doc) { resetDocForm(); return; }
  const snap = { document_acquired: Boolean(doc.acquired), document_issuer: doc.issuer ?? "", document_released_date: doc.released_date ?? null };
  Object.assign(docForm, snap);
  docInitialSnapshot.value = snap;
};
const openExternal = (url) => { if (url) window.open(url, "_blank", "noopener,noreferrer"); };
const triggerPhotoInput = () => photoInputRef.value?.click();
const triggerRegFormInput = () => regFormInputRef.value?.click();
const onPhotoSelected = (e) => {
  const file = e?.target?.files?.[0]; e.target.value = "";
  if (!file) return;
  if (file.size > MAX_PHOTO_BYTES) { $snack?.("warning", { message: "الحد الأقصى لحجم الصورة 2MB" }); return; }
  revokeLocalPhoto(); formState.student_image = file; formState.remove_student_image = false; photoFailed.value = false; localPhotoObjectUrl.value = URL.createObjectURL(file);
};
const markRemovePhoto = () => { revokeLocalPhoto(); formState.student_image = null; formState.remove_student_image = true; };
const onRegFormSelected = (e) => {
  const file = e?.target?.files?.[0]; e.target.value = "";
  if (!file) return;
  if (file.size > MAX_FORM_BYTES) { $snack?.("warning", { message: "الحد الأقصى لحجم الاستمارة 5MB" }); return; }
  formState.registration_form = file; formState.remove_registration_form = false;
};
const markRemoveRegForm = () => { formState.registration_form = null; formState.remove_registration_form = true; };
const onDocFileSelected = (e) => {
  const file = e?.target?.files?.[0]; e.target.value = "";
  if (!file) return;
  if (file.size > MAX_FORM_BYTES) { $snack?.("warning", { message: "الحد الأقصى لحجم الوثيقة 5MB" }); return; }
  docForm.document_image = file;
};

const extractErr = (err, fallback) => {
  const d = err?.response?.data;
  if (!d) return fallback;
  if (typeof d.detail === "string") return d.detail;
  if (typeof d.message === "string") return d.message;
  const firstVal = Object.values(d)[0];
  return Array.isArray(firstVal) ? String(firstVal[0]) : fallback;
};

const submitQuickUpdate = async () => {
  if (nameDebounceTimer) { clearNameDebounce(); formState.name_en = formState.name_ar?.trim() ? translateArabicName(formState.name_ar) : ""; }
  const id = localStudent.value?.id;
  if (!id || !$axios || !hasDirtyChanges.value) return;
  if (quickFormRef.value && !(await quickFormRef.value.validate()).valid) return;
  const hasFiles = Boolean(formState.student_image || formState.registration_form || docForm.document_image);
  let payload;
  if (hasFiles) {
    payload = new FormData();
    if (formState.student_image) payload.append("student_image", formState.student_image);
    if (formState.remove_student_image) payload.append("remove_student_image", "true");
    if (formState.registration_form) payload.append("registration_form", formState.registration_form);
    if (formState.remove_registration_form) payload.append("remove_registration_form", "true");
    SCALAR_FIELDS.forEach((k) => { if ((formState[k] ?? "") !== (initialSnapshot.value[k] ?? "")) payload.append(k, formState[k] ?? ""); });
    if (hasDocumentChanges.value) {
      payload.append("class_document_id", String(docForm.class_document_id));
      if (docForm.document_image) payload.append("document_image", docForm.document_image);
      if (Boolean(docForm.document_acquired) !== Boolean(docInitialSnapshot.value.document_acquired)) payload.append("document_acquired", String(Boolean(docForm.document_acquired)));
      if ((docForm.document_issuer ?? "") !== (docInitialSnapshot.value.document_issuer ?? "")) payload.append("document_issuer", docForm.document_issuer ?? "");
      if ((docForm.document_released_date ?? "") !== (docInitialSnapshot.value.document_released_date ?? "")) payload.append("document_released_date", docForm.document_released_date ?? "");
    }
  } else {
    payload = {};
    if (formState.remove_student_image) payload.remove_student_image = true;
    if (formState.remove_registration_form) payload.remove_registration_form = true;
    SCALAR_FIELDS.forEach((k) => { if ((formState[k] ?? "") !== (initialSnapshot.value[k] ?? "")) payload[k] = formState[k] === "" ? null : formState[k]; });
    if (hasDocumentChanges.value) {
      payload.class_document_id = docForm.class_document_id;
      if (Boolean(docForm.document_acquired) !== Boolean(docInitialSnapshot.value.document_acquired)) payload.document_acquired = Boolean(docForm.document_acquired);
      if ((docForm.document_issuer ?? "") !== (docInitialSnapshot.value.document_issuer ?? "")) payload.document_issuer = docForm.document_issuer || null;
      if ((docForm.document_released_date ?? "") !== (docInitialSnapshot.value.document_released_date ?? "")) payload.document_released_date = docForm.document_released_date || null;
    }
  }
  saving.value = true;
  try {
    const { data } = await $axios.post(`api/academic/students/${id}/quick-update/`, payload, hasFiles ? { headers: { "Content-Type": "multipart/form-data" } } : undefined);
    $snack?.("update", { message: data?.message || "تم حفظ التعديلات بنجاح" });
    if (data?.data) { localStudent.value = data.data; hydrateForm(data.data); emit("updated", data.data); }
    if (props.getData) props.getData();
    if (isReadyForApproval.value && !localStudent.value?.is_approved) justBecameReady.value = true;
    else emit("update:modelValue", false);
  } catch (err) {
    $alert?.("error", { title: "تعذر حفظ التعديلات", message: extractErr(err, "حدث خطأ أثناء حفظ تعديلات الطالب.") });
  } finally { saving.value = false; }
};

const approveStudent = async () => {
  const id = localStudent.value?.id;
  if (!id || !$axios || hasDirtyChanges.value) return;
  savingApproval.value = true;
  try {
    const { data } = await $axios.post(`api/academic/students/${id}/approve/`);
    $snack?.("update", { message: data?.message || "تم اعتماد الطالب بنجاح" });
    if (data?.data) { localStudent.value = data.data; hydrateForm(data.data); emit("approved", data.data); }
    if (props.getData) props.getData();
    emit("update:modelValue", false);
  } catch (err) {
    $alert?.("error", { title: "تعذر اعتماد الطالب", message: extractErr(err, "لم تكتمل بيانات الطالب للاعتماد.") });
  } finally { savingApproval.value = false; }
};
</script>

<style scoped>
.edit-body { padding: 12px 16px; display: flex; flex-direction: column; gap: 12px; }
.media-card, .form-panel { padding: 12px; border-radius: 6px; border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity, 0.14)); background-color: rgb(var(--v-theme-surface)); }
.avatar-frame { width: 64px; height: 74px; border-radius: 6px; overflow: hidden; display: flex; align-items: center; justify-content: center; flex-shrink: 0; cursor: pointer; border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity, 0.2)); background-color: rgba(var(--v-theme-on-surface), 0.03); }
.avatar-frame--missing { border-style: dashed; border-color: rgba(var(--v-theme-error), 0.45); }
.min-w-0 { min-width: 0; }
.doc-panel-title { display: flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 700; color: rgb(var(--v-theme-on-surface)); margin-bottom: 6px; }
.compact-doc-select :deep(.v-field) { min-height: 36px !important; font-size: 13px !important; }
.compact-doc-select :deep(.v-field__input) { min-height: 36px !important; padding-top: 0 !important; padding-bottom: 0 !important; align-items: center; }
.compact-doc-select :deep(.v-label) { font-size: 13px !important; }
</style>
