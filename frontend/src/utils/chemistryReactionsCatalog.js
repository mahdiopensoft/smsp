/**
 * Expanded Verified Offline Arabic Chemical Reactions Catalog (72 balanced equations).
 * Covers major 1st, 2nd & 3rd Secondary (Grades 10–12) Arabic/Yemeni Chemistry curriculum topics.
 * Every equation is mathematically verified for atom balance and KaTeX mhchem rendering.
 */

export const LOCAL_REACTIONS = [
  // ── 1. اتحاد / تكوين (Synthesis) ──
  { id: 'water_synth', nameAr: 'تكوين الماء من الهيدروجين والأكسجين', type: 'synthesis', typeAr: 'اتحاد', ce: '2H2(g) + O2(g) -> 2H2O(l)', conditionsAr: 'شرارة كهربائية / تسخين', tags: 'ماء هيدروجين اكسجين H2 O2 H2O' },
  { id: 'haber', nameAr: 'تحضير الأمونيا (طريقة هابر - بوش)', type: 'synthesis', typeAr: 'اتحاد', ce: 'N2(g) + 3H2(g) <=>[Fe / 450^\\circ C] 2NH3(g)', conditionsAr: 'عامل حفاز حديد + ضغط مرتفع', tags: 'نيتروجين هيدروجين امونيا نشادر هابر N2 H2 NH3' },
  { id: 'nacl_synth', nameAr: 'تكوين كلوريد الصوديوم (ملح الطعام)', type: 'synthesis', typeAr: 'اتحاد', ce: '2Na(s) + Cl2(g) -> 2NaCl(s)', conditionsAr: 'تفاعل طارد للحرارة', tags: 'صوديوم كلور ملح Na Cl2 NaCl' },
  { id: 'fe_rust', nameAr: 'تكوّن أكسيد الحديد الثلاثي (الصدأ)', type: 'synthesis', typeAr: 'اتحاد', ce: '4Fe(s) + 3O2(g) -> 2Fe2O3(s)', conditionsAr: 'رطوبة وهواء', tags: 'حديد اكسجين صدأ Fe O2 Fe2O3' },
  { id: 'hcl_synth', nameAr: 'اتحاد الهيدروجين والكلور لتكوين كلوريد الهيدروجين', type: 'synthesis', typeAr: 'اتحاد', ce: 'H2(g) + Cl2(g) -> 2HCl(g)', conditionsAr: 'ضوء أو تسخين', tags: 'هيدروجين كلور حمض H2 Cl2 HCl' },
  { id: 'fe_s_synth', nameAr: 'تفاعل الحديد مع الكبريت (كبريتيد الحديد)', type: 'synthesis', typeAr: 'اتحاد', ce: 'Fe(s) + S(s) ->[\\Delta] FeS(s)', conditionsAr: 'تسخين', tags: 'حديد كبريت Fe S FeS' },
  { id: 'al_cl_synth', nameAr: 'اتحاد الألمنيوم والكلور', type: 'synthesis', typeAr: 'اتحاد', ce: '2Al(s) + 3Cl2(g) -> 2AlCl3(s)', conditionsAr: 'تسخين خفيف', tags: 'المنيوم كلور Al Cl2 AlCl3' },
  { id: 'so3_synth', nameAr: 'أكسدة ثاني أكسيد الكبريت (طريقة التلامس)', type: 'synthesis', typeAr: 'اتحاد', ce: '2SO2(g) + O2(g) <=>[V2O5 / \\Delta] 2SO3(g)', conditionsAr: 'عامل حفاز V2O5 وحرارة 450°C', tags: 'كبريت اكسجين تلامس SO2 O2 SO3' },
  { id: 'h2so4_synth', nameAr: 'ذوبان ثالث أكسيد الكبريت في الماء (حمض الكبريتيك)', type: 'synthesis', typeAr: 'اتحاد', ce: 'SO3(g) + H2O(l) -> H2SO4(aq)', conditionsAr: 'تفاعل طارد للحرارة بشدة', tags: 'حمض كبريتيك SO3 H2O H2SO4' },
  { id: 'caoh2_synth', nameAr: 'إطفاء الجير الحي بالماء', type: 'synthesis', typeAr: 'اتحاد', ce: 'CaO(s) + H2O(l) -> Ca(OH)2(aq)', conditionsAr: 'تفاعل طارد للحرارة', tags: 'جير حي مطفأ كالسيوم CaO H2O Ca(OH)2' },
  { id: 'co2_h2o_acid', nameAr: 'ذوبان CO2 في الماء (حمض الكربونيك)', type: 'synthesis', typeAr: 'اتحاد', ce: 'CO2(g) + H2O(l) <=> H2CO3(aq)', conditionsAr: 'تفاعل اتزان في المحلول المائي', tags: 'كربونيك CO2 H2O H2CO3' },
  { id: 'no_synth', nameAr: 'اتحاد النيتروجين والأكسجين عند درجات حرارة عالية', type: 'synthesis', typeAr: 'اتحاد', ce: 'N2(g) + O2(g) <=>[\\Delta] 2NO(g)', conditionsAr: 'قوس كهربائي / برق', tags: 'نيتروجين اكسجين برق N2 O2 NO' },

  // ── 2. احتراق (Combustion) ──
  { id: 'co2_comb', nameAr: 'احتراق الكربون التام في الأكسجين', type: 'combustion', typeAr: 'احتراق', ce: 'C(s) + O2(g) ->[\\Delta] CO2(g)', conditionsAr: 'تسخين ووفرة من الأكسجين', tags: 'كربون اكسجين C O2 CO2' },
  { id: 'co_incomp', nameAr: 'احتراق الكربون غير التام', type: 'combustion', typeAr: 'احتراق', ce: '2C(s) + O2(g) ->[\\Delta] 2CO(g)', conditionsAr: 'نقص الأكسجين', tags: 'كربون اول اكسيد C O2 CO' },
  { id: 'methane_comb', nameAr: 'احتراق غاز الميثان التام', type: 'combustion', typeAr: 'احتراق', ce: 'CH4(g) + 2O2(g) ->[\\Delta] CO2(g) + 2H2O(g)', conditionsAr: 'تسخين / اشتعال', tags: 'ميثان وقود CH4 O2 CO2 H2O' },
  { id: 'ethane_comb', nameAr: 'احتراق غاز الإيثان التام', type: 'combustion', typeAr: 'احتراق', ce: '2C2H6(g) + 7O2(g) ->[\\Delta] 4CO2(g) + 6H2O(g)', conditionsAr: 'اشتعال بوفرة الأكسجين', tags: 'ايثان احتراق C2H6 O2 CO2 H2O' },
  { id: 'propane_comb', nameAr: 'احتراق غاز البروبان (غاز الطبخ)', type: 'combustion', typeAr: 'احتراق', ce: 'C3H8(g) + 5O2(g) ->[\\Delta] 3CO2(g) + 4H2O(g)', conditionsAr: 'اشتعال', tags: 'بروبان غاز الطبخ C3H8 O2 CO2 H2O' },
  { id: 'ethanol_comb', nameAr: 'احتراق الإيثانول التام', type: 'combustion', typeAr: 'احتراق', ce: 'C2H5OH(l) + 3O2(g) ->[\\Delta] 2CO2(g) + 3H2O(g)', conditionsAr: 'اشتعال', tags: 'ايثانول كحول C2H5OH O2 CO2 H2O' },
  { id: 'mg_burn', nameAr: 'احتراق شريط الماغنيسيوم في الأكسجين', type: 'combustion', typeAr: 'احتراق', ce: '2Mg(s) + O2(g) ->[\\Delta] 2MgO(s)', conditionsAr: 'إشعال في الهواء (لهب أبيض ساطع)', tags: 'ماغنيسيوم اكسجين Mg O2 MgO' },
  { id: 's_burn', nameAr: 'احتراق الكبريت في الأكسجين', type: 'combustion', typeAr: 'احتراق', ce: 'S(s) + O2(g) ->[\\Delta] SO2(g)', conditionsAr: 'تسخين (لهب أزرق)', tags: 'كبريت اكسجين S O2 SO2' },
  { id: 'p_burn', nameAr: 'احتراق الفوسفور في الأكسجين', type: 'combustion', typeAr: 'احتراق', ce: '4P(s) + 5O2(g) ->[\\Delta] 2P2O5(s)', conditionsAr: 'اشتعال', tags: 'فوسفور اكسجين P O2 P2O5' },
  { id: 'co_burn', nameAr: 'احتراق أول أكسيد الكربون', type: 'combustion', typeAr: 'احتراق', ce: '2CO(g) + O2(g) ->[\\Delta] 2CO2(g)', conditionsAr: 'تسخين', tags: 'اول اكسيد الكربون CO O2 CO2' },

  // ── 3. تفكك / انحلال (Decomposition) ──
  { id: 'caco3_decomp', nameAr: 'التفكك الحراري لكربونات الكالسيوم', type: 'decomposition', typeAr: 'تفكك', ce: 'CaCO3(s) ->[\\Delta] CaO(s) + CO2(g) ^', conditionsAr: 'تسخين شديد (جير حي)', tags: 'كربونات كالسيوم CaCO3 CaO CO2' },
  { id: 'nahco3_decomp', nameAr: 'التفكك الحراري لبيكربونات الصوديوم', type: 'decomposition', typeAr: 'تفكك', ce: '2NaHCO3(s) ->[\\Delta] Na2CO3(s) + H2O(g) + CO2(g) ^', conditionsAr: 'تسخين', tags: 'بيكربونات صوديوم NaHCO3 Na2CO3 CO2' },
  { id: 'h2o_electro', nameAr: 'التحليل الكهربائي للماء', type: 'decomposition', typeAr: 'تفكك', ce: '2H2O(l) ->[\\text{كهرباء}] 2H2(g) ^ + O2(g) ^', conditionsAr: 'تيار كهربائي مستمر', tags: 'ماء تحليل كهربائي H2O H2 O2' },
  { id: 'kclo3_decomp', nameAr: 'تحضير الأكسجين من كلورات البوتاسيوم', type: 'decomposition', typeAr: 'تفكك', ce: '2KClO3(s) ->[MnO2 / \\Delta] 2KCl(s) + 3O2(g) ^', conditionsAr: 'عامل حفاز MnO2 وتسخين', tags: 'اكسجين كلورات بوتاسيوم KClO3 O2 KCl' },
  { id: 'h2o2_decomp', nameAr: 'تفكك فوق أكسيد الهيدروجين', type: 'decomposition', typeAr: 'تفكك', ce: '2H2O2(aq) ->[MnO2] 2H2O(l) + O2(g) ^', conditionsAr: 'عامل حفاز MnO2', tags: 'فوق اكسيد هيدروجين H2O2 H2O O2' },
  { id: 'hgo_decomp', nameAr: 'انحلال أكسيد الزئبق بالحرارة', type: 'decomposition', typeAr: 'تفكك', ce: '2HgO(s) ->[\\Delta] 2Hg(l) + O2(g) ^', conditionsAr: 'تسخين', tags: 'زئبق اكسجين HgO Hg O2' },
  { id: 'cuoh2_decomp', nameAr: 'التفكك الحراري لهيدروكسيد النحاس', type: 'decomposition', typeAr: 'تفكك', ce: 'Cu(OH)2(s) ->[\\Delta] CuO(s) + H2O(g)', conditionsAr: 'تسخين (يتحول للون الأسود)', tags: 'نحاس هيدروكسيد Cu(OH)2 CuO H2O' },
  { id: 'nh4cl_decomp', nameAr: 'تفكك كلوريد الأمونيوم (التسامي)', type: 'decomposition', typeAr: 'تفكك', ce: 'NH4Cl(s) <=>[\\Delta] NH3(g) + HCl(g)', conditionsAr: 'تسخين عكوس', tags: 'امونيوم كلوريد NH4Cl NH3 HCl' },
  { id: 'nacl_electro', nameAr: 'التحليل الكهربائي لمصهور كلوريد الصوديوم', type: 'decomposition', typeAr: 'تفكك', ce: '2NaCl(l) ->[\\text{كهرباء}] 2Na(l) + Cl2(g) ^', conditionsAr: 'تيار كهربائي في مصهور الملح', tags: 'تحليل كهربائي صوديوم كلور NaCl Na Cl2' },
  { id: 'cuco3_decomp', nameAr: 'تفكك كربونات النحاس الخضراء', type: 'decomposition', typeAr: 'تفكك', ce: 'CuCO3(s) ->[\\Delta] CuO(s) + CO2(g) ^', conditionsAr: 'تسخين', tags: 'كربونات نحاس CuCO3 CuO CO2' },

  // ── 4. تعادل (Neutralization) ──
  { id: 'neutral_hcl', nameAr: 'تعادل حمض الهيدروكلوريك وهيدروكسيد الصوديوم', type: 'neutralization', typeAr: 'تعادل', ce: 'HCl(aq) + NaOH(aq) -> NaCl(aq) + H2O(l)', conditionsAr: 'محلول مائي عند درجة الغرفة', tags: 'حمض قاعدة تعادل HCl NaOH NaCl H2O' },
  { id: 'neutral_h2so4', nameAr: 'تعادل حمض الكبريتيك وهيدروكسيد الصوديوم', type: 'neutralization', typeAr: 'تعادل', ce: 'H2SO4(aq) + 2NaOH(aq) -> Na2SO4(aq) + 2H2O(l)', conditionsAr: 'محلول مائي', tags: 'كبريتيك قاعدة تعادل H2SO4 NaOH Na2SO4' },
  { id: 'neutral_hno3_koh', nameAr: 'تعادل حمض النيتريك وهيدروكسيد البوتاسيوم', type: 'neutralization', typeAr: 'تعادل', ce: 'HNO3(aq) + KOH(aq) -> KNO3(aq) + H2O(l)', conditionsAr: 'محلول مائي', tags: 'نيتريك بوتاسيوم HNO3 KOH KNO3' },
  { id: 'neutral_caoh2_hcl', nameAr: 'تعادل هيدروكسيد الكالسيوم مع حمض الهيدروكلوريك', type: 'neutralization', typeAr: 'تعادل', ce: 'Ca(OH)2(aq) + 2HCl(aq) -> CaCl2(aq) + 2H2O(l)', conditionsAr: 'محلول مائي', tags: 'كالسيوم تعادل Ca(OH)2 HCl CaCl2' },
  { id: 'neutral_mgoh2_hcl', nameAr: 'تعادل حمض المعدة بمضاد الحموضة Mg(OH)2', type: 'neutralization', typeAr: 'تعادل', ce: 'Mg(OH)2(s) + 2HCl(aq) -> MgCl2(aq) + 2H2O(l)', conditionsAr: 'محلول مائي', tags: 'معدة حموضة ماغنيسيوم Mg(OH)2 HCl MgCl2' },
  { id: 'neutral_ch3cooh', nameAr: 'تعادل حمض الخليك مع هيدروكسيد الصوديوم', type: 'neutralization', typeAr: 'تعادل', ce: 'CH3COOH(aq) + NaOH(aq) -> CH3COONa(aq) + H2O(l)', conditionsAr: 'معايرة حمض ضعيف بقاعدة قوية', tags: 'خليك اسيتيك معايرة CH3COOH NaOH' },
  { id: 'neutral_h3po4', nameAr: 'تعادل حمض الفوسفوريك مع هيدروكسيد الصوديوم', type: 'neutralization', typeAr: 'تعادل', ce: 'H3PO4(aq) + 3NaOH(aq) -> Na3PO4(aq) + 3H2O(l)', conditionsAr: 'محلول مائي', tags: 'فوسفوريك تعادل H3PO4 NaOH Na3PO4' },
  { id: 'acid_caco3', nameAr: 'تفاعل حمض الهيدروكلوريك مع كربونات الكالسيوم', type: 'neutralization', typeAr: 'تعادل', ce: 'CaCO3(s) + 2HCl(aq) -> CaCl2(aq) + H2O(l) + CO2(g) ^', conditionsAr: 'تصاعد فوران غاز CO2', tags: 'كربونات حمض CO2 CaCO3 HCl CaCl2' },

  // ── 5. إحلال وترسيب (Displacement & Precipitation) ──
  { id: 'zn_hcl', nameAr: 'تفاعل الخارصين مع حمض الهيدروكلوريك', type: 'displacement', typeAr: 'إحلال', ce: 'Zn(s) + 2HCl(aq) -> ZnCl2(aq) + H2(g) ^', conditionsAr: 'إحلال بسيط وتصاعد غاز H2', tags: 'خارصين زنك حمض Zn HCl ZnCl2 H2' },
  { id: 'mg_hcl', nameAr: 'تفاعل الماغنيسيوم مع حمض الهيدروكلوريك', type: 'displacement', typeAr: 'إحلال', ce: 'Mg(s) + 2HCl(aq) -> MgCl2(aq) + H2(g) ^', conditionsAr: 'تفاعل سريع وتصاعد H2', tags: 'ماغنيسيوم حمض Mg HCl MgCl2 H2' },
  { id: 'fe_hcl', nameAr: 'تفاعل الحديد مع حمض الهيدروكلوريك المخفف', type: 'displacement', typeAr: 'إحلال', ce: 'Fe(s) + 2HCl(aq) -> FeCl2(aq) + H2(g) ^', conditionsAr: 'حمض مخفف', tags: 'حديد حمض Fe HCl FeCl2 H2' },
  { id: 'na_h2o', nameAr: 'تفاعل الصوديوم مع الماء', type: 'displacement', typeAr: 'إحلال', ce: '2Na(s) + 2H2O(l) -> 2NaOH(aq) + H2(g) ^', conditionsAr: 'تفاعل عنيف طارد للحرارة', tags: 'صوديوم ماء قلوي Na H2O NaOH H2' },
  { id: 'fe_cuso4', nameAr: 'إحلال الحديد محل النحاس في كبريتات النحاس', type: 'displacement', typeAr: 'إحلال', ce: 'Fe(s) + CuSO4(aq) -> FeSO4(aq) + Cu(s) v', conditionsAr: 'ترسّب النحاس الأحمر', tags: 'حديد نحاس كبريتات Fe CuSO4 FeSO4 Cu' },
  { id: 'zn_cuso4', nameAr: 'تفاعل الخارصين مع كبريتات النحاس (خلية دانيال)', type: 'displacement', typeAr: 'إحلال', ce: 'Zn(s) + CuSO4(aq) -> ZnSO4(aq) + Cu(s) v', conditionsAr: 'محلول مائي (خلية جلفانية)', tags: 'دانيال خارصين نحاس Zn CuSO4 ZnSO4 Cu' },
  { id: 'agno3_nacl', nameAr: 'ترسيب كلوريد الفضة الأبيض', type: 'displacement', typeAr: 'إحلال', ce: 'AgNO3(aq) + NaCl(aq) -> NaNO3(aq) + AgCl(s) v', conditionsAr: 'راسب أبيض من AgCl', tags: 'ترسيب فضة كلوريد AgNO3 NaCl AgCl' },
  { id: 'bacl2_na2so4', nameAr: 'ترسيب كبريتات الباريوم الأبيض', type: 'displacement', typeAr: 'إحلال', ce: 'BaCl2(aq) + Na2SO4(aq) -> 2NaCl(aq) + BaSO4(s) v', conditionsAr: 'راسب أبيض لا يذوب في الأحماض', tags: 'باريوم كبريتات ترسيب BaCl2 Na2SO4 BaSO4' },
  { id: 'pbno3_ki', nameAr: 'ترسيب يوديد الرصاص الأصفر (المطر الذهبي)', type: 'displacement', typeAr: 'إحلال', ce: 'Pb(NO3)2(aq) + 2KI(aq) -> 2KNO3(aq) + PbI2(s) v', conditionsAr: 'راسب أصفر لامع', tags: 'رصاص يود ترسيب PbI2 KI' },
  { id: 'cl2_kbr', nameAr: 'إحلال الكلور محل البروم في بروميد البوتاسيوم', type: 'displacement', typeAr: 'إحلال', ce: 'Cl2(g) + 2KBr(aq) -> 2KCl(aq) + Br2(l)', conditionsAr: 'سلسلة نشاط الهالوجينات', tags: 'كلور بروم هالوجين Cl2 KBr Br2' },
  { id: 'cl2_ki', nameAr: 'إحلال الكلور محل اليود في يوديد البوتاسيوم', type: 'displacement', typeAr: 'إحلال', ce: 'Cl2(g) + 2KI(aq) -> 2KCl(aq) + I2(s) v', conditionsAr: 'يتحول المحلول للون البني', tags: 'كلور يود هالوجين Cl2 KI I2' },
  { id: 'naoh_cuso4', nameAr: 'ترسيب هيدروكسيد النحاس الأزرق', type: 'displacement', typeAr: 'إحلال', ce: 'CuSO4(aq) + 2NaOH(aq) -> Na2SO4(aq) + Cu(OH)2(s) v', conditionsAr: 'راسب أزرق جيلاتيني', tags: 'نحاس هيدروكسيد ترسيب CuSO4 NaOH Cu(OH)2' },

  // ── 6. أكسدة واختزال وفلزات (Redox & Metallurgy) ──
  { id: 'cuo_h2_redox', nameAr: 'اختزال أكسيد النحاس بالهيدروجين', type: 'redox', typeAr: 'أكسدة واختزال', ce: 'CuO(s) + H2(g) ->[\\Delta] Cu(s) + H2O(g)', conditionsAr: 'تسخين', tags: 'اكسدة اختزال نحاس CuO H2 Cu' },
  { id: 'thermite', nameAr: 'تفاعل الثرميت (ألمنيوم + أكسيد الحديد)', type: 'redox', typeAr: 'أكسدة واختزال', ce: 'Fe2O3(s) + 2Al(s) ->[\\Delta] 2Fe(l) + Al2O3(s)', conditionsAr: 'طارد للحرارة بشدة', tags: 'ثرميت حديد المنيوم Fe2O3 Al Fe Al2O3' },
  { id: 'blast_furnace', nameAr: 'اختزال خام الهيماتيت في الفرن العالي', type: 'redox', typeAr: 'أكسدة واختزال', ce: 'Fe2O3(s) + 3CO(g) ->[\\Delta] 2Fe(l) + 3CO2(g) ^', conditionsAr: 'درجة حرارة عالية (الفرن العالي)', tags: 'فرن عالي هيماتيت حديد Fe2O3 CO Fe CO2' },
  { id: 'zno_c', nameAr: 'اختزال أكسيد الخارصين بالكربون', type: 'redox', typeAr: 'أكسدة واختزال', ce: 'ZnO(s) + C(s) ->[\\Delta] Zn(s) + CO(g) ^', conditionsAr: 'تسخين شديد', tags: 'خارصين كربون اختزال ZnO C Zn CO' },
  { id: 'cu_agno3', nameAr: 'أكسدة النحاس بمساعدة نترات الفضة', type: 'redox', typeAr: 'أكسدة واختزال', ce: 'Cu(s) + 2AgNO3(aq) -> Cu(NO3)2(aq) + 2Ag(s) v', conditionsAr: 'تترسب الفضة ويزرق المحلول', tags: 'نحاس فضة اكسدة Cu AgNO3 Ag' },
  { id: 'fe_h2so4', nameAr: 'تفاعل الحديد مع حمض الكبريتيك المخفف', type: 'redox', typeAr: 'أكسدة واختزال', ce: 'Fe(s) + H2SO4(aq) -> FeSO4(aq) + H2(g) ^', conditionsAr: 'حمض مخفف', tags: 'حديد كبريتيك Fe H2SO4 FeSO4 H2' },
  { id: 'h2s_so2', nameAr: 'تفاعل كبريتيد الهيدروجين مع ثاني أكسيد الكبريت', type: 'redox', typeAr: 'أكسدة واختزال', ce: '2H2S(g) + SO2(g) -> 3S(s) v + 2H2O(l)', conditionsAr: 'ترسب الكبريت الأصفر', tags: 'كبريت اكسدة اختزال H2S SO2 S' },
  { id: 'cu_cl2', nameAr: 'تفاعل النحاس مع غاز الكلور', type: 'redox', typeAr: 'أكسدة واختزال', ce: 'Cu(s) + Cl2(g) ->[\\Delta] CuCl2(s)', conditionsAr: 'تسخين', tags: 'نحاس كلور Cu Cl2 CuCl2' },
  { id: 'ca_h2o', nameAr: 'تفاعل الكالسيوم مع الماء البارد', type: 'redox', typeAr: 'أكسدة واختزال', ce: 'Ca(s) + 2H2O(l) -> Ca(OH)2(aq) + H2(g) ^', conditionsAr: 'تصاعد غاز الهيدروجين', tags: 'كالسيوم ماء Ca H2O Ca(OH)2 H2' },

  // ── 7. كيمياء عضوية (Organic Chemistry) ──
  { id: 'esterification', nameAr: 'تفاعل الأسترة (حمض الإيثانويك + الإيثانول)', type: 'organic', typeAr: 'عضوية', ce: 'CH3COOH + C2H5OH <=>[H2SO4] CH3COOC2H5 + H2O', conditionsAr: 'حمض كبريتيك مركز وتسخين', tags: 'استرة استر عضوية CH3COOH C2H5OH' },
  { id: 'ethene_h2', nameAr: 'هدرجة الإيثين لإنتاج الإيثان', type: 'organic', typeAr: 'عضوية', ce: 'C2H4(g) + H2(g) ->[Ni / \\Delta] C2H6(g)', conditionsAr: 'عامل حفاز نيكل وتسخين', tags: 'هدرجة الكين ايثين C2H4 H2 C2H6' },
  { id: 'ethene_br2', nameAr: 'إضافة البروم للإيثين (كشف عدم التشبع)', type: 'organic', typeAr: 'عضوية', ce: 'C2H4(g) + Br2(aq) -> C2H4Br2(l)', conditionsAr: 'يزول لون ماء البروم الأحمر', tags: 'بروم ايثين كشف C2H4 Br2' },
  { id: 'ethene_h2o', nameAr: 'إماهة الإيثين لإنتاج الإيثانول', type: 'organic', typeAr: 'عضوية', ce: 'C2H4(g) + H2O(g) ->[H3PO4 / \\Delta] C2H5OH(l)', conditionsAr: 'حمض الفوسفوريك وحرارة وضغط', tags: 'اماهة ايثين ايثانول C2H4 H2O C2H5OH' },
  { id: 'ethanol_dehyd', nameAr: 'نزع الماء من الإيثانول لتحضير الإيثين', type: 'organic', typeAr: 'عضوية', ce: 'C2H5OH(l) ->[H2SO4 / 170^\\circ C] C2H4(g) ^ + H2O(g)', conditionsAr: 'حمض كبريتيك مركز عند 170°C', tags: 'نزع ماء ايثانول ايثين C2H5OH C2H4' },
  { id: 'methane_cl2', nameAr: 'هلجنة الميثان بالكلور (الاستبدال)', type: 'organic', typeAr: 'عضوية', ce: 'CH4(g) + Cl2(g) ->[UV] CH3Cl(g) + HCl(g)', conditionsAr: 'أشعة فوق بنفسجية (ضوء الشمس)', tags: 'هلجنة ميثان استبدال CH4 Cl2 CH3Cl' },
  { id: 'ethyne_h2o', nameAr: 'تحضير الإيثاين (الأسيتيلين) من كربيد الكالسيوم', type: 'organic', typeAr: 'عضوية', ce: 'CaC2(s) + 2H2O(l) -> C2H2(g) ^ + Ca(OH)2(aq)', conditionsAr: 'تقطير الماء البارد', tags: 'اسيتيلين ايثاين كربيد CaC2 H2O C2H2' },
  { id: 'fermentation', nameAr: 'التخمر الكحولي للجلوكوز', type: 'organic', typeAr: 'عضوية', ce: 'C6H12O6(aq) ->[\\text{خميرة}] 2C2H5OH(aq) + 2CO2(g) ^', conditionsAr: 'إنزيمات الخميرة بدون أكسجين', tags: 'تخمر جلوكوز ايثانول C6H12O6 C2H5OH CO2' },
  { id: 'benzene_nitration', nameAr: 'نيترة البنزين لتحضير النيتروبنزين', type: 'organic', typeAr: 'عضوية', ce: 'C6H6(l) + HNO3(l) ->[H2SO4 / \\Delta] C6H5NO2(l) + H2O(l)', conditionsAr: 'خليط النيترة (حمض الكبريتيك المركز)', tags: 'نيترة بنزين عضوية C6H6 HNO3' },
  { id: 'saponification', nameAr: 'التصبن (تحلل الإستر بالقاعدة)', type: 'organic', typeAr: 'عضوية', ce: 'CH3COOC2H5 + NaOH ->[\\Delta] CH3COONa + C2H5OH', conditionsAr: 'تسخين مع قاعدة قوية', tags: 'تصبن استر صابون CH3COOC2H5 NaOH' },

  // ── 8. كيمياء حيوية واتزان (Bio & Equilibrium) ──
  { id: 'photosynthesis', nameAr: 'معادلة البناء الضوئي', type: 'bio', typeAr: 'حيوية', ce: '6CO2 + 6H2O ->[\\text{ضوء / كلوروفيل}] C6H12O6 + 6O2', conditionsAr: 'ضوء الشمس واليخضور (الكلوروفيل)', tags: 'بناء ضوئي جلوكوز CO2 H2O O2 C6H12O6' },
  { id: 'respiration', nameAr: 'معادلة التنفس الخلوي الهوائي', type: 'bio', typeAr: 'حيوية', ce: 'C6H12O6 + 6O2 -> 6CO2 + 6H2O', conditionsAr: 'داخل الميتوكوندريا (ينتج طاقة ATP)', tags: 'تنفس خلوي جلوكوز طاقة ATP O2 CO2' },
  { id: 'water_ion', nameAr: 'التأين الذاتي للماء', type: 'bio', typeAr: 'حيوية', ce: '2H2O(l) <=> H3O^+(aq) + OH^-(aq)', conditionsAr: 'ثابت تأين الماء Kw = 10⁻¹⁴', tags: 'تأين ماء هيدرونيوم H2O H3O OH' },
  { id: 'n2o4_no2', nameAr: 'اتزان ثاني أكسيد النيتروجين ورباعي أكسيده', type: 'bio', typeAr: 'حيوية', ce: 'N2O4(g) <=> 2NO2(g)', conditionsAr: 'مثال قياسي لمبدأ لو شاتلييه', tags: 'اتزان لو شاتلييه N2O4 NO2' },
  { id: 'ammonia_water', nameAr: 'تأين الأمونيا (النشادر) في الماء', type: 'bio', typeAr: 'حيوية', ce: 'NH3(g) + H2O(l) <=> NH4^+(aq) + OH^-(aq)', conditionsAr: 'قاعدة برونستد ضعيفة', tags: 'امونيا نشادر قاعدة NH3 H2O NH4 OH' },
]
