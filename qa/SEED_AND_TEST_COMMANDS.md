# دليل أوامر تهيئة وتوليد بيانات الاختبار بالترتيب الصحيح (SMSP)

> **ضمان الأمان:** جميع أوامر التهيئة وتوليد الطلاب (`bootstrap_smsp`, `sync_all_screens`, `seed_hierarchy_from_json`, `seed_full_academic_and_students`, `seed_official_grade9_curriculum`, `seed_grade9_students`, `seed_grade12_students`) **تراكمية وقابلة لإعادة التشغيل بأمان (Idempotent)** ولا تحذف أي سجل قائم:
> - تحتفظ بكل الطلاب السابقين وبنفس `academic_number` و`seat_number` و`exam_center` و`StudentExamRegistration`.
> - تُضيف فقط الأرقام الناقصة إذا رفعت `--count` (مثلاً من `3200` إلى `5000`).
> - لا تعدّل أسماء الطلاب الحاليين إلا عند تمرير `--refresh-names` صراحةً.

---

## 0. ملاحظة مهمة قبل التشغيل على جهاز جديد (أو بعد نسخ المشروع)

1. **لا تدمج مجلد `backend/migrations` فوق مجلد قديم:**
   عند نسخ المشروع لجهاز آخر، **احذف** مجلد `backend/migrations` القديم بالكامل في الجهاز المستقبِل أولاً ثم انسخ المجلد الجديد مكانه، لتجنّب تضارب ملفات الهجرة (مثل `0002_initial` أو `KeyError: ('academic', 'examcenter')`).
2. **اختر أمر Python حسب نظام التشغيل:**
   - **Windows (داخل `backend` مع تفعيل `work_core_venv`):** استخدم `python manage.py ...` (أو `py manage.py ...`).
   - **Linux (من جذر المشروع):** استخدم `/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py ...`.

*(جميع الأوامر التالية مكتوبة بصيغة `python manage.py ...` من داخل مجلد `backend/` لتعمل مباشرة على Windows وLinux بعد تفعيل البيئة).*

---

## 1. (اختياري) تصفير قاعدة البيانات بالكامل لبيئة تجريبية جديدة فقط

> ⚠️ **تحذير:** نفّذ هذا الأمر **فقط** إذا كانت قاعدة البيانات تجريبية وتريد البدء من الصفر تماماً.

**Windows (PowerShell) / Linux:**
```powershell
python manage.py shell -c "from django.db import connection; cur = connection.cursor(); cur.execute('DROP SCHEMA public CASCADE; CREATE SCHEMA public;'); print('DB_RESET_OK')"
```

---

## 2. التشغيل السريع الموحّد (الأمر الجامع الموصى به)

بدلاً من تشغيل الأوامر يدوياً واحداً تلو الآخر، يمكنك بعد `migrate` استخدام الأمر الجامع **`bootstrap_smsp`** الذي ينفّذ كل المراحل بالترتيب الاعتمادي الصحيح تلقائياً:

```powershell
# 1. تطبيق الهجرات أولاً
python manage.py migrate

# 2. معاينة الترتيب بدون كتابة (Dry-Run)
python manage.py bootstrap_smsp --with-official-curriculum --g9-count 3200 --g12-count 3200 --dry-run

# 3. التشغيل القياسي السريع (الشاشات + الهيكلية + البنية الأكاديمية + 30 طالب تاسع + 30 ثالث ثانوي)
python manage.py bootstrap_smsp

# 4. التشغيل المتوسط مع المنهج الرسمي للصف التاسع و 3200 طالب لكل صف
python manage.py bootstrap_smsp --with-official-curriculum --g9-count 3200 --g12-count 3200

# 5. التشغيل الوطني الشامل (جميع 22 محافظة و 349 مديرية في اليمن + ~800 مركز امتحاني + 250,000 تاسع + 250,000 ثالث ثانوي = 500,000 طالب)
python manage.py bootstrap_smsp --with-national-centers --centers-per-directorate 2 --with-official-curriculum --g9-count 250000 --g12-count 250000
```

> **ملاحظة للأداء الوطني (500,000 طالب):**
> - يفعّل `bootstrap_smsp` تلقائياً `seed_yemen_national_centers` عند تمرير عدد طلاب `>= 10,000`.
> - يعمل التوليد بدفعات متدفّقة عبر **`PostgreSQL COPY FROM STDIN`** (بـ `10,000` طالب لكل دفعة) بذاكرة أقل من `120 MB` وسرعة عالية مع عرض التقدم اللحظي والوقت المتبقي، وهو **قابل للاستكمال التلقائي** إذا أوقفت الأمر وأعدت تشغيله.

