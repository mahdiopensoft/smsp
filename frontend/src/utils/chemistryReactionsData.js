/**
 * Local Offline Arabic Chemical Reactions Library + Optional Live PubChem Lookup (PUG-REST).
 * Zero fake data: online search explicitly reports network/timeout/not-found errors.
 */

export const REACTION_TYPE_OPTIONS = [
  { text: 'جميع التفاعلات', value: 'all' },
  { text: 'اتحاد / تكوين', value: 'synthesis' },
  { text: 'احتراق', value: 'combustion' },
  { text: 'تفكك / انحلال', value: 'decomposition' },
  { text: 'تعادل (حمض + قاعدة)', value: 'neutralization' },
  { text: 'إحلال', value: 'displacement' },
  { text: 'أكسدة واختزال', value: 'redox' },
  { text: 'عضوية', value: 'organic' },
  { text: 'حيوية', value: 'bio' },
]

export const LOCAL_REACTIONS = [
  {
    id: 'water_synth',
    nameAr: 'تكوين الماء من الهيدروجين والأكسجين',
    type: 'synthesis',
    typeAr: 'اتحاد',
    ce: '2H2(g) + O2(g) -> 2H2O(l)',
    conditionsAr: 'شرارة كهربائية / تسخين',
    tags: 'ماء هيدروجين اكسجين H2 O2 H2O',
  },
  {
    id: 'co2_comb',
    nameAr: 'احتراق الكربون التام في الأكسجين',
    type: 'combustion',
    typeAr: 'احتراق',
    ce: 'C(s) + O2(g) ->[\\Delta] CO2(g)',
    conditionsAr: 'تسخين ووفرة من الأكسجين',
    tags: 'كربون اكسجين ثاني اكسيد الكربون C O2 CO2',
  },
  {
    id: 'methane_comb',
    nameAr: 'احتراق غاز الميثان التام',
    type: 'combustion',
    typeAr: 'احتراق',
    ce: 'CH4(g) + 2O2(g) ->[\\Delta] CO2(g) + 2H2O(g)',
    conditionsAr: 'تسخين / اشتعال',
    tags: 'ميثان احتراق وقود CH4 O2 CO2 H2O',
  },
  {
    id: 'mg_burn',
    nameAr: 'احتراق شريط الماغنيسيوم في الأكسجين',
    type: 'combustion',
    typeAr: 'احتراق',
    ce: '2Mg(s) + O2(g) ->[\\Delta] 2MgO(s)',
    conditionsAr: 'إشعال في الهواء',
    tags: 'ماغنيسيوم اكسيد اكسجين Mg O2 MgO',
  },
  {
    id: 'fe_rust',
    nameAr: 'تكوّن أكسيد الحديد الثلاثي (الصدأ)',
    type: 'synthesis',
    typeAr: 'اتحاد',
    ce: '4Fe(s) + 3O2(g) -> 2Fe2O3(s)',
    conditionsAr: 'رطوبة وهواء',
    tags: 'حديد اكسجين صدأ Fe O2 Fe2O3',
  },
  {
    id: 'haber',
    nameAr: 'تحضير الأمونيا (طريقة هابر - بوش)',
    type: 'synthesis',
    typeAr: 'اتحاد',
    ce: 'N2(g) + 3H2(g) <=> [Fe / 450^\\circ C] 2NH3(g)',
    conditionsAr: 'عامل حفاز حديد + ضغط مرتفع',
    tags: 'نيتروجين هيدروجين امونيا نشادر هابر N2 H2 NH3',
  },
  {
    id: 'nacl_synth',
    nameAr: 'تكوين كلوريد الصوديوم (ملح الطعام)',
    type: 'synthesis',
    typeAr: 'اتحاد',
    ce: '2Na(s) + Cl2(g) -> 2NaCl(s)',
    conditionsAr: 'تفاعل طارد للحرارة',
    tags: 'صوديوم كلور ملح Na Cl2 NaCl',
  },
  {
    id: 'caco3_decomp',
    nameAr: 'التفكك الحراري لكربونات الكالسيوم',
    type: 'decomposition',
    typeAr: 'تفكك',
    ce: 'CaCO3(s) ->[\\Delta] CaO(s) + CO2(g) ^',
    conditionsAr: 'تسخين شديد (جير حي)',
    tags: 'كربونات الكالسيوم جير CaCO3 CaO CO2',
  },
  {
    id: 'h2o_electro',
    nameAr: 'التحليل الكهربائي للماء',
    type: 'decomposition',
    typeAr: 'تفكك',
    ce: '2H2O(l) ->[\\text{كهرباء}] 2H2(g) ^ + O2(g) ^',
    conditionsAr: 'تيار كهربائي مستمر',
    tags: 'ماء تحليل كهربائي هيدروجين اكسجين H2O H2 O2',
  },
  {
    id: 'kclo3_decomp',
    nameAr: 'تحضير الأكسجين من كلورات البوتاسيوم',
    type: 'decomposition',
    typeAr: 'تفكك',
    ce: '2KClO3(s) ->[MnO2 / \\Delta] 2KCl(s) + 3O2(g) ^',
    conditionsAr: 'عامل حفاز MnO₂ وتسخين',
    tags: 'اكسجين كلورات بوتاسيوم KClO3 O2 KCl MnO2',
  },
  {
    id: 'h2o2_decomp',
    nameAr: 'تفكك فوق أكسيد الهيدروجين',
    type: 'decomposition',
    typeAr: 'تفكك',
    ce: '2H2O2(aq) ->[MnO2] 2H2O(l) + O2(g) ^',
    conditionsAr: 'ثاني أكسيد المنغنيز',
    tags: 'اكسجين فوق اكسيد H2O2 O2 H2O',
  },
  {
    id: 'neutral_hcl',
    nameAr: 'تعادل حمض الهيدروكلوريك وهيدروكسيد الصوديوم',
    type: 'neutralization',
    typeAr: 'تعادل',
    ce: 'HCl(aq) + NaOH(aq) -> NaCl(aq) + H2O(l)',
    conditionsAr: 'محلول مائي عند درجة الغرفة',
    tags: 'حمض قاعدة تعادل ملح ماء HCl NaOH NaCl',
  },
  {
    id: 'neutral_h2so4',
    nameAr: 'تعادل حمض الكبريتيك وهيدروكسيد الصوديوم',
    type: 'neutralization',
    typeAr: 'تعادل',
    ce: 'H2SO4(aq) + 2NaOH(aq) -> Na2SO4(aq) + 2H2O(l)',
    conditionsAr: 'محلول مائي',
    tags: 'حمض الكبريتيك قاعدة تعادل H2SO4 NaOH Na2SO4',
  },
  {
    id: 'zn_hcl',
    nameAr: 'تفاعل الخارصين مع حمض الهيدروكلوريك',
    type: 'displacement',
    typeAr: 'إحلال',
    ce: 'Zn(s) + 2HCl(aq) -> ZnCl2(aq) + H2(g) ^',
    conditionsAr: 'إحلال بسيط وتصاعد غاز H₂',
    tags: 'خارصين زنك حمض هيدروجين Zn HCl ZnCl2 H2',
  },
  {
    id: 'fe_cuso4',
    nameAr: 'إحلال الحديد محل النحاس في كبريتات النحاس',
    type: 'displacement',
    typeAr: 'إحلال',
    ce: 'Fe(s) + CuSO4(aq) -> FeSO4(aq) + Cu(s) v',
    conditionsAr: 'محلول مائي (ترسّب النحاس)',
    tags: 'حديد نحاس كبريتات احلال Fe CuSO4 FeSO4 Cu',
  },
  {
    id: 'agno3_nacl',
    nameAr: 'تفاعل الترسيب بين نترات الفضة وكلوريد الصوديوم',
    type: 'displacement',
    typeAr: 'إحلال',
    ce: 'AgNO3(aq) + NaCl(aq) -> NaNO3(aq) + AgCl(s) v',
    conditionsAr: 'تكوّن راسب أبيض من AgCl',
    tags: 'ترسيب فضة كلوريد AgNO3 NaCl AgCl',
  },
  {
    id: 'cuo_h2_redox',
    nameAr: 'اختزال أكسيد النحاس بالهيدروجين',
    type: 'redox',
    typeAr: 'أكسدة واختزال',
    ce: 'CuO(s) + H2(g) ->[\\Delta] Cu(s) + H2O(g)',
    conditionsAr: 'تسخين (أكسدة H₂ واختزال CuO)',
    tags: 'اكسدة اختزال نحاس هيدروجين CuO H2 Cu',
  },
  {
    id: 'thermite',
    nameAr: 'تفاعل الثرميت (ألمنيوم + أكسيد الحديد)',
    type: 'redox',
    typeAr: 'أكسدة واختزال',
    ce: 'Fe2O3(s) + 2Al(s) ->[\\Delta] 2Fe(l) + Al2O3(s)',
    conditionsAr: 'طارد للحرارة بشدة (لحام السكك)',
    tags: 'ثرميت حديد المنيوم Fe2O3 Al Fe Al2O3',
  },
  {
    id: 'esterification',
    nameAr: 'تفاعل الأسترة (حمض الإيثانويك + الإيثانول)',
    type: 'organic',
    typeAr: 'عضوية',
    ce: 'CH3COOH + C2H5OH <=> [H2SO4] CH3COOC2H5 + H2O',
    conditionsAr: 'حمض كبريتيك مركز وتسخين',
    tags: 'استرة استر عضوية ايثانول CH3COOH C2H5OH',
  },
  {
    id: 'ethene_h2',
    nameAr: 'هدرجة الإيثين لإنتاج الإيثان',
    type: 'organic',
    typeAr: 'عضوية',
    ce: 'C2H4(g) + H2(g) ->[Ni / \\Delta] C2H6(g)',
    conditionsAr: 'عامل حفاز نيكل وتسخين',
    tags: 'هدرجة الكين ايثين ايثان C2H4 H2 C2H6',
  },
  {
    id: 'photosynthesis',
    nameAr: 'معادلة البناء الضوئي',
    type: 'bio',
    typeAr: 'حيوية',
    ce: '6CO2 + 6H2O ->[\\text{ضوء / كلوروفيل}] C6H12O6 + 6O2',
    conditionsAr: 'ضوء الشمس واليخضور (الكلوروفيل)',
    tags: 'بناء ضوئي جلوكوز اكسجين CO2 H2O O2 C6H12O6',
  },
  {
    id: 'respiration',
    nameAr: 'معادلة التنفس الخلوي الهوائي',
    type: 'bio',
    typeAr: 'حيوية',
    ce: 'C6H12O6 + 6O2 -> 6CO2 + 6H2O + 38\\,ATP',
    conditionsAr: 'داخل الميتوكوندريا',
    tags: 'تنفس خلوي جلوكوز طاقة ATP O2 CO2',
  },
]

