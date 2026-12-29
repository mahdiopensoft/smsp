<template>
  <div class="qb-tos-page-v4">
    <!-- Filters Control Bar (Theme Compatible) -->
    <filter-fields label="خيارات التصفية والبحث في جداول المواصفات" class="main-card border-0 pa-5 rounded-2xl mb-6">
      <v-row dense class="align-center">
        <!-- Institution Type Selector (مدارس / جامعات / معاهد) -->
        <auto-list
          :key="`tos-inst-${filterResetKey}`"
          v-model="filterInstitutionType"
          name="LocalTextOption"
          :objects="institutionTypeOptions"
          cols="3"
          label="نوع المؤسسة التعليمية"
          icon="domain"
          :add="false"
          @update:model-value="onInstitutionTypeChange"
        />

        <!-- الظهور مشروط باختيار نوع المؤسسة: مدارس أو جامعات أو معاهد -->
        <template v-if="filterInstitutionType">
          <!-- 🏫 School Filters -->
          <template v-if="filterInstitutionType === 'school'">
            <auto-list
              v-model="filterStage"
              name="Stage"
              placeholder="المرحلة الدراسية"
              cols="3"
              :add="false"
              @update:model-value="onStageChange"
            />
            <auto-list
              v-model="filterClassTrack"
              name="ClassTrackByStage"
              :param="filterStage"
              placeholder="الصف والمسار"
              cols="3"
              :add="false"
              :disabled="!filterStage"
              @update:model-value="onClassTrackChange"
            />
          </template>

          <!-- 🎓 University Filters -->
          <template v-if="filterInstitutionType === 'university'">
            <auto-list
              v-model="filterCollege"
              name="College"
              placeholder="الكلية الجامعية"
              cols="3"
              :add="false"
              @update:model-value="onCollegeChange"
            />
            <auto-list
              v-model="filterDepartment"
              name="DepartmentByCollege"
              :param="filterCollege"
              placeholder="القسم الأكاديمي"
              cols="3"
              :add="false"
              :disabled="!filterCollege"
              @update:model-value="onDepartmentChange"
            />
            <auto-list
              v-model="filterSpecialization"
              name="Specialization"
              :param="filterDepartment"
              placeholder="التخصص والبرنامج"
              cols="3"
              :add="false"
              :disabled="!filterDepartment"
              @update:model-value="onSpecializationChange"
            />
            <auto-list
              v-model="filterSemesterSubject"
              name="SemesterSubject"
              :param="filterSpecialization"
              placeholder="مقرر الفصل الجامعي"
              cols="3"
              :add="false"
              :disabled="!filterSpecialization"
              @update:model-value="filterSubject = null"
            />
          </template>

          <!-- 🏢 Institute Filters -->
          <template v-if="filterInstitutionType === 'institute'">
            <auto-list
              v-model="filterInstituteField"
              name="InstituteField"
              placeholder="المجال المهني"
              cols="3"
              :add="false"
              @update:model-value="() => { filterInstituteEducationSystem = null; filterInstituteSpecialization = null; filterInstituteCurriculum = null; filterInstituteSubject = null; }"
            />
            <auto-list
              v-model="filterInstituteEducationSystem"
              name="InstituteEducationSystem"
              :param="filterInstituteField"
              placeholder="نظام التعليم"
              cols="3"
              :add="false"
              :disabled="!filterInstituteField"
              @update:model-value="() => { filterInstituteSpecialization = null; filterInstituteCurriculum = null; filterInstituteSubject = null; }"
            />
            <auto-list
              v-model="filterInstituteSpecialization"
              name="InstituteSpecialization"
              :param="filterInstituteSpecParam"
              placeholder="التخصص المهني"
              cols="3"
              :add="false"
              :disabled="!filterInstituteEducationSystem"
              @update:model-value="() => { filterInstituteCurriculum = null; filterInstituteSubject = null; }"
            />
            <auto-list
              v-model="filterInstituteCurriculum"
              name="InstituteCurriculum"
              :param="filterInstituteSpecialization"
              placeholder="الخطة الدراسية"
              cols="3"
              :add="false"
              :disabled="!filterInstituteSpecialization"
              @update:model-value="filterInstituteSubject = null"
            />
            <auto-list
              v-model="filterInstituteSubject"
              name="InstituteSubject"
              :param="filterInstituteCurriculum"
              placeholder="المادة التدريبية"
              cols="3"
              :add="false"
              :disabled="!filterInstituteCurriculum"
            />
          </template>

          <!-- Subject Filter (Filtered by School or University) -->
          <auto-list
            v-if="filterInstitutionType === 'school'"
            v-model="filterSubject"
            name="SchoolSubject"
            :param="subjectFilterParam"
            :placeholder="subjectPlaceholder"
            cols="3"
            :add="false"
          />
          <auto-list
            v-else-if="filterInstitutionType === 'university'"
            v-model="filterSubject"
            name="Subject"
            :param="subjectFilterParam"
            :placeholder="subjectPlaceholder"
            cols="3"
            :add="false"
          />
        </template>

        <!-- Filter Actions -->
        <v-col cols="auto" class="d-flex align-center gap-2">
          <custom-btn
            type="filter"
            label="فلترة"
            color="primary"
            class="font-weight-bold px-6 mb-6"
            :click="applyFilters"
          />
          <custom-btn
            icon="filter-off"
            :click="resetFilters"
            variant="tonal"
            color="error"
            label="الغاء فلترة"
            class="font-weight-bold mb-6"
          />
        </v-col>
      </v-row>
    </filter-fields>

    <!-- Data Table View -->
    <div class="main-card rounded-2xl overflow-hidden mb-8">
      <custom-data-table
        ref="tableRef"
        v-bind="{
          items,
          getData,
          headers,
          delItem: url,
          create: openNewTOSDialog,
        }"
        :customLoading="loading"
        class="bg-transparent tos-data-table"
        :hasFilter="false"
        :log="false"
        :actionList="(item) => [
          { title_ar: 'استعراض المخطط', title_en: 'Preview Blueprint', click: () => viewBlueprint(item) },
          { title_ar: 'تعديل جدول المواصفات', title_en: 'Edit', click: () => editTOS(item) },
        ]"
      >
        <template v-slot:item-slot="{ item, key }">
          <template v-if="key === 'name'">
            <div class="font-weight-bold text-body-2 text-primary cursor-pointer" @click="viewBlueprint(item)">
              {{ item.name }}
            </div>
          </template>

          <template v-else-if="key === 'institution_type'">
            <span class="text-body-2 font-weight-medium">
              {{ item.institution_type_display || getInstitutionTypeLabel(item.institution_type) }}
            </span>
          </template>

          <template v-else-if="key === 'subject_name'">
            <v-chip color="primary" size="small" variant="tonal" class="font-weight-medium">
              {{ item.subject_name || `مادة #${item.subject}` }}
            </v-chip>
          </template>

          <template v-else-if="key === 'level_name'">
            <span class="text-body-2 text-medium-emphasis">{{ item.level_name || '-' }}</span>
          </template>

          <template v-else-if="key === 'total_questions_count'">
            <v-chip size="small" color="secondary" variant="tonal" class="font-weight-medium">
              {{ item.total_questions_count }} سؤالاً
            </v-chip>
          </template>

          <template v-else-if="key === 'total_marks'">
            <span class="text-body-2 font-weight-bold">{{ item.total_marks }} درجة</span>
          </template>

          <template v-else-if="key === 'units_count'">
            <span class="text-body-2">{{ item.units_count ?? (item.matrix_data || []).length }} وحدة</span>
          </template>

          <template v-else-if="key === 'is_active'">
            <v-chip size="x-small" :color="item.is_active ? 'success' : 'error'" variant="tonal" class="font-weight-medium">
              {{ item.is_active ? 'مفعل' : 'غير مفعل' }}
            </v-chip>
          </template>
        </template>
      </custom-data-table>
    </div>

    <!-- Create / Edit TOS Dialog (CustomDialog Component) -->
    <CustomDialog
      v-model="formDialog"
      width="960"
      height="85vh"
      :title="isEditing ? 'تعديل جدول المواصفات' : 'بناء جدول مواصفات جديد'"
      subTitle="تحديد النطاق الأكاديمي وتوزيع الأوزان النسبية للوحدات ومستويات بلوم (%)"
    >
      <div :key="formRenderKey" class="tos-dialog-body">
        <!-- Sector Selector -->
        <v-btn-toggle
          v-model="formData.institution_type"
          mandatory
          color="primary"
          variant="outlined"
          density="compact"
          rounded="lg"
          class="w-100 d-flex tos-sector-toggle mb-3"
          @update:model-value="onFormInstitutionTypeToggle"
        >
          <v-btn value="school" class="flex-grow-1 font-weight-bold">
            <v-icon start size="16">mdi-school-outline</v-icon>
            مدرسي
          </v-btn>
          <v-btn value="university" class="flex-grow-1 font-weight-bold">
            <v-icon start size="16">mdi-domain</v-icon>
            جامعي
          </v-btn>
          <v-btn value="institute" class="flex-grow-1 font-weight-bold">
            <v-icon start size="16">mdi-tools</v-icon>
            مهني / معاهد
          </v-btn>
        </v-btn-toggle>

        <!-- Section 1: Basic Info & Academic Scope -->
        <filter-fields label="البيانات الأساسية والنطاق الأكاديمي" class="tos-fieldset pa-3 mb-3">
          <v-row dense class="tos-form-grid align-start">
            <custom-text-field v-model="formData.name" cols="6" label="عنوان جدول المواصفات" icon="format-title" placeholder="مثال: جدول مواصفات الرياضيات - الفصل الأول" :maxLength="255" :rules="[$required, $max_length(255)]" hideDetails="auto" />
            <custom-text-field v-model="formData.total_questions_count" cols="3" type="number" min="1" max="500" label="عدد الأسئلة" icon="format-list-numbered" :rules="[$required, v => (Number(v) >= 1 && Number(v) <= 500) || 'بين 1 و 500']" hideDetails="auto" />
            <custom-text-field v-model="formData.total_marks" cols="3" type="number" min="1" max="1000" label="الدرجة الكلية" icon="star-circle-outline" :rules="[$required, v => (Number(v) >= 1 && Number(v) <= 1000) || 'بين 1 و 1000']" hideDetails="auto" />

            <!-- School Hierarchy -->
            <template v-if="formData.institution_type === 'school'">
              <auto-list v-model="formStage" name="Stage" placeholder="المرحلة الدراسية" cols="4" :add="false" @update:model-value="onFormStageChange" />
              <auto-list v-model="formClassTrack" name="ClassTrackByStage" :param="formStage" placeholder="الصف والمسار" cols="4" :add="false" :disabled="!formStage" @update:model-value="onFormClassTrackChange" />
              <auto-list v-model="formData.subject" name="SchoolSubject" :param="schoolSubjectParam" placeholder="المادة الدراسية *" cols="4" :add="false" @update:model-value="onSubjectSelected" />
            </template>

            <!-- University Hierarchy -->
            <template v-if="formData.institution_type === 'university'">
              <auto-list v-model="formCollege" name="College" placeholder="الكلية الجامعية" cols="6" :add="false" @update:model-value="() => { if (!isLoadingEdit) { formDepartment = null; formSpecialization = null; formData.semesterSubject = null; formData.subject = null; matrixRows = []; } }" />
              <auto-list v-model="formDepartment" name="DepartmentByCollege" :param="formCollege" placeholder="القسم الأكاديمي" cols="6" :add="false" :disabled="!formCollege" @update:model-value="() => { if (!isLoadingEdit) { formSpecialization = null; formData.semesterSubject = null; formData.subject = null; matrixRows = []; } }" />
              <auto-list v-model="formSpecialization" name="Specialization" :param="formDepartment" placeholder="التخصص والبرنامج" cols="6" :add="false" :disabled="!formDepartment" @update:model-value="() => { if (!isLoadingEdit) { formData.semesterSubject = null; formData.subject = null; matrixRows = []; } }" />
              <auto-list v-model="formData.semesterSubject" name="SemesterSubject" :param="formSpecialization" placeholder="مقرر الفصل الجامعي *" cols="6" :add="false" @update:model-value="onSemesterSubjectSelected" />
            </template>

            <!-- Institute Hierarchy -->
            <template v-if="formData.institution_type === 'institute'">
              <auto-list v-model="formInstituteField" name="InstituteField" placeholder="المجال المهني" cols="4" :add="false" @update:model-value="() => { if (!isLoadingEdit) { formInstituteEducationSystem = null; formInstituteSpecialization = null; formInstituteCurriculum = null; formData.instituteSubject = null; matrixRows = []; } }" />
              <auto-list v-model="formInstituteEducationSystem" name="InstituteEducationSystem" :param="formInstituteField" placeholder="نظام التعليم" cols="4" :add="false" :disabled="!formInstituteField" @update:model-value="() => { if (!isLoadingEdit) { formInstituteSpecialization = null; formInstituteCurriculum = null; formData.instituteSubject = null; matrixRows = []; } }" />
              <auto-list v-model="formInstituteSpecialization" name="InstituteSpecialization" :param="formInstituteSpecParam" placeholder="التخصص المهني" cols="4" :add="false" :disabled="!formInstituteEducationSystem" @update:model-value="() => { if (!isLoadingEdit) { formInstituteCurriculum = null; formData.instituteSubject = null; matrixRows = []; } }" />
              <auto-list v-model="formInstituteCurriculum" name="InstituteCurriculum" :param="formInstituteSpecialization" placeholder="الخطة الدراسية" cols="6" :add="false" :disabled="!formInstituteSpecialization" @update:model-value="() => { if (!isLoadingEdit) { formData.instituteSubject = null; matrixRows = []; } }" />
              <auto-list v-model="formData.instituteSubject" name="InstituteSubject" :param="formInstituteCurriculum" placeholder="المادة التدريبية للمعهد *" cols="6" :add="false" :disabled="!formInstituteCurriculum" @update:model-value="onInstituteSubjectSelected" />
            </template>
          </v-row>
        </filter-fields>

        <!-- Section 2: Bloom Weights Matrix -->
        <filter-fields label="مصفوفة توزيع الأوزان النسبية للوحدات ومستويات بلوم (%)" class="tos-fieldset pa-3">
          <div v-if="loadingUnits || matrixRows.length > 0 || formData.subject || formData.semesterSubject || formData.instituteSubject">
            <custom-data-table
              :key="`tos-matrix-${formData.institution_type}`"
              :headers="matrixHeaders"
              :items="matrixRows"
              itemValue="unit_id"
              :customLoading="loadingUnits"
              :pagination="false"
              :showTop="false"
              :actions="false"
              :showSelect="false"
              :numbering="true"
              :restore="false"
              :log="false"
              :search="false"
              :hasFilter="false"
              :ExportToExcel="false"
              :select_header="false"
              :refresh="false"
              class="tos-matrix-cdt mb-0"
            >
              <template #action>
                <v-chip
                  v-if="matrixRows.length > 0"
                  size="small"
                  :color="totalWeightSum === 100 ? 'success' : 'error'"
                  variant="tonal"
                  class="font-weight-medium px-3"
                >
                  إجمالي الوزن: {{ totalWeightSum }}% / 100%
                </v-chip>
              </template>
              <template #item-slot="{ item, key, index }">
                <span v-if="key === 'numbering'" class="text-caption text-medium-emphasis">{{ index + 1 }}</span>
                <span v-else-if="key === 'unit_name'" class="font-weight-medium text-body-2">{{ item.unit_name }}</span>
                <v-text-field
                  v-else-if="bloomKeys.includes(key)"
                  v-model.number="item.weights[key]"
                  type="number"
                  min="0"
                  max="100"
                  density="compact"
                  variant="outlined"
                  hide-details
                  class="tos-cell-input my-1"
                />
                <span v-else-if="key === 'row_total'" class="font-weight-bold text-primary">{{ calculateRowTotal(item) }}%</span>
              </template>
            </custom-data-table>
          </div>
          <div v-else class="pa-4 text-center text-caption text-medium-emphasis">
            <v-icon size="18" class="me-1">mdi-arrow-up-circle-outline</v-icon>
            اختر المادة الدراسية أعلاه لعرض وحداتها وتوزيع الأوزان النسبية لمستويات بلوم.
          </div>
        </filter-fields>
      </div>

      <template #actions>
        <custom-btn
          type="cancel"
          :click="() => (formDialog = false)"
          elevation="0"
        />
        <custom-btn
          :type="isEditing ? 'update' : 'save'"
          :click="saveTOS"
          :loading="saving"
          color="primary"
          :disabled="totalWeightSum !== 100 || !formData.name || (formData.institution_type === 'school' ? !formData.subject : (formData.institution_type === 'institute' ? !formData.instituteSubject : (!formData.subject && !formData.semesterSubject)))"
          :label="isEditing ? 'حفظ التعديلات' : 'حفظ جدول المواصفات'"
          class="font-weight-bold px-5"
        />
      </template>
    </CustomDialog>

    <!-- Blueprint View Dialog (CustomDialog Component) -->
    <CustomDialog
      v-model="blueprintDialog"
      width="780"
      title="مخطط أعداد الأسئلة المستهدفة (Exam Blueprint)"
      :subTitle="selectedBlueprint ? `${selectedBlueprint.tos_name} • إجمالي الأسئلة: ${selectedBlueprint.total_questions}` : ''"
    >
      <div v-if="selectedBlueprint">
        <!-- Bloom Summary Totals -->
        <div v-if="selectedBlueprint.bloom_totals" class="d-flex flex-wrap gap-2 mb-4">
          <v-chip v-for="(cnt, bloom) in selectedBlueprint.bloom_totals" :key="bloom" color="primary" variant="tonal" class="font-weight-medium">
            {{ bloom }}: {{ cnt }} أسئلة
          </v-chip>
        </div>

        <v-table class="border rounded-xl">
          <thead>
            <tr class="bg-slate-50">
              <th class="pa-3 font-weight-bold">الوحدة الدراسية</th>
              <th class="pa-3 font-weight-bold text-center">تذكر</th>
              <th class="pa-3 font-weight-bold text-center">فهم</th>
              <th class="pa-3 font-weight-bold text-center">تطبيق</th>
              <th class="pa-3 font-weight-bold text-center">تحليل</th>
              <th class="pa-3 font-weight-bold text-center">تقييم</th>
              <th class="pa-3 font-weight-bold text-center">ابتكار</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="b in selectedBlueprint.blueprint" :key="b.unit_id">
              <td class="pa-3 font-weight-bold">{{ b.unit_name }}</td>
              <td class="pa-3 text-center">{{ b.bloom_counts['remember'] || 0 }}</td>
              <td class="pa-3 text-center">{{ b.bloom_counts['understand'] || 0 }}</td>
              <td class="pa-3 text-center">{{ b.bloom_counts['apply'] || 0 }}</td>
              <td class="pa-3 text-center">{{ b.bloom_counts['analyze'] || 0 }}</td>
              <td class="pa-3 text-center">{{ b.bloom_counts['evaluate'] || 0 }}</td>
              <td class="pa-3 text-center">{{ b.bloom_counts['create'] || 0 }}</td>
            </tr>
          </tbody>
        </v-table>
      </div>

      <template #actions>
        <custom-btn
          type="cancel"
          :click="() => blueprintDialog = false"
          variant="text"
          label="إغلاق"
          class="font-weight-bold ms-auto"
        />
      </template>
    </CustomDialog>

    <!-- Delete Confirmation Modal (DeleteDialog Component) -->
    <DeleteDialog
      v-model="deleteDialog"
      title="حذف جدول المواصفات"
      :message="`هل أنت متأكد من حذف جدول المواصفات '${tosToDelete ? tosToDelete.name : ''}'؟`"
      @confirm-delete="executeDeleteTOS"
    />
  </div>
