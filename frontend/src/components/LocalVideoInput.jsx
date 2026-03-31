import { motion } from 'framer-motion'

export function LocalVideoInput({ file, onFileChange, disabled }) {
  const label = file ? `Selected: ${file.name}` : 'Choose a video file...'

  return (
    <div className="relative">
      <motion.div
        className="flex flex-col sm:flex-row gap-2 rounded-2xl bg-[var(--surface)] border border-[var(--border)] p-3 sm:p-2 shadow-xl glow-sm"
        whileFocus={{ boxShadow: '0 0 40px -10px rgba(99, 102, 241, 0.35)' }}
      >
        <div className="flex-1 min-w-0 px-3 py-2 text-[var(--text-muted)] text-sm">
          <p className="font-medium text-[var(--text)] mb-1">Local video</p>
          <p className="truncate">{label}</p>
        </div>
        <motion.label
          className="inline-flex items-center justify-center px-6 py-3 rounded-xl bg-indigo-500 hover:bg-indigo-400 text-white font-medium cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          whileHover={{ scale: disabled ? 1 : 1.02 }}
          whileTap={{ scale: disabled ? 1 : 0.98 }}
        >
          <span>Browse</span>
          <input
            type="file"
            accept="video/*"
            disabled={disabled}
            className="hidden"
            onChange={(e) => onFileChange(e.target.files?.[0] ?? null)}
          />
        </motion.label>
      </motion.div>
      <p className="mt-2 text-xs text-[var(--text-muted)]">
        Upload a local video file to convert it into a vertical short or batch of clips.
      </p>
    </div>
  )
}

