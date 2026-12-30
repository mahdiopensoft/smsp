<div dir="rtl">

# دليل أوامر تهيئة وتجهيز النظام (SMSP)

> جميع أوامر التهيئة (`bootstrap_smsp`, `sync_all_screens`, `seed_*`) **آمنة لإعادة التشغيل (Idempotent)** ولا تحذف أي بيانات قائمة.
> نفّذ جميع الأوامر التالية من داخل مجلد **`backend/`** بعد تفعيل البيئة الافتراضية.

---

## المسار السريع بالترتيب (موصى به)

### 1. تطبيق الهجرات وبناء الجداول

<div dir="ltr">

```powershell
python manage.py migrate
python manage.py migrate --database=screen
python manage.py migrate --database=log
```

</div>

### 2. إنشاء حساب المدير (لبيئة جديدة أو بعد تصفير القاعدة)

<div dir="ltr">

```powershell
python manage.py createsuperuser
```

</div>

### 3. تهيئة الأنظمة والشاشات والبيانات بأمر واحد (`bootstrap_smsp`)
اختر الحجم المناسب لبيئتك:

<div dir="ltr">

```powershell
# أ) تشغيل سريع (الأنظمة + الشاشات + الهيكلية + البنية الأكاديمية + 30 طالب تاسع + 30 ثالث ثانوي)
python manage.py bootstrap_smsp

# ب) تشغيل متوسط (مع المنهج الرسمي للصف التاسع و 3,200 طالب لكل صف)
python manage.py bootstrap_smsp --with-official-curriculum --g9-count 3200 --g12-count 3200

# ج) تشغيل وطني شامل (22 محافظة + 349 مديرية + ~800 مركز + 250,000 تاسع + 250,000 ثالث ثانوي)
python manage.py bootstrap_smsp --with-national-centers --centers-per-directorate 2 --with-official-curriculum --g9-count 250000 --g12-count 250000
```

</div>

*(للمعاينة الآمنة بدون كتابة في قاعدة البيانات، أضف `--dry-run` في نهاية الأمر).*

### 4. تشغيل النظام

<div dir="ltr">

```powershell
# الباكند (من داخل backend/)
python manage.py runserver 0.0.0.0:5001 --noreload

# عامل Celery للطباعة والتصحيح (في طرفية ثانية داخل backend/)
python -m celery -A config worker -Q smsp-001.printing,smsp-001.grading --pool=threads --concurrency=2 -l info

# الفرونتند (في طرفية ثالثة داخل frontend/)
npm run dev
```

</div>

---

## التشغيل اليدوي خطوة بخطوة (عند الحاجة لمرحلة واحدة فقط)

<div dir="ltr">

```powershell
# 1) تحميل ملفات JSON للأنظمة الـ 10 والشاشات الأساسية والصلاحيات + مزامنة الشاشات والكنترول
python manage.py sync_all_screens

# 2) تحميل الأعوام والهيكل الجغرافي والمدارس والمراكز المبدئية من JSON
python manage.py seed_hierarchy_from_json

# 3) (اختياري) توسيع المكاتب والمدارس والمراكز على كامل محافظات اليمن الـ 22
python manage.py seed_yemen_national_centers --centers-per-directorate 2

# 4) تهيئة الصفوف والمسارات والمواد وأنظمة الدرجات والفترات واللجان والجداول
python manage.py seed_full_academic_and_students --with-hierarchy --academic-only

# 5) (اختياري) بذر المنهج الرسمي وبنك أسئلة الصف التاسع
python manage.py seed_official_grade9_curriculum

# 6) توليد أو توسيع الطلاب (يضيف الفارق فقط دون حذف السابقين)
python manage.py seed_grade9_students --count 3200
python manage.py seed_grade12_students --count 3200
```

</div>

*(لتحديث أسماء الطلاب القدامى فقط أضف `--refresh-names`، وللأعداد الكبيرة استخدم `--chunk-size 10000`).*

---

## تصفير قاعدة البيانات (للبيئات التجريبية فقط)

> ⚠️ يحذف جميع الجداول والبيانات؛ يجب بعدها تنفيذ الخطوات **1 ← 2 ← 3** أعلاه وإعادة تشغيل سيرفر الباكند.

<div dir="ltr">

```powershell
python manage.py shell -c "from django.db import connection; cur = connection.cursor(); cur.execute('DROP SCHEMA public CASCADE; CREATE SCHEMA public;'); print('DB_RESET_OK')"
```

</div>

---

## فحص سريع لسلامة البيانات

<div dir="ltr">

```powershell
python manage.py shell -c "from academic.models import Student; print('Total:', Student.objects.filter(is_deleted=False).count(), '| G9:', Student.objects.filter(student_id__startswith='G9-', is_deleted=False).count(), '| G12:', Student.objects.filter(student_id__startswith='G12-', is_deleted=False).count())"
```

</div>

---

## تنبيهات وحلول سريعة

| المشكلة | الحل |
| :--- | :--- |
| `relation "django_session" does not exist` أو خطأ CORS/500 بعد التصفير | نفّذ الخطوة **1 (`migrate`)** ثم **2 (`createsuperuser`)** ثم أعد تشغيل الباكند |
| `KeyError: ('academic', 'examcenter')` عند النسخ لجهاز جديد | احذف مجلد `backend/migrations` القديم بالكامل قبل نسخ المجلد الجديد ثم شغّل `migrate` |
| `Grade 9 SchoolClassTrack not found` | شغّل `seed_full_academic_and_students --with-hierarchy --academic-only` قبل توليد الطلاب |
| `No schools found` | شغّل `seed_hierarchy_from_json` أولاً |

---

## أهم الملفات المرجعية
- **الأمر الجامع:** `backend/academic/management/commands/bootstrap_smsp.py`
- **الأنظمة والشاشات + JSON المدمج:** `backend/academic/management/commands/sync_all_screens.py`، `backend/academic/services/systems_screens_fixture_seed.py`، و`backend/scripts/fixtures/screens/` (`01_screens_system.json`, `02_screens_screen.json`, `03_screens_permission.json`)
- **الهيكلية الجغرافية والمراكز:** `backend/academic/management/commands/seed_hierarchy_from_json.py` و`backend/scripts/fixtures/hierarchy/`
- **البنية الأكاديمية والطلاب:** `backend/academic/management/commands/seed_full_academic_and_students.py`، `seed_official_grade9_curriculum.py`، `seed_yemen_national_centers.py`، `seed_grade9_students.py`، `seed_grade12_students.py`

</div>
