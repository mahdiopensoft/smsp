# دليل أوامر تهيئة وتوليد بيانات الاختبار بالترتيب الصحيح (SMSP)

> **ضمان الأمان:** جميع أوامر التهيئة وتوليد الطلاب (`sync_all_screens`, `seed_hierarchy_from_json`, `seed_full_academic_and_students`, `seed_grade9_students`, `seed_grade12_students`) **تراكمية وقابلة لإعادة التشغيل بأمان (Idempotent)** ولا تحذف أي سجل قائم:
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

## 2. التسلسل الإلزامي للتهيئة (نفّذ بالترتيب من 1 إلى 5)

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

*(هذا الأمر يُنشئ كامل التهيئة الأكاديمية + 60 طالباً مبدئياً موزّعين بين الصف التاسع والثالث الثانوي. إذا أردت تشغيل التهيئة الأكاديمية فقط بدون طلاب مبدئيين، يمكنك تنفيذ:)*
```powershell
python manage.py shell -c "from academic.services.schools.full_seed_service import seed_academic_setup; seed_academic_setup(); print('ACADEMIC_SETUP_OK')"
```

---

## 3. الخطوة (5): توليد / توسيع طلاب الصف التاسع (`stage=2` إعدادي، `8` مواد)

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

## 4. الخطوة (6): توليد / توسيع طلاب الثالث الثانوي - علمي (`stage=3` ثانوي، `7` مواد)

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

## 5. اختصار النسخ واللصق السريع (إعداد كامل من الصفر في Windows PowerShell)

```powershell
# من داخل مجلد backend بعد تفعيل البيئة الافتراضية
python manage.py migrate
python manage.py sync_all_screens
python manage.py seed_hierarchy_from_json
python manage.py seed_full_academic_and_students --with-hierarchy
python manage.py seed_grade9_students --count 3200
python manage.py seed_grade12_students --count 3200
```

---

## 6. نطاقات الأرقام المنفصلة (صفر تصادم بين الصفين)

| البند | الصف التاسع (`g9`) | الثالث الثانوي علمي (`g12`) |
| :--- | :--- | :--- |
| المرحلة / المسار | `stage=2` (إعدادي)، `level.order=9` | `stage=3` (ثانوي)، `level.order=12` |
| بادئة `student_id` | `G9-1446-XXXX` | `G12-1446-XXXX` |
| الرقم الأكاديمي | `14460001+` | `1446120001+` |
| رقم الجلوس | `900001+` | `1200001+` |
| الرقم السري | `500001+` | `700001+` |
| هوية ولي الأمر | `9901XXXXXX` | `9912XXXXXX` |
| رمز `PSN` | `PSN-1446-XXXXX` | `PSN12-1446-XXXXX` |
| سنة الميلاد | `2010` / `2011` | `2007` / `2008` |
| سعة الأسماء الفريدة | `1,113,600` طالب لكل جنس (`offset=0`) | `1,113,600` طالب لكل جنس (`offset=10000`) |
| عدد المواد المرتبطة | `8` مواد | `7` مواد |
| صورة الطالب الافتراضية | `media/students/photos/student_default.png` | `media/students/photos/student_default.png` |

---

## 7. أمر التحقق السريع من سلامة البيانات وعدم وجود تكرار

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

## 8. حل المشاكل الشائعة بسرعة

| الخطأ | السبب | الحل |
| :--- | :--- | :--- |
| `KeyError: ('academic', 'examcenter')` أثناء `migrate` | دمج مجلد `backend/migrations` فوق ملفات هجرة محلية قديمة (`0002_initial` / `merge`) | احذف `backend/migrations` بالكامل وانسخ النسخة السليمة مكانه، ثم صفّر القاعدة وشغّل `migrate` |
| `CommandError: Grade 9 SchoolClassTrack not found.` | تشغيل `seed_grade9_students` قبل إنشاء الصفوف ومسارات الصفوف | نفّذ الخطوة (4): `python manage.py seed_full_academic_and_students --with-hierarchy` أولاً |
| `No schools found. Run seed_hierarchy_from_json first.` | عدم تحميل الهيكلية والمدارس والمراكز | نفّذ الخطوة (3): `python manage.py seed_hierarchy_from_json` أولاً |
| `unrecognized arguments: ...--with-hierarchy` | نسيان المسافة بين اسم الأمر و`--with-hierarchy` | اكتب مسافة واضحة: `python manage.py seed_full_academic_and_students --with-hierarchy` |

---

## 9. الملفات المرجعية
- تهيئة الشاشات: `backend/academic/management/commands/sync_all_screens.py`
- تحميل الهيكلية JSON: `backend/academic/management/commands/seed_hierarchy_from_json.py`
- التهيئة الأكاديمية الكاملة: `backend/academic/management/commands/seed_full_academic_and_students.py` و `backend/academic/services/schools/full_seed_service.py`
- محرّك توليد الطلاب الموحّد: `backend/academic/services/schools/student_seed_service.py`
- مولّد الأسماء الفريدة: `backend/academic/services/schools/grade9_seed_constants.py`
- أمر الصف التاسع: `backend/academic/management/commands/seed_grade9_students.py`
- أمر الثالث الثانوي: `backend/academic/management/commands/seed_grade12_students.py`
