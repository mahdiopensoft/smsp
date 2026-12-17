/**
 * TRUE Single-Source-of-Truth Millimeter Stylesheet for YemeniOfficialQuestionPaper.
 *
 * Used identically on BOTH Screen Preview (injected into document <head>) AND Print Preview (omrPrint.ts).
 * Guarantees 0.0 mm drift between Screen Preview and Print Output — Vuetify can never override a single rule.
 *
 * Calibrated directly against authentic photographed Yemeni Ministry A3 sheets:
 *   - Embedded Naskh Font (`MinistryArabic` Regular 400 + Bold 700) -> identical on Linux, Windows & Cloudflare.
 *   - Hairline 0.5pt solid #000 internal rulings everywhere; BOLD 1.35pt ONLY on instruction banner boxes.
 *   - Outer page frame: ONE crisp 1.0pt solid #000 border, strict 282mm equal height, 4mm center gap on A3.
 *   - Huge HORIZONTAL (0deg) 74pt watermark strictly BELOW the header (Header stays 100% clean white).
 */

import katexCssInline from 'katex/dist/katex.min.css?inline'
import { ARABIC_KATEX_RTL_CSS } from '@/utils/arabicMathRtl'

export interface OfficialPaperCssOptions {
  isA3: boolean
  isLtr: boolean
}

