# دليل السكربتات المساعدة والتأسيس (Backend Utility Scripts)

يحتوي هذا المجلد على كافة سكربتات التهيئة الأولية وبذر البيانات والصيانة والاختبار، منظمة بحسب وظيفتها ليبقى جذر المشروع نظيفاً ومهنياً.

---

## هيكلية المجلد:

### 1. `seeds/` (سكربتات بذر البيانات الأولية)
- `seed_students.py`: بذر طلاب تجريبيين مع أرقام الجلوس وربطهم بالاختبارات.
- `seed_institutes_data.py`: بذر بيانات المعاهد والتعليم الفني والتدريب المهني.
- `seed_higher_education_orgs.py`: بذر مؤسسات وكليات وتخصصات التعليم العالي.
- `seed_study_systems.py`: بذر أنظمة التعليم والترميز.
- `seed_yemen_educational_hierarchy.py`: بذر الهيكلية التعليمية اليمنية (المراحل، الصفوف، المسارات، المواد).

### 2. `setup/` (سكربتات تسجيل وتهيئة الشاشات)
- **`sync_all_screens.py`** *(الأمر الموحد الشامل — يستدعي `python3 backend/manage.py sync_all_screens`)*:
  المصدر الوحيد لتسجيل وتحديث وترتيب كافة شاشات المنصة (المدارس، الجامعات، المعاهد، الاختبارات والطباعة، التصحيح الآلي OMR، مسارات الاعتماد، التقارير، ومزامنة بوابة الكنترول) وتنظيف الشاشات الملغاة وإزالة أي تكرارات تلقائياً.
- `organize_frontend_academic_screens.py`: أداة توليد/تنظيم ملفات شاشات الواجهة الأمامية.
- `create_grade9_sanaa_history_exam.py` & `seed_history_submissions.py`: سكربتات بذر اختبار تجريبي.

### 3. `maintenance/` (سكربتات الصيانة والترحيل)
- `fix_schema.py`: تصحيحات على بنية ومخطط الجداول.
- `delete_migrations.py`: تنظيف ملفات الهجرة أثناء إعادة البناء.
- `reset_db_sequences.py`: إعادة ضبط وتصفير تسلسل مفاتيح الجداول (Sequences).
- `backup_data.py`: عمل نسخة احتياطية من البيانات.
- `migrate_schools_and_universities.py`: ترحيل ومطابقة بيانات المدارس والجامعات.
- `folders_commit.py` & `allow_folders.txt`: أدوات تثبيت وتنظيم المجلدات.

### 4. `tests/` (سكربتات الاختبار والفحص)
- `test_multipage_and_control.py`: فحص التصحيح الجماعي المتعدد (PDF/ADF) وسجل الكنترول.
- `test_omr_grading.py`: فحص واختبار دقة محرك قراءة الفقاعات وتصحيحها.
- `verify_exam_dispatch_pipeline.py`: اختبار تدفق إرسال وتوزيع الاختبارات.

---

## كيفية تشغيل أي سكربت:
من داخل مجلد `backend/`:
```bash
# مثال لتشغيل سكربت بذر الطلاب:
PYTHONPATH=. python scripts/seeds/seed_students.py

# مثال لتشغيل سكربت اختبار التصحيح:
PYTHONPATH=. python scripts/tests/test_omr_grading.py
```