---

### الخطوة (3ب — للتوسعة الوطنية على كل محافظات اليمن): توليد المكاتب والمدارس والمراكز لجميع الـ 22 محافظة و349 مديرية
```powershell
# معاينة آمنة بدون كتابة (Dry-Run)
python manage.py seed_yemen_national_centers --centers-per-directorate 2 --dry-run

# التشغيل الفعلي (~790 مركز امتحاني و ~1,600 مدرسة عبر كل 22 محافظة و 349 مديرية في اليمن)
python manage.py seed_yemen_national_centers --centers-per-directorate 2

# أو بكثافة أعلى (3 مراكز لكل مديرية ← ~1,140 مركز امتحاني و ~2,280 مدرسة)
python manage.py seed_yemen_national_centers --centers-per-directorate 3
```

### تشغيل التوليد الوطني للطلاب خطوة بخطوة (250,000 تاسع + 250,000 ثالث ثانوي)
```powershell
# 1. توسيع المراكز والمدارس لجميع محافظات اليمن الـ 22
python manage.py seed_yemen_national_centers --centers-per-directorate 2

# 2. توليد 250,000 طالب صف تاسع (بـ COPY السريع، ~10,000 طالب/دفعة)
python manage.py seed_grade9_students --count 250000 --chunk-size 10000

# 3. توليد 250,000 طالب ثالث ثانوي علمي (بـ COPY السريع، ~10,000 طالب/دفعة)
python manage.py seed_grade12_students --count 250000 --chunk-size 10000
```

*(كما يمكنك تشغيل نفس خط التأسيس مع إعادة ضبط تسلسل PostgreSQL تلقائياً عبر: `python scripts/manage_scripts.py bootstrap --with-official-curriculum --g9-count 3200 --g12-count 3200`)*

---

## 3. التسلسل اليدوي خطوة بخطوة (عند الحاجة لتشغيل مرحلة واحدة فقط)

### الخطوة (1): تطبيق الهجرات وبناء الجداول
```powershell
python manage.py migrate
```

### الخطوة (2): مزامنة الشاشات والصلاحيات وإعدادات المزامنة
```powershell
python manage.py sync_all_screens
```

### الخطوة (3): تحميل الهيكل الجغرافي والمؤسسي والأعوام والمراكز
يحمّل: الأعوام الدراسية، الدولة، المحافظات، المديريات، العزل، الهيكلية والمدارس، المراكز الامتحانية:
```powershell
python manage.py seed_hierarchy_from_json
```

### الخطوة (4): تهيئة البنية الأكاديمية والمناهج والدرجات واللجان والجداول
> ⚠️ **مهم جداً:** يجب تنفيذ هذه الخطوة **قبل** `seed_grade9_students` أو `seed_grade12_students` لأنها تنشئ الصفوف (`G09..G12`)، المسارات، مسارات الصفوف (`SchoolClassTrack`)، المواد، الوحدات، الدروس، أنظمة الدرجات، الفترات الامتحانية، اللجان، وجداول الامتحانات.

```powershell
python manage.py seed_full_academic_and_students --with-hierarchy
```

*(لتشغيل التهيئة الأكاديمية فقط بدون إنشاء الطلاب المبدئيين، مرّر `--academic-only`:)*
```powershell
python manage.py seed_full_academic_and_students --with-hierarchy --academic-only
```

### الخطوة (4ب — اختيارية): بذر المنهج الرسمي وبنك أسئلة الصف التاسع من ملفات JSON المحلية
```powershell
python manage.py seed_official_grade9_curriculum
```

---

## 4. الخطوة (5): توليد / توسيع طلاب الصف التاسع (`stage=2` إعدادي، `8` مواد)

### معاينة آمنة بدون كتابة (Dry-Run)
```powershell
python manage.py seed_grade9_students --count 5000 --dry-run
```

### التشغيل الفعلي (`3,200` طالب)
```powershell
python manage.py seed_grade9_students --count 3200
```

### التوسعة إلى `5,000` طالب (يضيف فقط الفارق دون حذف السابقين)
```powershell
python manage.py seed_grade9_students --count 5000
```

### تحديث أسماء الطلاب القدامى فقط إلى أسماء فريدة (دون المساس بالمقاعد أو المراكز)
```powershell
python manage.py seed_grade9_students --count 3200 --refresh-names
```

---

## 5. الخطوة (6): توليد / توسيع طلاب الثالث الثانوي - علمي (`stage=3` ثانوي، `7` مواد)

