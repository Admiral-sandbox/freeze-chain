'use client'
import { motion } from 'framer-motion'
import { SignalEvent } from '@/lib/types'

const BANKS = [
  { id: 'AXIS-001', name: 'Axis Bank', color: '#378ADD' },
  { id: 'HDFC-001', name: 'HDFC Bank', color: '#7F77DD' },
  { id: 'ICICI-001', name: 'ICICI Bank', color: '#EF9F27' },
]

interface Props {
  signals: SignalEvent[]
}

export default function BankTimeline({ signals }: Props) {
  const total = Math.max(signals.length, 1)

  return (
    <div className="flex flex-col gap-3">
      {BANKS.map((bank) => {
        const mine = signals.filter((s) => s.bank_id === bank.id)
        return (
          <div key={bank.id} className="flex items-center gap-3">
            <span className="text-xs w-20 shrink-0 font-medium" style={{ color: bank.color }}>
              {bank.name}
            </span>
            <div className="flex-1 relative h-1.5 rounded-full" style={{ background: '#1e2433' }}>
              {mine.map((sig, i) => {
                const pos = signals.indexOf(sig)
                return (
                  <motion.div
                    key={sig.signal_id}
                    initial={{ scale: 0, opacity: 0 }}
                    animate={{ scale: 1, opacity: 1 }}
                    transition={{ delay: i * 0.1 }}
                    title={`${sig.account_id} · ${Math.round(sig.confidence * 100)}%`}
                    className="absolute top-1/2 w-3 h-3 rounded-full cursor-pointer"
                    style={{
                      left: `calc(${(pos / total) * 100}% )`,
                      transform: 'translate(-50%, -50%)',
                      background: bank.color,
                      border: sig.overlap_triggered ? '2px solid #E24B4A' : 'none',
                    }}
                  />
                )
              })}
            </div>
            <span className="text-xs w-5 text-right" style={{ color: '#555' }}>
              {mine.length}
            </span>
          </div>
        )
      })}
      {signals.length === 0 && (
        <p className="text-xs text-center py-1" style={{ color: '#444' }}>
          Timeline populates as signals arrive
        </p>
      )}
    </div>
  )
}
