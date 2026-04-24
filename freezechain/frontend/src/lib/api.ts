const BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export async function postSignal(payload: {
  bank_id: string
  account_id: string
  confidence: number
  hop_depth?: number
  evidence?: string
}) {
  const r = await fetch(`${BASE}/api/v1/signal`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}

export async function getConsensus(account_id: string) {
  const r = await fetch(`${BASE}/api/v1/consensus/${account_id}`)
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}

export async function getGraph(account_id: string, hops = 2) {
  const r = await fetch(`${BASE}/api/v1/graph/${account_id}?hops=${hops}`)
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}

export async function runSimulation(scenario: string) {
  const r = await fetch(`${BASE}/api/v1/simulate?scenario=${scenario}`, { method: 'POST' })
  if (!r.ok) throw new Error(await r.text())
  return r.json()
}
