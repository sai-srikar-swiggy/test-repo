import { useEffect, useRef, useCallback } from 'react'

type WSMessage = Record<string, unknown>

interface UseWebSocketOptions {
  onMessage?: (data: WSMessage) => void
  onOpen?: () => void
  onClose?: () => void
  reconnectInterval?: number
}

export function useWebSocket(path: string, options: UseWebSocketOptions = {}) {
  const ws = useRef<WebSocket | null>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout>>()
  const { onMessage, onOpen, onClose, reconnectInterval = 5000 } = options

  const connect = useCallback(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const url = `${protocol}//${window.location.host}${path}`
    const socket = new WebSocket(url)
    ws.current = socket

    socket.onopen = () => {
      console.debug('[WS] Connected', path)
      onOpen?.()
      // Send keepalive ping every 30s
      const pingInterval = setInterval(() => {
        if (socket.readyState === WebSocket.OPEN) {
          socket.send('ping')
        } else {
          clearInterval(pingInterval)
        }
      }, 30_000)
    }

    socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as WSMessage
        onMessage?.(data)
      } catch {
        // pong or non-JSON message — ignore
      }
    }

    socket.onclose = () => {
      console.debug('[WS] Disconnected', path)
      onClose?.()
      reconnectTimer.current = setTimeout(connect, reconnectInterval)
    }

    socket.onerror = (err) => {
      console.warn('[WS] Error', path, err)
    }
  }, [path, onMessage, onOpen, onClose, reconnectInterval])

  useEffect(() => {
    connect()
    return () => {
      clearTimeout(reconnectTimer.current)
      ws.current?.close()
    }
  }, [connect])

  const send = useCallback((data: WSMessage) => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify(data))
    }
  }, [])

  return { send }
}
