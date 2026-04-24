'use client'
import { SignalEvent } from '@/lib/types'
import { motion } from 'framer-motion'

interface Props { signals: SignalEvent[] }

export default function EvidenceChain({ signals }: Props) {
  // Build chains from signal order — each new account adds a hop
  const flaggedSequence = Array.from(
    new Map(signals.map(s => [s.account_id, s])).values()
  ).slice(0, 8)

  if (flaggedSequence.length === 0) {
    return (
      <p className="text-xs text-gray-600 py-2">
        Evidence paths appear as signals arrive
      </p>
    )
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-1.5 flex-wrap">
        {flaggedSequence.map((s, i) => (
          <div key={s.account_id} className="flex items-center gap-1.5">
            <motion.span
              initial={{ scale: 0.8, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              transition={{ delay: i * 0.08 }}
              className="px-2.5 py-1 rounded-full text-xs font-medium"
              style={{
                background: s.overlap_triggered ? '#2a1010' : '#1f1800',
                color:      s.overlap_triggered ? '#E24B4A' : '#EF9F27',
                border:     `1px solid ${s.overlap_triggered ? '#E24B4A44' : '#EF9F2744'}`,
              }}
            >
              {s.account_id}
            </motion.span>
            {i < flaggedSequence.length - 1 && (
              <span className="text-gray-600 text-sm">→</span>
            )}
          </div>
        ))}
      </div>

      <div className="flex flex-wrap gap-2 mt-1">
        {flaggedSequence.map(s => (
          <span key={s.signal_id} className="text-[10px] text-gray-600">
            {s.account_id}: {s.evidence || 'flagged'}
          </span>
        ))}
      </div>
    </div>
  )
}
