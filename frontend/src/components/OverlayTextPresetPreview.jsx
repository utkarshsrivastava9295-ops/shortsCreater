/**
 * Mini 9:16 frame approximating how overlay text will read on the final short.
 * Browser fonts differ slightly from server-rendered video, but colors, bar, and layout match.
 */

function hexToRgba(hex, opacity) {
  const h = (hex || '#000').replace('#', '')
  const full = h.length === 3 ? h.split('').map((c) => c + c).join('') : h.slice(0, 6)
  const n = parseInt(full, 16)
  if (Number.isNaN(n)) return `rgba(0,0,0,${opacity})`
  const r = (n >> 16) & 255
  const g = (n >> 8) & 255
  const b = n & 255
  return `rgba(${r},${g},${b},${opacity})`
}

const SIZE_REM = {
  small: '0.62rem',
  medium: '0.78rem',
  large: '0.95rem',
  xlarge: '1.12rem',
}

const FONT_STACK = {
  sans: 'ui-sans-serif, system-ui, sans-serif',
  serif: 'Georgia, "Times New Roman", serif',
  bold: 'ui-sans-serif, system-ui, sans-serif',
  rounded: '"Comic Sans MS", "Chalkboard SE", "Noto Sans Devanagari", cursive',
  mono: 'ui-monospace, "Cascadia Mono", "Consolas", monospace',
}

const FONT_WEIGHT = {
  sans: 600,
  serif: 600,
  bold: 800,
  rounded: 700,
  mono: 600,
}

/** Map backend stroke width to CSS px for preview (-1 = auto thickish) */
function previewStrokePx(strokeWidth) {
  const sw = Number(strokeWidth)
  if (sw === -1) return 1.75
  if (sw <= 0) return 0
  if (sw === 1) return 1
  if (sw === 2) return 2
  if (sw === 4) return 3.5
  if (sw >= 6) return 5
  return 2
}

export function OverlayTextPresetPreview({
  previewText,
  textColor,
  strokeColor,
  strokeWidth,
  bgColor,
  bgOpacity,
  boxEnabled,
  position,
  align,
  sizePreset,
  fontFamily,
  textShadow,
  className = '',
}) {
  const ff = FONT_STACK[fontFamily] ? fontFamily : 'sans'
  const sizeRem = SIZE_REM[sizePreset] || SIZE_REM.medium
  const strokePx = previewStrokePx(strokeWidth)
  const textAlign = align === 'left' ? 'left' : align === 'right' ? 'right' : 'center'
  const justify =
    align === 'left' ? 'justify-start' : align === 'right' ? 'justify-end' : 'justify-center'

  const textStyle = {
    color: textColor,
    fontFamily: `${FONT_STACK[ff]}, "Noto Sans Devanagari", sans-serif`,
    fontWeight: FONT_WEIGHT[ff],
    fontSize: sizeRem,
    lineHeight: 1.2,
    textAlign,
    WebkitTextStroke: strokePx > 0 ? `${strokePx}px ${strokeColor}` : undefined,
    paintOrder: 'stroke fill',
    textShadow: textShadow ? `2px 2px 4px rgba(0,0,0,0.55)` : undefined,
  }

  const barStyle = {
    backgroundColor: hexToRgba(bgColor, bgOpacity),
    borderRadius: '0.35rem',
    padding: '0.2rem 0.45rem',
    maxWidth: '100%',
    boxSizing: 'border-box',
  }

  const block = (
    <div className={`flex w-full min-w-0 ${justify}`}>
      {boxEnabled ? (
        <div style={barStyle}>
          <div style={textStyle} className="break-words">
            {previewText}
          </div>
        </div>
      ) : (
        <div style={{ ...textStyle, maxWidth: '100%' }} className="break-words px-0.5">
          {previewText}
        </div>
      )}
    </div>
  )

  return (
    <div
      className={`relative flex flex-col rounded-lg overflow-hidden border border-white/15 bg-gradient-to-b from-zinc-600 via-zinc-800 to-zinc-950 ${className}`}
      style={{ aspectRatio: '9 / 16' }}
      aria-hidden
    >
      <div className="absolute inset-0 opacity-40 bg-[radial-gradient(ellipse_at_30%_20%,rgba(99,102,241,0.35),transparent_55%)]" />
      <div className="relative z-[1] flex flex-col flex-1 min-h-0 w-full h-full">
        {position === 'top' && (
          <>
            <div className="px-1.5 pt-1.5 shrink-0">{block}</div>
            <div className="flex-1 min-h-[30%]" />
          </>
        )}
        {position === 'bottom' && (
          <>
            <div className="flex-1 min-h-[30%]" />
            <div className="px-1.5 pb-1.5 shrink-0">{block}</div>
          </>
        )}
        {position === 'center' && (
          <div className="flex flex-1 items-center px-1.5 py-2 min-h-0">
            <div className={`w-full flex ${justify}`}>{block}</div>
          </div>
        )}
      </div>
    </div>
  )
}
