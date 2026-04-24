'use client'
import { motion } from 'framer-motion'

interface Props {
  score: number
  triggered: boolean
}

function scoreColor(s: number) {
  if (s >= 75) return '#E24B4A'
  if (s >= 45) return '#EF9F27'
  if (s > 0)   return '#1D9E75'
  return '#5F5E5A'
}

function scoreLabel(s: number) {
  if (s >= 75) return 'CONSENSUS HIGH'
  if (s >= 45) return 'CONVERGING'
  if (s > 0)   return 'SIGNALS RECEIVED'
  return 'AWAITING'
}

export default function ConsensusMeter({ score, triggered }: Props) {
  const color = scoreColor(score)
  const label = scoreLabel(score)

  // Arc: 270° sweep, starting from 135° (bottom-left)
  const R = 54
  const CX = 70, CY = 70
  const totalArc = 270
  const startAngle = 135
  const filled = (score / 100) * totalArc
  const endAngle = startAngle + filled

  function polar(cx: number, cy: number, r: number, deg: number) {
    const rad = (deg - 90) * (Math.PI / 180)
    return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) }
  }

  function arcPath(start: number, end: number, r: number) {
    const s = polar(CX, CY, r, start)
    const e = polar(CX, CY, r, end)
    const large = end - start > 180 ? 1 : 0
    return `M ${s.x} ${s.y} A ${r} ${r} 0 ${large} 1 ${e.x} ${e.y}`
  }

  return (
    <div className="flex flex-col items-center gap-3">
      <div className="relative">
        <svg width="140" height="140" viewBox="0 0 140 140">
          {/* Track */}
          <path
            d={arcPath(startAngle, startAngle + totalArc, R)}
            fill="none" stroke="#2a2a2a" strokeWidth="10" strokeLinecap="round"
          />
          {/* Filled arc */}
          <motion.path
            d={arcPath(startAngle, endAngle, R)}
            fill="none" stroke={color} strokeWidth="10" strokeLinecap="round"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: score / 100 }}
            transition={{ duration: 0.8, ease: 'easeOut' }}
          />
          {/* Score text */}
          <text x={CX} y={CY - 6} textAnchor="middle" fill={color}
            style={{ fontSize: 28, fontWeight: 500, fontFamily: 'inherit' }}>
            {Math.round(score)}
          </text>
          <text x={CX} y={CY + 14} textAnchor="middle" fill="#888"
            style={{ fontSize: 11, fontFamily: 'inherit' }}>
            {label}
          </text>
        </svg>

        {triggered && (
          <motion.div
            className="absolute inset-0 rounded-full pointer-events-none"
            style={{ border: `2px solid ${color}`, borderRadius: '50%' }}
            animate={{ opacity: [0.4, 1, 0.4] }}
            transition={{ duration: 1.6, repeat: Infinity }}
          />
        )}
      </div>

      {triggered && (
        <motion.div
          initial={{ opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-xs font-medium px-3 py-1 rounded-full"
          style={{ background: '#2a1010', color: '#E24B4A', border: '1px solid #E24B4A44' }}
        >
          Agreement threshold met
        </motion.div>
      )}
    </div>
  )
}
