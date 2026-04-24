import { useEffect, useRef, useCallback } from 'react'
import { WsMessage } from '@/lib/types'

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000/ws/live'

export function useWebSocket(onMessage: (event: WsMessage) => void) {
  const ws = useRef<WebSocket | null>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout>>()

  const connect = useCallback(() => {
    if (ws.current?.readyState === WebSocket.OPEN) return

    ws.current = new WebSocket(WS_URL)

    ws.current.onopen = () => {
      console.log('[WS] Connected')
    }

    ws.current.onmessage = (e) => {
      try {
        const data: WsMessage = JSON.parse(e.data)
        onMessage(data)
      } catch {
        // ignore malformed frames
      }
    }

    ws.current.onclose = () => {
      console.log('[WS] Disconnected — reconnecting in 3s')
      reconnectTimer.current = setTimeout(connect, 3000)
    }

    ws.current.onerror = () => {
      ws.current?.close()
    }
  }, [onMessage])

  useEffect(() => {
    connect()
    return () => {
      clearTimeout(reconnectTimer.current)
      const s = ws.current
      if (s) {
        s.onclose = null
        s.onerror = null
        s.close()
        ws.current = null
      }
    }
  }, [connect])

  const send = useCallback((msg: string) => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(msg)
    }
  }, [])

  return { send }
}