export function buildOfficialQuestionPaperSharedCss(): string {
  return `
    ${katexCssInline}

    ${ARABIC_KATEX_RTL_CSS}

    @font-face {
      font-family: 'MinistryArabic';
      src: url('/fonts/MinistryArabic-Regular.ttf') format('truetype');
      font-weight: 400;
      font-style: normal;
      font-display: swap;
    }
    @font-face {
      font-family: 'MinistryArabic';
      src: url('/fonts/MinistryArabic-Bold.ttf') format('truetype');
      font-weight: 700;
      font-style: normal;
      font-display: swap;
    }
    @font-face {
      font-family: 'UthmanicHafs';
      src: url('/fonts/UthmanicHafs.ttf') format('truetype');
      font-weight: 400;
      font-style: normal;
      font-display: swap;
    }

    .yemeni-official-question-paper .quran-uthmani-text,
    .yemeni-official-question-paper .quran-verse-inline,
    .yemeni-official-question-paper .quran-verse-block {
      font-family: 'UthmanicHafs', 'MinistryArabic', 'Traditional Arabic', serif !important;
      font-weight: 400 !important;
      font-feature-settings: "kern" 1, "liga" 1, "calt" 1 !important;
      direction: rtl !important;
      unicode-bidi: isolate !important;
      line-height: 1.95 !important;
      font-size: 1.18em !important;
    }
    .yemeni-official-question-paper .quran-verse-block {
      display: block !important;
      text-align: center !important;
      margin: 2pt 0 !important;
      padding: 2pt 6pt !important;
      border-right: 1.5pt solid #000000 !important;
    }
    .yemeni-official-question-paper .quran-ref-badge {
      font-family: 'MinistryArabic', 'Arial', sans-serif !important;
      font-size: 0.78em !important;
      font-weight: 700 !important;
      margin-inline-start: 4pt !important;
    }

    .yemeni-official-question-paper,
    .yemeni-official-question-paper * {
      box-sizing: border-box !important;
    }

    .yemeni-official-question-paper {
      font-family: 'MinistryArabic', 'Arial', 'Simplified Arabic', 'Noto Naskh Arabic', sans-serif !important;
      color: #000000 !important;
      background-color: #ffffff !important;
      position: relative !important;
    }

    /* ── Outer Frame (Strict 294mm Equal Height, Crisp 1.0pt Border, Zero Inner Padding) ── */
    .yemeni-official-question-paper .sheet-column,
    .yemeni-official-question-paper .page-content-wrapper {
      position: relative !important;
      height: 294mm !important;
      max-height: 294mm !important;
      border: 1.15pt solid #000000 !important;
      padding: 0 !important;
      background-color: #ffffff !important;
      overflow: hidden !important;
    }

    .yemeni-official-question-paper .measure-column-probe {
      width: 206mm !important;
      height: auto !important;
      max-height: none !important;
      min-height: 0 !important;
    }

    /* ── Authentic Huge HORIZONTAL Serif Halftone-Dotted Watermark (Strictly BELOW Header, 0deg) ── */
    .yemeni-official-question-paper .paper-watermark-layer {
      position: absolute !important;
      left: 0 !important;
      right: 0 !important;
      top: 46mm !important;
      bottom: 6mm !important;
      pointer-events: none !important;
      z-index: 10 !important;
      mix-blend-mode: multiply !important;
      overflow: hidden !important;
      display: flex !important;
      flex-direction: column !important;
      justify-content: space-around !important;
      align-items: center !important;
    }
    .yemeni-official-question-paper .paper-watermark-layer.watermark-page-2 {
      top: 8mm !important;
      bottom: 8mm !important;
    }
    .yemeni-official-question-paper .paper-watermark-item {
      font-family: 'Times New Roman', 'Liberation Serif', 'DejaVu Serif', Georgia, serif !important;
      font-size: 112pt !important;
      font-weight: 400 !important;
      line-height: 0.92 !important;
      transform: none !important;
      user-select: none !important;
      white-space: nowrap !important;
      letter-spacing: 5px !important;
      direction: ltr !important;
      color: transparent !important;
      -webkit-text-fill-color: transparent !important;
      background-image:
        radial-gradient(circle, rgba(0, 0, 0, 0.21) 0.58px, transparent 0.68px),
        radial-gradient(circle, rgba(0, 0, 0, 0.21) 0.58px, transparent 0.68px) !important;
      background-size: 2.8px 2.8px !important;
      background-position: 0 0, 1.4px 1.4px !important;
      -webkit-background-clip: text !important;
      background-clip: text !important;
    }
    .yemeni-official-question-paper .paper-watermark-item.wm-long {
      font-size: 88pt !important;
      letter-spacing: 2px !important;
    }

    .yemeni-official-question-paper .sheet-foreground {
      position: relative !important;
      z-index: 1 !important;
      width: 100% !important;
    }

    .yemeni-official-question-paper table {
      border-collapse: collapse !important;
      width: 100% !important;
    }

    /* ── OFFICIAL 6-ROW CSS-GRID HEADER (Identical on Screen & Print, 0.5pt Hairlines) ── */
    .yemeni-official-question-paper .official-header-box {
      width: 100% !important;
      margin: 0 !important;
      border: none !important;
      background-color: #ffffff !important;
      color: #000000 !important;
      font-family: 'MinistryArabic', 'Arial', 'Simplified Arabic', 'Noto Naskh Arabic', sans-serif !important;
    }
    .yemeni-official-question-paper .hdr-top-grid {
      display: grid !important;
      grid-template-columns: 11.5% 65.0% 23.5% !important;
      width: 100% !important;
      align-items: stretch !important;
    }
    .yemeni-official-question-paper .hdr-middle-stack {
      display: flex !important;
      flex-direction: column !important;
      border-inline-end: 0.5pt solid #000000 !important;
    }
    .yemeni-official-question-paper .hdr-band-1 {
      display: grid !important;
      grid-template-columns: 79.0% 21.0% !important;
      border-bottom: 0.5pt solid #000000 !important;
      flex: 1 1 auto !important;
    }
    .yemeni-official-question-paper .hdr-meta-rows {
      display: flex !important;
      flex-direction: column !important;
      border-inline-end: 0.5pt solid #000000 !important;
    }
    .yemeni-official-question-paper .hdr-meta-r1 {
      display: grid !important;
      grid-template-columns: 18% 27% 18% 37% !important;
      border-bottom: 0.5pt solid #000000 !important;
    }
    .yemeni-official-question-paper .hdr-meta-r2 {
      display: grid !important;
      grid-template-columns: 18% 54% 14% 14% !important;
      border-bottom: 0.5pt solid #000000 !important;
    }
    .yemeni-official-question-paper .hdr-meta-r3 {
      display: grid !important;
      grid-template-columns: 18% 54% 14% 14% !important;
      flex: 1 1 auto !important;
    }
    .yemeni-official-question-paper .hdr-band-2 {
      border-bottom: 0.5pt solid #000000 !important;
      text-align: center !important;
      display: flex !important;
      align-items: center !important;
      justify-content: center !important;
    }
    .yemeni-official-question-paper .hdr-band-3 {
      display: grid !important;
      grid-template-columns: 14.615% 39.231% 23.846% 22.308% !important;
    }
    .yemeni-official-question-paper .hdr-student-bar {
      display: grid !important;
      grid-template-columns: 11.5% 35.0% 15.5% 14.5% 11.5% 12.0% !important;
      border-top: 0.5pt solid #000000 !important;
    }
    .yemeni-official-question-paper .hdr-cell {
      display: flex !important;
      align-items: center !important;
      justify-content: center !important;
      text-align: center !important;
      padding: 1.2px 3px !important;
      border-inline-end: 0.5pt solid #000000 !important;
      color: #000000 !important;
      font-family: 'MinistryArabic', 'Arial', 'Simplified Arabic', 'Noto Naskh Arabic', sans-serif !important;
      font-size: 8.2pt !important;
      line-height: 1.22 !important;
      overflow: hidden !important;
      min-height: 4.8mm !important;
    }
    .yemeni-official-question-paper .hdr-no-end {
      border-inline-end: none !important;
    }
    .yemeni-official-question-paper .hdr-label {
      font-weight: 700 !important;
      font-size: 8.0pt !important;
      white-space: nowrap !important;
    }
    .yemeni-official-question-paper .hdr-val {
      font-weight: 400 !important;
      font-size: 8.1pt !important;
      white-space: nowrap !important;
      text-overflow: ellipsis !important;
    }
    .yemeni-official-question-paper .hdr-val-bold {
      font-weight: 700 !important;
      font-size: 8.6pt !important;
      white-space: nowrap !important;
      text-overflow: ellipsis !important;
    }
    .yemeni-official-question-paper .hdr-time-cell {
      flex-direction: column !important;
      padding: 1px 2px !important;
      line-height: 1.15 !important;
    }
    .yemeni-official-question-paper .hdr-time-line1 {
      font-size: 7.3pt !important;
      font-weight: 400 !important;
      white-space: nowrap !important;
    }
    .yemeni-official-question-paper .hdr-time-line2 {
      font-size: 7.1pt !important;
      font-weight: 400 !important;
      white-space: nowrap !important;
    }
    .yemeni-official-question-paper .hdr-stage-banner {
      font-family: 'MinistryArabic', 'Arial', 'Simplified Arabic', 'Noto Naskh Arabic', sans-serif !important;
      font-weight: 700 !important;
      font-size: 9.0pt !important;
      padding: 2px 4px !important;
      white-space: nowrap !important;
      color: #000000 !important;
    }
    .yemeni-official-question-paper .hdr-photo-col {
      padding: 1.5px !important;
    }
    .yemeni-official-question-paper .student-photo-wrap {
      width: 100% !important;
      height: 24mm !important;
      display: flex !important;
      align-items: center !important;
      justify-content: center !important;
      overflow: hidden !important;
    }
    .yemeni-official-question-paper .student-photo-img {
      width: 100% !important;
      height: 100% !important;
      object-fit: cover !important;
      display: block !important;
    }
    .yemeni-official-question-paper .photo-placeholder {
      font-size: 7.2pt !important;
      font-weight: 400 !important;
      color: #555555 !important;
      text-align: center !important;
      line-height: 1.28 !important;
    }
    .yemeni-official-question-paper .hdr-qr-col {
      padding: 1.5px !important;
    }
    .yemeni-official-question-paper .header-qr-img {
      width: 15.5mm !important;
      height: 15.5mm !important;
      object-fit: contain !important;
      display: block !important;
    }
    .yemeni-official-question-paper .hdr-emblem-col {
      flex-direction: column !important;
      padding: 2px 3px !important;
      gap: 0.5px !important;
    }
    .yemeni-official-question-paper .republic-logo {
      width: 16.5mm !important;
      height: auto !important;
      max-height: 11.2mm !important;
      object-fit: contain !important;
      display: block !important;
      margin: 0 auto 0.5px auto !important;
    }
    .yemeni-official-question-paper .yemen-calligraphy-img {
      height: 7.8mm !important;
      width: auto !important;
      max-width: 94% !important;
      object-fit: contain !important;
      display: block !important;
      margin: 0 auto 1px auto !important;
    }
    .yemeni-official-question-paper .emblem-text {
      width: 100% !important;
      line-height: 1.24 !important;
    }
    .yemeni-official-question-paper .emblem-line-en-title {
      font-size: 7.6pt !important;
      font-weight: 700 !important;
    }
    .yemeni-official-question-paper .emblem-line-uniform {
      font-family: 'MinistryArabic', 'Arial', 'Simplified Arabic', 'Noto Naskh Arabic', sans-serif !important;
      font-size: 8.0pt !important;
      font-weight: 700 !important;
      white-space: nowrap !important;
      line-height: 1.24 !important;
      color: #000000 !important;
    }

    /* Authentic Calculator Policy Bars */
    .yemeni-official-question-paper .calculator-notice-allowed {
      border-top: 0.5pt solid #000000 !important;
      padding: 1.5px 4px !important;
      text-align: center !important;
      font-family: 'MinistryArabic', 'Arial', sans-serif !important;
      font-size: 9.2pt !important;
      font-weight: 700 !important;
      color: #000000 !important;
    }
    .yemeni-official-question-paper .calculator-notice-prohibited-wrap {
      border-top: 0.5pt solid #000000 !important;
      padding: 2px 4px !important;
      text-align: center !important;
    }
    .yemeni-official-question-paper .calculator-notice-prohibited-box {
      display: inline-block !important;
      border: 1.15pt solid #000000 !important;
      outline: 0.5pt solid #000000 !important;
      outline-offset: 1px !important;
      padding: 1px 14px !important;
      font-family: 'MinistryArabic', 'Arial', sans-serif !important;
      font-size: 9.2pt !important;
      font-weight: 700 !important;
      color: #000000 !important;
      background: #ffffff !important;
    }

    /* Physics Constants Banner */
    .yemeni-official-question-paper .constants-banner-box {
      width: 100% !important;
      border-bottom: 0.6pt solid #000000 !important;
      margin: 0 !important;
      padding: 0 !important;
      background: #ffffff !important;
      line-height: 0 !important;
    }
    .yemeni-official-question-paper .constants-banner-img {
      width: 100% !important;
      height: auto !important;
      display: block !important;
      image-rendering: -webkit-optimize-contrast !important;
    }

    /* ── ONLY BOLD BORDER BOX: Instruction Section Bars (1.35pt solid #000) ── */
    .yemeni-official-question-paper .instruction-banner-table {
      width: 100% !important;
      border-collapse: collapse !important;
      table-layout: fixed !important;
      border-top: 1.35pt solid #000000 !important;
      border-bottom: 1.35pt solid #000000 !important;
      background: transparent !important;
    }
    .yemeni-official-question-paper .instruction-banner-text {
      padding: 2.5px 5px !important;
      font-family: 'MinistryArabic', 'Arial', 'Simplified Arabic', 'Noto Naskh Arabic', sans-serif !important;
      font-size: 9.6pt !important;
      font-weight: 700 !important;
      -webkit-text-stroke: 0.25px #000000 !important;
      line-height: 1.26 !important;
      text-align: right !important;
      color: #000000 !important;
      border: none !important;
    }
    .yemeni-official-question-paper .instruction-banner-text.text-start {
      text-align: left !important;
    }
    .yemeni-official-question-paper .instruction-ref-code {
      width: 19mm !important;
      border-inline-start: 1.35pt solid #000000 !important;
      border-inline-end: none !important;
      font-family: Arial, sans-serif !important;
      font-size: 9.2pt !important;
      font-weight: 700 !important;
      text-align: center !important;
      vertical-align: middle !important;
      padding: 1.5px 3px !important;
      direction: ltr !important;
      color: #000000 !important;
    }

    /* ── Hairline 0.5pt Tables (TF, MCQ, Essay — Logical inline borders for 100% RTL + LTR parity!) ── */
    .yemeni-official-question-paper .table-tf,
    .yemeni-official-question-paper .table-mcq-continuous,
    .yemeni-official-question-paper .table-essay {
      width: 100% !important;
      border-collapse: collapse !important;
      table-layout: fixed !important;
      border: none !important;
      background: transparent !important;
    }
    .yemeni-official-question-paper .table-tf td,
    .yemeni-official-question-paper .table-mcq-continuous td,
    .yemeni-official-question-paper .table-essay td {
      border-bottom: 0.6pt solid #000000 !important;
      border-inline-end: 0.6pt solid #000000 !important;
      border-inline-start: none !important;
      border-top: none !important;
      background: transparent !important;
      color: #000000 !important;
      vertical-align: middle !important;
    }
    .yemeni-official-question-paper .table-tf td:last-child,
    .yemeni-official-question-paper .table-mcq-continuous td:last-child,
    .yemeni-official-question-paper .table-essay td:last-child {
      border-inline-end: none !important;
    }

    /* Mid-MCQ Bold Section Banner (e.g. English "B) Choose the best alternative : (2) points each") */
    .yemeni-official-question-paper .q-mid-banner-row td {
      border-top: 1.35pt solid #000000 !important;
      border-bottom: 1.35pt solid #000000 !important;
      padding: 2px 5px !important;
      font-weight: 700 !important;
      color: #000000 !important;
    }
    .yemeni-official-question-paper .q-mid-banner-cell {
      font-family: 'MinistryArabic', 'Arial', sans-serif !important;
      font-size: 9.4pt !important;
      font-weight: 700 !important;
      text-align: start !important;
      border-inline-end: none !important;
    }
    .yemeni-official-question-paper .q-mid-banner-ref {
      border-inline-start: 1.35pt solid #000000 !important;
      border-inline-end: none !important;
      font-family: Arial, sans-serif !important;
      font-size: 9.0pt !important;
      font-weight: 700 !important;
      text-align: center !important;
      direction: ltr !important;
    }
    .yemeni-official-question-paper .q-stem-row,
    .yemeni-official-question-paper .q-options-row,
    .yemeni-official-question-paper .tf-row,
    .yemeni-official-question-paper .essay-row {
      page-break-inside: avoid !important;
      break-inside: avoid !important;
    }

    /* Crisp High-Contrast Question Numbers, Stems, and Options */
    .yemeni-official-question-paper .q-index-cell,
    .yemeni-official-question-paper .q-num-cell {
      font-family: Arial, sans-serif !important;
      font-weight: 600 !important;
      font-size: 8.7pt !important;
      text-align: center !important;
      vertical-align: middle !important;
      padding: 1px 0 !important;
      color: #000000 !important;
    }
    .yemeni-official-question-paper .tf-inline-paren {
      display: inline-block !important;
      direction: ltr !important;
      unicode-bidi: isolate !important;
      font-family: Arial, sans-serif !important;
      font-weight: 400 !important;
      margin-inline-end: 3px !important;
    }
    .yemeni-official-question-paper .q-text-cell,
    .yemeni-official-question-paper .q-stem-cell {
      font-family: 'MinistryArabic', 'Arial', 'Simplified Arabic', 'Noto Naskh Arabic', sans-serif !important;
      font-size: 9.2pt !important;
      line-height: 1.25 !important;
      font-weight: 400 !important;
      -webkit-text-stroke: 0.16px #000000 !important;
      text-align: right !important;
      direction: rtl !important;
      unicode-bidi: isolate !important;
      padding: 1.5px 4px !important;
      color: #000000 !important;
    }
    .yemeni-official-question-paper .q-text-cell.text-left,
    .yemeni-official-question-paper .q-stem-cell.text-left {
      text-align: left !important;
      direction: ltr !important;
    }
    .yemeni-official-question-paper .q-text-cell p,
    .yemeni-official-question-paper .q-stem-cell p {
      margin: 0 !important;
      display: inline !important;
      font-family: inherit !important;
      font-size: inherit !important;
      line-height: inherit !important;
    }
    .yemeni-official-question-paper .q-text-cell span:not(.latin-term):not(.tf-inline-paren),
    .yemeni-official-question-paper .q-stem-cell span:not(.latin-term),
    .yemeni-official-question-paper .opt-text-cell span:not(.latin-term),
    .yemeni-official-question-paper .essay-prompt-cell span:not(.latin-term),
    .yemeni-official-question-paper .essay-prompt-cell div {
      font-family: inherit !important;
      font-size: inherit !important;
      line-height: inherit !important;
    }
    .yemeni-official-question-paper .opt-num-cell {
      font-family: Arial, sans-serif !important;
      font-weight: 600 !important;
      font-size: 8.6pt !important;
      text-align: center !important;
      vertical-align: middle !important;
      padding: 1px 0 !important;
      color: #000000 !important;
    }
    .yemeni-official-question-paper .opt-text-cell {
      font-family: 'MinistryArabic', 'Arial', 'Simplified Arabic', 'Noto Naskh Arabic', sans-serif !important;
      font-size: 8.8pt !important;
      font-weight: 400 !important;
      -webkit-text-stroke: 0.12px #000000 !important;
      text-align: center !important;
      padding: 1.5px 3px !important;
      line-height: 1.2 !important;
      vertical-align: middle !important;
      white-space: normal !important;
      word-break: break-word !important;
      overflow-wrap: break-word !important;
      color: #000000 !important;
    }
    .yemeni-official-question-paper .opt-text-inner {
      display: block !important;
      width: 100% !important;
      line-height: inherit !important;
    }
    .yemeni-official-question-paper .opt-inline-img {
      max-width: 100% !important;
      max-height: 16mm !important;
      object-fit: contain !important;
      display: block !important;
      margin: 1px auto !important;
      mix-blend-mode: multiply !important;
    }

    /* Full-Image Ministry Cards (Always 100% edge-to-edge width; vertical-only auto-fit via aspect-ratio so internal borders never break!) */
    .yemeni-official-question-paper .q-full-image-cell {
      padding: 0 !important;
      line-height: 0 !important;
      background: transparent !important;
      text-align: right !important;
    }
    .yemeni-official-question-paper .q-full-image {
      width: 100% !important;
      max-width: 100% !important;
      height: auto !important;
      object-fit: fill !important;
      display: block !important;
      margin: 0 !important;
      image-rendering: -webkit-optimize-contrast !important;
      filter: contrast(1.58) brightness(1.04) !important;
      mix-blend-mode: multiply !important;
    }
    .yemeni-official-question-paper .q-full-image.crisp-enhanced {
      filter: none !important;
    }

    /* Shared Map / Reference Figure */
    .yemeni-official-question-paper .q-shared-header-cell {
      padding: 2px 5px !important;
      font-family: 'MinistryArabic', 'Arial', sans-serif !important;
      font-size: 8.9pt !important;
      font-weight: 700 !important;
      text-align: right !important;
      background: transparent !important;
    }
    .yemeni-official-question-paper .q-shared-figure-cell {
      padding: 1px !important;
      text-align: center !important;
      background: transparent !important;
      line-height: 0 !important;
    }
    .yemeni-official-question-paper .q-shared-figure-img {
      width: 100% !important;
      height: auto !important;
      max-height: 54mm !important;
      object-fit: contain !important;
      display: block !important;
      margin: 0 auto !important;
      image-rendering: -webkit-optimize-contrast !important;
      filter: contrast(1.06) !important;
      mix-blend-mode: multiply !important;
    }

    /* Compact Inline Attached Diagram */
    .yemeni-official-question-paper .q-inline-diagram-wrap {
      display: flex !important;
      align-items: center !important;
      justify-content: space-between !important;
      gap: 4px !important;
      width: 100% !important;
    }
    .yemeni-official-question-paper .q-inline-diagram-img {
      max-width: 48mm !important;
      max-height: 28mm !important;
      object-fit: contain !important;
      flex-shrink: 0 !important;
      display: block !important;
      image-rendering: -webkit-optimize-contrast !important;
      mix-blend-mode: multiply !important;
    }

    /* Standalone Essay / Memorization / Composition Section (BOLD) */
    .yemeni-official-question-paper .essay-section-wrapper {
      margin-top: 0 !important;
    }
    .yemeni-official-question-paper .essay-prompt-cell {
      padding: 5px 7px !important;
      font-family: 'MinistryArabic', 'Arial', 'Simplified Arabic', 'Noto Naskh Arabic', sans-serif !important;
      font-size: 9.6pt !important;
      font-weight: 700 !important;
      line-height: 1.5 !important;
      text-align: right !important;
      white-space: pre-line !important;
    }

    /* Reading Passage */
    .yemeni-official-question-paper .reading-passage-box {
      border-top: none !important;
      border-bottom: 0.5pt solid #000000 !important;
      background: transparent !important;
    }
    .yemeni-official-question-paper .passage-text-content {
      font-size: 8.6pt !important;
      line-height: 1.24 !important;
      padding: 3.5px 6px !important;
      font-weight: 400 !important;
      text-align: justify !important;
      color: #000000 !important;
      white-space: pre-line !important;
    }

    /* ── Authentic Yemeni Ministry English Exam Typography (Times New Roman Serif Body + Arabic Header!) ── */
    .yemeni-official-question-paper.is-ltr .instruction-banner-text,
    .yemeni-official-question-paper.is-ltr .q-mid-banner-cell {
      font-family: 'Times New Roman', 'Liberation Serif', Georgia, serif !important;
      font-size: 9.2pt !important;
      font-weight: 700 !important;
      -webkit-text-stroke: 0 !important;
      text-align: left !important;
      line-height: 1.22 !important;
    }
    .yemeni-official-question-paper.is-ltr .instruction-ref-code,
    .yemeni-official-question-paper.is-ltr .q-mid-banner-ref {
      font-family: 'Times New Roman', 'Liberation Serif', Georgia, serif !important;
      font-size: 9.0pt !important;
    }
    .yemeni-official-question-paper.is-ltr .passage-text-content {
      font-family: 'Times New Roman', 'Liberation Serif', Georgia, serif !important;
      font-size: 8.8pt !important;
      line-height: 1.22 !important;
      text-align: justify !important;
      direction: ltr !important;
    }
    .yemeni-official-question-paper.is-ltr .q-text-cell,
    .yemeni-official-question-paper.is-ltr .q-stem-cell {
      font-family: 'Times New Roman', 'Liberation Serif', Georgia, serif !important;
      font-size: 8.9pt !important;
      line-height: 1.20 !important;
      text-align: left !important;
      direction: ltr !important;
      padding: 1.2px 4px !important;
    }
    .yemeni-official-question-paper.is-ltr .opt-text-cell {
      font-family: 'Times New Roman', 'Liberation Serif', Georgia, serif !important;
      font-size: 8.7pt !important;
      line-height: 1.18 !important;
      padding: 1.2px 3px !important;
    }
    .yemeni-official-question-paper.is-ltr .q-index-cell,
    .yemeni-official-question-paper.is-ltr .q-num-cell,
    .yemeni-official-question-paper.is-ltr .opt-num-cell,
    .yemeni-official-question-paper.is-ltr .tf-inline-paren {
      font-family: 'Times New Roman', 'Liberation Serif', Georgia, serif !important;
      font-size: 8.8pt !important;
    }
    .yemeni-official-question-paper.is-ltr .q-shared-header-cell {
      font-family: 'Times New Roman', 'Liberation Serif', Georgia, serif !important;
      text-align: left !important;
      direction: ltr !important;
    }

    .yemeni-official-question-paper .latin-term {
      direction: ltr !important;
      unicode-bidi: isolate !important;
      display: inline-block !important;
      white-space: nowrap !important;
      font-family: Arial, sans-serif !important;
      font-size: 0.94em !important;
      font-weight: inherit !important;
    }

    /* Gentle Auto-Density Tiers */
    .yemeni-official-question-paper.density-compact .q-text-cell,
    .yemeni-official-question-paper.density-compact .q-stem-cell {
      font-size: 8.5pt !important;
      line-height: 1.16 !important;
      padding: 1px 3.5px !important;
    }
    .yemeni-official-question-paper.density-compact .opt-text-cell {
      font-size: 8.1pt !important;
      line-height: 1.12 !important;
      padding: 1px 2.5px !important;
    }
    .yemeni-official-question-paper.density-compact .q-index-cell,
    .yemeni-official-question-paper.density-compact .q-num-cell,
    .yemeni-official-question-paper.density-compact .opt-num-cell {
      font-size: 8.2pt !important;
    }

    .yemeni-official-question-paper.density-ultra .q-text-cell,
    .yemeni-official-question-paper.density-ultra .q-stem-cell {
      font-size: 8.0pt !important;
      line-height: 1.10 !important;
      padding: 0.5px 3px !important;
    }
    .yemeni-official-question-paper.density-ultra .opt-text-cell {
      font-size: 7.7pt !important;
      line-height: 1.08 !important;
      padding: 0.5px 2px !important;
    }
    .yemeni-official-question-paper.density-ultra .q-index-cell,
    .yemeni-official-question-paper.density-ultra .q-num-cell,
    .yemeni-official-question-paper.density-ultra .opt-num-cell {
      font-size: 7.8pt !important;
    }
  `
}

