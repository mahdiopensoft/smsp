"""
Excel/JSON row parsing helpers for Question Bank bulk imports.
"""
import json
import pandas as pd

from bank.models.Question import Question


_LETTER_MAP = {
    "أ": 1, "ا": 1, "a": 1,
    "ب": 2, "b": 2,
    "ج": 3, "c": 3,
    "د": 4, "d": 4,
    "هـ": 5, "ه": 5, "e": 5,
}


def clean_str(val):
    if val is None or pd.isna(val):
        return ""
    s = str(val).strip()
    if s.lower() in ("nan", "none", "null"):
        return ""
    return s


def parse_difficulty(val):
    s = clean_str(val).lower()
    if s in ("1", "سهل", "easy"):
        return Question.DifficultyChoices.EASY
    if s in ("2", "متوسط", "medium"):
        return Question.DifficultyChoices.MEDIUM
    if s in ("3", "صعب", "hard"):
        return Question.DifficultyChoices.HARD
    return Question.DifficultyChoices.MEDIUM


def parse_bloom(val):
    from bank.utils.bloom import normalize_bloom_level
    return normalize_bloom_level(clean_str(val), default=Question.BloomChoices.APPLY)


def parse_mark(val, default=1.0):
    try:
        s = clean_str(val)
        return float(s) if s else default
    except (ValueError, TypeError):
        return default


def parse_time(val, default=1):
    try:
        s = clean_str(val)
        return int(float(s)) if s else default
    except (ValueError, TypeError):
        return default


def determine_question_type(raw_type, raw_correct, options):
    t = clean_str(raw_type).lower()
    if any(k in t for k in ("اختيار واحد", "single choice", "single", "واحد")):
        return Question.TypeChoices.SINGLE_CHOICE
    if any(k in t for k in ("متعدد", "multiple choice", "multiple", "عدة خيارات", "عدة إجابات", "خيارات متعددة")):
        return Question.TypeChoices.MULTIPLE_CHOICE
    if any(k in t for k in ("صح وخطأ", "صح او خطا", "صح و خطأ", "true/false", "true_false", "صواب")):
        return Question.TypeChoices.TRUE_FALSE
    if any(k in t for k in ("مقالي", "essay", "مقال")):
        return Question.TypeChoices.ESSAY

    ans_clean = clean_str(raw_correct).lower()
    if ans_clean in ("صح", "صواب", "نعم", "true", "خطأ", "خطا", "لا", "false", "ص", "خ"):
        return Question.TypeChoices.TRUE_FALSE
    if not options and ans_clean in ("1", "2", "0", "t", "f"):
        return Question.TypeChoices.TRUE_FALSE
    if any(sep in ans_clean for sep in (",", ";", "،", " و ")):
        return Question.TypeChoices.MULTIPLE_CHOICE
    if not options and len(ans_clean) > 2 and not ans_clean.isdigit():
        return Question.TypeChoices.ESSAY
    return Question.TypeChoices.SINGLE_CHOICE


def parse_multiple_correct_indices(raw_correct, options):
    s = clean_str(raw_correct).replace("،", ",").replace(";", ",").replace(" و ", ",")
    parts = [p.strip() for p in s.split(",") if p.strip()]
    correct_indices = set()
    for p in parts:
        p_lower = p.lower()
        if p_lower in _LETTER_MAP:
            correct_indices.add(_LETTER_MAP[p_lower])
        else:
            try:
                correct_indices.add(int(float(p)))
            except (ValueError, TypeError):
                matched = next((opt_num for opt_num, opt_val in options if opt_val.strip().lower() == p_lower), None)
                if matched:
                    correct_indices.add(matched)
    return correct_indices or {1}


def parse_single_correct_index(raw_correct, options):
    s = clean_str(raw_correct).lower()
    if s in _LETTER_MAP:
        return _LETTER_MAP[s]
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return next((opt_num for opt_num, opt_val in options if opt_val.strip().lower() == s), 1)


def parse_true_false_val(raw_correct):
    s = clean_str(raw_correct).lower()
    if s in ("صح", "صواب", "نعم", "true", "1", "أ", "a"):
        return True
    if s in ("خطأ", "خطا", "لا", "false", "2", "ب", "b"):
        return False
    return True


def parse_questions_payload(questions_raw):
    if isinstance(questions_raw, str):
        try:
            parsed_list = json.loads(questions_raw)
        except (ValueError, TypeError):
            parsed_list = []
    elif isinstance(questions_raw, list):
        parsed_list = questions_raw
    else:
        parsed_list = []

    rows = []
    for item in parsed_list:
        if not isinstance(item, dict):
            continue
        q_text = clean_str(item.get("text"))
        if not q_text:
            continue
        opts = []
        for opt_i in (1, 2, 3, 4):
            val = clean_str(item.get(f"opt{opt_i}"))
            if val:
                opts.append((opt_i, val))
        rows.append({
            "text": q_text,
            "options": opts,
            "raw_correct": clean_str(item.get("answer")),
            "raw_type": clean_str(item.get("type")),
            "mark": item.get("mark", 1.0),
            "difficulty": item.get("difficulty", "2"),
            "bloom": item.get("bloomLevel") or item.get("bloom", "تطبيق"),
            "time": item.get("time", 1),
            "unit": clean_str(item.get("unit")),
            "lesson": clean_str(item.get("lesson")),
            "objective": clean_str(item.get("objective")),
        })
    return rows