</template>

<script>
import shared from 'external-components'
import { examsService } from '@/services/examsService'
import { academicService } from '@/services/academicService'

export default {
  name: 'TableOfSpecificationsView',

  data() {
    return {
      url: 'api/exams/table-of-specifications/',
      loading: false,
      saving: false,
      items: { results: [], pagination: {} },
      subjects: [],
      headers: [
        { title: 'عنوان جدول المواصفات', key: 'name', sortable: true, minWidth: '180px' },
        { title: 'المؤسسة', key: 'institution_type', sortable: true, width: '95px' },
        { title: 'المادة / المقرر', key: 'subject_name', sortable: false, minWidth: '130px' },
        { title: 'الصف / المستوى', key: 'level_name', sortable: false, minWidth: '130px' },
        { title: 'الأسئلة', key: 'total_questions_count', sortable: true, align: 'center', width: '95px' },
        { title: 'الدرجة', key: 'total_marks', sortable: true, align: 'center', width: '90px' },
        { title: 'الوحدات', key: 'units_count', sortable: false, align: 'center', width: '85px' },
        { title: 'الحالة', key: 'is_active', sortable: true, align: 'center', width: '80px' },
      ],

      // Filters
      filterResetKey: 0,
      filterInstitutionType: null,
      institutionTypeOptions: [
        { text: "تعليم مدرسي", value: "school", icon: "mdi-school" },
        { text: "تعليم جامعي", value: "university", icon: "mdi-domain" },
        { text: "معاهد وتدريب مهني", value: "institute", icon: "mdi-tools" },
      ],
      filterCollege: null,
      filterDepartment: null,
      filterSpecialization: null,
      filterSemesterSubject: null,
      filterInstituteField: null,
      filterInstituteEducationSystem: null,
      filterInstituteSpecialization: null,
      filterInstituteCurriculum: null,
      filterInstituteSubject: null,
      filterStage: null,
      filterClassTrack: null,
      filterSubject: null,
      searchQuery: '',

      formDialog: false,
      blueprintDialog: false,
      deleteDialog: false,

      formStage: null,
      formClassTrack: null,
      formCollege: null,
      formDepartment: null,
      formSpecialization: null,
      formInstituteField: null,
      formInstituteEducationSystem: null,
      formInstituteSpecialization: null,
      formInstituteCurriculum: null,

      selectedBlueprint: null,
      tosToDelete: null,
      isEditing: false,
      isLoadingEdit: false,
      formRenderKey: 0,
      loadingUnits: false,
      unitsRequestSeq: 0,
      bloomKeys: ['remember', 'understand', 'apply', 'analyze', 'evaluate', 'create'],

      formData: {
        id: null,
        name: '',
        institution_type: 'school',
        subject: null,
        semesterSubject: null,
        instituteSubject: null,
        total_questions_count: 30,
        total_marks: 100.0,
      },

      matrixRows: [],
    }
  },

  computed: {
    totalWeightSum() {
      return this.matrixRows.reduce((sum, row) => sum + this.calculateRowTotal(row), 0)
    },

    matrixHeaders() {
      const isUniv = this.formData.institution_type === 'university'
      return [
        { title: isUniv ? 'مفردة / موضوع المقرر' : 'الوحدة الدراسية', key: 'unit_name', sortable: false, minWidth: '185px' },
        { title: 'تذكر', key: 'remember', sortable: false, align: 'center', width: '82px' },
        { title: 'فهم', key: 'understand', sortable: false, align: 'center', width: '82px' },
        { title: 'تطبيق', key: 'apply', sortable: false, align: 'center', width: '82px' },
        { title: 'تحليل', key: 'analyze', sortable: false, align: 'center', width: '82px' },
        { title: 'تقييم', key: 'evaluate', sortable: false, align: 'center', width: '82px' },
        { title: 'ابتكار', key: 'create', sortable: false, align: 'center', width: '82px' },
        { title: isUniv ? 'وزن المفردة (%)' : 'وزن الوحدة (%)', key: 'row_total', sortable: false, align: 'center', width: '105px' },
      ]
    },

    subjectFilterParam() {
      if (this.filterInstitutionType === 'school') {
        const p = {}
        if (this.filterClassTrack) {
          p.class_track = this.filterClassTrack
        } else if (this.filterStage) {
          p.stage = this.filterStage
        }
        return Object.keys(p).length ? p : null
      }
      if (this.filterInstitutionType === 'university') {
        const p = { institution_type: 'university' }
        if (this.filterSemesterSubject) {
          p.semester_subject = this.filterSemesterSubject
        } else if (this.filterSpecialization) {
          p.specialization = this.filterSpecialization
        } else if (this.filterDepartment) {
          p.department = this.filterDepartment
        } else if (this.filterCollege) {
          p.college = this.filterCollege
        }
        return p
      }
      return null
    },

    subjectPlaceholder() {
      if (this.filterInstitutionType === 'school') return 'المادة الدراسية'
      if (this.filterInstitutionType === 'university') return 'المقرر الجامعي'
      return 'يرجى تحديد نوع المؤسسة (مدارس أو جامعات) لتصفية المادة'
    },

    filterInstituteSpecParam() {
      const p = {}
      if (this.filterInstituteField) p.field = this.filterInstituteField
      if (this.filterInstituteEducationSystem) p.education_system = this.filterInstituteEducationSystem
      return Object.keys(p).length ? p : null
    },

    schoolSubjectParam() {
      const p = {}
      if (this.formClassTrack) {
        p.class_track = this.formClassTrack
      } else if (this.formStage) {
        p.stage = this.formStage
      }
      return Object.keys(p).length ? p : null
    },

    formInstituteSpecParam() {
      const p = {}
      if (this.formInstituteField) p.field = this.formInstituteField
      if (this.formInstituteEducationSystem) p.education_system = this.formInstituteEducationSystem
      return Object.keys(p).length ? p : null
    },
  },

  methods: {
    calculateRowTotal(row) {
      const w = row.weights || {}
      return (
        (Number(w.remember) || 0) +
        (Number(w.understand) || 0) +
        (Number(w.apply) || 0) +
        (Number(w.analyze) || 0) +
        (Number(w.evaluate) || 0) +
        (Number(w.create) || 0)
      )
    },

    getInstitutionTypeLabel(type) {
      const map = {
        school: 'تعليم مدرسي',
        university: 'تعليم جامعي',
        institute: 'معاهد وتدريب مهني',
      }
      return map[type] || type || '-'
    },

    async getData(tableParams = null) {
      this.loading = true
      try {
        const rawParams = tableParams?.params ? tableParams.params : (tableParams || {})
        const params = {
          page: rawParams.page || 1,
          page_size: rawParams.page_size || 10,
          hasPagination: true,
        }
        if (rawParams.sort_by) params.sort_by = rawParams.sort_by
        if (rawParams.search) params.search = rawParams.search
        else if (this.searchQuery) params.search = this.searchQuery

        if (this.filterInstitutionType && this.filterInstitutionType !== 'all') params.institution_type = this.filterInstitutionType
        if (this.filterCollege) params.college = this.filterCollege
        if (this.filterDepartment) params.department = this.filterDepartment
        if (this.filterSpecialization) params.specialization = this.filterSpecialization
        if (this.filterSemesterSubject) params.semester_subject = this.filterSemesterSubject
        if (this.filterInstituteSubject) params.institute_subject = this.filterInstituteSubject
        if (this.filterInstituteField) params.institute_field = this.filterInstituteField
        if (this.filterStage) params.stage = this.filterStage
        if (this.filterClassTrack) params.class_track = this.filterClassTrack
        if (this.filterSubject) params.subject = this.filterSubject

        const data = await examsService.getTablesOfSpecifications(params)
        if (data && Array.isArray(data.results)) {
          this.items = data
        } else if (Array.isArray(data)) {
          this.items = {
            results: data,
            pagination: { count: data.length, current_page: 1, num_pages: 1, page_size: data.length || 10 },
          }
        } else {
          this.items = { results: [], pagination: {} }
        }
        return this.items
      } catch (err) {
        console.error('Error loading TOS tables:', err)
        this.items = { results: [], pagination: {} }
      } finally {
        this.loading = false
      }
    },

    async reloadTable(resetPage = false) {
      if (this.$refs.tableRef) {
        if (resetPage && this.$refs.tableRef.params) {
          this.$refs.tableRef.params.page = 1
        }
        if (typeof this.$refs.tableRef.fetchData === 'function') {
          await this.$refs.tableRef.fetchData()
          return
        }
      }
      await this.getData()
    },

    applyFilters() {
      this.reloadTable(true)
    },

    onInstitutionTypeChange() {
      this.filterStage = null
      this.filterClassTrack = null
      this.filterCollege = null
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterInstituteField = null
      this.filterInstituteEducationSystem = null
      this.filterInstituteSpecialization = null
      this.filterInstituteCurriculum = null
      this.filterInstituteSubject = null
      this.filterSubject = null
    },

    onStageChange() {
      this.filterClassTrack = null
      this.filterSubject = null
    },

    onClassTrackChange() {
      this.filterSubject = null
    },

    onCollegeChange() {
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterSubject = null
    },

    onDepartmentChange() {
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterSubject = null
    },

    onSpecializationChange() {
      this.filterSemesterSubject = null
      this.filterSubject = null
    },

    onFormStageChange() {
      if (this.isLoadingEdit) return
      this.formClassTrack = null
      this.formData.subject = null
      this.matrixRows = []
    },

    onFormClassTrackChange() {
      if (this.isLoadingEdit) return
      this.formData.subject = null
      this.matrixRows = []
    },

    onFormInstitutionTypeToggle() {
      if (this.isLoadingEdit) return
      this.formData.subject = null
      this.formData.semesterSubject = null
      this.formData.instituteSubject = null
      this.formStage = null
      this.formClassTrack = null
      this.formCollege = null
      this.formDepartment = null
      this.formSpecialization = null
      this.formInstituteField = null
      this.formInstituteEducationSystem = null
      this.formInstituteSpecialization = null
      this.formInstituteCurriculum = null
      this.matrixRows = []
    },

    resetFilters() {
      this.filterInstitutionType = null
      this.filterCollege = null
      this.filterDepartment = null
      this.filterSpecialization = null
      this.filterSemesterSubject = null
      this.filterInstituteField = null
      this.filterInstituteEducationSystem = null
      this.filterInstituteSpecialization = null
      this.filterInstituteCurriculum = null
      this.filterInstituteSubject = null
      this.filterStage = null
      this.filterClassTrack = null
      this.filterSubject = null
      this.searchQuery = ''
      this.filterResetKey += 1
      this.$nextTick(() => this.reloadTable(true))
    },

    async loadSubjects() {
      try {
        const res = await academicService.getSubjects()
        this.subjects = (res.results || res || []).map(s => ({
          id: s.id,
          name: s.name_ar || s.name_en || s.name || `مادة #${s.id}`,
        }))
      } catch (err) {
        console.error('Error loading subjects:', err)
      }
    },

    async onSubjectSelected(subjectId) {
      if (this.isLoadingEdit) return
      const seq = ++this.unitsRequestSeq
      if (!subjectId) {
        this.matrixRows = []
        this.loadingUnits = false
        return
      }
      this.loadingUnits = true
      this.matrixRows = []
      try {
        let res
        if (this.formData.institution_type === 'school') {
          const params = { school_subject: subjectId }
          if (this.formClassTrack) params.class_track = this.formClassTrack
          else if (this.formStage) params.stage = this.formStage
          res = await academicService.getSchoolUnits(params)
        } else {
          res = await academicService.getUnits({ subject_id: subjectId })
        }
        if (seq !== this.unitsRequestSeq) return
        const units = Array.isArray(res) ? res : (res?.results || res?.data || [])
        this.matrixRows = units.map(u => ({
          unit_id: u.id,
          unit_name: u.name_ar || u.name_en || u.name || `وحدة #${u.id}`,
          weights: { remember: 0, understand: 0, apply: 0, analyze: 0, evaluate: 0, create: 0 },
        }))
      } catch (err) {
        console.error('Error loading units for TOS:', err)
      } finally {
        if (seq === this.unitsRequestSeq) this.loadingUnits = false
      }
    },

    async onSemesterSubjectSelected(semSubjectId) {
      if (this.isLoadingEdit) return
      const seq = ++this.unitsRequestSeq
      if (!semSubjectId) {
        this.matrixRows = []
        this.formData.subject = null
        this.loadingUnits = false
        return
      }
      this.loadingUnits = true
      this.matrixRows = []
      try {
        const [res, semSub] = await Promise.all([
          academicService.getUnits({ semester_subject_id: semSubjectId }),
          shared.getData({ path: `api/academic/semester-subjects/${semSubjectId}/` }).catch((err) => {
            console.warn('Could not resolve semester subject FK:', err)
            return null
          }),
        ])
        if (seq !== this.unitsRequestSeq) return
        const units = Array.isArray(res) ? res : (res?.results || res?.data || [])
        this.matrixRows = units.map(u => ({
          unit_id: u.id,
          unit_name: u.name_ar || u.name_en || u.name || `وحدة #${u.id}`,
          weights: { remember: 0, understand: 0, apply: 0, analyze: 0, evaluate: 0, create: 0 },
        }))
        if (semSub && (semSub.fk_subject || semSub.fk_subject_id)) {
          this.formData.subject = semSub.fk_subject || semSub.fk_subject_id
        }
      } catch (err) {
        console.error('Error loading units for University TOS:', err)
      } finally {
        if (seq === this.unitsRequestSeq) this.loadingUnits = false
      }
    },

    async onInstituteSubjectSelected(instSubjectId) {
      if (this.isLoadingEdit) return
      const seq = ++this.unitsRequestSeq
      if (!instSubjectId) {
        this.matrixRows = []
        this.formData.subject = null
        this.formData.instituteSubject = null
        this.loadingUnits = false
        return
      }
      this.loadingUnits = true
      this.matrixRows = []
      try {
        const res = await academicService.getInstituteUnits({ subject: instSubjectId })
        if (seq !== this.unitsRequestSeq) return
        const units = Array.isArray(res) ? res : (res?.results || res?.data || [])
        this.matrixRows = units.map(u => ({
          unit_id: u.id,
          unit_name: u.name_ar || u.name_en || u.name || `الوحدة #${u.id}`,
          weights: { remember: 0, understand: 0, apply: 0, analyze: 0, evaluate: 0, create: 0 },
        }))
        this.formData.subject = instSubjectId
        this.formData.instituteSubject = instSubjectId
      } catch (err) {
        console.error('Error loading units for Institute TOS:', err)
      } finally {
        if (seq === this.unitsRequestSeq) this.loadingUnits = false
      }
    },

    openNewTOSDialog() {
      this.isEditing = false
      this.isLoadingEdit = false
      this.formData = { id: null, name: '', institution_type: 'school', subject: null, semesterSubject: null, instituteSubject: null, total_questions_count: 30, total_marks: 100.0 }
      this.formStage = null
      this.formClassTrack = null
      this.formCollege = null
      this.formDepartment = null
      this.formSpecialization = null
      this.formInstituteField = null
      this.formInstituteEducationSystem = null
      this.formInstituteSpecialization = null
      this.formInstituteCurriculum = null
      this.matrixRows = []
      this.formRenderKey += 1
      this.formDialog = true
    },

    editTOS(tos) {
      this.isEditing = true
      this.isLoadingEdit = true
      const instType = tos.institution_type || 'school'

      // Populate all parent & child values BEFORE mounting AutoLists (via formRenderKey)
      // so AutoList onMounted initializes lastSerializedParam to the final param and never emits null resets.
      this.formStage = instType === 'school' ? (tos.stage_id ?? null) : null
      this.formClassTrack = instType === 'school' ? (tos.class_track_id ?? null) : null
      this.formCollege = instType === 'university' ? (tos.college_id ?? null) : null
      this.formDepartment = instType === 'university' ? (tos.department_id ?? null) : null
      this.formSpecialization = instType === 'university' ? (tos.specialization_id ?? null) : null
      this.formInstituteField = instType === 'institute' ? (tos.institute_field_id ?? null) : null
      this.formInstituteEducationSystem = instType === 'institute' ? (tos.institute_education_system_id ?? null) : null
      this.formInstituteSpecialization = instType === 'institute' ? (tos.institute_specialization_id ?? null) : null
      this.formInstituteCurriculum = instType === 'institute' ? (tos.institute_curriculum_id ?? null) : null

      this.formData = {
        id: tos.id,
        name: tos.name,
        institution_type: instType,
        subject: instType === 'school' ? (tos.school_subject_id || tos.subject || null) : (tos.subject || null),
        semesterSubject: instType === 'university' ? (tos.semester_subject || null) : null,
        instituteSubject: instType === 'institute' ? (tos.institute_subject_id || tos.subject || null) : null,
        total_questions_count: tos.total_questions_count,
        total_marks: tos.total_marks,
      }
      this.matrixRows = (tos.matrix_data || []).map((row) => ({
        ...row,
        weights: {
          remember: 0,
          understand: 0,
          apply: 0,
          analyze: 0,
          evaluate: 0,
          create: 0,
          ...(row.weights || {}),
        },
      }))

      this.formRenderKey += 1
      this.formDialog = true
      this.$nextTick(() => {
        this.isLoadingEdit = false
      })
    },

    async saveTOS() {
      this.saving = true
      try {
        if (this.formData.institution_type === 'university' && !this.formData.subject && this.formData.semesterSubject) {
          try {
            const semSub = await shared.getData({ path: `api/academic/semester-subjects/${this.formData.semesterSubject}/` })
            if (semSub && (semSub.fk_subject || semSub.fk_subject_id)) {
              this.formData.subject = semSub.fk_subject || semSub.fk_subject_id
            }
          } catch (err) {
          console.warn('Could not resolve semester subject FK:', err)
        }
        }

        const payload = {
          name: this.formData.name,
          institution_type: this.formData.institution_type,
          subject: this.formData.subject,
          total_questions_count: Number(this.formData.total_questions_count),
          total_marks: Number(this.formData.total_marks),
          matrix_data: this.matrixRows,
        }
        if (this.formData.institution_type === 'school') {
          payload.school_subject = this.formData.subject
          if (this.formClassTrack) payload.class_track = this.formClassTrack
        }
        if (this.formData.institution_type === 'institute') {
          payload.institute_subject = this.formData.instituteSubject || this.formData.subject
        }
        if (this.isEditing && this.formData.id) {
          await examsService.updateTableOfSpecifications(this.formData.id, payload)
        } else {
          await examsService.createTableOfSpecifications(payload)
        }
        this.formDialog = false
        await this.reloadTable()
      } catch (err) {
        console.error('Error saving TOS:', err)
      } finally {
        this.saving = false
      }
    },

    confirmDeleteTOS(tos) {
      this.tosToDelete = tos
      this.deleteDialog = true
    },

    async executeDeleteTOS() {
      if (!this.tosToDelete) return
      try {
        await examsService.deleteTableOfSpecifications(this.tosToDelete.id)
        this.deleteDialog = false
        this.tosToDelete = null
        await this.reloadTable()
      } catch (err) {
        console.error('Error deleting TOS:', err)
      }
    },

    async viewBlueprint(tos) {
      try {
        const res = await examsService.getTOSBlueprint(tos.id)
        this.selectedBlueprint = res
        this.blueprintDialog = true
      } catch (err) {
        console.error('Error fetching TOS blueprint:', err)
      }
    },
  },

  mounted() {
    // custom-data-table automatically triggers initial getData() on mount
    this.loadSubjects()
  },
}
</script>

