import { printOmrElement } from '../../utils/omrPrint'
import { exportSvgSheetImage, exportSvgSheetPdf } from '@/components/omr_templates/questionPaperExporter'

function findActiveSheetSvg(): SVGSVGElement | null {
  return (
    document.querySelector('.sheet-artboard-container svg.yemeni-ministry-sheet-svg') ||
    document.querySelector('.sheet-artboard-container svg.yemeni-sheet-svg') ||
    document.querySelector('.sheet-artboard-container svg[viewBox="0 0 210 148.5"]') ||
    document.querySelector('.sheet-artboard-container svg[viewBox="0 0 210 297"]') ||
    document.querySelector('.sheet-artboard-container svg.omr-svg') ||
    document.querySelector('.sheet-artboard-container svg')
  ) as SVGSVGElement | null
}

function getSvgDimensionsMm(svgEl: SVGSVGElement): { widthMm: number; heightMm: number } {
  const viewBox = svgEl.getAttribute('viewBox') || '0 0 210 148.5'
  const parts = viewBox.trim().split(/[\s,]+/).map(Number)
  return {
    widthMm: parts[2] || 210,
    heightMm: parts[3] || 148.5,
  }
}

export function useCanvasExport() {
  async function printSheet(config: any, presentationMode: string) {
    const svgEl = (
      document.querySelector('.sheet-artboard-container svg.yemeni-ministry-sheet-svg') ||
      document.querySelector('.sheet-artboard-container svg.yemeni-sheet-svg') ||
      document.querySelector('.sheet-artboard-container svg[viewBox="0 0 210 148.5"]') ||
      document.querySelector('.sheet-artboard-container svg[viewBox="0 0 210 297"]') ||
      document.querySelector('.sheet-artboard-container svg.omr-svg') ||
      document.querySelector('.sheet-artboard-container svg')
    ) as SVGGraphicsElement

    if (svgEl) {
      await printOmrElement(svgEl, {
        title: config?.template_name || 'OMR_Sheet',
        isA5: presentationMode === 'compact_a5',
      })
    } else {
      window.print()
    }
  }

  async function exportPNG(config: any) {
    const svgEl = findActiveSheetSvg()
    if (!svgEl) {
      console.error('No SVG element found to export')
      return
    }
    const { widthMm, heightMm } = getSvgDimensionsMm(svgEl)
    const subject = config?.header?.exam_name || config?.template_name || 'ورقة_الإجابة'
    const seat = config?.header?.seat_number || ''
    await exportSvgSheetImage(svgEl, {
      filenameBase: `ورقة_الإجابة_${subject}${seat ? `_${seat}` : ''}`,
      widthMm,
      heightMm,
      dpi: 600,
    })
  }

  async function exportPDF(config: any) {
    const svgEl = findActiveSheetSvg()
    if (!svgEl) {
      console.error('No SVG element found to export')
      return
    }
    const { widthMm, heightMm } = getSvgDimensionsMm(svgEl)
    const subject = config?.header?.exam_name || config?.template_name || 'ورقة_الإجابة'
    const seat = config?.header?.seat_number || ''
    await exportSvgSheetPdf(svgEl, {
      filenameBase: `ورقة_الإجابة_${subject}${seat ? `_${seat}` : ''}`,
      widthMm,
      heightMm,
      dpi: 600,
    })
  }

  function exportJson(config: any) {
    try {
      const jsonStr = JSON.stringify(config, null, 2)
      const blob = new Blob([jsonStr], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${config?.template_id || 'template'}_config.json`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
    } catch (e) {
      console.error('Export JSON failed:', e)
    }
  }

  return {
    printSheet,
    exportPNG,
    exportPDF,
    exportJson,
  }
}
