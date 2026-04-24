import { useState, useCallback } from 'react'
import { ConsensusState, SignalEvent, GraphData } from '@/lib/types'

const EMPTY_GRAPH: GraphData = { nodes: [], edges: [] }

const INITIAL: ConsensusState = {
  score: 0,
  supporting_banks: [],
  total_signals: 0,
  overlap_triggered: false,
  overlap_count: 0,
  graph: EMPTY_GRAPH,
  signals: [],
}

export function useConsensusStore() {
  const [state, setState] = useState<ConsensusState>(INITIAL)

  const handleEvent = useCallback((event: SignalEvent) => {
    setState(prev => ({
      score:             event.consensus_score,
      supporting_banks:  event.supporting_banks,
      total_signals:     event.total_signals,
      overlap_triggered: event.overlap_triggered,
      overlap_count:     event.overlap_count,
      graph:             event.graph ?? prev.graph,
      signals:           [event, ...prev.signals].slice(0, 50),
    }))
  }, [])

  const reset = useCallback(() => setState(INITIAL), [])

  return { state, handleEvent, reset }
}