### معاينة آمنة بدون كتابة (Dry-Run)
```powershell
python manage.py seed_grade12_students --count 5000 --dry-run
```

### التشغيل الفعلي (`3,200` طالب)
```powershell
python manage.py seed_grade12_students --count 3200
```

### التوسعة إلى `5,000` طالب (يضيف فقط الفارق دون حذف السابقين)
```powershell
python manage.py seed_grade12_students --count 5000
```

### تحديث الأسماء فقط (عند الحاجة)
```powershell
python manage.py seed_grade12_students --count 3200 --refresh-names
```

---

## 6. اختصار النسخ واللصق السريع (إعداد كامل من الصفر في Windows PowerShell)

```powershell
# من داخل مجلد backend بعد تفعيل البيئة الافتراضية
python manage.py migrate
python manage.py bootstrap_smsp --with-official-curriculum --g9-count 3200 --g12-count 3200
```

---

## 7. خريطة أوامر `academic/management/commands/` وخدمات البذر

| الترتيب | الأمر | الوظيفة | الاعتمادية |
| :---: | :--- | :--- | :--- |
| **جامع** | `bootstrap_smsp` | يشغّل المراحل (1 -> 5) تلقائياً بالترتيب الصحيح | بعد `migrate` |
| **1** | `sync_all_screens` | مزامنة جميع الشاشات والصلاحيات (يستدعي `setup_control_gate_sync`) | بعد `migrate` |
| **1ب** | `setup_control_gate_sync` | تسجيل مصانع مزامنة نظام الكنترول | يُستدعى تلقائياً من (1) |
| **2** | `seed_hierarchy_from_json` | الأعوام، الهيكل الجغرافي، المدارس، المراكز الامتحانية المبدئية | بعد (1) |
| **2ب** | `seed_yemen_national_centers` | توسيع المكاتب (22 محافظة / 349 مديرية) والمدارس (~1,600+) والمراكز الامتحانية (~790–1,140+) في كل اليمن | بعد (2) |
| **3** | `seed_full_academic_and_students` | الصفوف، المسارات، المواد، الدرجات، الفترات، اللجان، الجداول (+ `--academic-only`) | بعد (2) |
| **4** | `seed_official_grade9_curriculum` | وحدات ودروس ومخرجات وبنك أسئلة الصف التاسع الرسمي | بعد (3) |
| **5أ** | `seed_grade9_students` | توليد/توسعة طلاب الصف التاسع (`G9-`) | بعد (3) |
| **5ب** | `seed_grade12_students` | توليد/توسعة طلاب الثالث الثانوي علمي (`G12-`) | بعد (3) |
| **صيانة** | `reset_smsp_data` | تصفير بيانات النظام وسجلات المزامنة لإعادة المزامنة من جديد | اختياري (للبيئات التجريبية) |

---

## 8. نطاقات الأرقام المنفصلة (صفر تصادم بين الصفين)

| البند | الصف التاسع (`g9`) | الثالث الثانوي علمي (`g12`) |
| :--- | :--- | :--- |
| المرحلة / المسار | `stage=2` (إعدادي)، `level.order=9` | `stage=3` (ثانوي)، `level.order=12` |
| بادئة `student_id` | `G9-1447-0001..250000` | `G12-1447-0001..250000` |
| الرقم الأكاديمي | `14470001+` (سعة 1,000,000+) | `1447120001+` (سعة 1,000,000+) |
| رقم الجلوس | `900001..1199999` ثم `3000001+` | `1200001..2200000+` |
| الرقم السري | `500001..700000` ثم `2500001+` | `700001..900000` ثم `4500001+` |
| هوية ولي الأمر | `9901000001..9901999999` | `9912000001..9912999999` |
| هاتف ولي الأمر / الطالب | `773xxxxxx` / `733xxxxxx` | `776xxxxxx` / `736xxxxxx` |
| رمز `PSN` | `PSN-1447-00001+` | `PSN12-1447-00001+` |
| سنة الميلاد | `2010` / `2011` | `2007` / `2008` |
| سعة الأسماء الفريدة | **50,560,000** اسم رباعي/جنس (`offset=0`) | **50,560,000** اسم رباعي/جنس (`offset=300000`) |
| عدد المواد المرتبطة | `7` مواد (`G09_GEN`) | `8` مواد (`G12_SCI`) |
| صورة الطالب الافتراضية | `media/students/photos/student_default.png` | `media/students/photos/student_default.png` |

---

## 9. أمر التحقق السريع من سلامة البيانات وعدم وجود تكرار

