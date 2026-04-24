'use client'
import dynamic from 'next/dynamic'
import { useCallback, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useWebSocket }       from '@/hooks/useWebSocket'
import { useConsensusStore }  from '@/hooks/useConsensusStore'
import ConsensusMeter from '@/components/ConsensusMeter'
import SignalFeed     from '@/components/SignalFeed'
import SystemicIntelligencePanel from '@/components/SystemicIntelligencePanel'

const GraphView = dynamic(() => import('@/components/GraphView'), { ssr: false })
import EvidenceChain  from '@/components/EvidenceChain'
import BankTimeline   from '@/components/BankTimeline'
import SimControls    from '@/components/SimControls'
import { SignalEvent, WsMessage } from '@/lib/types'

const BANK_DISPLAY: Record<string, string> = {
  'AXIS-001': 'Axis Bank', 'HDFC-001': 'HDFC Bank', 'ICICI-001': 'ICICI Bank',
}

export default function Dashboard() {
  const { state, handleEvent, reset } = useConsensusStore()
  const [wsMessages, setWsMessages] = useState<WsMessage[]>([])

  const onMessage = useCallback((e: WsMessage) => {
    setWsMessages(prev => [...prev, e].slice(-50))
    if (e.type === 'consensus_update') {
      handleEvent(e)
    }
  }, [handleEvent])
  useWebSocket(onMessage)

  const { score, supporting_banks, total_signals, overlap_triggered, graph, signals } = state

  return (
    <div className="min-h-screen p-4 md:p-6" style={{ background: '#0f1117' }}>
      <div className="flex min-h-[calc(100vh-2rem)] flex-col gap-4 xl:flex-row">
        <div className="flex-[3]">
          {/* Header */}
          <div className="mb-6 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-7 w-7 items-center justify-center rounded-lg" style={{ background: '#185FA5' }}>
                <span style={{ fontSize: 14 }}>⬡</span>
              </div>
              <div>
                <h1 className="text-base font-medium leading-none text-gray-100">FreezeChain</h1>
                <p className="mt-0.5 text-xs text-gray-500">Real-time inter-bank coordination protocol</p>
              </div>
            </div>
            <div className="flex items-center gap-2 text-xs text-gray-500">
              <span className="h-2 w-2 rounded-full bg-green-500 animate-pulse" />
              3 institutions connected · Live
            </div>
          </div>

          <AnimatePresence>
            {overlap_triggered && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                className="mb-4 rounded-xl px-4 py-3 text-sm font-medium"
                style={{
                  background: '#2a1010',
                  border: '1px solid #E24B4A55',
                  color: '#E24B4A',
                }}
              >
                ⚑ Cross-institution agreement reached — independent signals confirm a shared entity cluster
              </motion.div>
            )}
          </AnimatePresence>

          <div className="mb-4 grid grid-cols-3 gap-3">
            {[
              { label: 'Consensus score', value: Math.round(score), color: score >= 75 ? '#E24B4A' : score >= 45 ? '#EF9F27' : '#5DCAA5' },
              { label: 'Signals received', value: total_signals, color: '#378ADD' },
              { label: 'Entities in cluster', value: graph.nodes.length, color: '#7F77DD' },
            ].map(m => (
              <div key={m.label} className="rounded-xl p-3" style={{ background: '#161b22', border: '0.5px solid #2a2a2a' }}>
                <p className="mb-1 text-[10px] uppercase tracking-wide text-gray-500">{m.label}</p>
                <p className="text-2xl font-medium" style={{ color: m.color }}>{m.value}</p>
              </div>
            ))}
          </div>

          <div className="mb-4 grid grid-cols-1 gap-4 lg:grid-cols-5">
            <div className="rounded-xl p-4 lg:col-span-3" style={{ background: '#161b22', border: '0.5px solid #2a2a2a' }}>
              <p className="mb-3 text-[10px] uppercase tracking-wide text-gray-500">Transaction graph</p>
              <GraphView graph={graph} signals={signals} triggered={overlap_triggered} wsMessages={wsMessages} />
            </div>

            <div className="flex flex-col gap-4 lg:col-span-2">
              <div className="flex flex-col items-center rounded-xl p-4" style={{ background: '#161b22', border: '0.5px solid #2a2a2a' }}>
                <p className="mb-3 self-start text-[10px] uppercase tracking-wide text-gray-500">Collective confidence</p>
                <ConsensusMeter score={score} triggered={overlap_triggered} />
              </div>

              <div className="rounded-xl p-4" style={{ background: '#161b22', border: '0.5px solid #2a2a2a' }}>
                <p className="mb-3 text-[10px] uppercase tracking-wide text-gray-500">Participating institutions</p>
                <div className="flex flex-col gap-2">
                  {['AXIS-001','HDFC-001','ICICI-001'].map((bid, i) => {
                    const active = supporting_banks.includes(bid)
                    const colors = ['#378ADD','#7F77DD','#EF9F27']
                    return (
                      <div key={bid} className="flex items-center gap-2">
                        <span className="h-2 w-2 rounded-full" style={{ background: active ? colors[i] : '#2a2a2a' }} />
                        <span className="text-xs" style={{ color: active ? '#e2e2e0' : '#555' }}>
                          {BANK_DISPLAY[bid]}
                        </span>
                        {active && (
                          <span className="ml-auto rounded px-1.5 py-0.5 text-[10px]"
                            style={{ background: `${colors[i]}20`, color: colors[i] }}>
                            reporting
                          </span>
                        )}
                      </div>
                    )
                  })}
                </div>
              </div>
            </div>
          </div>

          <div className="mb-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-xl p-4" style={{ background: '#161b22', border: '0.5px solid #2a2a2a' }}>
              <p className="mb-3 text-[10px] uppercase tracking-wide text-gray-500">Evidence chain</p>
              <EvidenceChain signals={signals} />
            </div>
            <div className="rounded-xl p-4" style={{ background: '#161b22', border: '0.5px solid #2a2a2a' }}>
              <p className="mb-3 text-[10px] uppercase tracking-wide text-gray-500">Live signal feed</p>
              <SignalFeed signals={signals} />
            </div>
          </div>

          <div className="mb-4 rounded-xl p-4" style={{ background: '#161b22', border: '0.5px solid #2a2a2a' }}>
            <p className="mb-3 text-[10px] uppercase tracking-wide text-gray-500">
              Institution signal timeline
            </p>
            <BankTimeline signals={signals} />
          </div>

          <div className="rounded-xl p-4" style={{ background: '#161b22', border: '0.5px solid #2a2a2a' }}>
            <p className="mb-3 text-[10px] uppercase tracking-wide text-gray-500">Simulation controls</p>
            <SimControls onReset={reset} />
          </div>
        </div>

        <div className="xl:flex-[2] xl:border-l xl:border-slate-700/50 xl:pl-4 xl:overflow-y-auto">
          <SystemicIntelligencePanel wsMessages={wsMessages} />
        </div>
      </div>
    </div>
  )
}
