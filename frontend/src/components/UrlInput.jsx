import { motion } from 'framer-motion'

export function UrlInput({ value, onChange, onFetch, loading, disabled }) {
  return (
    <div className="relative">
      <motion.div
        className="flex gap-2 rounded-2xl bg-[var(--surface)] border border-[var(--border)] p-2 shadow-xl glow-sm"
        whileFocus={{ boxShadow: '0 0 40px -10px rgba(99, 102, 241, 0.35)' }}
      >
        <input
          type="url"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && onFetch()}
          placeholder="Paste YouTube video URL..."
          className="flex-1 min-w-0 bg-transparent px-5 py-4 text-[var(--text)] placeholder:text-[var(--text-muted)] focus:outline-none text-lg"
          disabled={disabled}
        />
        <motion.button
          type="button"
          onClick={onFetch}
          disabled={!value.trim() || loading || disabled}
          className="px-6 py-4 rounded-xl bg-indigo-500 hover:bg-indigo-400 text-white font-medium disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
        >
          {loading ? (
            <span className="flex items-center gap-2">
              <Spinner />
              Fetching…
            </span>
          ) : (
            'Load'
          )}
        </motion.button>
      </motion.div>
    </div>
  )
}

function Spinner() {
  return (
    <motion.span
      className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full"
      animate={{ rotate: 360 }}
      transition={{ duration: 0.8, repeat: Infinity, ease: 'linear' }}
    />
  )
}
