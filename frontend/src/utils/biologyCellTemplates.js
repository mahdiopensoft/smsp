/**
 * Textbook-Grade Layered Vector Biology Templates (Cells & DNA — 100% Offline).
 * Coordinate space: 520 × 400. Every pin target (tx, ty) is mapped onto the SVG inside 700×460 stage (+90, +30 offset).
 */

export const BIO_CELL_TEMPLATES = {
  animal_cell: {
    title: 'الخلية الحيوانية النموذجية',
    svg: `
      <defs>
        <radialGradient id="acCyto" cx="48%" cy="46%" r="54%">
          <stop offset="0%" stop-color="#fff7ed"/>
          <stop offset="75%" stop-color="#ffedd5"/>
          <stop offset="100%" stop-color="#fed7aa"/>
        </radialGradient>
        <radialGradient id="acNuc" cx="42%" cy="38%" r="55%">
          <stop offset="0%" stop-color="#e9d5ff"/>
          <stop offset="100%" stop-color="#a855f7"/>
        </radialGradient>
        <linearGradient id="acMito" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#fb923c"/>
          <stop offset="100%" stop-color="#c2410c"/>
        </linearGradient>
      </defs>
      <rect width="520" height="400" fill="#ffffff"/>
      <!-- Plasma Membrane (double lipid bilayer contour) -->
      <path d="M260,36 C362,32 454,88 468,184 C480,272 414,358 296,368 C176,378 68,326 52,226 C38,128 124,42 260,36 Z" fill="url(#acCyto)" stroke="#9a3412" stroke-width="5"/>
      <path d="M260,44 C356,40 446,94 460,185 C471,268 408,350 294,360 C180,370 76,320 60,225 C47,132 129,50 260,44 Z" fill="none" stroke="#c2410c" stroke-width="1.4" stroke-dasharray="5 3"/>

      <!-- Rough Endoplasmic Reticulum (cisternae wrapping nucleus + ribosomes) -->
      <path d="M188,126 C140,128 112,175 118,225 C124,268 156,294 202,292" fill="none" stroke="#1d4ed8" stroke-width="12" stroke-linecap="round" opacity="0.22"/>
      <path d="M186,126 C140,128 114,175 120,224 C126,266 158,290 202,290 M176,142 C142,150 130,184 134,218 C138,248 162,272 194,274 M170,158 C150,168 144,192 148,214 C151,234 168,252 188,256" fill="none" stroke="#1e40af" stroke-width="3.2" stroke-linecap="round"/>
      <!-- Ribosome dots on ER -->
      <g fill="#0f172a">
        <circle cx="148" cy="136" r="2.2"/><circle cx="132" cy="156" r="2.2"/><circle cx="122" cy="184" r="2.2"/>
        <circle cx="121" cy="216" r="2.2"/><circle cx="130" cy="248" r="2.2"/><circle cx="152" cy="274" r="2.2"/>
        <circle cx="178" cy="288" r="2.2"/><circle cx="142" cy="176" r="2"/><circle cx="138" cy="204" r="2"/>
        <circle cx="156" cy="238" r="2"/><circle cx="164" cy="154" r="2"/>
      </g>

      <!-- Nucleus + Nuclear Envelope with Pores + Nucleolus -->
      <circle cx="242" cy="198" r="64" fill="url(#acNuc)" stroke="#581c87" stroke-width="3.5"/>
      <circle cx="242" cy="198" r="59" fill="none" stroke="#f3e8ff" stroke-width="2" stroke-dasharray="11 5"/>
      <!-- Chromatin threads -->
      <path d="M210,174 Q230,156 260,170 T286,204 Q276,236 244,238 T206,206" fill="none" stroke="#6b21a8" stroke-width="1.5" opacity="0.6"/>
      <circle cx="228" cy="190" r="22" fill="#581c87" stroke="#3b0764" stroke-width="2"/>
      <circle cx="222" cy="184" r="7" fill="#a855f7" opacity="0.45"/>

      <!-- Golgi Apparatus (stacked curved cisternae + budding vesicles) -->
      <g transform="translate(362,258) rotate(-14)">
        <path d="M-36,-18 C-14,-28 14,-28 36,-18" fill="none" stroke="#0f766e" stroke-width="7" stroke-linecap="round"/>
        <path d="M-42,-6 C-16,-16 16,-16 42,-6" fill="none" stroke="#14b8a6" stroke-width="7" stroke-linecap="round"/>
        <path d="M-38,6 C-14,-3 14,-3 38,6" fill="none" stroke="#0f766e" stroke-width="6.5" stroke-linecap="round"/>
        <path d="M-28,18 C-10,10 10,10 28,18" fill="none" stroke="#14b8a6" stroke-width="5.5" stroke-linecap="round"/>
        <circle cx="-44" cy="4" r="5" fill="#14b8a6" stroke="#115e59" stroke-width="1.2"/>
        <circle cx="44" cy="-14" r="4.5" fill="#14b8a6" stroke="#115e59" stroke-width="1.2"/>
        <circle cx="38" cy="18" r="4" fill="#0f766e" stroke="#115e59" stroke-width="1.2"/>
      </g>

      <!-- Mitochondria with realistic folded cristae -->
      <g transform="translate(370,132) rotate(-26)">
        <ellipse cx="0" cy="0" rx="44" ry="21" fill="url(#acMito)" stroke="#7c2d12" stroke-width="2.4"/>
        <ellipse cx="0" cy="0" rx="38" ry="15" fill="#ffedd5" stroke="#9a3412" stroke-width="1.2"/>
        <path d="M-32,0 L-22,-10 L-14,10 L-4,-11 L4,11 L14,-10 L22,10 L32,0" fill="none" stroke="#c2410c" stroke-width="2.4" stroke-linejoin="round"/>
      </g>
      <g transform="translate(212,320) rotate(12)">
        <ellipse cx="0" cy="0" rx="40" ry="18" fill="url(#acMito)" stroke="#7c2d12" stroke-width="2.4"/>
        <ellipse cx="0" cy="0" rx="34" ry="12.5" fill="#ffedd5" stroke="#9a3412" stroke-width="1.2"/>
        <path d="M-28,0 L-18,-8 L-10,8 L0,-9 L10,9 L18,-8 L28,0" fill="none" stroke="#c2410c" stroke-width="2.2" stroke-linejoin="round"/>
      </g>

      <!-- Centrioles (perpendicular barrel cylinders) -->
      <g transform="translate(316,96)">
        <rect x="-12" y="-6" width="24" height="10" rx="3" fill="#fde047" stroke="#854d0e" stroke-width="1.8"/>
        <rect x="6" y="-12" width="10" height="24" rx="3" fill="#facc15" stroke="#854d0e" stroke-width="1.8"/>
      </g>

      <!-- Lysosome & Vacuoles & Free Ribosomes -->
      <circle cx="156" cy="96" r="15" fill="#fecdd3" stroke="#be123c" stroke-width="2"/>
      <circle cx="152" cy="92" r="3" fill="#e11d48"/><circle cx="160" cy="100" r="2.5" fill="#e11d48"/>
      <circle cx="404" cy="202" r="13" fill="#e0f2fe" stroke="#0369a1" stroke-width="2"/>
      <g fill="#475569">
        <circle cx="332" cy="192" r="2.5"/><circle cx="348" cy="186" r="2.5"/><circle cx="298" cy="272" r="2.5"/>
        <circle cx="256" cy="92" r="2.5"/><circle cx="282" cy="116" r="2.5"/><circle cx="118" cy="288" r="2.5"/>
      </g>
    `,
    pins: [
      { label: '1', name: 'الغشاء البلازمي', lx: 638, ly: 66, tx: 468, ty: 88 },
      { label: '2', name: 'الميتوكوندريا', lx: 638, ly: 150, tx: 472, ty: 156 },
      { label: '3', name: 'النواة والنوية', lx: 638, ly: 235, tx: 356, ty: 226 },
      { label: '4', name: 'جهاز جولجي', lx: 638, ly: 325, tx: 468, ty: 294 },
      { label: '5', name: 'الشبكة الإندوبلازمية', lx: 62, ly: 230, tx: 214, ty: 226 },
    ],
  },

  plant_cell: {
    title: 'الخلية النباتية النموذجية',
    svg: `
      <defs>
        <linearGradient id="pcWall" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#15803d"/>
          <stop offset="100%" stop-color="#166534"/>
        </linearGradient>
        <radialGradient id="pcVac" cx="40%" cy="38%" r="60%">
          <stop offset="0%" stop-color="#f0f9ff"/>
          <stop offset="100%" stop-color="#7dd3fc"/>
        </radialGradient>
        <radialGradient id="pcNuc" cx="40%" cy="35%" r="58%">
          <stop offset="0%" stop-color="#e9d5ff"/>
          <stop offset="100%" stop-color="#9333ea"/>
        </radialGradient>
      </defs>
      <rect width="520" height="400" fill="#ffffff"/>
      <!-- Thick Cellulose Cell Wall (beveled hexagon/octagon) -->
      <polygon points="108,26 412,26 482,110 482,290 412,374 108,374 38,290 38,110" fill="#dcfce7" stroke="url(#pcWall)" stroke-width="11" stroke-linejoin="round"/>
      <!-- Plasmodesmata channels -->
      <g stroke="#dcfce7" stroke-width="4">
        <line x1="258" y1="20" x2="258" y2="34"/><line x1="482" y1="198" x2="488" y2="198"/>
        <line x1="32" y1="202" x2="44" y2="202"/><line x1="262" y1="368" x2="262" y2="380"/>
      </g>
      <!-- Inner Plasma Membrane & Cytoplasm -->
      <polygon points="116,42 404,42 466,116 466,284 404,358 116,358 54,284 54,116" fill="#fefce8" stroke="#ca8a04" stroke-width="2.6" stroke-linejoin="round"/>

      <!-- Large Central Vacuole (Tonoplast) -->
      <path d="M188,78 C295,62 392,98 400,192 C408,278 340,322 246,316 C174,310 144,264 156,192 C164,132 146,88 188,78 Z" fill="url(#pcVac)" stroke="#0284c7" stroke-width="3"/>
      <path d="M196,104 Q250,92 292,110" fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round" opacity="0.65"/>

      <!-- Nucleus pushed to the side -->
      <circle cx="122" cy="242" r="44" fill="url(#pcNuc)" stroke="#581c87" stroke-width="3"/>
      <circle cx="122" cy="242" r="39" fill="none" stroke="#f3e8ff" stroke-width="1.8" stroke-dasharray="9 4"/>
      <circle cx="116" cy="238" r="15" fill="#581c87" stroke="#3b0764" stroke-width="1.8"/>

      <!-- Chloroplasts with realistic stacked grana thylakoids -->
      <g transform="translate(422,126) rotate(48)">
        <ellipse cx="0" cy="0" rx="34" ry="18" fill="#16a34a" stroke="#14532d" stroke-width="2.2"/>
        <ellipse cx="0" cy="0" rx="28" ry="13" fill="#86efac"/>
        <g fill="#14532d">
          <rect x="-18" y="-8" width="9" height="4" rx="1.5"/><rect x="-18" y="-2" width="9" height="4" rx="1.5"/><rect x="-18" y="4" width="9" height="4" rx="1.5"/>
          <rect x="-4" y="-9" width="9" height="4" rx="1.5"/><rect x="-4" y="-3" width="9" height="4" rx="1.5"/><rect x="-4" y="3" width="9" height="4" rx="1.5"/>
          <rect x="10" y="-6" width="9" height="4" rx="1.5"/><rect x="10" y="0" width="9" height="4" rx="1.5"/>
        </g>
        <line x1="-10" y1="0" x2="10" y2="0" stroke="#15803d" stroke-width="1.4"/>
      </g>
      <g transform="translate(422,272) rotate(-42)">
        <ellipse cx="0" cy="0" rx="34" ry="18" fill="#16a34a" stroke="#14532d" stroke-width="2.2"/>
        <ellipse cx="0" cy="0" rx="28" ry="13" fill="#86efac"/>
        <g fill="#14532d">
          <rect x="-18" y="-7" width="9" height="4" rx="1.5"/><rect x="-18" y="-1" width="9" height="4" rx="1.5"/>
          <rect x="-4" y="-8" width="9" height="4" rx="1.5"/><rect x="-4" y="-2" width="9" height="4" rx="1.5"/><rect x="-4" y="4" width="9" height="4" rx="1.5"/>
          <rect x="10" y="-5" width="9" height="4" rx="1.5"/><rect x="10" y="1" width="9" height="4" rx="1.5"/>
        </g>
      </g>
      <g transform="translate(122,126) rotate(-52)">
        <ellipse cx="0" cy="0" rx="32" ry="16" fill="#16a34a" stroke="#14532d" stroke-width="2.2"/>
        <ellipse cx="0" cy="0" rx="26" ry="11.5" fill="#86efac"/>
        <g fill="#14532d">
          <rect x="-15" y="-5" width="8" height="3.5" rx="1"/><rect x="-15" y="1" width="8" height="3.5" rx="1"/>
          <rect x="-2" y="-6" width="8" height="3.5" rx="1"/><rect x="-2" y="0" width="8" height="3.5" rx="1"/>
          <rect x="11" y="-4" width="8" height="3.5" rx="1"/>
        </g>
      </g>

      <!-- Mitochondrion -->
      <g transform="translate(278,340)">
        <ellipse cx="0" cy="0" rx="34" ry="14" fill="#fb923c" stroke="#7c2d12" stroke-width="2"/>
        <ellipse cx="0" cy="0" rx="29" ry="9.5" fill="#ffedd5"/>
        <path d="M-24,0 L-16,-6 L-8,6 L0,-7 L8,7 L16,-6 L24,0" fill="none" stroke="#c2410c" stroke-width="2" stroke-linejoin="round"/>
      </g>

      <!-- Golgi near nucleus -->
      <g transform="translate(184,332) rotate(6)">
        <path d="M-24,-7 Q0,-13 24,-7 M-28,0 Q0,-6 28,0 M-22,7 Q0,2 22,7" fill="none" stroke="#0f766e" stroke-width="4" stroke-linecap="round"/>
      </g>
    `,
    pins: [
      { label: '1', name: 'الجدار الخلوي', lx: 638, ly: 66, tx: 536, ty: 88 },
      { label: '2', name: 'البلاستيدة الخضراء', lx: 638, ly: 156, tx: 522, ty: 156 },
      { label: '3', name: 'الفجوة العصارية', lx: 638, ly: 256, tx: 376, ty: 222 },
      { label: '4', name: 'الميتوكوندريا', lx: 638, ly: 355, tx: 392, ty: 370 },
      { label: '5', name: 'النواة', lx: 60, ly: 274, tx: 196, ty: 272 },
    ],
  },

  dna_helix: {
    title: 'تركيب اللولب المزدوج للحمض النووي (DNA)',
    svg: `
      <rect width="520" height="400" fill="#ffffff"/>
      <!-- Base Pair Rungs (color-coded A=T, G≡C) -->
      <g stroke-width="7" stroke-linecap="round">
        <!-- Rung 1: A = T -->
        <line x1="168" y1="62" x2="258" y2="62" stroke="#22c55e"/><line x1="262" y1="62" x2="352" y2="62" stroke="#f59e0b"/>
        <!-- Rung 2: G ≡ C -->
        <line x1="204" y1="98" x2="258" y2="98" stroke="#3b82f6"/><line x1="262" y1="98" x2="316" y2="98" stroke="#ef4444"/>
        <!-- Rung 3: C ≡ G -->
        <line x1="216" y1="138" x2="258" y2="138" stroke="#ef4444"/><line x1="262" y1="138" x2="304" y2="138" stroke="#3b82f6"/>
        <!-- Rung 4: T = A -->
        <line x1="168" y1="184" x2="258" y2="184" stroke="#f59e0b"/><line x1="262" y1="184" x2="352" y2="184" stroke="#22c55e"/>
        <!-- Rung 5: G ≡ C -->
        <line x1="204" y1="224" x2="258" y2="224" stroke="#3b82f6"/><line x1="262" y1="224" x2="316" y2="224" stroke="#ef4444"/>
        <!-- Rung 6: A = T -->
        <line x1="216" y1="266" x2="258" y2="266" stroke="#22c55e"/><line x1="262" y1="266" x2="304" y2="266" stroke="#f59e0b"/>
        <!-- Rung 7: C ≡ G -->
        <line x1="168" y1="312" x2="258" y2="312" stroke="#ef4444"/><line x1="262" y1="312" x2="352" y2="312" stroke="#3b82f6"/>
        <!-- Rung 8: T = A -->
        <line x1="204" y1="348" x2="258" y2="348" stroke="#f59e0b"/><line x1="262" y1="348" x2="316" y2="348" stroke="#22c55e"/>
      </g>
      <!-- Hydrogen bond dashes -->
      <g stroke="#0f172a" stroke-width="1.6" stroke-dasharray="2 2">
        <line x1="254" y1="62" x2="266" y2="62"/><line x1="254" y1="98" x2="266" y2="98"/>
        <line x1="254" y1="138" x2="266" y2="138"/><line x1="254" y1="184" x2="266" y2="184"/>
        <line x1="254" y1="224" x2="266" y2="224"/><line x1="254" y1="266" x2="266" y2="266"/>
        <line x1="254" y1="312" x2="266" y2="312"/><line x1="254" y1="348" x2="266" y2="348"/>
      </g>
      <!-- Sugar-Phosphate Backbones (3D shaded ribbons) -->
      <path d="M150,36 C150,118 370,118 370,184 C370,256 150,256 150,312 C150,342 182,360 218,372" fill="none" stroke="#1e3a8a" stroke-width="13" stroke-linecap="round"/>
      <path d="M150,36 C150,118 370,118 370,184 C370,256 150,256 150,312 C150,342 182,360 218,372" fill="none" stroke="#60a5fa" stroke-width="5" stroke-linecap="round"/>
      <path d="M370,36 C370,118 150,118 150,184 C150,256 370,256 370,312 C370,342 338,360 302,372" fill="none" stroke="#991b1b" stroke-width="13" stroke-linecap="round"/>
      <path d="M370,36 C370,118 150,118 150,184 C150,256 370,256 370,312 C370,342 338,360 302,372" fill="none" stroke="#f87171" stroke-width="5" stroke-linecap="round"/>
      <!-- Direction & Base Labels -->
      <g font-family="Arial, sans-serif" font-size="14" font-weight="bold" fill="#0f172a">
        <text x="122" y="42">5'</text><text x="382" y="42">3'</text>
        <text x="195" y="388">3'</text><text x="308" y="388">5'</text>
      </g>
      <g font-family="Arial, sans-serif" font-size="11" font-weight="bold" fill="#ffffff" text-anchor="middle">
        <text x="216" y="66">A</text><text x="304" y="66">T</text>
        <text x="220" y="188">T</text><text x="300" y="188">A</text>
        <text x="216" y="316">C</text><text x="304" y="316">G</text>
      </g>
      <!-- Mini Base Legend -->
      <g transform="translate(22, 386)" font-family="Tajawal, Arial" font-size="11" font-weight="bold" fill="#334155">
        <rect x="0" y="-10" width="12" height="10" rx="2" fill="#22c55e"/><text x="16" y="-1">A</text>
        <rect x="34" y="-10" width="12" height="10" rx="2" fill="#f59e0b"/><text x="50" y="-1">T</text>
        <rect x="68" y="-10" width="12" height="10" rx="2" fill="#3b82f6"/><text x="84" y="-1">G</text>
        <rect x="102" y="-10" width="12" height="10" rx="2" fill="#ef4444"/><text x="118" y="-1">C</text>
      </g>
    `,
    pins: [
      { label: '1', name: 'رابطة هيدروجينية', lx: 64, ly: 92, tx: 348, ty: 92 },
      { label: '2', name: 'عمود السكر والفوسفات', lx: 636, ly: 170, tx: 462, ty: 204 },
      { label: '3', name: 'زوج قواعد (T = A)', lx: 636, ly: 256, tx: 428, ty: 214 },
    ],
  },
}
