import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { api } from '../api'

const STEP_LABELS = [
  { key: 'queued', label: 'Queued', icon: '⏳' },
  { key: 'downloading', label: 'Download', icon: '⬇️' },
  { key: 'converting', label: 'Convert', icon: '🔄' },
  { key: 'completed', label: 'Ready', icon: '✅' },
]

function formatElapsed(ms) {
  const sec = Math.floor(ms / 1000)
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return m > 0 ? `${m}m ${s}s` : `${s}s`
}

export function JobStatus({ jobId, onDone }) {
  const [job, setJob] = useState(null)
  const [polling, setPolling] = useState(true)
  const [elapsed, setElapsed] = useState(0)
  const [showLogs, setShowLogs] = useState(false)

  useEffect(() => {
    let t
    const poll = async () => {
      try {
        const data = await api.getJob(jobId)
        setJob(data)
        if (data.status === 'completed' || data.status === 'failed') {
          setPolling(false)
        }
      } catch {
        setPolling(false)
      }
    }
    poll()
    if (polling) {
      t = setInterval(poll, 800)
    }
    return () => clearInterval(t)
  }, [jobId, polling])

  useEffect(() => {
    if (!job?.started_at) return
    const start = new Date(job.started_at).getTime()
    const tick = () => setElapsed(Date.now() - start)
    tick()
    const id = setInterval(tick, 1000)
    return () => clearInterval(id)
  }, [job?.started_at])

  if (!job) {
    return (
      <motion.div
        className="mt-8 rounded-2xl bg-slate-800/90 border-2 border-slate-600 shadow-xl shadow-black/30 p-8 text-center"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
      >
        <div className="inline-block w-8 h-8 border-2 border-slate-500 border-t-indigo-400 rounded-full animate-spin" />
        <p className="mt-3 text-slate-300 font-medium">Starting...</p>
      </motion.div>
    )
  }

  const isDone = job.status === 'completed'
  const isFailed = job.status === 'failed'
  const inProgress = !isDone && !isFailed
  const statusStep = STEP_LABELS.findIndex(s => s.key === job.status) + 1
  const currentStepIndex = statusStep > 0
    ? Math.min(statusStep, STEP_LABELS.length)
    : Math.min(job.stage_index ?? 3, STEP_LABELS.length) || 3
  const progressPct = job.progress ?? 0

  return (
    <div
      className="mt-8 rounded-2xl bg-slate-800/90 border-2 border-slate-600 shadow-xl shadow-black/30 overflow-hidden"
      style={{ opacity: 1 }}
    >
      {/* Step panel - high contrast, stands out from page */}
      <div className="px-6 pt-6 pb-4 bg-slate-800/95 rounded-t-2xl">
        <div className="flex items-center justify-between gap-4 mb-4">
          <span className="text-lg font-bold text-white">
            {isFailed ? 'Failed' : `Step ${currentStepIndex} of ${STEP_LABELS.length}`}
          </span>
          {job.started_at && (
            <span className="text-sm font-medium text-slate-300 tabular-nums">
              Elapsed: {formatElapsed(elapsed)}
            </span>
          )}
        </div>

        <div className="flex gap-2 sm:gap-3">
          {STEP_LABELS.map((step, i) => {
            const stepNum = i + 1
            const active = step.key === job.status
            const done = stepNum < currentStepIndex || (isDone && step.key === 'completed')
            const isCurrent = active || (isFailed && stepNum === currentStepIndex)
            return (
              <div
                key={step.key}
                className={`flex-1 min-w-0 rounded-xl border-2 p-3 text-center transition-colors ${
                  done
                    ? 'border-emerald-400 bg-emerald-500/20'
                    : isCurrent
                    ? 'border-indigo-400 bg-indigo-500/25'
                    : 'border-slate-500 bg-slate-700/60'
                }`}
              >
                <span className="block text-xl mb-1" aria-hidden>
                  {done ? '✓' : step.icon}
                </span>
                <span
                  className={`block text-sm font-semibold truncate ${
                    done ? 'text-emerald-300' : isCurrent ? 'text-indigo-200' : 'text-slate-400'
                  }`}
                >
                  {step.label}
                </span>
              </div>
            )
          })}
        </div>

        <p className="mt-4 text-white font-semibold flex items-center gap-2 text-base">
          <span>{STEP_LABELS.find(s => s.key === job.status)?.icon ?? '⏳'}</span>
          {job.message}
        </p>
      </div>

      {/* Progress bar (when in progress) */}
      {inProgress && (
        <div className="px-6 pb-4 bg-slate-800/95">
          <div className="h-3 rounded-full bg-slate-600 overflow-hidden">
            <motion.div
              className="h-full bg-indigo-500 rounded-full"
              initial={{ width: 0 }}
              animate={{ width: `${progressPct}%` }}
              transition={{ type: 'spring', stiffness: 50, damping: 20 }}
            />
          </div>
          <p className="text-right text-sm font-semibold text-slate-300 mt-1 tabular-nums">{progressPct}%</p>
        </div>
      )}

      {/* Error message when failed */}
      {isFailed && job.message && (
        <div className="mx-6 mb-4 p-4 rounded-xl bg-red-950/50 border-2 border-red-500/50 text-red-200 text-sm font-mono overflow-x-auto max-h-32 overflow-y-auto">
          {job.message}
        </div>
      )}

      {/* Actions + optional logs - high contrast buttons */}
      <div className="p-6 flex flex-col sm:flex-row sm:items-center gap-4 border-t-2 border-slate-600 bg-slate-800/80">
        <div className="flex-1" />
        <div className="flex flex-wrap gap-3">
          <AnimatePresence>
            {isDone && job.download_url && (
              <motion.a
                href={api.downloadUrl(jobId)}
                download={job.is_batch ? `shorts_batch_${jobId}.zip` : `short_${jobId}.mp4`}
                className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-white font-semibold transition-colors"
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.98 }}
              >
                {job.is_batch ? 'Download ZIP' : 'Download short'}
              </motion.a>
            )}
          </AnimatePresence>
          {Array.isArray(job.logs) && job.logs.length > 0 && (
            <motion.button
              type="button"
              onClick={() => setShowLogs(!showLogs)}
              className="px-4 py-2.5 rounded-xl border-2 border-slate-500 bg-slate-700/80 text-slate-200 hover:bg-slate-600 hover:text-white hover:border-slate-400 font-medium text-sm transition-colors"
            >
              {showLogs ? 'Hide logs' : 'Show logs'}
            </motion.button>
          )}
          <motion.button
            type="button"
            onClick={onDone}
            className="px-5 py-2.5 rounded-xl border-2 border-slate-500 bg-slate-700/80 text-slate-200 hover:bg-slate-600 hover:text-white hover:border-slate-400 font-medium transition-colors"
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
          >
            {isDone || isFailed ? 'New video' : 'Cancel'}
          </motion.button>
        </div>
      </div>

      <AnimatePresence>
        {showLogs && Array.isArray(job.logs) && job.logs.length > 0 && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="border-t-2 border-slate-600 overflow-hidden"
          >
            <div className="p-4 bg-slate-900 max-h-40 overflow-y-auto font-mono text-xs text-slate-300 space-y-1">
              {job.logs.map((line, i) => (
                <div key={i}>{line}</div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
