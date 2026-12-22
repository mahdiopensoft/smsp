/**
 * Arabic student name normalization & simple offline transliteration for quick-edit auto-fill.
 */
const COMMON_NAMES = {
  محمد: "Mohammed", احمد: "Ahmed", علي: "Ali", عمر: "Omar", خالد: "Khaled",
  ابراهيم: "Ibrahim", اسماعيل: "Ismail", يوسف: "Youssef", حسن: "Hassan", حسين: "Hussein",
  سعيد: "Saeed", سالم: "Salem", ناصر: "Nasser", صالح: "Saleh", عبدالله: "Abdullah",
  عبدالرحمن: "Abdulrahman", عبدالعزيز: "Abdulaziz", طارق: "Tarek", عادل: "Adel", فهد: "Fahad",
  فيصل: "Faisal", ياسر: "Yasser", زيد: "Zaid", مازن: "Mazen", وليد: "Walid",
  فاطمة: "Fatima", عائشة: "Aisha", مريم: "Maryam", خديجة: "Khadija", زينب: "Zainab",
  سارة: "Sara", هدى: "Huda", امل: "Amal", نورة: "Noura", ليلى: "Layla",
  ال: "Al-", بن: "Bin", بنت: "Bint", ابو: "Abu", ام: "Umm",
};

const CHAR_MAP = {
  ا: "a", آ: "a", أ: "a", إ: "i", ى: "a", ب: "b", ت: "t", ث: "th", ج: "j",
  ح: "h", خ: "kh", د: "d", ذ: "dh", ر: "r", ز: "z", س: "s", ش: "sh", ص: "s",
  ض: "d", ط: "t", ظ: "z", ع: "a", غ: "gh", ف: "f", ق: "q", ك: "k", ل: "l",
  م: "m", ن: "n", ه: "h", ة: "a", و: "w", ي: "y", ء: "", ئ: "i", ؤ: "o",
};

export function normalizeHamze(text) {
  return String(text || "")
    .replace(/[\u064B-\u0652]/g, "")
    .replace(/\s+/g, " ")
    .replace(/^\s+/, "");
}

function transliterateWord(word) {
  const plain = word.replace(/[أإآ]/g, "ا");
  if (COMMON_NAMES[plain]) return COMMON_NAMES[plain];
  if (plain.startsWith("ال") && plain.length > 3) {
    return "Al-" + transliterateWord(plain.slice(2));
  }
  const out = Array.from(word, (ch) => CHAR_MAP[ch] ?? ch).join("");
  return out ? out[0].toUpperCase() + out.slice(1) : "";
}

export function translateArabicName(arabicName) {
  const cleaned = normalizeHamze(arabicName).trim();
  if (!cleaned) return "";
  return cleaned
    .split(" ")
    .filter(Boolean)
    .map(transliterateWord)
    .join(" ")
    .replace(/Al-\s+/g, "Al-");
}