def extract_rows_from_excel(file_obj):
    df = pd.read_excel(file_obj)
    if df.empty:
        return None

    headers = [str(c).strip() for c in df.columns]
    type_idx = question_idx = answer_idx = mark_idx = None
    difficulty_idx = bloom_idx = time_idx = unit_idx = lesson_idx = objective_idx = None
    opt_indices = []

    for idx, h in enumerate(headers):
        h_lower = h.lower()
        if "نوع" in h_lower or "type" in h_lower:
            type_idx = idx
        elif any(k in h_lower for k in ("نص السؤال", "نص", "السؤال", "question", "content")):
            question_idx = idx
        elif any(k in h_lower for k in ("الخيار", "خيار", "option", "بديل")):
            opt_indices.append(idx)
        elif any(k in h_lower for k in ("صحيحة", "إجابة", "مرجعية", "answer", "correct")):
            answer_idx = idx
        elif any(k in h_lower for k in ("درجة", "mark", "score")):
            mark_idx = idx
        elif any(k in h_lower for k in ("صعوبة", "difficulty")):
            difficulty_idx = idx
        elif any(k in h_lower for k in ("بلوم", "bloom")):
            bloom_idx = idx
        elif any(k in h_lower for k in ("زمن", "وقت", "time", "دقيقة")):
            time_idx = idx
        elif any(k in h_lower for k in ("هدف", "مخرج", "objective", "outcome")):
            objective_idx = idx
        elif any(k in h_lower for k in ("وحدة", "unit")):
            unit_idx = idx
        elif any(k in h_lower for k in ("درس", "lesson")):
            lesson_idx = idx

    total_cols = df.shape[1]
    if question_idx is None:
        col0_header = headers[0].lower() if headers else ""
        col0_val = clean_str(df.iloc[0, 0]).lower() if len(df) > 0 else ""
        is_first_col_type = (
            "نوع" in col0_header
            or col0_val in ("اختيار واحد", "صح وخطأ", "خيارات متعددة", "مقالي", "single choice", "true/false")
        )
        if is_first_col_type:
            type_idx, question_idx = 0, 1
            opt_indices = [2, 3, 4, 5] if total_cols >= 6 else []
            answer_idx = 6 if total_cols > 6 else (5 if total_cols == 6 else None)
            mark_idx = 7 if total_cols > 7 else None
            difficulty_idx = 8 if total_cols > 8 else None
            bloom_idx = 9 if total_cols > 9 else None
        else:
            type_idx, question_idx = None, 0
            opt_indices = [1, 2, 3, 4] if total_cols >= 5 else []
            answer_idx = 5 if total_cols > 5 else (4 if total_cols == 5 else None)
            mark_idx = 6 if total_cols > 6 else None
            difficulty_idx = 7 if total_cols > 7 else None
            bloom_idx = 8 if total_cols > 8 else None

    rows = []
    for _, row in df.iterrows():
        q_text = clean_str(row.iloc[question_idx]) if question_idx is not None and question_idx < len(row) else ""
        if not q_text or q_text.startswith("نص السؤال") or q_text.startswith("نوع السؤال"):
            continue

        options = []
        for order_num, col_i in enumerate(opt_indices, start=1):
            if col_i < len(row):
                opt_val = clean_str(row.iloc[col_i])
                if opt_val:
                    options.append((order_num, opt_val))

        rows.append({
            "text": q_text,
            "options": options,
            "raw_correct": clean_str(row.iloc[answer_idx]) if answer_idx is not None and answer_idx < len(row) else "",
            "raw_type": clean_str(row.iloc[type_idx]) if type_idx is not None and type_idx < len(row) else "",
            "mark": row.iloc[mark_idx] if mark_idx is not None and mark_idx < len(row) else 1.0,
            "difficulty": row.iloc[difficulty_idx] if difficulty_idx is not None and difficulty_idx < len(row) else "2",
            "bloom": row.iloc[bloom_idx] if bloom_idx is not None and bloom_idx < len(row) else "تطبيق",
            "time": row.iloc[time_idx] if time_idx is not None and time_idx < len(row) else 1,
            "unit": clean_str(row.iloc[unit_idx]) if unit_idx is not None and unit_idx < len(row) else "",
            "lesson": clean_str(row.iloc[lesson_idx]) if lesson_idx is not None and lesson_idx < len(row) else "",
            "objective": clean_str(row.iloc[objective_idx]) if objective_idx is not None and objective_idx < len(row) else "",
        })
    return rows
