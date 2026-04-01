const API = '/api'

async function handleRes(r) {
  if (!r.ok) {
    const data = await r.json().catch(() => ({}))
    throw new Error(data.detail || r.statusText || 'Request failed')
  }
  return r.json()
}

function _appendOverlayStyleForm(form, opts) {
  const pos = ['top', 'center', 'bottom'].includes(opts.overlay_text_position)
    ? opts.overlay_text_position
    : 'bottom'
  const al = ['left', 'center', 'right'].includes(opts.overlay_text_align)
    ? opts.overlay_text_align
    : 'center'
  const sz = ['small', 'medium', 'large', 'xlarge'].includes(opts.overlay_text_size_preset)
    ? opts.overlay_text_size_preset
    : 'medium'
  const ff = ['sans', 'serif', 'bold', 'rounded', 'mono'].includes(opts.overlay_font_family)
    ? opts.overlay_font_family
    : 'sans'
  const sw = Number(opts.overlay_text_stroke_width)
  const strokeW = Number.isFinite(sw) ? Math.min(10, Math.max(-1, Math.trunc(sw))) : -1
  const op = Number(opts.overlay_bg_opacity)
  const bgOp = Number.isFinite(op) ? Math.min(1, Math.max(0, op)) : 0.72

  form.append('overlay_text_color', opts.overlay_text_color ?? '#ffffff')
  form.append('overlay_text_stroke_color', opts.overlay_text_stroke_color ?? '#101018')
  form.append('overlay_text_stroke_width', String(strokeW))
  form.append('overlay_bg_color', opts.overlay_bg_color ?? '#1a1a2e')
  form.append('overlay_bg_opacity', String(bgOp))
  form.append('overlay_box_enabled', opts.overlay_box_enabled !== false ? 'true' : 'false')
  form.append('overlay_text_position', pos)
  form.append('overlay_text_align', al)
  form.append('overlay_text_size_preset', sz)
  form.append('overlay_font_family', ff)
  form.append('overlay_text_shadow', opts.overlay_text_shadow !== false ? 'true' : 'false')
}