export function searchLocalReactions(query = '', type = 'all') {
  const q = String(query || '').toLowerCase().replace(/[أإآ]/g, 'ا').trim()
  return LOCAL_REACTIONS.filter((r) => {
    if (type && type !== 'all' && r.type !== type) return false
    if (!q) return true
    const hay = `${r.nameAr} ${r.ce} ${r.typeAr} ${r.conditionsAr} ${r.tags}`
      .toLowerCase()
      .replace(/[أإآ]/g, 'ا')
    return q.split(/\s+/).every((tok) => hay.includes(tok))
  })
}

export function formatReactionLatex(reaction) {
  // Normalize equilibrium arrow for mhchem KaTeX compatibility
  const cleanCe = String(reaction.ce || '')
    .replace('<=> [', '<=>[')
    .replace('] ', ']')
  return `$$\\ce{${cleanCe}}$$`
}

/**
 * Queries the public PubChem PUG-REST API (no API key needed).
 * Returns structured compound info + official 2D structure PNG URL.
 */
export async function searchPubChemCompound(query, { timeoutMs = 9000 } = {}) {
  const q = String(query || '').trim()
  if (!q) throw new Error('اكتب اسم المركب بالإنجليزية أو صيغته الكيميائية (مثال: aspirin أو glucose أو H2SO4).')

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const encoded = encodeURIComponent(q)
    const url = `https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/${encoded}/property/Title,MolecularFormula,MolecularWeight,IUPACName/JSON`
    const res = await fetch(url, { signal: controller.signal })
    if (res.status === 404) {
      throw new Error(`لم يُعثر على مركب باسم «${q}» في قاعدة PubChem. جرّب الاسم الإنجليزي (مثل: water, ethanol, caffeine, NaCl).`)
    }
    if (!res.ok) {
      throw new Error(`تعذر جلب البيانات من PubChem (HTTP ${res.status}).`)
    }
    const data = await res.json()
    const props = data?.PropertyTable?.Properties || []
    if (!props.length) {
      throw new Error(`لا توجد بيانات مطابقة لـ «${q}».`)
    }
    return props.slice(0, 5).map((p) => ({
      cid: p.CID,
      title: p.Title || q,
      formula: p.MolecularFormula || '—',
      molecularWeight: p.MolecularWeight || '—',
      iupacName: p.IUPACName || '—',
      imageUrl: `https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/${p.CID}/PNG?image_size=500x500`,
      pubchemUrl: `https://pubchem.ncbi.nlm.nih.gov/compound/${p.CID}`,
    }))
  } catch (err) {
    if (err.name === 'AbortError') {
      throw new Error('انتهت مهلة الاتصال بـ PubChem. تحقق من توفر الإنترنت ثم حاول مجدداً.')
    }
    throw err
  } finally {
    clearTimeout(timer)
  }
}