<style scoped>
.main-card {
  background: rgb(var(--v-theme-surface)) !important;
  border-color: rgba(var(--v-border-color), 0.12) !important;
}

.tos-data-table :deep(th), .tos-data-table :deep(td) { padding-inline: 10px !important; }
.tos-dialog-body { padding: 4px 6px; }
.tos-sector-toggle { border-color: rgba(var(--v-border-color), 0.22) !important; }
.tos-fieldset { border-color: rgba(var(--v-border-color), 0.2) !important; background: rgb(var(--v-theme-surface)); }
.tos-fieldset legend { font-size: 0.82rem; font-weight: 600; color: rgba(var(--v-theme-on-surface), 0.72); }
.tos-form-grid :deep(> .v-col) { padding-top: 4px !important; padding-bottom: 4px !important; }
.tos-form-grid :deep(.v-input__details) { min-height: 0 !important; padding-top: 2px !important; }
.tos-form-grid :deep(.v-input__details:not(:has(.v-messages__message))) { display: none !important; }
.tos-matrix-cdt :deep(.custom-data-table-toolbar) { padding: 6px 12px !important; min-height: 36px; }
.tos-matrix-cdt :deep(th), .tos-matrix-cdt :deep(td) { padding: 4px 6px !important; }
.tos-cell-input { max-width: 74px; margin-inline: auto; }
.tos-cell-input :deep(input) { text-align: center; font-weight: 600; padding-inline: 4px !important; }
</style>