function _overlayStyleJson(opts) {
  const pos = ['top', 'center', 'bottom'].includes(opts.overlay_text_position)
    ? opts.overlay_text_position
    : 'bottom'
  const al = ['left', 'center', 'right'].includes(opts.overlay_text_align)
    ? opts.overlay_text_align
    : 'center'
  const sz = ['small', 'medium', 'large', 'xlarge'].includes(opts.overlay_text_size_preset)
    ? opts.overlay_text_size_preset
    : 'medium'
  const ff = ['sans', 'serif', 'bold', 'rounded', 'mono'].includes(opts.overlay_font_family)
    ? opts.overlay_font_family
    : 'sans'
  const sw = Number(opts.overlay_text_stroke_width)
  const strokeW = Number.isFinite(sw) ? Math.min(10, Math.max(-1, Math.trunc(sw))) : -1
  const op = Number(opts.overlay_bg_opacity)
  const bgOp = Number.isFinite(op) ? Math.min(1, Math.max(0, op)) : 0.72

  return {
    overlay_text_color: opts.overlay_text_color ?? '#ffffff',
    overlay_text_stroke_color: opts.overlay_text_stroke_color ?? '#101018',
    overlay_text_stroke_width: strokeW,
    overlay_bg_color: opts.overlay_bg_color ?? '#1a1a2e',
    overlay_bg_opacity: bgOp,
    overlay_box_enabled: opts.overlay_box_enabled !== false,
    overlay_text_position: pos,
    overlay_text_align: al,
    overlay_text_size_preset: sz,
    overlay_font_family: ff,
    overlay_text_shadow: opts.overlay_text_shadow !== false,
  }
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
      form.append('use_face_center', opts.use_face_center ? 'true' : 'false')
      form.append('use_ai_suggestion', opts.use_ai_suggestion ? 'true' : 'false')
      form.append('resolution', resolution)
      form.append('fps', String(fps))
      form.append('clip_selection_ai', opts.clip_selection_ai === 'local' ? 'local' : 'openai')
      if (opts.num_clips != null && opts.num_clips >= 1 && opts.seconds_per_clip != null && opts.seconds_per_clip > 0) {
        form.append('num_clips', String(Math.min(20, Math.max(1, opts.num_clips))))
        form.append('seconds_per_clip', String(Math.min(60, Math.max(5, opts.seconds_per_clip))))
        form.append('use_ai_best_clips', opts.use_ai_best_clips ? 'true' : 'false')
      }
      if (opts.clip_timestamps != null && Array.isArray(opts.clip_timestamps) && opts.clip_timestamps.length > 0) {
        form.append('clip_timestamps', JSON.stringify(opts.clip_timestamps))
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
      form.append('replace_audio_start_sec', String(opts.replace_audio_start_sec ?? 0))
      if (opts.replace_audio_end_sec != null && opts.replace_audio_end_sec !== '' && Number(opts.replace_audio_end_sec) > 0) {
        form.append('replace_audio_end_sec', String(Number(opts.replace_audio_end_sec)))
      }
      form.append('loop_video_to_replace_audio', opts.loop_video_to_replace_audio ? 'true' : 'false')
      form.append('mix_original_video_audio', opts.mix_original_video_audio ? 'true' : 'false')
      form.append(
        'original_video_audio_volume_percent',
        String(
          Math.min(100, Math.max(0, Number(opts.original_video_audio_volume_percent ?? 20)))
        )
      )
      if (opts.overlay_text != null && String(opts.overlay_text).trim()) {
        form.append('overlay_text', String(opts.overlay_text).trim().slice(0, 500))
        _appendOverlayStyleForm(form, opts)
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
      use_face_center: Boolean(opts.use_face_center),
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
    if (opts.clip_timestamps != null && Array.isArray(opts.clip_timestamps) && opts.clip_timestamps.length > 0) {
      body.clip_timestamps = opts.clip_timestamps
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
    if (opts.replace_audio_start_sec != null && Number(opts.replace_audio_start_sec) > 0) {
      body.replace_audio_start_sec = Number(opts.replace_audio_start_sec)
    }
    if (opts.replace_audio_end_sec != null && opts.replace_audio_end_sec !== '' && Number(opts.replace_audio_end_sec) > 0) {
      body.replace_audio_end_sec = Number(opts.replace_audio_end_sec)
    }
    if (opts.loop_video_to_replace_audio) {
      body.loop_video_to_replace_audio = true
    }
    if (opts.mix_original_video_audio) {
      body.mix_original_video_audio = true
    }
    if (opts.original_video_audio_volume_percent != null && opts.original_video_audio_volume_percent !== '') {
      body.original_video_audio_volume_percent = Math.min(
        100,
        Math.max(0, Number(opts.original_video_audio_volume_percent))
      )
    }
    if (opts.overlay_text != null && String(opts.overlay_text).trim()) {
      body.overlay_text = String(opts.overlay_text).trim().slice(0, 500)
      Object.assign(body, _overlayStyleJson(opts))
    }
    const r = await fetch(`${API}/create`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    return handleRes(r)
  },

  async createShortFromUpload(file, opts = {}) {
    if (!(file instanceof File)) {
      throw new Error('No video file provided')
    }

    const resolution = ['540p', '720p', '1080p', '1440p'].includes(opts.resolution) ? opts.resolution : '1080p'
    const fps = [24, 25, 30, 60].includes(opts.fps) ? opts.fps : 30
    const hasAudioFile = opts.replace_audio_file instanceof File

    const form = new FormData()
    form.append('video', file)
    form.append('start_sec', String(opts.start_sec ?? 0))
    form.append('duration_sec', String(opts.duration_sec ?? 60))
    form.append('use_blur_background', opts.use_blur_background !== false ? 'true' : 'false')
    form.append('use_face_center', opts.use_face_center ? 'true' : 'false')
    form.append('use_ai_suggestion', opts.use_ai_suggestion ? 'true' : 'false')
    form.append('resolution', resolution)
    form.append('fps', String(fps))
    form.append('clip_selection_ai', opts.clip_selection_ai === 'local' ? 'local' : 'openai')

    if (opts.num_clips != null && opts.num_clips >= 1 && opts.seconds_per_clip != null && opts.seconds_per_clip > 0) {
      form.append('num_clips', String(Math.min(20, Math.max(1, opts.num_clips))))
      form.append('seconds_per_clip', String(Math.min(60, Math.max(5, opts.seconds_per_clip))))
      form.append('use_ai_best_clips', opts.use_ai_best_clips ? 'true' : 'false')
    }
    if (opts.clip_timestamps != null && Array.isArray(opts.clip_timestamps) && opts.clip_timestamps.length > 0) {
      form.append('clip_timestamps', JSON.stringify(opts.clip_timestamps))
    }

    if (
      opts.music_card_song != null &&
      opts.music_card_album != null &&
      String(opts.music_card_song).trim() &&
      String(opts.music_card_album).trim()
    ) {
      form.append('music_card_song', String(opts.music_card_song).trim())
      form.append('music_card_album', String(opts.music_card_album).trim())
      form.append('music_card_animation', opts.music_card_animation ?? 'none')
      form.append('music_card_style', opts.music_card_style ?? 'default')
      form.append('music_card_text_animation', opts.music_card_text_animation ?? 'none')
      form.append('music_card_viz_style', opts.music_card_viz_style ?? 'bars')
      form.append('music_card_viz_sync_audio', opts.music_card_viz_sync_audio ? 'true' : 'false')
    }

    if (hasAudioFile) {
      form.append('audio', opts.replace_audio_file)
    }
    form.append('replace_audio_start_sec', String(opts.replace_audio_start_sec ?? 0))
    if (opts.replace_audio_end_sec != null && opts.replace_audio_end_sec !== '' && Number(opts.replace_audio_end_sec) > 0) {
      form.append('replace_audio_end_sec', String(Number(opts.replace_audio_end_sec)))
    }
    form.append('loop_video_to_replace_audio', opts.loop_video_to_replace_audio ? 'true' : 'false')
    form.append('mix_original_video_audio', opts.mix_original_video_audio ? 'true' : 'false')
    form.append(
      'original_video_audio_volume_percent',
      String(
        Math.min(100, Math.max(0, Number(opts.original_video_audio_volume_percent ?? 20)))
      )
    )
    if (opts.overlay_text != null && String(opts.overlay_text).trim()) {
      form.append('overlay_text', String(opts.overlay_text).trim().slice(0, 500))
      _appendOverlayStyleForm(form, opts)
    }

    const r = await fetch(`${API}/create-upload`, {
      method: 'POST',
      body: form,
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
