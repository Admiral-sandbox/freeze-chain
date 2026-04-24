'use client'
import { motion, AnimatePresence } from 'framer-motion'
import { SignalEvent } from '@/lib/types'

const BANK_COLORS: Record<string, string> = {
  'AXIS-001':  '#378ADD',
  'HDFC-001':  '#7F77DD',
  'ICICI-001': '#EF9F27',
}
const BANK_NAMES: Record<string, string> = {
  'AXIS-001':  'Axis',
  'HDFC-001':  'HDFC',
  'ICICI-001': 'ICICI',
}

interface Props { signals: SignalEvent[] }

export default function SignalFeed({ signals }: Props) {
  return (
    <div className="flex flex-col gap-2 overflow-y-auto max-h-72 pr-1">
      <AnimatePresence initial={false}>
        {signals.length === 0 && (
          <p className="text-xs text-gray-500 py-4 text-center">No signals yet — run a simulation</p>
        )}
        {signals.map((s) => {
          const bankColor = BANK_COLORS[s.bank_id] || '#888'
          const bankName  = BANK_NAMES[s.bank_id]  || s.bank_id
          const confPct   = Math.round(s.confidence * 100)

          return (
            <motion.div
              key={s.signal_id}
              layout
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.25 }}
              className="flex items-start gap-2 p-2.5 rounded-lg text-xs"
              style={{ background: '#161b22', border: '0.5px solid #2a2a2a' }}
            >
              <span
                className="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-medium"
                style={{ background: `${bankColor}20`, color: bankColor }}
              >
                {bankName}
              </span>

              <div className="flex-1 min-w-0">
                <span className="font-medium text-gray-200">{s.account_id}</span>
                <span className="text-gray-500 ml-1">· {s.evidence || 'Institution signal'}</span>
              </div>

              <span
                className="shrink-0 px-1.5 py-0.5 rounded text-[10px] font-medium"
                style={{
                  background: confPct >= 85 ? '#2a1010' : confPct >= 70 ? '#1f1800' : '#1a1a1a',
                  color:      confPct >= 85 ? '#E24B4A' : confPct >= 70 ? '#EF9F27' : '#888',
                }}
              >
                {confPct}%
              </span>
            </motion.div>
          )
        })}
      </AnimatePresence>
    </div>
  )
}
