/**
 * Complete Arabic localization for MathLive 0.111.x context menu, submenus, and tooltips.
 *
 * MathLive ships an incomplete built-in `ar` table (31 keys missing, and several existing
 * strings inverted/awkward such as `add row above` / `add row below` / `undo`).
 * We merge our verified Arabic table via `MathfieldElement.strings` and toggle
 * `MathfieldElement.locale` between `'ar'` (Arabic mode) and `'en'` (Latin mode).
 */

export const ARABIC_MATHLIVE_STRINGS = {
  // Keyboard & toolbar tooltips
  'keyboard.tooltip.symbols': 'رموز',
  'keyboard.tooltip.greek': 'حروف يونانية',
  'keyboard.tooltip.numeric': 'أرقام وعمليات',
  'keyboard.tooltip.alphabetic': 'حروف لاتينية',
  'tooltip.copy to clipboard': 'نسخ إلى الحافظة',
  'tooltip.cut to clipboard': 'قص إلى الحافظة',
  'tooltip.paste from clipboard': 'لصق من الحافظة',
  'tooltip.undo': 'تراجع',
  'tooltip.redo': 'إعادة',
  'tooltip.toggle virtual keyboard': 'إظهار/إخفاء لوحة المفاتيح',
  'tooltip.menu': 'القائمة',

  // Matrix & array actions
  'menu.insert matrix': 'إدراج مصفوفة',
  'menu.borders': 'حدود المصفوفة',
  'menu.array.add row above': 'إضافة صف قبل',
  'menu.array.add row below': 'إضافة صف بعد',
  'menu.array.add column before': 'إضافة عمود قبل',
  'menu.array.add column after': 'إضافة عمود بعد',
  'menu.array.delete row': 'حذف الصف',
  'menu.array.delete rows': 'حذف الصفوف المحددة',
  'menu.array.delete column': 'حذف العمود',
  'menu.array.delete columns': 'حذف الأعمدة المحددة',

  // Insert submenu (missing from MathLive built-in ar)
  'menu.insert': 'إدراج',
  'menu.insert.abs': 'القيمة المطلقة',
  'menu.insert.nth-root': 'الجذر النوني',
  'menu.insert.log-base': 'لوغاريتم للأساس أ',
  'menu.insert.heading-calculus': 'التفاضل والتكامل',
  'menu.insert.derivative': 'المشتقة',
  'menu.insert.nth-derivative': 'المشتقة النونية',
  'menu.insert.integral': 'التكامل',
  'menu.insert.sum': 'المجموع',
  'menu.insert.product': 'حاصل الضرب',
  'menu.insert.heading-complex-numbers': 'الأعداد المركبة',
  'menu.insert.modulus': 'المقياس',
  'menu.insert.argument': 'السعة (الزاوية)',
  'menu.insert.real-part': 'الجزء الحقيقي',
  'menu.insert.imaginary-part': 'الجزء التخيلي',
  'menu.insert.conjugate': 'المرافق',

  // Mode submenu
  'menu.mode': 'الوضع',
  'menu.mode-math': 'رياضيات',
  'menu.mode-text': 'نص',
  'menu.mode-latex': 'كود LaTeX',

  // Style, color & clipboard menus
  'menu.font-style': 'نمط الخط',
  'menu.accent': 'التشكيل والعلامات',
  'menu.decoration': 'التنسيق والخطوط',
  'menu.color': 'لون النص',
  'menu.background-color': 'لون الخلفية',
  'menu.cut': 'قص',
  'menu.copy': 'نسخ',
  'menu.copy-as-latex': 'نسخ كـ LaTeX',
  'menu.copy-as-typst': 'نسخ كـ Typst',
  'menu.copy-as-ascii-math': 'نسخ كـ ASCII Math',
  'menu.copy-as-mathml': 'نسخ كـ MathML',
  'menu.paste': 'لصق',
  'menu.select-all': 'تحديد الكل',

  // Font style tooltips
  'tooltip.blackboard': 'خط الأعداد (Blackboard)',
  'tooltip.bold': 'عريض',
  'tooltip.italic': 'مائل',
  'tooltip.fraktur': 'قوطي (Fraktur)',
  'tooltip.script': 'خط يدوي (Script)',
  'tooltip.caligraphic': 'زخرفي (Calligraphic)',
  'tooltip.typewriter': 'آلة كاتبة',
  'tooltip.roman-upright': 'مستقيم (Roman)',
  'tooltip.row-by-col': '%@ × %@',

  // Colors
  'color.red': 'أحمر',
  'color.orange': 'برتقالي',
  'color.yellow': 'أصفر',
  'color.lime': 'ليموني',
  'color.green': 'أخضر',
  'color.teal': 'أزرق مخضر',
  'color.cyan': 'سماوي',
  'color.blue': 'أزرق',
  'color.indigo': 'نيلي',
  'color.purple': 'بنفسجي',
  'color.magenta': 'أرجواني',
  'color.black': 'أسود',
  'color.dark-grey': 'رمادي داكن',
  'color.grey': 'رمادي',
  'color.light-grey': 'رمادي فاتح',
  'color.white': 'أبيض',
}

let isRegistered = false

export function applyMathLiveLocale(MathfieldElementCtor, isArabic = true) {
  if (!MathfieldElementCtor) return
  if (!isRegistered) {
    MathfieldElementCtor.strings = { ar: ARABIC_MATHLIVE_STRINGS }
    isRegistered = true
  }
  const targetLocale = isArabic ? 'ar' : 'en'
  if (MathfieldElementCtor.locale !== targetLocale) {
    MathfieldElementCtor.locale = targetLocale
  }
}