### Windows (PowerShell — من داخل `backend/`)
```powershell
@'
from django.db.models import Count
from academic.models import Student, StudentSeatAssignment
g9 = Student.objects.filter(student_id__startswith='G9-', is_deleted=False)
g12 = Student.objects.filter(student_id__startswith='G12-', is_deleted=False)
g9n, g12n = set(g9.values_list('name_ar', flat=True)), set(g12.values_list('name_ar', flat=True))
print('Total active:', Student.objects.filter(is_deleted=False).count())
print('G9:', g9.count(), 'unique_names:', len(g9n))
print('G12:', g12.count(), 'unique_names:', len(g12n))
print('Cross-grade overlap:', len(g9n & g12n))
print('Dup seats:', StudentSeatAssignment.objects.filter(is_deleted=False).values('seat_number').annotate(c=Count('id')).filter(c__gt=1).count())
'@ | python manage.py shell
```

### Linux (Bash — من جذر المشروع)
```bash
PYTHONPATH=backend DJANGO_SETTINGS_MODULE=config.settings /home/mahdi/miniconda3/envs/bigmodels/bin/python -c "
import django; django.setup()
from django.db.models import Count
from academic.models import Student, StudentSeatAssignment
g9 = Student.objects.filter(student_id__startswith='G9-', is_deleted=False)
g12 = Student.objects.filter(student_id__startswith='G12-', is_deleted=False)
g9n, g12n = set(g9.values_list('name_ar', flat=True)), set(g12.values_list('name_ar', flat=True))
print('Total active:', Student.objects.filter(is_deleted=False).count())
print('G9:', g9.count(), 'unique_names:', len(g9n))
print('G12:', g12.count(), 'unique_names:', len(g12n))
print('Cross-grade overlap:', len(g9n & g12n))
print('Dup seats:', StudentSeatAssignment.objects.filter(is_deleted=False).values('seat_number').annotate(c=Count('id')).filter(c__gt=1).count())
"
```

---

## 10. حل المشاكل الشائعة بسرعة

| الخطأ | السبب | الحل |
| :--- | :--- | :--- |
| `KeyError: ('academic', 'examcenter')` أثناء `migrate` | دمج مجلد `backend/migrations` فوق ملفات هجرة محلية قديمة (`0002_initial` / `merge`) | احذف `backend/migrations` بالكامل وانسخ النسخة السليمة مكانه، ثم صفّر القاعدة وشغّل `migrate` |
| `CommandError: Grade 9 SchoolClassTrack not found.` | تشغيل `seed_grade9_students` قبل إنشاء الصفوف ومسارات الصفوف | نفّذ الخطوة (4): `python manage.py seed_full_academic_and_students --with-hierarchy` أولاً |
| `No schools found. Run seed_hierarchy_from_json first.` | عدم تحميل الهيكلية والمدارس والمراكز | نفّذ الخطوة (3): `python manage.py seed_hierarchy_from_json` أولاً |
| `unrecognized arguments: ...--with-hierarchy` | نسيان المسافة بين اسم الأمر و`--with-hierarchy` | اكتب مسافة واضحة: `python manage.py seed_full_academic_and_students --with-hierarchy` |

---

## 11. الملفات المرجعية
- الأمر الجامع الموحّد: `backend/academic/management/commands/bootstrap_smsp.py`
- تهيئة الشاشات: `backend/academic/management/commands/sync_all_screens.py` و `backend/academic/management/commands/setup_control_gate_sync.py`
- تحميل الهيكلية JSON: `backend/academic/management/commands/seed_hierarchy_from_json.py`
- التهيئة الأكاديمية الكاملة: `backend/academic/management/commands/seed_full_academic_and_students.py`
- المنهج الرسمي للصف التاسع: `backend/academic/management/commands/seed_official_grade9_curriculum.py`
- حزمة خدمات البذر المفصولة (`backend/academic/services/seeding/`):
  - `full_seed_service.py` — التهيئة الأكاديمية الكاملة والدرجات واللجان والجداول
  - `curriculum_seed_service.py` — الصفوف والمسارات والمواد والوحدات والدروس
  - `student_seed_service.py` — محرّك توليد الطلاب الموحّد (`G9` و`G12`)
  - `grade9_seed_constants.py` — ثوابت المدارس ومولّد الأسماء الفريدة
- أمر الصف التاسع: `backend/academic/management/commands/seed_grade9_students.py`
- أمر الثالث الثانوي: `backend/academic/management/commands/seed_grade12_students.py`
- تصفير البيانات: `backend/academic/management/commands/reset_smsp_data.py`
- مشغّل السكربتات الموحّد: `backend/scripts/manage_scripts.py`
