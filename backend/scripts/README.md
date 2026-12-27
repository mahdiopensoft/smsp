# دليل السكربتات الموحّد (Backend Utility Scripts)

تُدار جميع سكربتات التأسيس والصيانة والبذر والتحقق من نقطة دخول واحدة مرتّبة حسب الاعتمادية: **`manage_scripts.py`**.

---

## تسلسل المراحل والاعتمادية

```text
backend/scripts/
├── manage_scripts.py         # نقطة التشغيل الموحدة لجميع المراحل بالترتيب
├── run_omr_production.sh     # تشغيل خدمة OMR للإنتاج
├── data/                     # بيانات جغرافية مرجعية (الدول، المحافظات، المديريات)
├── fixtures/                 # ملفات JSON للهيكلية الأساسية (تُقرأ من seed_hierarchy_from_json)
├── maintenance/              # المرحلة 1: صيانة قاعدة البيانات والنسخ الاحتياطي
│   ├── backup_data.py        # تصدير النسخ الاحتياطية (يعتمد عليه restore_default_db.py)
│   ├── restore_default_db.py # استعادة البيانات الافتراضية بالترتيب الاعتمادي
│   └── reset_db_sequences.py # إعادة ضبط تسلسل مفاتيح PostgreSQL
├── seeds/                    # المرحلة 2: البذر التكميلي المرتب حسب الاعتمادية
│   ├── seed_study_systems.py                 # 1. أنظمة الدراسة
│   ├── seed_higher_education_orgs.py         # 2. مؤسسات التعليم العالي
│   ├── seed_institutes_data.py               # 3. بيانات المعاهد
│   ├── seed_chemistry_bank_questions.py      # 4. بنك أسئلة الكيمياء
│   ├── create_grade9_sanaa_history_exam.py   # 5. إنشاء اختبار التاريخ التجريبي
│   └── seed_history_submissions.py           # 6. تسليمات الطلاب (يعتمد على الخطوة 5)
└── verification/             # المرحلة 3: اختبارات الفحص والتحقق
    ├── test_omr_grading.py
    ├── test_multipage_and_control.py
    └── verify_exam_dispatch_pipeline.py
```

---

## أوامر التشغيل الموحدة (من داخل `backend/`)

```powershell
# عرض جميع المراحل والاعتماديات
python scripts/manage_scripts.py list

# 1. التأسيس الرسمي الكامل (migrate -> bootstrap_smsp -> reset-seq)
python scripts/manage_scripts.py bootstrap
# أو مع المنهج الرسمي وعدد طلاب محدد:
python scripts/manage_scripts.py bootstrap --with-official-curriculum --g9-count 3200 --g12-count 3200

# 2. البذر التكميلي (أنظمة الدراسة -> الجامعات -> المعاهد -> أسئلة الكيمياء)
python scripts/manage_scripts.py seed-extra

# 3. إنشاء اختبار التاريخ التجريبي وتسليماته
python scripts/manage_scripts.py demo-exam

# 4. الصيانة (backup | restore | reset-seq)
python scripts/manage_scripts.py maintain reset-seq
python scripts/manage_scripts.py maintain backup
python scripts/manage_scripts.py maintain restore

# 5. تشغيل فحوصات التحقق (OMR وخط توزيع الاختبارات)
python scripts/manage_scripts.py verify

# معاينة أي مرحلة بدون تنفيذ فعلي
python scripts/manage_scripts.py --dry-run bootstrap
```
