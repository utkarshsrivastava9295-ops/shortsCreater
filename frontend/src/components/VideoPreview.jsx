import { useState } from 'react'
import { motion } from 'framer-motion'

export function VideoPreview({ info, onConvert, converting, onReset }) {
  const duration = info.duration || 0
  const durationStr =
    duration >= 3600
      ? `${Math.floor(duration / 3600)}:${String(Math.floor((duration % 3600) / 60)).padStart(2, '0')}:${String(Math.floor(duration % 60)).padStart(2, '0')}`
      : `${Math.floor(duration / 60)}:${String(Math.floor(duration % 60)).padStart(2, '0')}`

  const [numClips, setNumClips] = useState(3)
  const [secondsPerClip, setSecondsPerClip] = useState(30)
  const [resolution, setResolution] = useState('1080p')
  const [fps, setFps] = useState(30)
  const [useAiBestClips, setUseAiBestClips] = useState(true)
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
  const useBatch = numClips >= 1 && secondsPerClip >= 5

  const qualityOpts = () => ({
    resolution,
    fps,
    use_blur_background: true,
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
  })

  const handleCreateSingle = () => {
    onConvert({ ...qualityOpts(), duration_sec: Math.min(60, duration), clip_selection_ai: clipSelectionAi })
  }

  const handleCreateBatch = () => {
    if (!useBatch) return
    onConvert({
      ...qualityOpts(),
      num_clips: Math.min(20, numClips),
      seconds_per_clip: Math.min(60, secondsPerClip),
      use_ai_best_clips: useAiBestClips,
      clip_selection_ai: clipSelectionAi,
    })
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
            </div>
            <p className="text-xs text-[var(--text-muted)] mt-2">
              Higher resolution and 60 fps for clearer, smoother shorts. Output is vertical 9:16.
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
            <p className="text-xs text-[var(--text-muted)] mt-2">
              {useBatch
                ? `${numClips} clips × ${secondsPerClip}s each${useAiBestClips ? `, ${clipSelectionAi === 'local' ? 'Local (Ollama)' : 'OpenAI'} selects best cuts` : ' (sequential)'}, then captioned & ZIP.`
                : 'Set 1–20 clips and 5–60 sec each for batch.'}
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
            <div className="mt-3 pt-3 border-t border-[var(--border)]">
              <p className="text-sm text-[var(--text-muted)] mb-2">Replace video audio (optional)</p>
              <input
                type="file"
                accept="audio/*,.mp3,.wav,.m4a,.aac"
                onChange={(e) => setReplaceAudioFile(e.target.files?.[0] ?? null)}
                className="block w-full text-sm text-[var(--text)] file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-indigo-500/20 file:text-indigo-400"
              />
              {replaceAudioFile && (
                <p className="text-xs text-[var(--text-muted)] mt-1">
                  {replaceAudioFile.name} — will overwrite the short&apos;s audio
                </p>
              )}
            </div>
            {addMusicCard && (
              <p className="text-xs text-[var(--text-muted)] mt-2">
                Card position is a bit higher. Choose animation, style, and visualizer; optionally sync to audio or replace track.
              </p>
            )}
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
                `Create ${numClips} clips (ZIP)`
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
