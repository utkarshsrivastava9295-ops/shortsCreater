import { useState, useEffect, useMemo } from 'react'
import { motion } from 'framer-motion'
import { OVERLAY_TEXT_PRESETS, overlayStateMatchesPreset } from '../constants/overlayTextPresets'
import { OverlayTextPresetPreview } from './OverlayTextPresetPreview'

export function VideoPreview({ info, onConvert, converting, onReset }) {
  const duration = info.duration || 0
  const durationStr =
    duration >= 3600
      ? `${Math.floor(duration / 3600)}:${String(Math.floor((duration % 3600) / 60)).padStart(2, '0')}:${String(Math.floor(duration % 60)).padStart(2, '0')}`
      : `${Math.floor(duration / 60)}:${String(Math.floor(duration % 60)).padStart(2, '0')}`

  const [numClips, setNumClips] = useState(3)
  const [secondsPerClip, setSecondsPerClip] = useState(30)
  const [useCustomTimestamps, setUseCustomTimestamps] = useState(false)
  const [clipTimestamps, setClipTimestamps] = useState(() => Array(3).fill(null).map(() => [0, 0]))
  const [resolution, setResolution] = useState('1080p')
  const [fps, setFps] = useState(30)
  const [useAiBestClips, setUseAiBestClips] = useState(true)
  useEffect(() => {
    setClipTimestamps((prev) => {
      const n = Math.min(20, Math.max(1, numClips))
      if (prev.length === n) return prev
      if (prev.length < n) return [...prev, ...Array(n - prev.length).fill(null).map(() => [0, 0])]
      return prev.slice(0, n)
    })
  }, [numClips])
  const [clipSelectionAi, setClipSelectionAi] = useState('openai') // 'openai' | 'local'
  const [addMusicCard, setAddMusicCard] = useState(false)
  const [musicCardSong, setMusicCardSong] = useState('')
  const [musicCardAlbum, setMusicCardAlbum] = useState('')
  const [musicCardAnimation, setMusicCardAnimation] = useState('slide_up')
  const [musicCardStyle, setMusicCardStyle] = useState('default')
  const [musicCardTextAnimation, setMusicCardTextAnimation] = useState('fade_in')
  const [musicCardVizStyle, setMusicCardVizStyle] = useState('bars_3d')
  const [musicCardVizSyncAudio, setMusicCardVizSyncAudio] = useState(false)
  const [replaceAudioFile, setReplaceAudioFile] = useState(null)
  const [replaceAudioStartSec, setReplaceAudioStartSec] = useState(0)
  const [replaceAudioEndSec, setReplaceAudioEndSec] = useState('')
  const [loopVideoToReplaceAudio, setLoopVideoToReplaceAudio] = useState(false)
  const [mixOriginalVideoAudio, setMixOriginalVideoAudio] = useState(false)
  const [originalVideoAudioVolumePercent, setOriginalVideoAudioVolumePercent] = useState(20)
  const [overlayVideoText, setOverlayVideoText] = useState('')
  const [overlayTextColor, setOverlayTextColor] = useState('#ffffff')
  const [overlayStrokeColor, setOverlayStrokeColor] = useState('#101018')
  const [overlayStrokeWidth, setOverlayStrokeWidth] = useState(-1)
  const [overlayBgColor, setOverlayBgColor] = useState('#1a1a2e')
  const [overlayBgOpacity, setOverlayBgOpacity] = useState(0.72)
  const [overlayBoxEnabled, setOverlayBoxEnabled] = useState(true)
  const [overlayPosition, setOverlayPosition] = useState('bottom')
  const [overlayAlign, setOverlayAlign] = useState('center')
  const [overlaySizePreset, setOverlaySizePreset] = useState('medium')
  const [overlayFontFamily, setOverlayFontFamily] = useState('sans')
  const [overlayTextShadow, setOverlayTextShadow] = useState(true)
  const hasValidCustomTimestamps = useCustomTimestamps && clipTimestamps.some(
    (ts) => Array.isArray(ts) && ts.length >= 2 && ts[1] > ts[0] && ts[0] >= 0
  )
  const useBatch = (numClips >= 1 && secondsPerClip >= 5) || hasValidCustomTimestamps

  const overlayStyleState = useMemo(
    () => ({
      textColor: overlayTextColor,
      strokeColor: overlayStrokeColor,
      strokeWidth: overlayStrokeWidth,
      bgColor: overlayBgColor,
      bgOpacity: overlayBgOpacity,
      boxEnabled: overlayBoxEnabled,
      position: overlayPosition,
      align: overlayAlign,
      sizePreset: overlaySizePreset,
      fontFamily: overlayFontFamily,
      textShadow: overlayTextShadow,
    }),
    [
      overlayTextColor,
      overlayStrokeColor,
      overlayStrokeWidth,
      overlayBgColor,
      overlayBgOpacity,
      overlayBoxEnabled,
      overlayPosition,
      overlayAlign,
      overlaySizePreset,
      overlayFontFamily,
      overlayTextShadow,
    ]
  )

  const activeOverlayPreset = useMemo(
    () => OVERLAY_TEXT_PRESETS.find((p) => overlayStateMatchesPreset(overlayStyleState, p)) ?? null,
    [overlayStyleState]
  )

  const applyOverlayPreset = (preset) => {
    const s = preset.style
    setOverlayTextColor(s.textColor)
    setOverlayStrokeColor(s.strokeColor)
    setOverlayStrokeWidth(s.strokeWidth)
    setOverlayBgColor(s.bgColor)
    setOverlayBgOpacity(s.bgOpacity)
    setOverlayBoxEnabled(s.boxEnabled)
    setOverlayPosition(s.position)
    setOverlayAlign(s.align)
    setOverlaySizePreset(s.sizePreset)
    setOverlayFontFamily(s.fontFamily)
    setOverlayTextShadow(s.textShadow)
  }

  const overlayLivePreviewText =
    String(overlayVideoText).trim() ||
    (activeOverlayPreset?.sampleLine ?? 'Type your caption above to preview')

  const [useFaceCenter, setUseFaceCenter] = useState(false)
  const qualityOpts = () => ({
    resolution,
    fps,
    use_blur_background: true,
    use_face_center: useFaceCenter,
    ...(addMusicCard && musicCardSong.trim() && musicCardAlbum.trim()
      ? {
          music_card_song: musicCardSong.trim(),
          music_card_album: musicCardAlbum.trim(),
          music_card_animation: musicCardAnimation,
          music_card_style: musicCardStyle,
          music_card_text_animation: musicCardTextAnimation,
          music_card_viz_style: musicCardVizStyle,
          music_card_viz_sync_audio: musicCardVizSyncAudio,
        }
      : {}),
    replace_audio_file: replaceAudioFile,
    replace_audio_start_sec: replaceAudioStartSec,
    ...(replaceAudioEndSec !== '' && Number(replaceAudioEndSec) > 0
      ? { replace_audio_end_sec: Number(replaceAudioEndSec) }
      : {}),
    loop_video_to_replace_audio: loopVideoToReplaceAudio,
    ...(replaceAudioFile
      ? {
          mix_original_video_audio: mixOriginalVideoAudio,
          original_video_audio_volume_percent: Math.min(
            100,
            Math.max(0, Number(originalVideoAudioVolumePercent) || 0)
          ),
        }
      : {}),
    ...(String(overlayVideoText).trim()
      ? {
          overlay_text: String(overlayVideoText).trim().slice(0, 500),
          overlay_text_color: overlayTextColor,
          overlay_text_stroke_color: overlayStrokeColor,
          overlay_text_stroke_width: overlayStrokeWidth,
          overlay_bg_color: overlayBgColor,
          overlay_bg_opacity: overlayBgOpacity,
          overlay_box_enabled: overlayBoxEnabled,
          overlay_text_position: overlayPosition,
          overlay_text_align: overlayAlign,
          overlay_text_size_preset: overlaySizePreset,
          overlay_font_family: overlayFontFamily,
          overlay_text_shadow: overlayTextShadow,
        }
      : {}),
  })

  const handleCreateSingle = () => {
    onConvert({ ...qualityOpts(), duration_sec: Math.min(60, duration), clip_selection_ai: clipSelectionAi })
  }

  const handleCreateBatch = () => {
    if (!useBatch) return
    const opts = {
      ...qualityOpts(),
      num_clips: Math.min(20, numClips),
      seconds_per_clip: Math.min(60, secondsPerClip),
      use_ai_best_clips: useAiBestClips,
      clip_selection_ai: clipSelectionAi,
    }
    if (hasValidCustomTimestamps) {
      opts.clip_timestamps = clipTimestamps
        .filter((ts) => Array.isArray(ts) && ts.length >= 2 && ts[1] > ts[0] && ts[0] >= 0)
        .map((ts) => [Number(ts[0]), Number(ts[1])])
    }
    onConvert(opts)
  }

  return (
    <motion.div
      className="mt-8 rounded-2xl bg-[var(--surface)] border border-[var(--border)] overflow-hidden glow-sm"
      layout
    >
      <div className="flex flex-col sm:flex-row gap-0">
        <div className="relative w-full sm:w-64 flex-shrink-0 aspect-video sm:aspect-auto sm:h-40 bg-black/40">
          {info.thumbnail && (
            <img
              src={info.thumbnail}
              alt=""
              className="absolute inset-0 w-full h-full object-cover"
            />
          )}
          <div className="absolute bottom-2 right-2 px-2 py-0.5 rounded bg-black/70 text-xs font-medium">
            {durationStr}
          </div>
        </div>
        <div className="flex-1 p-6 flex flex-col justify-center">
          <h3 className="font-semibold text-lg text-[var(--text)] line-clamp-2 mb-2">
            {info.title}
          </h3>
          <p className="text-sm text-[var(--text-muted)] mb-4">
            Single short (max 60s) or batch: N clips with AI captions in a ZIP.
          </p>

          {/* Resolution & frame rate */}
          <div className="mb-4 p-4 rounded-xl bg-black/20 border border-[var(--border)]">
            <p className="text-sm font-medium text-[var(--text)] mb-3">Quality (resolution & refresh rate)</p>
            <div className="flex flex-wrap items-center gap-4">
              <label className="flex items-center gap-2">
                <span className="text-sm text-[var(--text-muted)]">Resolution</span>
                <select
                  value={resolution}
                  onChange={(e) => setResolution(e.target.value)}
                  className="px-3 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                >
                  <option value="540p">540p (540×960)</option>
                  <option value="720p">720p HD (720×1280)</option>
                  <option value="1080p">1080p Full HD (1080×1920)</option>
                  <option value="1440p">1440p (1440×2560)</option>
                </select>
              </label>
              <label className="flex items-center gap-2">
                <span className="text-sm text-[var(--text-muted)]">Frame rate</span>
                <select
                  value={fps}
                  onChange={(e) => setFps(Number(e.target.value))}
                  className="px-3 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                >
                  <option value={24}>24 fps</option>
                  <option value={25}>25 fps</option>
                  <option value={30}>30 fps</option>
                  <option value={60}>60 fps</option>
                </select>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={useFaceCenter}
                  onChange={(e) => setUseFaceCenter(e.target.checked)}
                  className="rounded border-[var(--border)] bg-[var(--surface)] text-indigo-500"
                />
                <span className="text-sm text-[var(--text)]">Center on face (AI)</span>
              </label>
            </div>
            <p className="text-xs text-[var(--text-muted)] mt-2">
              Higher resolution and 60 fps for clearer, smoother shorts. Output is vertical 9:16.
              {useFaceCenter && ' Face center uses AI to detect and center the face in the frame.'}
            </p>
          </div>

          {/* Optional batch options */}
          <div className="mb-4 p-4 rounded-xl bg-black/20 border border-[var(--border)]">
            <p className="text-sm font-medium text-[var(--text)] mb-3">Optional batch (ZIP)</p>
            <div className="flex flex-wrap items-center gap-4">
              <label className="flex items-center gap-2">
                <span className="text-sm text-[var(--text-muted)]">Clips</span>
                <input
                  type="number"
                  min={1}
                  max={20}
                  value={numClips}
                  onChange={(e) => setNumClips(Number(e.target.value) || 1)}
                  className="w-16 px-2 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                />
              </label>
              <label className="flex items-center gap-2">
                <span className="text-sm text-[var(--text-muted)]">Sec/clip</span>
                <input
                  type="number"
                  min={5}
                  max={60}
                  value={secondsPerClip}
                  onChange={(e) => setSecondsPerClip(Number(e.target.value) || 30)}
                  className="w-16 px-2 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                />
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={useCustomTimestamps}
                  onChange={(e) => setUseCustomTimestamps(e.target.checked)}
                  className="rounded border-[var(--border)] bg-[var(--surface)] text-indigo-500"
                />
                <span className="text-sm text-[var(--text)]">Custom start/end per clip</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={useAiBestClips}
                  onChange={(e) => setUseAiBestClips(e.target.checked)}
                  className="rounded border-[var(--border)] bg-[var(--surface)] text-indigo-500"
                />
                <span className="text-sm text-[var(--text)]">AI picks best moments</span>
              </label>
              {useAiBestClips && (
                <label className="flex items-center gap-2">
                  <span className="text-sm text-[var(--text-muted)]">Best-clip AI</span>
                  <select
                    value={clipSelectionAi}
                    onChange={(e) => setClipSelectionAi(e.target.value)}
                    className="px-3 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                  >
                    <option value="openai">OpenAI</option>
                    <option value="local">Local (Ollama)</option>
                  </select>
                </label>
              )}
            </div>
            {useCustomTimestamps && (
              <div className="mt-3 p-3 rounded-lg bg-black/10 border border-[var(--border)]">
                <p className="text-xs text-[var(--text-muted)] mb-2">
                  Start and end time (seconds) per clip. Default 0, 0 uses sec/clip above. When end &gt; start, creates clip at that exact range.
                </p>
                <div className="flex flex-col gap-2">
                  {clipTimestamps.map((ts, i) => (
                    <div key={i} className="flex items-center gap-2 flex-wrap">
                      <span className="text-xs text-[var(--text-muted)] w-8">Clip {i + 1}</span>
                      <label className="flex items-center gap-1">
                        <span className="text-xs text-[var(--text-muted)]">Start</span>
                        <input
                          type="number"
                          min={0}
                          step={0.5}
                          value={ts[0] ?? 0}
                          onChange={(e) => {
                            const v = parseFloat(e.target.value) || 0
                            setClipTimestamps((prev) => {
                              const next = [...prev]
                              next[i] = [v, next[i]?.[1] ?? 0]
                              return next
                            })
                          }}
                          className="w-16 px-1.5 py-1 rounded bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-xs"
                        />
                      </label>
                      <label className="flex items-center gap-1">
                        <span className="text-xs text-[var(--text-muted)]">End</span>
                        <input
                          type="number"
                          min={0}
                          step={0.5}
                          value={ts[1] ?? 0}
                          onChange={(e) => {
                            const v = parseFloat(e.target.value) || 0
                            setClipTimestamps((prev) => {
                              const next = [...prev]
                              next[i] = [next[i]?.[0] ?? 0, v]
                              return next
                            })
                          }}
                          className="w-16 px-1.5 py-1 rounded bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-xs"
                        />
                      </label>
                    </div>
                  ))}
                </div>
              </div>
            )}
            <p className="text-xs text-[var(--text-muted)] mt-2">
              {useBatch
                ? hasValidCustomTimestamps
                  ? `${clipTimestamps.filter((ts) => Array.isArray(ts) && ts[1] > ts[0]).length} clips (custom times)`
                  : `${numClips} clips × ${secondsPerClip}s each${useAiBestClips ? `, ${clipSelectionAi === 'local' ? 'Local (Ollama)' : 'OpenAI'} selects best cuts` : ' (sequential)'}, then captioned & ZIP.`
                : 'Set 1–20 clips and 5–60 sec each, or use custom start/end per clip for batch.'}
            </p>
          </div>

          {/* Music card overlay (bottom center: visualizer + song/album) */}
          <div className="mb-4 p-4 rounded-xl bg-black/20 border border-[var(--border)]">
            <p className="text-sm font-medium text-[var(--text)] mb-3">Music card (bottom center)</p>
            <label className="flex items-center gap-2 cursor-pointer mb-3">
              <input
                type="checkbox"
                checked={addMusicCard}
                onChange={(e) => setAddMusicCard(e.target.checked)}
                className="rounded border-[var(--border)] bg-[var(--surface)] text-indigo-500"
              />
              <span className="text-sm text-[var(--text)]">Add music card (visualizer + song/album)</span>
            </label>
            {addMusicCard && (
              <>
                <div className="flex flex-wrap items-center gap-4 mb-3">
                  <label className="flex flex-col gap-1">
                    <span className="text-sm text-[var(--text-muted)]">Song name</span>
                    <input
                      type="text"
                      value={musicCardSong}
                      onChange={(e) => setMusicCardSong(e.target.value)}
                      placeholder="Song title"
                      className="min-w-[180px] px-3 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm placeholder:text-[var(--text-muted)]"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="text-sm text-[var(--text-muted)]">Album</span>
                    <input
                      type="text"
                      value={musicCardAlbum}
                      onChange={(e) => setMusicCardAlbum(e.target.value)}
                      placeholder="Album name"
                      className="min-w-[180px] px-3 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm placeholder:text-[var(--text-muted)]"
                    />
                  </label>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-3">
                  <label className="flex flex-col gap-1">
                    <span className="text-sm text-[var(--text-muted)]">Card animation</span>
                    <select
                      value={musicCardAnimation}
                      onChange={(e) => setMusicCardAnimation(e.target.value)}
                      className="px-3 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                    >
                      <option value="none">None</option>
                      <option value="slide_up">Slide up</option>
                      <option value="fade_in">Fade in</option>
                      <option value="bounce_in">Bounce in</option>
                    </select>
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="text-sm text-[var(--text-muted)]">Card style</span>
                    <select
                      value={musicCardStyle}
                      onChange={(e) => setMusicCardStyle(e.target.value)}
                      className="px-3 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                    >
                      <option value="default">Default</option>
                      <option value="minimal">Minimal</option>
                      <option value="glass">Glass</option>
                    </select>
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="text-sm text-[var(--text-muted)]">Text animation</span>
                    <select
                      value={musicCardTextAnimation}
                      onChange={(e) => setMusicCardTextAnimation(e.target.value)}
                      className="px-3 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                    >
                      <option value="none">None</option>
                      <option value="fade_in">Fade in</option>
                    </select>
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="text-sm text-[var(--text-muted)]">Visualizer style</span>
                    <select
                      value={musicCardVizStyle}
                      onChange={(e) => setMusicCardVizStyle(e.target.value)}
                      className="px-3 py-1.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                    >
                      <option value="bars">Bars</option>
                      <option value="bars_3d">Bars 3D</option>
                      <option value="circle">Circle</option>
                      <option value="circle_3d">Circle 3D</option>
                      <option value="waveform">Waveform</option>
                      <option value="waveform_3d">Waveform 3D</option>
                    </select>
                  </label>
                </div>
                <label className="flex items-center gap-2 cursor-pointer mb-3">
                  <input
                    type="checkbox"
                    checked={musicCardVizSyncAudio}
                    onChange={(e) => setMusicCardVizSyncAudio(e.target.checked)}
                    className="rounded border-[var(--border)] bg-[var(--surface)] text-indigo-500"
                  />
                  <span className="text-sm text-[var(--text)]">Sync visualizer to audio</span>
                </label>
              </>
            )}
            {/* Optional: replace video audio with custom file */}
            <div className="mt-3 pt-3 border-t border-[var(--border)] rounded-xl bg-black/10 p-3">
              <p className="text-sm font-medium text-[var(--text)] mb-2">Custom audio track (optional)</p>
              <p className="text-xs text-[var(--text-muted)] mb-2">
                Choose an audio file to replace the video sound. Set start/end (seconds) to use only part of the file.
              </p>
              <input
                type="file"
                accept="audio/*,.mp3,.wav,.m4a,.aac"
                onChange={(e) => setReplaceAudioFile(e.target.files?.[0] ?? null)}
                className="block w-full text-sm text-[var(--text)] file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-indigo-500/20 file:text-indigo-400"
              />
              {replaceAudioFile && (
                <p className="text-xs text-[var(--text-muted)] mt-1">
                  {replaceAudioFile.name} — replaces video audio
                </p>
              )}
              <div className="mt-3 flex flex-wrap items-end gap-3">
                <label className="flex flex-col gap-1">
                  <span className="text-xs text-[var(--text-muted)]">Audio start (sec)</span>
                  <input
                    type="number"
                    min={0}
                    step={0.1}
                    value={replaceAudioStartSec}
                    onChange={(e) => setReplaceAudioStartSec(Number(e.target.value) || 0)}
                    className="w-24 px-2 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                  />
                </label>
                <label className="flex flex-col gap-1">
                  <span className="text-xs text-[var(--text-muted)]">Audio end (sec)</span>
                  <input
                    type="number"
                    min={0}
                    step={0.1}
                    value={replaceAudioEndSec}
                    onChange={(e) => setReplaceAudioEndSec(e.target.value)}
                    placeholder="Full length"
                    className="w-28 px-2 py-1 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm placeholder:text-[var(--text-muted)]"
                  />
                </label>
                <label className="flex items-center gap-2 cursor-pointer pb-1">
                  <input
                    type="checkbox"
                    checked={loopVideoToReplaceAudio}
                    onChange={(e) => setLoopVideoToReplaceAudio(e.target.checked)}
                    className="rounded border-[var(--border)] bg-[var(--surface)] text-indigo-500"
                  />
                  <span className="text-sm text-[var(--text)]">Loop video to match audio length</span>
                </label>
              </div>
              {replaceAudioFile && (
                <div className="mt-3 pt-3 border-t border-[var(--border)] space-y-2">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={mixOriginalVideoAudio}
                      onChange={(e) => setMixOriginalVideoAudio(e.target.checked)}
                      className="rounded border-[var(--border)] bg-[var(--surface)] text-indigo-500"
                    />
                    <span className="text-sm text-[var(--text)]">Also mix in original video sound</span>
                  </label>
                  {mixOriginalVideoAudio && (
                    <label className="flex flex-col gap-1 max-w-xs">
                      <span className="text-xs text-[var(--text-muted)]">
                        Original video sound in mix ({originalVideoAudioVolumePercent}% — rest is your track)
                      </span>
                      <input
                        type="range"
                        min={0}
                        max={100}
                        step={1}
                        value={originalVideoAudioVolumePercent}
                        onChange={(e) => setOriginalVideoAudioVolumePercent(Number(e.target.value))}
                        className="w-full accent-indigo-500"
                      />
                    </label>
                  )}
                  <p className="text-xs text-[var(--text-muted)]">
                    If the short has no audio, output uses only your file. At 0% original, behavior matches full
                    replacement.
                  </p>
                </div>
              )}
              <p className="text-xs text-[var(--text-muted)] mt-2">
                If the short is shorter than your audio segment, enable loop to repeat the video until the audio ends.
                Batch ZIP splits the selected audio range evenly across clips.
              </p>
            </div>
            {addMusicCard && (
              <p className="text-xs text-[var(--text-muted)] mt-2">
                Card position is a bit higher. Choose animation, style, and visualizer; optionally sync to audio or replace track.
              </p>
            )}
          </div>

          <div className="mb-4 p-4 rounded-xl bg-black/20 border border-[var(--border)]">
            <label className="block">
              <span className="text-sm font-medium text-[var(--text)]">Text on video (optional)</span>
              <textarea
                value={overlayVideoText}
                onChange={(e) => setOverlayVideoText(e.target.value)}
                maxLength={500}
                rows={2}
                placeholder="Headline or caption — style it below"
                className="mt-2 w-full px-3 py-2 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm placeholder:text-[var(--text-muted)] resize-y min-h-[3rem]"
              />
            </label>
            <p className="text-xs text-[var(--text-muted)] mt-1">
              Long lines wrap with side margins. Same text on every clip in a batch. Style applies when text is non-empty.
            </p>

            <div className="mt-4 pt-4 border-t border-[var(--border)]">
              <p className="text-xs font-medium text-[var(--text-muted)] uppercase tracking-wide mb-1">
                Quick styles
              </p>
              <p className="text-xs text-[var(--text-muted)] mb-3">
                One tap applies colors, font, bar, and position. Each card shows a sample on a 9:16 frame (approximate;
                final video uses server fonts).
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                {OVERLAY_TEXT_PRESETS.map((preset) => (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => applyOverlayPreset(preset)}
                    className={`rounded-xl border p-2.5 text-left transition-all hover:border-indigo-500/50 bg-[var(--surface)]/80 ${
                      activeOverlayPreset?.id === preset.id
                        ? 'ring-2 ring-indigo-500 border-indigo-500/50'
                        : 'border-[var(--border)]'
                    }`}
                  >
                    <OverlayTextPresetPreview
                      className="w-[4.25rem] mx-auto mb-2"
                      previewText={preset.sampleLine}
                      textColor={preset.style.textColor}
                      strokeColor={preset.style.strokeColor}
                      strokeWidth={preset.style.strokeWidth}
                      bgColor={preset.style.bgColor}
                      bgOpacity={preset.style.bgOpacity}
                      boxEnabled={preset.style.boxEnabled}
                      position={preset.style.position}
                      align={preset.style.align}
                      sizePreset={preset.style.sizePreset}
                      fontFamily={preset.style.fontFamily}
                      textShadow={preset.style.textShadow}
                    />
                    <div className="font-semibold text-xs text-[var(--text)] leading-tight">{preset.label}</div>
                    <div className="text-[10px] text-[var(--text-muted)] leading-snug mt-0.5">{preset.hint}</div>
                  </button>
                ))}
              </div>

              <div className="mt-4 flex flex-col sm:flex-row gap-4 items-start p-3 rounded-xl bg-black/25 border border-[var(--border)]">
                <div className="flex-shrink-0 w-full sm:w-auto flex justify-center sm:block">
                  <OverlayTextPresetPreview
                    className="w-full max-w-[8rem] sm:w-32 mx-auto sm:mx-0"
                    previewText={overlayLivePreviewText}
                    textColor={overlayTextColor}
                    strokeColor={overlayStrokeColor}
                    strokeWidth={overlayStrokeWidth}
                    bgColor={overlayBgColor}
                    bgOpacity={overlayBgOpacity}
                    boxEnabled={overlayBoxEnabled}
                    position={overlayPosition}
                    align={overlayAlign}
                    sizePreset={overlaySizePreset}
                    fontFamily={overlayFontFamily}
                    textShadow={overlayTextShadow}
                  />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-medium text-[var(--text)]">Live preview</p>
                  <p className="text-xs text-[var(--text-muted)] mt-1">
                    Uses your text (or the active preset sample). Output at {resolution} may scale type slightly; Hindi
                    and other scripts match better in the exported video than in this browser mockup.
                  </p>
                  {activeOverlayPreset ? (
                    <p className="text-xs text-indigo-300/90 mt-2">
                      Active preset: <span className="font-medium text-[var(--text)]">{activeOverlayPreset.label}</span>
                    </p>
                  ) : (
                    <p className="text-xs text-amber-200/85 mt-2">
                      Custom style — tweak the controls below; no preset matches exactly.
                    </p>
                  )}
                </div>
              </div>
            </div>

            <div className="mt-4 pt-4 border-t border-[var(--border)]">
              <p className="text-xs font-medium text-[var(--text-muted)] uppercase tracking-wide mb-3">
                Look & layout
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                <label className="flex flex-col gap-1">
                  <span className="text-xs text-[var(--text-muted)]">Text color</span>
                  <input
                    type="color"
                    value={overlayTextColor}
                    onChange={(e) => setOverlayTextColor(e.target.value)}
                    className="h-9 w-full max-w-[5.5rem] rounded-lg cursor-pointer bg-[var(--surface)] border border-[var(--border)]"
                    aria-label="Text fill color"
                  />
                </label>
                <label className="flex flex-col gap-1">
                  <span className="text-xs text-[var(--text-muted)]">Outline color</span>
                  <input
                    type="color"
                    value={overlayStrokeColor}
                    onChange={(e) => setOverlayStrokeColor(e.target.value)}
                    className="h-9 w-full max-w-[5.5rem] rounded-lg cursor-pointer bg-[var(--surface)] border border-[var(--border)]"
                    aria-label="Text outline color"
                  />
                </label>
                <label className="flex flex-col gap-1 sm:col-span-1 col-span-2">
                  <span className="text-xs text-[var(--text-muted)]">Outline width</span>
                  <select
                    value={String(overlayStrokeWidth)}
                    onChange={(e) => setOverlayStrokeWidth(Number(e.target.value))}
                    className="px-2 py-2 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                  >
                    <option value="-1">Auto (readable)</option>
                    <option value="0">None</option>
                    <option value="1">Thin</option>
                    <option value="2">Medium</option>
                    <option value="4">Bold</option>
                    <option value="6">Heavy</option>
                  </select>
                </label>
                <label className="flex flex-col gap-1">
                  <span className="text-xs text-[var(--text-muted)]">Background</span>
                  <input
                    type="color"
                    value={overlayBgColor}
                    onChange={(e) => setOverlayBgColor(e.target.value)}
                    className="h-9 w-full max-w-[5.5rem] rounded-lg cursor-pointer bg-[var(--surface)] border border-[var(--border)]"
                    aria-label="Background bar color"
                  />
                </label>
                <label className="flex flex-col gap-1 col-span-2 sm:col-span-2">
                  <span className="text-xs text-[var(--text-muted)]">
                    Background opacity ({Math.round(overlayBgOpacity * 100)}%)
                  </span>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.02}
                    value={overlayBgOpacity}
                    onChange={(e) => setOverlayBgOpacity(Number(e.target.value))}
                    className="w-full accent-indigo-500"
                  />
                </label>
                <label className="flex items-center gap-2 col-span-2 sm:col-span-3 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={overlayBoxEnabled}
                    onChange={(e) => setOverlayBoxEnabled(e.target.checked)}
                    className="rounded border-[var(--border)] text-indigo-500 focus:ring-indigo-500"
                  />
                  <span className="text-sm text-[var(--text)]">Rounded background bar behind text</span>
                </label>
                <label className="flex flex-col gap-1">
                  <span className="text-xs text-[var(--text-muted)]">Vertical position</span>
                  <select
                    value={overlayPosition}
                    onChange={(e) => setOverlayPosition(e.target.value)}
                    className="px-2 py-2 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                  >
                    <option value="top">Top</option>
                    <option value="center">Center</option>
                    <option value="bottom">Bottom</option>
                  </select>
                </label>
                <label className="flex flex-col gap-1">
                  <span className="text-xs text-[var(--text-muted)]">Alignment</span>
                  <select
                    value={overlayAlign}
                    onChange={(e) => setOverlayAlign(e.target.value)}
                    className="px-2 py-2 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                  >
                    <option value="left">Left</option>
                    <option value="center">Center</option>
                    <option value="right">Right</option>
                  </select>
                </label>
                <label className="flex flex-col gap-1">
                  <span className="text-xs text-[var(--text-muted)]">Size</span>
                  <select
                    value={overlaySizePreset}
                    onChange={(e) => setOverlaySizePreset(e.target.value)}
                    className="px-2 py-2 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                  >
                    <option value="small">Small</option>
                    <option value="medium">Medium</option>
                    <option value="large">Large</option>
                    <option value="xlarge">Extra large</option>
                  </select>
                </label>
                <label className="flex flex-col gap-1 col-span-2 sm:col-span-1">
                  <span className="text-xs text-[var(--text-muted)]">Font style</span>
                  <select
                    value={overlayFontFamily}
                    onChange={(e) => setOverlayFontFamily(e.target.value)}
                    className="px-2 py-2 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] text-sm"
                  >
                    <option value="sans">Sans</option>
                    <option value="serif">Serif</option>
                    <option value="bold">Bold</option>
                    <option value="rounded">Rounded</option>
                    <option value="mono">Mono</option>
                  </select>
                </label>
                <label className="flex items-center gap-2 col-span-2 sm:col-span-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={overlayTextShadow}
                    onChange={(e) => setOverlayTextShadow(e.target.checked)}
                    className="rounded border-[var(--border)] text-indigo-500 focus:ring-indigo-500"
                  />
                  <span className="text-sm text-[var(--text)]">Drop shadow (depth)</span>
                </label>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-3">
            <motion.button
              type="button"
              onClick={handleCreateSingle}
              disabled={converting}
              className="px-5 py-2.5 rounded-xl bg-indigo-500 hover:bg-indigo-400 text-white font-medium disabled:opacity-50 transition-colors"
              whileHover={{ scale: 1.03 }}
              whileTap={{ scale: 0.98 }}
            >
              {converting ? (
                <span className="flex items-center gap-2">
                  <Spinner />
                  Creating...
                </span>
              ) : (
                'Create single short'
              )}
            </motion.button>
            <motion.button
              type="button"
              onClick={handleCreateBatch}
              disabled={converting || !useBatch}
              className="px-5 py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white font-medium disabled:opacity-50 transition-colors"
              whileHover={{ scale: 1.03 }}
              whileTap={{ scale: 0.98 }}
            >
              {converting ? (
                <span className="flex items-center gap-2">
                  <Spinner />
                  Creating batch...
                </span>
              ) : (
                `Create ${hasValidCustomTimestamps ? clipTimestamps.filter((ts) => Array.isArray(ts) && ts[1] > ts[0]).length : numClips} clips (ZIP)`
              )}
            </motion.button>
            <motion.button
              type="button"
              onClick={onReset}
              disabled={converting}
              className="px-5 py-2.5 rounded-xl border border-[var(--border)] text-[var(--text-muted)] hover:text-[var(--text)] hover:border-indigo-500/50 transition-colors"
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
            >
              Change video
            </motion.button>
          </div>
        </div>
      </div>
    </motion.div>
  )
}

function Spinner() {
  return (
    <motion.span
      className="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full"
      animate={{ rotate: 360 }}
      transition={{ duration: 0.8, repeat: Infinity, ease: 'linear' }}
    />
  )
}
