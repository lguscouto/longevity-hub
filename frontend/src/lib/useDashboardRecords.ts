import { useCallback, useRef, useState } from 'react'
import { requestJson } from './api'

export type RecordsState = 'idle' | 'loading' | 'refreshing' | 'ready' | 'error'

interface Records<T> {
  state: RecordsState
  rows: T[]
}

// Cada fonte termina de forma independente. Só a última consulta pode publicar resultados.
export function useDashboardRecords<T>(path: string) {
  const [{ state, rows }, setRecords] = useState<Records<T>>({ state: 'idle', rows: [] })
  const revision = useRef(0)
  const load = useCallback(async (enabled: boolean) => {
    const current = ++revision.current
    if (!enabled) {
      setRecords({ state: 'idle', rows: [] })
      return
    }
    setRecords(previous => previous.rows.length
      ? { ...previous, state: 'refreshing' }
      : { state: 'loading', rows: [] })
    try {
      const result = await requestJson<T[]>(path)
      if (current !== revision.current) return
      if (!Array.isArray(result)) throw new Error('Formato de resposta inesperado')
      setRecords({ state: 'ready', rows: result })
    } catch {
      if (current === revision.current) setRecords({ state: 'error', rows: [] })
    }
  }, [path])
  return { state, rows, load, pending: state === 'idle' || state === 'loading' }
}
