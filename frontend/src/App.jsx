import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { UrlInput } from './components/UrlInput'
import { VideoPreview } from './components/VideoPreview'
import { JobStatus } from './components/JobStatus'
import { api } from './api'

const container = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.08 },
  },
}

const item = {
  hidden: { opacity: 0, y: 16 },
  show: { opacity: 1, y: 0 },
}

export default function App() {
  const [url, setUrl] = useState('')
  const [videoInfo, setVideoInfo] = useState(null)
  const [loadingInfo, setLoadingInfo] = useState(false)
  const [jobId, setJobId] = useState(null)
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState(null)

  const fetchInfo = async () => {
    if (!url.trim()) return
    setError(null)
    setLoadingInfo(true)
    setVideoInfo(null)
    try {
      const info = await api.getInfo(url.trim())
      setVideoInfo(info)
    } catch (e) {
      setError(e.message || 'Could not load video info')
    } finally {
      setLoadingInfo(false)
    }
  }

  const createShort = async (opts = {}) => {
    if (!url.trim()) return
    setError(null)
    setCreating(true)
    setJobId(null)
    try {
      const res = await api.createShort(url.trim(), opts)
      setJobId(res.job_id)
    } catch (e) {
      setError(e.message || 'Failed to start conversion')
    } finally {
      setCreating(false)
    }
  }

  const reset = () => {
    setUrl('')
    setVideoInfo(null)
    setJobId(null)
    setError(null)
  }

  return (
    <div className="min-h-screen bg-grid">
      <motion.div
        className="max-w-2xl mx-auto px-6 py-12 md:py-16"
        variants={container}
        initial="hidden"
        animate="show"
      >
        <motion.header variants={item} className="text-center mb-12">
          <motion.h1
            className="text-4xl md:text-5xl font-bold tracking-tight mb-2"
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
          >
            <span className="bg-gradient-to-r from-indigo-400 to-violet-400 bg-clip-text text-transparent">
              YouTube to Shorts
            </span>
          </motion.h1>
          <motion.p
            className="text-[var(--text-muted)] text-lg"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.2 }}
          >
            Paste a YouTube link and get a vertical short in seconds
          </motion.p>
        </motion.header>

        <motion.div variants={item}>
          <UrlInput
            value={url}
            onChange={setUrl}
            onFetch={fetchInfo}
            loading={loadingInfo}
            disabled={creating}
          />
        </motion.div>

        <AnimatePresence mode="wait">
          {error && (
            <motion.div
              key="error"
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              exit={{ opacity: 0, height: 0 }}
              className="mt-4 p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-red-300 text-sm"
            >
              {error}
            </motion.div>
          )}
        </AnimatePresence>

        <AnimatePresence>
          {videoInfo && !jobId && (
            <motion.div
              key="preview"
              variants={item}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ type: 'spring', stiffness: 300, damping: 30 }}
            >
              <VideoPreview
                info={videoInfo}
                onConvert={createShort}
                converting={creating}
                onReset={reset}
              />
            </motion.div>
          )}
        </AnimatePresence>

        <AnimatePresence>
          {jobId && (
            <motion.div
              key="job"
              initial={{ opacity: 0, scale: 0.98 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
            >
              <JobStatus jobId={jobId} onDone={() => setJobId(null)} />
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>
    </div>
  )
}
