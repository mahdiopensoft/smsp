"""
grading_policy.py — Academic Scoring Policy Engine
==================================================
Deterministic, mathematically sound calculation of question scores
based on academic policies (negative marking, multiple fills, crossed-out marks).
"""

from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from .config import ScoringPolicyConfig


@dataclass
class GradingDecision:
    """Result of grading a single question under the active policy."""
    marks_awarded: float
    is_correct: Optional[bool]
    status_code: str
    needs_review: bool
    explanation: str


def normalize_choice(choice: Any) -> str:
    """Standardize Arabic words, letters, numbers, and True/False symbols to standard uppercase Latin."""
    if choice is None or choice == "":
        return ""
    c = str(choice).strip().upper()
    mapping = {
        "1": "A", "2": "B", "3": "C", "4": "D", "5": "E",
        "أ": "A", "ا": "A", "ب": "B", "ج": "C", "د": "D", "هـ": "E", "ه": "E",
        "صح": "A", "ص": "A", "T": "A", "TRUE": "A", "✓": "A",
        "خطأ": "B", "خ": "B", "F": "B", "FALSE": "B", "✗": "B",
    }
    return mapping.get(c, c)


def evaluate_question_score(
    marked_choice: Optional[str],
    all_marked_choices: List[str],
    bubble_state: str,
    correct_choice: Optional[str],
    max_mark: float,
    policy: Optional[ScoringPolicyConfig] = None,
    choice_confidences: Optional[Dict[str, float]] = None,
    is_true_false: bool = False,
) -> GradingDecision:
    """
    Computes marks and evaluation status for a single question.
    """
    if policy is None:
        policy = ScoringPolicyConfig()

    max_mark = float(max_mark)

    # 1. Blank / Unanswered Question
    if not marked_choice and not all_marked_choices:
        penalty = float(policy.blank_answer_penalty) * max_mark
        marks = round(-penalty, 2) if penalty > 0 else 0.0
        return GradingDecision(
            marks_awarded=marks,
            is_correct=False,
            status_code="BLANK",
            needs_review=False,
            explanation="السؤال متروك فارغاً بدون تظليل."
        )

    # Normalize choices for safe comparison (Arabic words, numbers, and Latin letters)
    norm_correct = normalize_choice(correct_choice) if correct_choice else None
    norm_marked = normalize_choice(marked_choice) if marked_choice else None
    norm_all = [normalize_choice(c) for c in all_marked_choices if c]

    # If no answer key is defined for this question
    if not norm_correct:
        return GradingDecision(
            marks_awarded=0.0,
            is_correct=None,
            status_code="NO_ANSWER_KEY",
            needs_review=True,
            explanation="لم يتم تحديد إجابة نموذجية لهذا السؤال."
        )

    # 2. Multiple Marked Bubbles (>= 2 choices filled)
    if len(norm_all) >= 2 or bubble_state == "multiple":
        # 2.0 Optional Dominant Fill Resolution (half-filled + full-filled, e.g. Q30)
        if getattr(policy, "dominant_fill_enabled", False) and choice_confidences and len(all_marked_choices) >= 2:
            ranked = sorted(
                [(ch, float(choice_confidences.get(ch, 0.0))) for ch in all_marked_choices],
                key=lambda item: -item[1]
            )
            delta = ranked[0][1] - ranked[1][1]
            min_delta = float(getattr(policy, "dominant_fill_delta", 0.20) or 0.20)
            if delta >= min_delta:
                dom_choice = ranked[0][0]
                norm_dom = normalize_choice(dom_choice)
                if norm_correct and norm_dom == norm_correct:
                    return GradingDecision(
                        marks_awarded=max_mark,
                        is_correct=True,
                        status_code="DOMINANT_FILL_CORRECT",
                        needs_review=False,
                        explanation=f"اعتماد الدائرة الأغمق تلقائياً ({dom_choice} بفارق امتلاء {delta:.0%}): إجابة صحيحة ({max_mark}/{max_mark})."
                    )
                else:
                    penalty = float(policy.wrong_answer_penalty) * max_mark
                    marks = round(-penalty, 2) if penalty > 0 else 0.0
                    if getattr(policy, "score_floor_mode", "ALLOW_NEGATIVE") == "PER_QUESTION_ZERO":
                        marks = max(0.0, marks)
                    return GradingDecision(
                        marks_awarded=marks,
                        is_correct=False,
                        status_code="DOMINANT_FILL_WRONG",
                        needs_review=False,
                        explanation=f"اعتماد الدائرة الأغمق تلقائياً ({dom_choice} بفارق امتلاء {delta:.0%}): إجابة خاطئة ({marks})."
                    )

        # 2.0.5 Dedicated True/False double-bubble policy (صح + خطأ معاً)
        if is_true_false:
            tf_pol = str(getattr(policy, "tf_double_bubble_policy", "ZERO") or "ZERO").upper()
            if tf_pol == "PARTIAL_50":
                partial_mark = round(max_mark * 0.50, 2)
                return GradingDecision(
                    marks_awarded=partial_mark,
                    is_correct=True,
                    status_code="TF_MULTI_PARTIAL_50",
                    needs_review=True,
                    explanation=f"تظليل مزدوج في صح وخطأ: مُنح نصف الدرجة ({partial_mark}/{max_mark}) حسب سياسة صح/خطأ."
                )
            if tf_pol == "FLAG_REVIEW":
                return GradingDecision(
                    marks_awarded=0.0,
                    is_correct=None,
                    status_code="TF_MULTI_FLAGGED",
                    needs_review=True,
                    explanation="تظليل مزدوج في صح وخطأ: معلّق للتدقيق البشري."
                )
            if tf_pol == "ZERO_FLAG":
                return GradingDecision(
                    marks_awarded=0.0,
                    is_correct=False,
                    status_code="TF_MULTI_ZERO_FLAG",
                    needs_review=True,
                    explanation="تظليل مزدوج في صح وخطأ: صفر درجات مع إحالة للتدقيق البشري."
                )
            return GradingDecision(
                marks_awarded=0.0,
                is_correct=False,
                status_code="TF_MULTI_ZERO",
                needs_review=False,
                explanation="تظليل مزدوج في صح وخطأ (صح + خطأ معاً): يُحتسب خطأ (صفر درجات) تلقائياً وفق السياسة."
            )

        is_correct_in_multi = (norm_correct in norm_all) if norm_correct else False

        one_correct_pol = policy.multi_one_correct_policy if policy.multi_one_correct_policy is not None else policy.multi_choice_policy
        both_wrong_pol = getattr(policy, "multi_both_wrong_policy", "ZERO") or "ZERO"

        if is_correct_in_multi:
            # ── Sub-case 2.1: One of the marked choices IS CORRECT ──
            if one_correct_pol == "FULL":
                return GradingDecision(
                    marks_awarded=max_mark,
                    is_correct=True,
                    status_code="MULTI_FULL",
                    needs_review=False,
                    explanation=f"تظليل خيارين أحدهما صحيح: مُنحت الدرجة الكاملة ({max_mark}/{max_mark}) حسب السياسة المعتمدة."
                )
            elif one_correct_pol == "PARTIAL_50":
                partial_mark = round(max_mark * 0.50, 2)
                return GradingDecision(
                    marks_awarded=partial_mark,
                    is_correct=True,
                    status_code="MULTI_PARTIAL_50",
                    needs_review=True,
                    explanation=f"تظليل خيارين أحدهما صحيح: مُنح نصف الدرجة ({partial_mark}/{max_mark})."
                )
            elif one_correct_pol == "FLAG_REVIEW":
                return GradingDecision(
                    marks_awarded=0.0,
                    is_correct=None,
                    status_code="MULTI_FLAGGED",
                    needs_review=True,
                    explanation="تظليل متعدد معلّق (أحدهما صحيح): بانتظار قرار المصحح البشري في الكنترول."
                )
            elif one_correct_pol == "SPLIT_PENALTY":
                penalty = float(policy.wrong_answer_penalty) * max_mark
                net_mark = max(0.0, round(max_mark - penalty, 2))
                return GradingDecision(
                    marks_awarded=net_mark,
                    is_correct=True,
                    status_code="MULTI_SPLIT_PENALTY",
                    needs_review=True,
                    explanation=f"تظليل متعدد مع خصم عقوبة الخطأ: {net_mark}/{max_mark}."
                )
            else:
                # Strict standard: ZERO (Default Yemen Ministry Rule)
                return GradingDecision(
                    marks_awarded=0.0,
                    is_correct=False,
                    status_code="MULTI_DISQUALIFIED",
                    needs_review=True,
                    explanation="تظليل خيارات متعددة (بينها إجابة صحيحة): إلغاء وتصفير السؤال وفق اللائحة الوزارية."
                )
        else:
            # ── Sub-case 2.2: BOTH marked choices ARE WRONG ──
            if both_wrong_pol == "APPLY_PENALTY":
                penalty = float(policy.wrong_answer_penalty) * max_mark
                marks = round(-penalty, 2) if penalty > 0 else 0.0
                if getattr(policy, "score_floor_mode", "ALLOW_NEGATIVE") == "PER_QUESTION_ZERO":
                    marks = max(0.0, marks)
                return GradingDecision(
                    marks_awarded=marks,
                    is_correct=False,
                    status_code="MULTI_BOTH_WRONG_PENALTY",
                    needs_review=False,
                    explanation=f"تظليل خيارين كلاهما خاطئ: تم تطبيق عقوبة الإجابة الخاطئة ({marks})."
                )
            elif both_wrong_pol == "DOUBLE_PENALTY":
                penalty = float(policy.wrong_answer_penalty) * 2 * max_mark
                marks = round(-penalty, 2) if penalty > 0 else 0.0
                if getattr(policy, "score_floor_mode", "ALLOW_NEGATIVE") == "PER_QUESTION_ZERO":
                    marks = max(0.0, marks)
                return GradingDecision(
                    marks_awarded=marks,
                    is_correct=False,
                    status_code="MULTI_DOUBLE_PENALTY",
                    needs_review=True,
                    explanation=f"تظليل خيارات متعددة خاطئة: تم تطبيق عقوبة مضاعفة ({marks}) لشبهة التحايل."
                )
            elif both_wrong_pol == "FLAG_REVIEW":
                return GradingDecision(
                    marks_awarded=0.0,
                    is_correct=False,
                    status_code="MULTI_BOTH_WRONG_FLAGGED",
                    needs_review=True,
                    explanation="تظليل خيارين كلاهما خاطئ: محال للمراجعة للتحقق من أسباب تكرار التظليل."
                )
            else:
                # Default ZERO
                skip_review = bool(getattr(policy, "smart_review_skip_both_wrong", True))
                return GradingDecision(
                    marks_awarded=0.0,
                    is_correct=False,
                    status_code="MULTI_BOTH_WRONG_ZERO",
                    needs_review=not skip_review,
                    explanation="تظليل خيارين كلاهما خاطئ: 0 درجات (تخطي التدقيق تلقائياً لتوفير وقت الكنترول)." if skip_review else "تظليل خيارين كلاهما خاطئ: 0 درجات دون خصم إضافي."
                )

    # 3. Crossed out with alternative choice
    if bubble_state == "crossed":
        if policy.crossed_choice_policy == "DISQUALIFY":
            return GradingDecision(
                marks_awarded=0.0,
                is_correct=False,
                status_code="CROSSED_DISQUALIFIED",
                needs_review=False,
                explanation="إجابة مشطوبة: تم إلغاء وتصفير السؤال حسب السياسة المعتمدة."
            )
        elif policy.crossed_choice_policy == "ACCEPT_FILLED" and norm_marked:
            # Grade the alternative choice
            pass
        elif policy.crossed_choice_policy == "FLAG_REVIEW":
            return GradingDecision(
                marks_awarded=0.0,
                is_correct=None,
                status_code="CROSSED_FLAGGED",
                needs_review=True,
                explanation="إجابة مشطوبة: تتطلب تدقيقاً للتأكد من نية الطالب."
            )

    # 3.5 Single Half-Filled / Faint mark
    if bubble_state == "half_filled":
        hf_pol = getattr(policy, "half_filled_policy", "FLAG_REVIEW") or "FLAG_REVIEW"
        if hf_pol == "REJECT_EMPTY":
            return GradingDecision(
                marks_awarded=0.0,
                is_correct=False,
                status_code="HALF_REJECTED_EMPTY",
                needs_review=False,
                explanation="تظليل باهت/غير مكتمل: اعتُبر فارغاً (0 درجات) حسب السياسة."
            )
        elif hf_pol == "FLAG_REVIEW":
            return GradingDecision(
                marks_awarded=0.0,
                is_correct=None,
                status_code="HALF_FLAGGED",
                needs_review=True,
                explanation="تظليل باهت/نصفي: محال للمراجعة البشرية للتحقق من نية الطالب."
            )

    # 4. Single Marked Choice: Correct or Wrong
    if norm_correct and norm_marked == norm_correct:
        return GradingDecision(
            marks_awarded=max_mark,
            is_correct=True,
            status_code="CORRECT",
            needs_review=False,
            explanation=f"إجابة صحيحة ({norm_marked}): منحت الدرجة كاملة ({max_mark})."
        )
    else:
        penalty = float(policy.wrong_answer_penalty) * max_mark
        marks = round(-penalty, 2) if penalty > 0 else 0.0
        return GradingDecision(
            marks_awarded=marks,
            is_correct=False,
            status_code="WRONG",
            needs_review=False,
            explanation=f"إجابة خاطئة ({norm_marked or '—'} مقابل {norm_correct or '—'}): الدرجة {marks}."
        )
