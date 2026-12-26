# أوامر توليد بيانات الاختبار (المدارس، المراكز، الطلاب)

> **ضمان الأمان:** أوامر توليد الطلاب (`seed_grade9_students` و`seed_grade12_students`) **لا تحذف أي سجل إطلاقاً** (لا يوجد بها أي `delete()`). وهي **تراكمية ومتكررة بأمان (Idempotent)**:
> - تحتفظ بكل الطلاب السابقين وبنفس `academic_number` و`seat_number` و`exam_center` و`StudentExamRegistration`.
> - تُضيف فقط الأرقام الناقصة إذا رفعت `--count` (مثلاً من `3200` إلى `5000`).
> - لا تعدّل أسماء الطلاب الحاليين إلا عند تمرير `--refresh-names` صراحةً.

---

## 1. مسار بيئة Python المعتمدة (Linux)
```bash
/home/mahdi/miniconda3/envs/bigmodels/bin/python
```
*(إذا كنت داخل بيئة `bigmodels` مفعّلة أو على جهاز ويندوز مفعّلة فيه البيئة، استخدم `python` مباشرةً.)*

---

## 2. تهيئة الهيكل الأساسي أولاً (المدارس، المراكز، المواد)
يُشغَّل مرة واحدة على أي قاعدة بيانات جديدة قبل توليد الطلاب:
```bash
/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py seed_hierarchy_from_json
```

---

## 3. توليد / توسيع طلاب الصف التاسع (`stage=2` إعدادي، `class_track=9`، `8` مواد)

### معاينة آمنة بدون كتابة (Dry-Run)
```bash
/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py seed_grade9_students --count 5000 --dry-run
```

### التشغيل الفعلي (`3,200` طالب — الحالة الحالية)
```bash
/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py seed_grade9_students --count 3200
```

### التوسعة إلى `5,000` طالب (يضيف فقط `1,800` جديد دون حذف السابقين)
```bash
/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py seed_grade9_students --count 5000
```

### تحديث أسماء الطلاب القدامى فقط إلى أسماء فريدة (دون المساس بالمقاعد أو المراكز)
```bash
/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py seed_grade9_students --count 3200 --refresh-names
```

---

## 4. توليد / توسيع طلاب الثالث الثانوي - علمي (`stage=3` ثانوي، `class_track=13`، `7` مواد)

### معاينة آمنة بدون كتابة (Dry-Run)
```bash
/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py seed_grade12_students --count 5000 --dry-run
```

### التشغيل الفعلي (`3,200` طالب — الحالة الحالية)
```bash
/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py seed_grade12_students --count 3200
```

### التوسعة إلى `5,000` طالب (يضيف فقط `1,800` جديد دون حذف السابقين)
```bash
/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py seed_grade12_students --count 5000
```

### تحديث الأسماء فقط (عند الحاجة)
```bash
/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py seed_grade12_students --count 3200 --refresh-names
```

---

## 5. نطاقات الأرقام المنفصلة (صفر تصادم بين الصفين)

| البند | الصف التاسع (`g9`) | الثالث الثانوي علمي (`g12`) |
| :--- | :--- | :--- |
| المرحلة / المسار | `stage=2` (إعدادي)، `track=9` | `stage=3` (ثانوي)، `track=13` |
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

## 6. أمر التحقق السريع من عدم وجود أي تكرار في قاعدة البيانات
```bash
PYTHONPATH=backend DJANGO_SETTINGS_MODULE=config.settings /home/mahdi/miniconda3/envs/bigmodels/bin/python -c "
import django; django.setup()
from django.db.models import Count
from academic.models import Student, Guardian, StudentSeatAssignment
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

## 7. الملفات المرجعية
- محرّك التوليد الموحّد: [student_seed_service.py](file:///home/mahdi/Desktop/m/NewQuestionBankV4/NewQuestionBank/backend/academic/services/schools/student_seed_service.py)
- مولّد الأسماء الفريدة: [grade9_seed_constants.py](file:///home/mahdi/Desktop/m/NewQuestionBankV4/NewQuestionBank/backend/academic/services/schools/grade9_seed_constants.py)
- أمر الصف التاسع: [seed_grade9_students.py](file:///home/mahdi/Desktop/m/NewQuestionBankV4/NewQuestionBank/backend/academic/management/commands/seed_grade9_students.py)
- أمر الثالث الثانوي: [seed_grade12_students.py](file:///home/mahdi/Desktop/m/NewQuestionBankV4/NewQuestionBank/backend/academic/management/commands/seed_grade12_students.py)
