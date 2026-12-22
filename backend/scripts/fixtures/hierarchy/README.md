# ملفات JSON للهيكلية الجغرافية والتنظيمية والامتحانية

حزمة جاهزة ومرتّبة لتحميل كاملة الهيكلية عبر Django `loaddata` (بعد استبعاد سجلات الاختبار العشوائية مثل `12313`, `131232`, `656565` وتنظيف روابط الصور/العناوين المحلية).

## محتوى الملفات (بالترتيب الإلزامي)
| # | الملف | السجلات | الوصف |
|---|---|---:|---|
| 1 | `01_common_country.json` | `1` | الدولة (`common.country`) |
| 2 | `02_common_governorate.json` | `15` | المحافظات النظيفة (`common.governorate`) |
| 3 | `03_common_directorate.json` | `222` | المديريات (`common.directorate`) |
| 4 | `04_common_region.json` | `1,799` | المناطق / العزل (`common.region`) |
| 5 | `05_organizations_hierarchy.json` | `74` | الهيكل التنظيمي مرتباً بالمستوى: `10` النظام (1) ← `20` الوزارة (1) ← `30` مكاتب المحافظات (10) ← `40` إدارات المديريات (26) ← `50` المدارس/الجامعات/المعاهد (36) |
| 6 | `06_school_exam_centers.json` | `2` | المراكز الامتحانية (`academic.examcenter`) |
| 7 | `07_school_sections_and_documents.json` | `8` | الشُعب الدراسية (`أ، ب، ج، د`) والوثائق الصفية (`academic.schoolsection`, `academic.schoolclassdocument`) |

## أوامر التنفيذ عند صديقك (بالترتيب)
```bash
# 1. تطبيق الترحيلات أولاً
python backend/manage.py migrate academic
python backend/manage.py migrate common
python backend/manage.py migrate bank
python backend/manage.py migrate submissions

# 2. تجربة آمنة بدون حفظ (اختياري)
python backend/manage.py seed_hierarchy_from_json --dry-run

# 3. الإدخال الفعلي للهيكلية كاملة + تصفير عدادات PostgreSQL تلقائياً
python backend/manage.py seed_hierarchy_from_json

# 4. تحديث قائمة الشاشات والأنظمة (اختياري إن كانت شاشة ناقصة)
python backend/manage.py sync_all_screens --skip-gate-sync
```

*(أو عبر `loaddata` المباشر إن رغبت):*
```bash
python backend/manage.py loaddata \
  backend/scripts/fixtures/hierarchy/01_common_country.json \
  backend/scripts/fixtures/hierarchy/02_common_governorate.json \
  backend/scripts/fixtures/hierarchy/03_common_directorate.json \
  backend/scripts/fixtures/hierarchy/04_common_region.json \
  backend/scripts/fixtures/hierarchy/05_organizations_hierarchy.json \
  backend/scripts/fixtures/hierarchy/06_school_exam_centers.json \
  backend/scripts/fixtures/hierarchy/07_school_sections_and_documents.json
```
