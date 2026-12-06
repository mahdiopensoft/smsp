"""
تعبئة بنك الأسئلة بـ 30 سؤالاً معتمداً لمادة الكيمياء (الثالث الثانوي - علمي)
موزعة على الوحدات الخمس المعتمدة (37..41) وبكافة مستويات الصعوبة (سهل، متوسط، صعب)
وأنواع الأسئلة (اختيار واحد Single Choice، صح وخطأ True/False).
"""

import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.contrib.auth import get_user_model
from django.db import transaction

from academic.models.schools.SchoolLesson import SchoolLesson
from bank.models.Answer import Answer
from bank.models.Question import Question

User = get_user_model()

# 6 questions per unit across all 5 Chemistry units (SchoolLesson 61..66 / SchoolUnit 37..41)
CHEMISTRY_BANK_QUESTIONS = [
    # ── Unit 37: الكيمياء العامة وغير العضوية (Lesson 61) ──────────────────────
    {
        "lesson_id": 61,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.EASY,
        "bloomLevel": Question.BloomChoices.REMEMBER,
        "content": "<p>ما نوع التهجين في ذرة الكربون المركزية في جزيء الميثان CH4؟</p>",
        "options": [("sp3", True), ("sp2", False), ("sp", False), ("dsp2", False)],
    },
    {
        "lesson_id": 61,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.MEDIUM,
        "bloomLevel": Question.BloomChoices.UNDERSTAND,
        "content": "<p>أي العناصر الانتقالية الآتية يمتلك أعلى حالة تأكسد شائعة (+7)؟</p>",
        "options": [("المنغنيز (Mn)", True), ("النحاس (Cu)", False), ("الخارصين (Zn)", False), ("النيكل (Ni)", False)],
    },
    {
        "lesson_id": 61,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.HARD,
        "bloomLevel": Question.BloomChoices.ANALYZE,
        "content": "<p>ما مقدار الزاوية بين الروابط التساهمية في جزيء الأمونيا NH3 بسبب زوج الإلكترونات الحر؟</p>",
        "options": [("107 درجات", True), ("109.5 درجات", False), ("120 درجة", False), ("180 درجة", False)],
    },
    {
        "lesson_id": 61,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.EASY,
        "bloomLevel": Question.BloomChoices.REMEMBER,
        "content": "<p>تتميز الرابطة الأيونية بأنها تنشأ غالباً بين فلز ولافلز نتيجة انتقال الإلكترونات.</p>",
        "isTrue": True,
    },
    {
        "lesson_id": 61,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.MEDIUM,
        "bloomLevel": Question.BloomChoices.UNDERSTAND,
        "content": "<p>الرابطة باي (π) أقوى من الرابطة سيجما (σ) لأن التداخل في باي يكون محورياً.</p>",
        "isTrue": False,
    },
    {
        "lesson_id": 61,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.HARD,
        "bloomLevel": Question.BloomChoices.EVALUATE,
        "content": "<p>تظهر معظم مركبات العناصر الانتقالية ملونة في محاليلها المائية بسبب وجود إلكترونات مفردة في المستوى الفرعي d.</p>",
        "isTrue": True,
    },

    # ── Unit 38: الكيمياء الفيزيائية (Lesson 62) ─────────────────────────────
    {
        "lesson_id": 62,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.EASY,
        "bloomLevel": Question.BloomChoices.REMEMBER,
        "content": "<p>ما تأثير العامل الحفاز على طاقة التنشيط للتفاعل الكيميائي؟</p>",
        "options": [("يخفض طاقة التنشيط", True), ("يرفع طاقة التنشيط", False), ("يغير حرارة التفاعل ΔH", False), ("يوقف التفاعل العكسي", False)],
    },
    {
        "lesson_id": 62,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.MEDIUM,
        "bloomLevel": Question.BloomChoices.APPLY,
        "content": "<p>حسب مبدأ لوشاتيليه، عند زيادة الضغط على تفاعل غازي متزن فإن الاتزان ينزاح نحو:</p>",
        "options": [("الجانب ذي العدد الأقل من المولات الغازية", True), ("الجانب ذي العدد الأكبر من المولات الغازية", False), ("النواتج دائماً", False), ("لا يتأثر الاتزان إطلاقاً", False)],
    },
    {
        "lesson_id": 62,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.HARD,
        "bloomLevel": Question.BloomChoices.ANALYZE,
        "content": "<p>إذا كانت قيمة ثابت الاتزان Kc لتفاعل ما أكبر بكثير من 1 (Kc >> 1)، فماذا يعني ذلك؟</p>",
        "options": [("تكون النواتج هي السائدة عند الاتزان", True), ("تكون المتفاعلات هي السائدة عند الاتزان", False), ("التفاعل غير قابل للحدوث", False), ("تركيز المتفاعلات يساوي ضعف النواتج", False)],
    },
    {
        "lesson_id": 62,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.EASY,
        "bloomLevel": Question.BloomChoices.REMEMBER,
        "content": "<p>تزداد سرعة التفاعل الكيميائي بزيادة درجة الحرارة نتيجة زيادة عدد التصادمات الفعالة.</p>",
        "isTrue": True,
    },
    {
        "lesson_id": 62,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.MEDIUM,
        "bloomLevel": Question.BloomChoices.UNDERSTAND,
        "content": "<p>تتغير قيمة ثابت الاتزان Kc عند إضافة عامل حفاز إلى نظام متزن دون تغيير درجة الحرارة.</p>",
        "isTrue": False,
    },
    {
        "lesson_id": 62,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.HARD,
        "bloomLevel": Question.BloomChoices.ANALYZE,
        "content": "<p>لا يدخل تركيز المواد الصلبة النقية والسوائل النقية في تعبير ثابت الاتزان Kc.</p>",
        "isTrue": True,
    },

    # ── Unit 39: الكيمياء العضوية (Lessons 63 & 66) ─────────────────────────
    {
        "lesson_id": 63,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.EASY,
        "bloomLevel": Question.BloomChoices.REMEMBER,
        "content": "<p>ما الصيغة العامة للألكانات غير الحلقية المشبعة؟</p>",
        "options": [("CnH2n+2", True), ("CnH2n", False), ("CnH2n-2", False), ("CnHn", False)],
    },
    {
        "lesson_id": 66,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.MEDIUM,
        "bloomLevel": Question.BloomChoices.UNDERSTAND,
        "content": "<p>ما المجموعة الوظيفية المميزة للألدهيدات؟</p>",
        "options": [("مجموعة الفورميل (-CHO)", True), ("مجموعة الهيدروكسيل (-OH)", False), ("مجموعة الكربوكسيل (-COOH)", False), ("مجموعة الإيثر (-O-)", False)],
    },
    {
        "lesson_id": 66,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.HARD,
        "bloomLevel": Question.BloomChoices.APPLY,
        "content": "<p>ماذا ينتج عن أكسدة الكحول الأولي أكسدة تامة باستخدام عامل مؤكسد قوي مثل KMnO4؟</p>",
        "options": [("حمض كربوكسيلي", True), ("كيتون", False), ("ألكين", False), ("إيثر", False)],
    },
    {
        "lesson_id": 63,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.EASY,
        "bloomLevel": Question.BloomChoices.REMEMBER,
        "content": "<p>تتفاعل الألكانات غالباً بالاستبدال لأن جميع روابطها تساهمية أحادية من نوع سيجما.</p>",
        "isTrue": True,
    },
    {
        "lesson_id": 66,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.MEDIUM,
        "bloomLevel": Question.BloomChoices.UNDERSTAND,
        "content": "<p>تقبل الكيتونات الأكسدة السهلة بمحلول فهلنج وكاشف تولنز وتكون مرآة فضية.</p>",
        "isTrue": False,
    },
    {
        "lesson_id": 63,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.HARD,
        "bloomLevel": Question.BloomChoices.ANALYZE,
        "content": "<p>وفق قاعدة ماركونيكوف عند إضافة HBr إلى البروبين يرتبط الهيدروجين بذرة الكربون الغنية بالهيدروجين.</p>",
        "isTrue": True,
    },

    # ── Unit 40: الكيمياء التحليلية والأحماض (Lesson 64) ─────────────────────
    {
        "lesson_id": 64,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.EASY,
        "bloomLevel": Question.BloomChoices.REMEMBER,
        "content": "<p>ما قيمة الرقم الهيدروجيني (pH) للمحلول المتعادل عند درجة حرارة 25°م؟</p>",
        "options": [("7", True), ("0", False), ("14", False), ("1", False)],
    },
    {
        "lesson_id": 64,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.MEDIUM,
        "bloomLevel": Question.BloomChoices.APPLY,
        "content": "<p>إذا كان تركيز أيون الهيدرونيوم [H3O+] يساوي 10^-3 مول/لتر، فما قيمة pH للمحلول؟</p>",
        "options": [("3", True), ("11", False), ("7", False), ("1", False)],
    },
    {
        "lesson_id": 64,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.HARD,
        "bloomLevel": Question.BloomChoices.ANALYZE,
        "content": "<p>يتكون المحلول المنظم الحمضي عادةً من:</p>",
        "options": [("حمض ضعيف وأحد أملاحه مع قاعدة قوية", True), ("حمض قوي وقاعدة قوية", False), ("حمض قوي وأحد أملاحه المتعادلة", False), ("ماء مقطر وملح طعام", False)],
    },
    {
        "lesson_id": 64,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.EASY,
        "bloomLevel": Question.BloomChoices.REMEMBER,
        "content": "<p>كلما انخفضت قيمة pH للمحلول المائي ازدادت حموضته.</p>",
        "isTrue": True,
    },
    {
        "lesson_id": 64,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.MEDIUM,
        "bloomLevel": Question.BloomChoices.UNDERSTAND,
        "content": "<p>مجموع قيمتي pH + pOH لأي محلول مائي عند 25°م يساوي 7.</p>",
        "isTrue": False,
    },
    {
        "lesson_id": 64,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.HARD,
        "bloomLevel": Question.BloomChoices.EVALUATE,
        "content": "<p>يقاوم المحلول المنظم التغير الحاد في قيمة pH عند إضافة كميات صغيرة من حمض أو قاعدة.</p>",
        "isTrue": True,
    },

    # ── Unit 41: الكيمياء الكهربائية (Lesson 65) ────────────────────────────
    {
        "lesson_id": 65,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.EASY,
        "bloomLevel": Question.BloomChoices.REMEMBER,
        "content": "<p>في الخلية الجلفانية، ما العملية التي تحدث عند قطب المصعد (الأنود)؟</p>",
        "options": [("عملية الأكسدة", True), ("عملية الاختزال", False), ("عملية التعادل", False), ("عملية الترسيب فقط", False)],
    },
    {
        "lesson_id": 65,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.MEDIUM,
        "bloomLevel": Question.BloomChoices.UNDERSTAND,
        "content": "<p>ما جهد قطب الهيدروجين القياسي (SHE) المستخدم كقطب مرجعي عند الظروف القياسية؟</p>",
        "options": [("0.00 فولت", True), ("+1.10 فولت", False), ("-0.76 فولت", False), ("+0.34 فولت", False)],
    },
    {
        "lesson_id": 65,
        "questionType": Question.TypeChoices.SINGLE_CHOICE,
        "difficulty": Question.DifficultyChoices.HARD,
        "bloomLevel": Question.BloomChoices.APPLY,
        "content": "<p>لتحويل التفاعل في خلية دانيال إلى تفاعل تلقائي منتج للتيار الكهربائي يجب أن تكون قيمة القوة الدافعة الكهربائية (E°cell):</p>",
        "options": [("موجبة (+)", True), ("سالبة (-)", False), ("تساوي صفراً", False), ("لا تعتمد على الإشارة", False)],
    },
    {
        "lesson_id": 65,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.EASY,
        "bloomLevel": Question.BloomChoices.REMEMBER,
        "content": "<p>تعمل القنطرة الملحية في الخلية الجلفانية على إغلاق الدائرة الكهربائية وحفظ التعادل الكهربائي بين نصفي الخلية.</p>",
        "isTrue": True,
    },
    {
        "lesson_id": 65,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.MEDIUM,
        "bloomLevel": Question.BloomChoices.UNDERSTAND,
        "content": "<p>تسري الإلكترونات في السلك الخارجي للخلية الجلفانية من المهبط (الكاثود) إلى المصعد (الأنود).</p>",
        "isTrue": False,
    },
    {
        "lesson_id": 65,
        "questionType": Question.TypeChoices.TRUE_FALSE,
        "difficulty": Question.DifficultyChoices.HARD,
        "bloomLevel": Question.BloomChoices.ANALYZE,
        "content": "<p>كلما زاد جهد الاختزال القياسي لنصف الخلية زادت قوته كعامل مؤكسد وميله لاكتساب الإلكترونات.</p>",
        "isTrue": True,
    },
]