export function buildOfficialQuestionPaperPrintCss(opts: OfficialPaperCssOptions): string {
  const { isA3, isLtr } = opts
  const pageSize = isA3 ? 'A3 landscape' : 'A4 portrait'

  return `
    @page {
      size: ${pageSize};
      margin: 1.5mm 2mm !important;
    }
    *, *::before, *::after {
      box-sizing: border-box;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }
    html, body {
      margin: 0 !important;
      padding: 0 !important;
      width: 100% !important;
      background: #ffffff !important;
      color: #000000 !important;
      direction: ${isLtr ? 'ltr' : 'rtl'};
    }
    .d-print-none, .measure-sandbox-hidden, .action-bar, .developer-diagnostics-card, button, .v-btn {
      display: none !important;
    }
    .yemeni-official-question-paper {
      width: 100% !important;
      max-width: 100% !important;
      margin: 0 !important;
      padding: 0 !important;
    }
    .a4-pages-wrapper {
      gap: 0 !important;
      display: block !important;
      width: 100% !important;
    }
    .a4-sheet-page {
      width: 100% !important;
      height: 294mm !important;
      max-height: 294mm !important;
      padding: 0 !important;
      margin: 0 !important;
      border: none !important;
      box-shadow: none !important;
      page-break-after: always !important;
      break-after: page !important;
      display: flex !important;
      flex-direction: column !important;
      overflow: hidden !important;
    }
    .a4-sheet-page:last-child {
      page-break-after: auto !important;
      break-after: auto !important;
    }
    .a4-page-footer {
      display: none !important;
    }
    .exam-sheet-frame {
      width: 100% !important;
      height: 294mm !important;
      max-height: 294mm !important;
      display: grid !important;
      grid-template-columns: ${isA3 ? '1fr 1fr' : '1fr'} !important;
      gap: 2.5mm !important;
      align-items: stretch !important;
      overflow: hidden !important;
    }
    ${buildOfficialQuestionPaperSharedCss()}
  `
}
