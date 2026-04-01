/**
 * Prestyled overlay packs for “text on video”. Values mirror backend OverlayTextStyle options.
 */
export const OVERLAY_TEXT_PRESETS = [
  {
    id: 'classic',
    label: 'Classic',
    hint: 'White on dark bar — default',
    sampleLine: 'Your caption here',
    style: {
      textColor: '#ffffff',
      strokeColor: '#101018',
      strokeWidth: -1,
      bgColor: '#1a1a2e',
      bgOpacity: 0.72,
      boxEnabled: true,
      position: 'bottom',
      align: 'center',
      sizePreset: 'medium',
      fontFamily: 'sans',
      textShadow: true,
    },
  },
  {
    id: 'tiktok',
    label: 'Bold social',
    hint: 'High contrast, thick outline',
    sampleLine: 'HOOK THEM HERE',
    style: {
      textColor: '#ffffff',
      strokeColor: '#000000',
      strokeWidth: 4,
      bgColor: '#000000',
      bgOpacity: 0.55,
      boxEnabled: true,
      position: 'bottom',
      align: 'center',
      sizePreset: 'large',
      fontFamily: 'bold',
      textShadow: true,
    },
  },
  {
    id: 'neon',
    label: 'Neon night',
    hint: 'Cyan glow on violet',
    sampleLine: 'Glow text',
    style: {
      textColor: '#5eead4',
      strokeColor: '#0f172a',
      strokeWidth: 2,
      bgColor: '#312e81',
      bgOpacity: 0.78,
      boxEnabled: true,
      position: 'bottom',
      align: 'center',
      sizePreset: 'medium',
      fontFamily: 'sans',
      textShadow: true,
    },
  },
  {
    id: 'news',
    label: 'News ticker',
    hint: 'Yellow on navy — broadcast feel',
    sampleLine: 'BREAKING: headline',
    style: {
      textColor: '#fef08a',
      strokeColor: '#1e3a5f',
      strokeWidth: 2,
      bgColor: '#1e3a8a',
      bgOpacity: 0.85,
      boxEnabled: true,
      position: 'bottom',
      align: 'left',
      sizePreset: 'medium',
      fontFamily: 'serif',
      textShadow: false,
    },
  },
  {
    id: 'minimal',
    label: 'Minimal',
    hint: 'No bar, soft shadow only',
    sampleLine: 'Simple & clean',
    style: {
      textColor: '#f8fafc',
      strokeColor: '#020617',
      strokeWidth: 1,
      bgColor: '#0f172a',
      bgOpacity: 0.35,
      boxEnabled: false,
      position: 'center',
      align: 'center',
      sizePreset: 'large',
      fontFamily: 'sans',
      textShadow: true,
    },
  },
  {
    id: 'glass',
    label: 'Glass card',
    hint: 'Frosted light panel',
    sampleLine: 'Elegant title',
    style: {
      textColor: '#f1f5f9',
      strokeColor: '#334155',
      strokeWidth: -1,
      bgColor: '#e2e8f0',
      bgOpacity: 0.28,
      boxEnabled: true,
      position: 'center',
      align: 'center',
      sizePreset: 'medium',
      fontFamily: 'sans',
      textShadow: true,
    },
  },
  {
    id: 'mono_tech',
    label: 'Tech mono',
    hint: 'Terminal-style caption',
    sampleLine: '> status: live',
    style: {
      textColor: '#4ade80',
      strokeColor: '#052e16',
      strokeWidth: 2,
      bgColor: '#14532d',
      bgOpacity: 0.75,
      boxEnabled: true,
      position: 'top',
      align: 'left',
      sizePreset: 'small',
      fontFamily: 'mono',
      textShadow: false,
    },
  },
  {
    id: 'playful',
    label: 'Playful',
    hint: 'Rounded font, pastel bar',
    sampleLine: 'Fun moment!',
    style: {
      textColor: '#1e1b4b',
      strokeColor: '#ffffff',
      strokeWidth: 2,
      bgColor: '#fde68a',
      bgOpacity: 0.88,
      boxEnabled: true,
      position: 'bottom',
      align: 'center',
      sizePreset: 'large',
      fontFamily: 'rounded',
      textShadow: true,
    },
  },
]

export function getOverlayPresetById(id) {
  return OVERLAY_TEXT_PRESETS.find((p) => p.id === id) ?? null
}

/**
 * True if current UI state matches a preset exactly (used to highlight selected card).
 */
export function overlayStateMatchesPreset(state, preset) {
  const s = preset.style
  return (
    state.textColor === s.textColor &&
    state.strokeColor === s.strokeColor &&
    state.strokeWidth === s.strokeWidth &&
    state.bgColor === s.bgColor &&
    state.bgOpacity === s.bgOpacity &&
    state.boxEnabled === s.boxEnabled &&
    state.position === s.position &&
    state.align === s.align &&
    state.sizePreset === s.sizePreset &&
    state.fontFamily === s.fontFamily &&
    state.textShadow === s.textShadow
  )
}
