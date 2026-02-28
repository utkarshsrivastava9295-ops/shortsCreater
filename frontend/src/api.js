const API = '/api'

async function handleRes(r) {
  if (!r.ok) {
    const data = await r.json().catch(() => ({}))
    throw new Error(data.detail || r.statusText || 'Request failed')
  }
  return r.json()
}

export const api = {
  async getInfo(url) {
    const r = await fetch(`${API}/info?url=${encodeURIComponent(url)}`, {
      method: 'POST',
    })
    return handleRes(r)
  },

  async createShort(url, opts = {}) {
    const hasAudioFile = opts.replace_audio_file instanceof File
    const resolution = ['540p', '720p', '1080p', '1440p'].includes(opts.resolution) ? opts.resolution : '1080p'
    const fps = [24, 25, 30, 60].includes(opts.fps) ? opts.fps : 30

    if (hasAudioFile) {
      const form = new FormData()
      form.append('url', url)
      form.append('start_sec', String(opts.start_sec ?? 0))
      form.append('duration_sec', String(opts.duration_sec ?? 60))
      form.append('use_blur_background', opts.use_blur_background !== false ? 'true' : 'false')
      form.append('use_ai_suggestion', opts.use_ai_suggestion ? 'true' : 'false')
      form.append('resolution', resolution)
      form.append('fps', String(fps))
      form.append('clip_selection_ai', opts.clip_selection_ai === 'local' ? 'local' : 'openai')
      if (opts.num_clips != null && opts.num_clips >= 1 && opts.seconds_per_clip != null && opts.seconds_per_clip > 0) {
        form.append('num_clips', String(Math.min(20, Math.max(1, opts.num_clips))))
        form.append('seconds_per_clip', String(Math.min(60, Math.max(5, opts.seconds_per_clip))))
        form.append('use_ai_best_clips', opts.use_ai_best_clips ? 'true' : 'false')
      }
      if (opts.music_card_song != null && opts.music_card_album != null && String(opts.music_card_song).trim() && String(opts.music_card_album).trim()) {
        form.append('music_card_song', String(opts.music_card_song).trim())
        form.append('music_card_album', String(opts.music_card_album).trim())
        form.append('music_card_animation', opts.music_card_animation ?? 'none')
        form.append('music_card_style', opts.music_card_style ?? 'default')
        form.append('music_card_text_animation', opts.music_card_text_animation ?? 'none')
        form.append('music_card_viz_style', opts.music_card_viz_style ?? 'bars')
        form.append('music_card_viz_sync_audio', opts.music_card_viz_sync_audio ? 'true' : 'false')
      }
      form.append('audio', opts.replace_audio_file)
      const r = await fetch(`${API}/create-with-audio`, { method: 'POST', body: form })
      return handleRes(r)
    }

    const body = {
      url,
      start_sec: opts.start_sec ?? 0,
      duration_sec: opts.duration_sec ?? 60,
      use_blur_background: opts.use_blur_background ?? true,
      use_ai_suggestion: opts.use_ai_suggestion ?? false,
      resolution,
      fps,
      clip_selection_ai: opts.clip_selection_ai === 'local' ? 'local' : 'openai',
    }
    if (opts.num_clips != null && opts.num_clips >= 1 && opts.seconds_per_clip != null && opts.seconds_per_clip > 0) {
      body.num_clips = Math.min(20, Math.max(1, opts.num_clips))
      body.seconds_per_clip = Math.min(60, Math.max(5, opts.seconds_per_clip))
      body.use_ai_best_clips = Boolean(opts.use_ai_best_clips)
    }
    if (opts.music_card_song != null && opts.music_card_album != null && String(opts.music_card_song).trim() && String(opts.music_card_album).trim()) {
      body.music_card_song = String(opts.music_card_song).trim()
      body.music_card_album = String(opts.music_card_album).trim()
      body.music_card_animation = opts.music_card_animation ?? 'none'
      body.music_card_style = opts.music_card_style ?? 'default'
      body.music_card_text_animation = opts.music_card_text_animation ?? 'none'
      body.music_card_viz_style = opts.music_card_viz_style ?? 'bars'
      body.music_card_viz_sync_audio = Boolean(opts.music_card_viz_sync_audio)
    }
    const r = await fetch(`${API}/create`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    return handleRes(r)
  },

  async getJob(jobId) {
    const r = await fetch(`${API}/job/${jobId}`)
    return handleRes(r)
  },

  downloadUrl(jobId) {
    return `${API}/download/${jobId}`
  },
}
