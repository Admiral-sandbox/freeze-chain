'use client'
import { useState } from 'react'
import { runSimulation } from '@/lib/api'
import { Scenario } from '@/lib/types'

const SCENARIOS: { key: Scenario; label: string; desc: string }[] = [
  { key: 'mule_chain', label: 'Chain Pattern', desc: 'Sequential relay across institutions' },
  { key: 'ring_network', label: 'Ring Pattern', desc: 'Circular flow — multi-bank agreement' },
  { key: 'rapid_burst', label: 'Burst Pattern', desc: 'Fan-out convergence detection' },
]

interface Props { onReset: () => void }

export default function SimControls({ onReset }: Props) {
  const [active, setActive] = useState<Scenario>('mule_chain')
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState('')

  async function handleRun() {
    setLoading(true)
    setStatus('Running…')
    try {
      const r = await runSimulation(active)
      setStatus(`Done — ${r.steps} signals, final score ${r.final_score}`)
    } catch (e: any) {
      setStatus(`Error: ${e.message}`)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex gap-2 flex-wrap">
        {SCENARIOS.map(s => (
          <button
            key={s.key}
            onClick={() => setActive(s.key)}
            className="text-xs px-3 py-1.5 rounded-lg transition-all"
            style={{
              background: active === s.key ? '#1a2535' : '#161b22',
              border: `0.5px solid ${active === s.key ? '#378ADD' : '#2a2a2a'}`,
              color: active === s.key ? '#378ADD' : '#888',
            }}
            title={s.desc}
          >
            {s.label}
          </button>
        ))}
      </div>

      <div className="flex gap-2 items-center">
        <button
          onClick={handleRun}
          disabled={loading}
          className="px-4 py-2 rounded-lg text-sm font-medium transition-all"
          style={{
            background: loading ? '#1a2535' : '#185FA5',
            color: '#fff',
            opacity: loading ? 0.7 : 1,
          }}
        >
          {loading ? 'Running…' : '▶ Run Simulation'}
        </button>

        <button
          onClick={onReset}
          className="px-3 py-2 rounded-lg text-sm transition-all"
          style={{ background: '#161b22', border: '0.5px solid #2a2a2a', color: '#888' }}
        >
          ↺ Reset
        </button>
      </div>

      {status && (
        <p className="text-xs" style={{ color: '#5DCAA5' }}>{status}</p>
      )}
    </div>
  )
}
