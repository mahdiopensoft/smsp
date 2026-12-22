/**
 * Textbook-Grade Layered Vector Biology Templates (Neuron, Spinal Cord, Heart — 100% Offline).
 * Coordinate space: 520 × 400. Stage offset is (+90, +30) inside 700 × 460 canvas.
 */

export const BIO_ANATOMY_TEMPLATES = {
  neuron: {
    title: 'تركيب الخلية العصبية النموذجية',
    svg: `
      <defs>
        <radialGradient id="nrSoma" cx="45%" cy="45%" r="55%">
          <stop offset="0%" stop-color="#e0e7ff"/>
          <stop offset="100%" stop-color="#818cf8"/>
        </radialGradient>
        <linearGradient id="nrMyelin" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stop-color="#fef08a"/>
          <stop offset="100%" stop-color="#eab308"/>
        </linearGradient>
      </defs>
      <rect width="520" height="400" fill="#ffffff"/>
      <!-- Dendrites (branched tapered arborization) -->
      <g stroke="#3730a3" stroke-linecap="round" stroke-linejoin="round" fill="none">
        <path d="M106,174 Q74,142 54,110 M76,144 L44,142 M90,158 L92,102" stroke-width="4.5"/>
        <path d="M92,196 Q58,196 28,184 M60,196 L36,210" stroke-width="4.5"/>
        <path d="M104,224 Q72,256 48,288 M76,252 L44,250 M90,240 L94,296" stroke-width="4.5"/>
        <path d="M126,158 Q122,126 138,94 M126,242 Q122,272 140,302" stroke-width="3.8"/>
      </g>
      <!-- Cell Body (Soma) -->
      <path d="M96,198 C92,162 122,146 154,158 C176,168 182,188 192,192 L192,208 C182,212 176,232 154,242 C122,254 92,238 96,198 Z" fill="url(#nrSoma)" stroke="#312e81" stroke-width="3"/>
      <!-- Nucleus & Nucleolus -->
      <circle cx="136" cy="200" r="22" fill="#c7d2fe" stroke="#312e81" stroke-width="2.4"/>
      <circle cx="136" cy="200" r="8" fill="#312e81"/>
      <!-- Nissl bodies -->
      <g fill="#4338ca" opacity="0.55">
        <ellipse cx="114" cy="176" rx="5" ry="2.5"/><ellipse cx="158" cy="174" rx="5" ry="2.5"/>
        <ellipse cx="112" cy="224" rx="5" ry="2.5"/><ellipse cx="160" cy="228" rx="4.5" ry="2.2"/>
      </g>

      <!-- Axon Core Fiber -->
      <line x1="190" y1="200" x2="430" y2="200" stroke="#4338ca" stroke-width="6"/>
      <!-- Myelin Sheaths (Schwann Cells with visible Nodes of Ranvier + Schwann nuclei) -->
      <g>
        <rect x="200" y="176" width="48" height="48" rx="18" fill="url(#nrMyelin)" stroke="#854d0e" stroke-width="2.4"/>
        <ellipse cx="224" cy="186" rx="7" ry="3.5" fill="#713f12"/>
        <rect x="260" y="176" width="48" height="48" rx="18" fill="url(#nrMyelin)" stroke="#854d0e" stroke-width="2.4"/>
        <ellipse cx="284" cy="214" rx="7" ry="3.5" fill="#713f12"/>
        <rect x="320" y="176" width="48" height="48" rx="18" fill="url(#nrMyelin)" stroke="#854d0e" stroke-width="2.4"/>
        <ellipse cx="344" cy="186" rx="7" ry="3.5" fill="#713f12"/>
        <rect x="380" y="176" width="44" height="48" rx="18" fill="url(#nrMyelin)" stroke="#854d0e" stroke-width="2.4"/>
        <ellipse cx="402" cy="214" rx="7" ry="3.5" fill="#713f12"/>
      </g>

      <!-- Axon Terminals & Synaptic Knobs -->
      <g stroke="#3730a3" stroke-width="3.5" stroke-linecap="round" fill="none">
        <path d="M430,200 Q458,176 476,144"/>
        <path d="M430,200 Q462,188 492,178"/>
        <path d="M430,200 Q462,212 492,222"/>
        <path d="M430,200 Q458,224 476,256"/>
      </g>
      <g fill="#4f46e5" stroke="#312e81" stroke-width="1.6">
        <circle cx="478" cy="142" r="7"/><circle cx="494" cy="177" r="7"/>
        <circle cx="494" cy="223" r="7"/><circle cx="478" cy="258" r="7"/>
      </g>
      <!-- Impulse Direction Arrow -->
      <path d="M212,262 L404,262" stroke="#0f766e" stroke-width="2.4" stroke-dasharray="6 4"/>
      <polygon points="404,256 418,262 404,268" fill="#0f766e"/>
      <text x="310" y="282" text-anchor="middle" font-family="Tajawal, Arial" font-size="13" font-weight="bold" fill="#0f766e">اتجاه السيال العصبي</text>
    `,
    pins: [
      { label: '1', name: 'الزوائد الشجيرية', lx: 64, ly: 86, tx: 146, ty: 148 },
      { label: '2', name: 'جسم الخلية والنواة', lx: 222, ly: 76, tx: 226, ty: 208 },
      { label: '3', name: 'الغمد المايليني', lx: 344, ly: 76, tx: 344, ty: 206 },
      { label: '4', name: 'عقدة رانفييه', lx: 432, ly: 348, tx: 404, ty: 230 },
      { label: '5', name: 'التفرعات النهائية', lx: 638, ly: 158, tx: 572, ty: 196 },
    ],
  },

  spinal_cord: {
    title: 'مقطع عرضي للحبل الشوكي (المادة الرمادية والبيضاء)',
    svg: `
      <rect width="520" height="400" fill="#ffffff"/>
      <!-- Dorsal & Ventral Roots (behind cord border) -->
      <g fill="none" stroke-linecap="round">
        <!-- Dorsal sensory root (left & right) -->
        <path d="M168,128 C108,108 66,134 26,184" stroke="#b45309" stroke-width="11"/>
        <path d="M168,128 C108,108 66,134 26,184" stroke="#fde68a" stroke-width="5"/>
        <path d="M352,128 C412,108 454,134 494,184" stroke="#b45309" stroke-width="11"/>
        <path d="M352,128 C412,108 454,134 494,184" stroke="#fde68a" stroke-width="5"/>
        <!-- Ventral motor root (left & right) -->
        <path d="M168,272 C108,292 66,266 26,216" stroke="#1d4ed8" stroke-width="11"/>
        <path d="M168,272 C108,292 66,266 26,216" stroke="#bfdbfe" stroke-width="5"/>
        <path d="M352,272 C412,292 454,266 494,216" stroke="#1d4ed8" stroke-width="11"/>
        <path d="M352,272 C412,292 454,266 494,216" stroke="#bfdbfe" stroke-width="5"/>
      </g>
      <!-- Dorsal Root Ganglia -->
      <ellipse cx="98" cy="126" rx="22" ry="13" fill="#fef3c7" stroke="#92400e" stroke-width="2.4"/>
      <ellipse cx="422" cy="126" rx="22" ry="13" fill="#fef3c7" stroke="#92400e" stroke-width="2.4"/>

      <!-- Outer White Matter -->
      <path d="M260,70 C338,70 404,126 404,200 C404,274 338,330 260,330 C182,330 116,274 116,200 C116,126 182,70 260,70 Z" fill="#f8fafc" stroke="#334155" stroke-width="4"/>
      <!-- Dorsal median sulcus & Ventral median fissure -->
      <line x1="260" y1="70" x2="260" y2="152" stroke="#64748b" stroke-width="2.4"/>
      <path d="M254,330 L260,264 L266,330" fill="#ffffff" stroke="#334155" stroke-width="2.4"/>

      <!-- Butterfly-shaped Gray Matter (Dorsal & Ventral Horns) -->
      <path d="M196,118 C176,110 162,130 180,174 C188,194 188,208 176,226 C158,256 164,290 198,284 C224,278 232,250 238,224 L282,224 C288,250 296,278 322,284 C356,290 362,256 344,226 C332,208 332,194 340,174 C358,130 344,110 324,118 C298,130 290,158 282,178 L238,178 C230,158 222,130 196,118 Z" fill="#94a3b8" stroke="#334155" stroke-width="2.8" stroke-linejoin="round"/>
      <!-- Central Canal -->
      <circle cx="260" cy="201" r="8.5" fill="#ffffff" stroke="#1e293b" stroke-width="2.4"/>
      <text x="260" y="54" text-anchor="middle" font-family="Tajawal, Arial" font-size="13" font-weight="bold" fill="#334155">الناحية الظهرية</text>
      <text x="260" y="354" text-anchor="middle" font-family="Tajawal, Arial" font-size="13" font-weight="bold" fill="#334155">الناحية البطنية</text>
    `,
    pins: [
      { label: '1', name: 'المادة البيضاء', lx: 64, ly: 82, tx: 295, ty: 120 },
      { label: '2', name: 'المادة الرمادية (قرن ظهري)', lx: 64, ly: 230, tx: 284, ty: 214 },
      { label: '3', name: 'العقدة الحسية (جذر ظهري)', lx: 636, ly: 88, tx: 512, ty: 152 },
      { label: '4', name: 'القناة المركزية', lx: 636, ly: 222, tx: 358, ty: 231 },
      { label: '5', name: 'الجذر البطني (حركي)', lx: 636, ly: 336, tx: 528, ty: 294 },
    ],
  },

  heart: {
    title: 'المخطط التشريحي لحجرات القلب الأربعة',
    svg: `
      <defs>
        <linearGradient id="htBlue" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#93c5fd"/><stop offset="100%" stop-color="#2563eb"/>
        </linearGradient>
        <linearGradient id="htRed" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#fca5a5"/><stop offset="100%" stop-color="#dc2626"/>
        </linearGradient>
      </defs>
      <rect width="520" height="400" fill="#ffffff"/>
      <!-- Superior & Inferior Vena Cava (Deoxygenated - Blue) -->
      <path d="M168,36 L168,142 L202,142 L202,36 Z" fill="#60a5fa" stroke="#1e3a8a" stroke-width="2.6"/>
      <path d="M174,300 L174,368 L206,368 L206,300 Z" fill="#60a5fa" stroke="#1e3a8a" stroke-width="2.6"/>
      <!-- Aorta Arch (Oxygenated - Red) -->
      <path d="M254,132 C254,48 338,48 346,120 L316,124 C310,78 282,80 282,132 Z" fill="#ef4444" stroke="#7f1d1d" stroke-width="2.6"/>
      <!-- Aorta Top Branches -->
      <path d="M276,66 L276,34 M300,62 L300,34 M324,70 L324,38" stroke="#dc2626" stroke-width="10" stroke-linecap="round"/>
      <!-- Pulmonary Artery (Blue) -->
      <path d="M236,158 C236,92 198,86 144,90" fill="none" stroke="#2563eb" stroke-width="18" stroke-linecap="round"/>
      <path d="M236,158 C236,92 198,86 144,90" fill="none" stroke="#93c5fd" stroke-width="8" stroke-linecap="round"/>
      <!-- Pulmonary Veins (Red) -->
      <path d="M362,152 L422,144 M368,176 L422,174" stroke="#dc2626" stroke-width="10" stroke-linecap="round"/>

      <!-- Outer Muscular Heart Contour -->
      <path d="M262,118 C170,90 120,166 148,252 C172,320 242,366 286,374 C334,358 394,296 392,216 C390,148 338,98 262,118 Z" fill="#991b1b" stroke="#450a0a" stroke-width="3.5"/>
      <!-- Right Chambers (viewer left — Blue deoxygenated) -->
      <path d="M160,152 Q188,128 248,136 L252,208 L158,208 Z" fill="url(#htBlue)" stroke="#1e3a8a" stroke-width="2.2"/>
      <path d="M162,216 L254,216 L266,348 Q206,318 162,216 Z" fill="url(#htBlue)" stroke="#1e3a8a" stroke-width="2.2"/>
      <!-- Left Chambers (viewer right — Red oxygenated, thicker wall!) -->
      <path d="M268,134 Q332,126 364,162 L364,206 L270,206 Z" fill="url(#htRed)" stroke="#7f1d1d" stroke-width="2.2"/>
      <path d="M274,216 L360,216 C362,284 328,336 284,352 Z" fill="url(#htRed)" stroke="#7f1d1d" stroke-width="2.2"/>
      <!-- Interventricular Septum -->
      <path d="M254,132 L272,356" stroke="#7f1d1d" stroke-width="11" stroke-linecap="round"/>
      <!-- Valves (Tricuspid & Mitral flaps) -->
      <path d="M174,210 L206,226 L238,210" fill="none" stroke="#ffffff" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M288,210 L318,226 L346,210" fill="none" stroke="#ffffff" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
      <!-- Direction arrows inside chambers -->
      <path d="M204,166 L204,202 M204,232 L222,286" stroke="#eff6ff" stroke-width="2.6" stroke-linecap="round"/>
      <path d="M318,166 L318,200 M318,232 L308,286" stroke="#fef2f2" stroke-width="2.6" stroke-linecap="round"/>
    `,
    pins: [
      { label: '1', name: 'الأذين الأيمن', lx: 64, ly: 175, tx: 292, ty: 202 },
      { label: '2', name: 'البطين الأيمن', lx: 64, ly: 296, tx: 300, ty: 298 },
      { label: '3', name: 'الأبهر (الأورطي)', lx: 636, ly: 82, tx: 422, ty: 108 },
      { label: '4', name: 'الأذين الأيسر', lx: 636, ly: 194, tx: 416, ty: 200 },
      { label: '5', name: 'البطين الأيسر', lx: 636, ly: 318, tx: 414, ty: 306 },
    ],
  },
}
