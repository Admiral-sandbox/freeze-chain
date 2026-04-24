export interface GraphNode {
  id: string
  type: 'account' | 'bank'
  suspect?: boolean
  val?: number
  community_id?: number
  sfi_score?: number
  pagerank_score?: number
  stress_level?: number
}

export interface GraphEdge {
  from: string
  to: string
  amount?: number
  source?: string
  target?: string
}

export interface GraphData {
  nodes: GraphNode[]
  edges: GraphEdge[]
}

export interface SignalEvent {
  type: 'consensus_update'
  signal_id: string
  bank_id: string
  account_id: string
  confidence: number
  evidence: string
  consensus_score: number
  supporting_banks: string[]
  total_signals: number
  overlap_triggered: boolean
  overlap_count: number
  graph: GraphData
}

export interface SfiUpdateEvent {
  type: 'SFI_UPDATE'
  scores: Record<string, number>
  network_state: 'STABLE' | 'STRESSED' | 'CRITICAL'
  timestamp: string
}

export interface CommunitiesDetectedEvent {
  type: 'COMMUNITIES_DETECTED'
  communities: Record<string, number>
  community_stress: Record<string, number>
}

export interface CascadeSimulationEvent {
  type: 'CASCADE_SIMULATION'
  banks_affected: Array<{
    bank_id: string
    projected_loss: number
    cascade_depth: number
    is_defaulted: boolean
  }>
  total_network_loss: number
  cascade_path: string[]
  triggered_by: string
}

export interface NetworkAlertEvent {
  type: 'NETWORK_ALERT'
  severity: 'STABLE' | 'STRESSED' | 'CRITICAL'
  message: string
  affected_bank: string
  sfi_score: number
  recommended_action: string
}

export type WsMessage =
  | SignalEvent
  | SfiUpdateEvent
  | CommunitiesDetectedEvent
  | CascadeSimulationEvent
  | NetworkAlertEvent

export interface ConsensusState {
  score: number
  supporting_banks: string[]
  total_signals: number
  overlap_triggered: boolean
  overlap_count: number
  graph: GraphData
  signals: SignalEvent[]
}

export type Scenario = 'mule_chain' | 'ring_network' | 'rapid_burst'
