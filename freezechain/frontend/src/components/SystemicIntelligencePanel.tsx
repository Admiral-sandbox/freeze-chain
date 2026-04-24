'use client'

import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { WsMessage } from '@/lib/types'

interface SFIData {
  bank_sfi_scores: Record<string, number>
  network_state: 'STABLE' | 'STRESSED' | 'CRITICAL'
  max_sfi: number
}

interface CascadeResult {
  banks_affected: Array<{ bank_id: string; projected_loss: number; cascade_depth: number; is_defaulted: boolean }>
  total_network_loss: number
  cascade_path: string[]
  triggered_by: string
}

interface Props {
  wsMessages: WsMessage[]
}

const STATE_COLORS = {
  STABLE: { bg: 'bg-emerald-500/10', text: 'text-emerald-400', border: 'border-emerald-500/30' },
  STRESSED: { bg: 'bg-amber-500/10', text: 'text-amber-400', border: 'border-amber-500/30' },
  CRITICAL: { bg: 'bg-red-500/10', text: 'text-red-400', border: 'border-red-500/30' },
}

export default function SystemicIntelligencePanel({ wsMessages }: Props) {
  const [sfiData, setSfiData] = useState<SFIData | null>(null)
  const [communities, setCommunities] = useState<Record<string, number>>({})
  const [cascadeResult, setCascadeResult] = useState<CascadeResult | null>(null)
  const [simulatingBank, setSimulatingBank] = useState<string | null>(null)
  const [isRunningCascade, setIsRunningCascade] = useState(false)
  const [networkAlerts, setNetworkAlerts] = useState<string[]>([])

  useEffect(() => {
    fetch('/api/systemic-fragility')
      .then(r => r.json())
      .then(data => setSfiData(data))
      .catch(() => setSfiData(null))

    fetch('/api/detect-communities', { method: 'POST' })
      .then(r => r.json())
      .then(data => setCommunities(data.communities || {}))
      .catch(() => setCommunities({}))
  }, [])

  useEffect(() => {
    if (!wsMessages.length) return
    const latest = wsMessages[wsMessages.length - 1]

    if (latest.type === 'SFI_UPDATE') {
      setSfiData({
        bank_sfi_scores: latest.scores,
        network_state: latest.network_state,
        max_sfi: Math.max(...Object.values(latest.scores)),
      })
    }

    if (latest.type === 'COMMUNITIES_DETECTED') {
      setCommunities(latest.communities || {})
    }

    if (latest.type === 'CASCADE_SIMULATION') {
      setCascadeResult(latest)
      setIsRunningCascade(false)
    }

    if (latest.type === 'NETWORK_ALERT') {
      setNetworkAlerts(prev => [latest.message, ...prev].slice(0, 5))
    }
  }, [wsMessages])

  const runCascadeSimulation = async (bankId: string) => {
    setSimulatingBank(bankId)
    setIsRunningCascade(true)
    setCascadeResult(null)
    await fetch('/api/cascade-simulation', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ bank_id: bankId, shock_amount: 150.0 }),
    })
  }

  const networkState = sfiData?.network_state || 'STABLE'
  const colors = STATE_COLORS[networkState]

  return (
    <div className="flex h-full flex-col gap-4 p-4 bg-slate-900 rounded-xl border border-slate-700/50">
      <motion.div
        animate={{ opacity: [0.82, 1, 0.82] }}
        transition={{ repeat: Infinity, duration: networkState === 'CRITICAL' ? 1.5 : 4 }}
        className={`px-4 py-3 rounded-lg border ${colors.bg} ${colors.border} flex items-center justify-between`}
      >
        <div>
          <div className="text-xs text-slate-400 font-mono tracking-widest uppercase mb-0.5">
            Network Fragility State
          </div>
          <div className={`text-xl font-bold ${colors.text}`}>
            {networkState}
          </div>
        </div>
        <div className="text-right">
          <div className="text-xs text-slate-400 mb-0.5">Peak SFI</div>
          <div className={`text-2xl font-mono font-bold ${colors.text}`}>
            {sfiData?.max_sfi?.toFixed(1) ?? '--'}
          </div>
        </div>
      </motion.div>

      <div>
        <div className="text-xs text-slate-400 font-mono tracking-widest uppercase mb-2">
          Systemic Fragility Index - per institution
        </div>
        <div className="flex flex-col gap-2">
          {Object.entries(sfiData?.bank_sfi_scores || {}).map(([bank, score]) => {
            const pct = Math.min(100, score)
            const barColor = pct > 70 ? 'bg-red-500' : pct > 40 ? 'bg-amber-500' : 'bg-emerald-500'
            const communityId = communities[bank]
            const communityColors = ['text-sky-400', 'text-violet-400', 'text-rose-400', 'text-teal-400']
            const commColor = communityId !== undefined ? communityColors[communityId % 4] : 'text-slate-400'

            return (
              <div key={bank} className="group">
                <div className="mb-1 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium text-slate-200">{bank}</span>
                    {communityId !== undefined && (
                      <span className={`text-xs font-mono ${commColor}`}>
                        cluster {communityId}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-mono text-slate-300">{score.toFixed(1)}</span>
                    <button
                      onClick={() => runCascadeSimulation(bank)}
                      disabled={isRunningCascade}
                      className="opacity-0 group-hover:opacity-100 rounded bg-slate-700 px-2 py-0.5 text-xs text-slate-300 transition-all hover:bg-slate-600"
                    >
                      {simulatingBank === bank && isRunningCascade ? 'simulating...' : 'simulate cascade'}
                    </button>
                  </div>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-slate-700/60">
                  <motion.div
                    className={`h-full rounded-full ${barColor}`}
                    initial={{ width: 0 }}
                    animate={{ width: `${pct}%` }}
                    transition={{ duration: 0.6, ease: 'easeOut' }}
                  />
                </div>
              </div>
            )
          })}
        </div>
      </div>

      <AnimatePresence>
        {cascadeResult && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="rounded-lg border border-red-500/20 bg-red-950/30 p-3"
          >
            <div className="mb-2 text-xs font-mono uppercase tracking-widest text-red-400">
              Cascade Simulation - what if {simulatingBank} defaults?
            </div>
            <div className="mb-2 font-mono text-xs text-slate-300">
              {cascadeResult.cascade_path.join(' → ')}
            </div>
            <div className="flex gap-4 text-sm">
              <div>
                <div className="text-xs text-slate-400">Banks Affected</div>
                <div className="font-bold text-white">{cascadeResult.banks_affected.length}</div>
              </div>
              <div>
                <div className="text-xs text-slate-400">Total Network Loss</div>
                <div className="font-bold font-mono text-red-400">{cascadeResult.total_network_loss.toFixed(1)}</div>
              </div>
              <div>
                <div className="text-xs text-slate-400">Defaulted</div>
                <div className="font-bold text-red-400">
                  {cascadeResult.banks_affected.filter(b => b.is_defaulted).length}
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {networkAlerts.length > 0 && (
        <div>
          <div className="mb-2 text-xs font-mono uppercase tracking-widest text-slate-400">Live Alerts</div>
          <div className="flex flex-col gap-1.5">
            {networkAlerts.map((alert, index) => (
              <motion.div
                key={`${alert}-${index}`}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1 - index * 0.18, x: 0 }}
                className="rounded border border-amber-500/10 bg-amber-500/5 px-2 py-1.5 font-mono text-xs text-amber-300/90"
              >
                {alert}
              </motion.div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}