def seed_chemistry_questions():
    print("🚀 بدء تغذية بنك الأسئلة بأسئلة الكيمياء المعتمدة للصف الثالث الثانوي...")
    creator = User.objects.filter(is_superuser=True).first() or User.objects.first()

    lessons_map = {
        sl.id: sl
        for sl in SchoolLesson.objects.filter(id__in=[61, 62, 63, 64, 65, 66], is_deleted=False)
    }
    missing_lessons = {spec["lesson_id"] for spec in CHEMISTRY_BANK_QUESTIONS} - set(lessons_map)
    if missing_lessons:
        raise RuntimeError(f"دروس الكيمياء غير موجودة في قاعدة البيانات: {sorted(missing_lessons)}")

    created_count = 0
    updated_count = 0

    with transaction.atomic():
        for spec in CHEMISTRY_BANK_QUESTIONS:
            lesson = lessons_map[spec["lesson_id"]]
            is_tf = spec["questionType"] == Question.TypeChoices.TRUE_FALSE
            q_defaults = {
                "school_lesson": lesson,
                "questionType": spec["questionType"],
                "difficulty": spec["difficulty"],
                "bloomLevel": spec["bloomLevel"],
                "defaultMark": 1.0,
                "isTrue": spec.get("isTrue") if is_tf else None,
                "status": Question.StatusChoices.APPROVED,
                "source_origin": Question.SourceOriginChoices.BANK,
                "institution_type": "school",
                "createdBy": creator,
                "reviewer": creator,
                "is_deleted": False,
            }

            q, created = Question.objects.update_or_create(
                content=spec["content"],
                school_lesson=lesson,
                is_deleted=False,
                defaults=q_defaults,
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

            # Sync Answer options idempotently
            desired_options = (
                [("صح", bool(spec["isTrue"])), ("خطأ", not bool(spec["isTrue"]))]
                if is_tf
                else spec["options"]
            )
            existing_opts = list(Answer.objects.filter(question=q, is_deleted=False).order_by("order_index"))
            if len(existing_opts) != len(desired_options):
                Answer.objects.filter(question=q).delete()
                Answer.objects.bulk_create([
                    Answer(question=q, text=txt, isTrue=flag, order_index=idx)
                    for idx, (txt, flag) in enumerate(desired_options)
                ])
            else:
                for idx, (txt, flag) in enumerate(desired_options):
                    opt = existing_opts[idx]
                    opt.text = txt
                    opt.isTrue = flag
                    opt.order_index = idx
                    opt.save(update_fields=["text", "isTrue", "order_index"])

    print(f"🎉 اكتمل: أسئلة جديدة={created_count}، محدّثة={updated_count}")
    approved_total = Question.objects.filter(
        school_lesson__unit_id__in=[37, 38, 39, 40, 41],
        status=Question.StatusChoices.APPROVED,
        source_origin=Question.SourceOriginChoices.BANK,
        is_deleted=False,
    ).count()
    print(f"📊 إجمالي أسئلة الكيمياء المعتمدة ببنك الأسئلة: {approved_total}")


if __name__ == "__main__":
    seed_chemistry_questions()
