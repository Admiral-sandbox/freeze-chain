'use client'
import ForceGraph2D from 'react-force-graph-2d'
import { useMemo, useRef, useCallback, useEffect, useState } from 'react'
import { GraphData, SignalEvent, WsMessage } from '@/lib/types'

interface Props {
  graph: GraphData
  signals: SignalEvent[]
  triggered: boolean
  wsMessages?: WsMessage[]
}

export default function GraphView({ graph, signals, triggered }: Props) {
  const fgRef = useRef<any>()
  const containerRef = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(400)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const ro = new ResizeObserver(() => setWidth(el.offsetWidth))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const flaggedIds = useMemo(
    () => new Set(signals.map(s => s.account_id)),
    [signals]
  )

  const overlapIds = useMemo(
    () => new Set(signals.filter(s => s.overlap_triggered).map(s => s.account_id)),
    [signals]
  )

  const fgData = useMemo(() => ({
    nodes: graph.nodes.map(n => ({
      id: n.id,
      label: n.id,
      type: n.type,
      community_id: n.community_id,
      sfi_score: n.sfi_score,
      pagerank_score: n.pagerank_score,
      stress_level: n.stress_level,
      val: n.type === 'bank'
        ? 8 + ((n.sfi_score ?? 0) / 10)
        : overlapIds.has(n.id) ? 8 : flaggedIds.has(n.id) ? 6 : 4,
      color: n.type === 'bank'
        ? ((n.sfi_score ?? 0) > 70 ? '#ef4444'
          : (n.sfi_score ?? 0) > 40 ? '#f59e0b'
          : ['#22d3ee', '#a78bfa', '#fb7185', '#34d399', '#f59e0b'][(n.community_id ?? 0) % 5])
        : overlapIds.has(n.id)
        ? '#E24B4A'
        : flaggedIds.has(n.id)
        ? '#EF9F27'
        : '#5F5E5A',
    })),
    links: graph.edges.map(e => ({
      source: e.from || e.source,
      target: e.to   || e.target,
      amount: e.amount ?? 0,
    })),
  }), [graph, flaggedIds, overlapIds])

  const nodeCanvasObject = useCallback((node: any, ctx: CanvasRenderingContext2D) => {
    const r = node.val ?? 4
    ctx.beginPath()
    ctx.arc(node.x, node.y, r, 0, 2 * Math.PI)
    ctx.fillStyle = node.color
    ctx.fill()

    // Glow ring on overlap
    if (overlapIds.has(node.id) && triggered) {
      ctx.beginPath()
      ctx.arc(node.x, node.y, r + 4, 0, 2 * Math.PI)
      ctx.strokeStyle = '#E24B4A66'
      ctx.lineWidth = 2
      ctx.stroke()
    }

    if (node.type === 'bank' && (node.sfi_score ?? 0) > 70) {
      ctx.beginPath()
      ctx.arc(node.x, node.y, r + 6, 0, 2 * Math.PI)
      ctx.strokeStyle = '#ef444444'
      ctx.lineWidth = 1.5
      ctx.stroke()
    }

    // Label
    ctx.fillStyle = '#ccc'
    ctx.font = '5px sans-serif'
    ctx.textAlign = 'center'
    ctx.fillText(node.label, node.x, node.y + r + 6)

    if (node.type === 'bank') {
      ctx.font = '4.5px sans-serif'
      ctx.fillStyle = '#94a3b8'
      const meta = `SFI ${Number(node.sfi_score ?? 0).toFixed(1)} · C${node.community_id ?? 0}`
      ctx.fillText(meta, node.x, node.y + r + 12)
    }
  }, [overlapIds, triggered])

  return (
    <div
      ref={containerRef}
      className="w-full rounded-xl overflow-hidden"
      style={{ height: 300, background: '#0d1117', border: '0.5px solid #2a2a2a' }}
    >
      {fgData.nodes.length === 0 ? (
        <div className="flex items-center justify-center h-full text-sm text-gray-600">
          Graph will appear after simulation starts
        </div>
      ) : (
        <ForceGraph2D
          ref={fgRef}
          graphData={fgData}
          nodeColor={(node: any) => node.color}
          nodeVal={(node: any) => node.val}
          nodeLabel={(node: any) => {
            if (node.type !== 'bank') return node.id
            return `${node.id}\nSFI: ${node.sfi_score?.toFixed(1) ?? 'N/A'}\nCluster: ${node.community_id ?? '?'}\nPageRank: ${node.pagerank_score?.toFixed(3) ?? 'N/A'}`
          }}
          nodeCanvasObject={nodeCanvasObject}
          nodeCanvasObjectMode={() => 'replace'}
          linkColor={(link: any) => {
            if ((link.stress_level ?? 0) > 0.7) return 'rgba(239, 68, 68, 0.6)'
            if ((link.stress_level ?? 0) > 0.4) return 'rgba(245, 158, 11, 0.5)'
            if ((link.amount ?? 0) > 40000) return 'rgba(55, 137, 221, 0.45)'
            return '#2a2a2a'
          }}
          linkWidth={(link: any) => Math.log((link.amount ?? 0) + 1) / 2 + 0.5}
          linkDirectionalArrowLength={3}
          linkDirectionalArrowRelPos={1}
          linkDirectionalParticles={2}
          linkDirectionalParticleSpeed={0.004}
          linkDirectionalParticleColor={() => '#378ADD'}
          backgroundColor="#0d1117"
          width={width}
          height={300}
          cooldownTicks={80}
          onNodeClick={(node: any) => {
            if (node.type === 'bank') {
              fetch('/api/cascade-simulation', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ bank_id: node.id, shock_amount: 150.0 }),
              })
            }
          }}
          onEngineStop={() => {
            const fg = fgRef.current
            if (fg && typeof fg.zoomToFit === 'function') fg.zoomToFit(400, 40)
          }}
        />
      )}
    </div>
  )
}
