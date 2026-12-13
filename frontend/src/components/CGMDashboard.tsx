import React, { useRef, useState } from 'react'
import { Activity, Zap, FileSpreadsheet, Download } from 'lucide-react'

import { ApiError, requestJson } from '../lib/api'
import { TermHelp } from './ui/TermHelp'
import { Button } from './ui'

export interface CGMSummary {
  date_ref: string
  mean_glucose: number
  glucose_sd?: number
  cv_pct?: number
  time_in_range_pct?: number
  time_above_range_pct?: number
  time_below_range_pct?: number
  total_readings: number
}

interface CGMDashboardProps {
  selectedDate: string
  summaries: CGMSummary[]
  onRefreshData?: () => void
}

export const CGMDashboard: React.FC<CGMDashboardProps> = ({ summaries, selectedDate, onRefreshData }) => {
  const latest = summaries.filter(s => s.date_ref && s.date_ref <= selectedDate)
    .sort((a, b) => b.date_ref.localeCompare(a.date_ref))[0]
  const formatDate = (date: string) => date.split('-').reverse().join('/')
  const metric = (value: number | undefined, unit: string) => Number.isFinite(value) ? `${value}${unit}` : '—'
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [isUploading, setIsUploading] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [messageTone, setMessageTone] = useState<'success' | 'error' | 'warning' | null>(null)

  const handleFileChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return

    setIsUploading(true)
    setMessage(null)
    setMessageTone(null)

    const formData = new FormData()
    formData.append('file', file)

    try {
      const body = await requestJson<{ status?: string; message?: string; detail?: string }>('/api/cgm/upload-csv', {
        method: 'POST',
        body: formData,
      })

      if (body.status === 'ok') {
        setMessage(body.message ?? 'CSV importado com sucesso')
        setMessageTone('success')
        onRefreshData?.()
      } else {
        setMessage(body.detail ?? body.message ?? 'Não foi possível importar o arquivo CSV.')
        setMessageTone('warning')
      }
    } catch (caught) {
      const detail = caught instanceof ApiError ? caught.message : 'Não foi possível enviar o arquivo CSV.'
      setMessage(detail)
      setMessageTone('error')
    } finally {
      setIsUploading(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  const handleExportCSV = () => {
    window.open('/api/cgm/export-csv', '_blank')
  }

  const metricTone = 'text-slate-900 dark:text-slate-100'

  return (
    <div className="surface-panel rounded-radius-xl p-6 border border-slate-200 dark:border-slate-800 space-y-6 shadow-sm">
      <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Zap className="h-5 w-5 text-amber-500 dark:text-amber-400" aria-hidden="true" />
            <span>Glicemia contínua (CGM)</span>
            <TermHelp termKey="cgm" />
          </h3>
          <p className="text-sm text-content-secondary">
            {latest?.date_ref === selectedDate ? 'Resumo do dia' : 'Sem leituras para o dia selecionado'} · {formatDate(selectedDate)}
            {latest && latest.date_ref !== selectedDate && <> · Último resumo disponível em {formatDate(latest.date_ref)}</>}
          </p>
          <p className="text-xs text-content-secondary">Origem CGM · Faixa de 70–140 mg/dL e metas sugeridas pelo Hub. Não são metas clínicas individuais.</p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <input
            type="file"
            accept=".csv"
            ref={fileInputRef}
            onChange={handleFileChange}
            className="hidden"
          />

          <Button
            variant="primary"
            size="sm"
            onClick={() => fileInputRef.current?.click()}
            disabled={isUploading}
            loading={isUploading}
            leftIcon={FileSpreadsheet}
            className="bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold"
          >
            {isUploading ? 'Importando...' : 'Importar CSV (Libre / Dexcom)'}
          </Button>

          <Button
            variant="secondary"
            size="sm"
            onClick={handleExportCSV}
            leftIcon={Download}
          >
            Exportar CSV
          </Button>
        </div>
      </div>

      {message && (
        <div
          role="alert"
          className={`p-3 rounded-radius-md border text-xs font-medium ${
            messageTone === 'success'
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-700 dark:text-emerald-400'
              : messageTone === 'warning'
                ? 'bg-amber-500/10 border-amber-500/30 text-amber-800 dark:text-amber-300'
                : 'bg-rose-500/10 border-rose-500/30 text-rose-700 dark:text-rose-400'
          }`}
        >
          {message}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="surface-card p-4 rounded-radius-lg border border-amber-500/20 bg-slate-50 dark:bg-slate-900/60 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase font-semibold text-slate-500 dark:text-slate-400">Glicemia média</span>
            <TermHelp termKey="mean_glucose" />
          </div>
          <div className={`text-2xl font-extrabold tabular-nums mt-1 ${metricTone}`}>
            {metric(latest?.mean_glucose, ' mg/dL')}
          </div>
          <span className="text-xs text-content-secondary mt-1 block">{latest ? 'Faixa sugerida: < 90 mg/dL' : 'Sem dados para a data'}</span>
        </div>

        <div className="surface-card p-4 rounded-radius-lg border border-amber-500/20 bg-slate-50 dark:bg-slate-900/60 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs uppercase font-semibold text-slate-500 dark:text-slate-400">Tempo na faixa (70–140)</span>
            <TermHelp termKey="tir" />
          </div>
          <div className={`text-2xl font-extrabold tabular-nums mt-1 ${metricTone}`}>
            {metric(latest?.time_in_range_pct, '%')}
          </div>
          <span className="text-xs text-content-secondary mt-1 block">{latest ? 'Meta sugerida: > 95%' : 'Sem dados para a data'}</span>
        </div>

        <div className="surface-card p-4 rounded-radius-lg border border-amber-500/20 bg-slate-50 dark:bg-slate-900/60 shadow-sm">
          <span className="text-xs uppercase font-semibold text-slate-500 dark:text-slate-400">Variabilidade (CV %)</span>
          <div className={`text-2xl font-extrabold tabular-nums mt-1 ${metricTone}`}>
            {metric(latest?.cv_pct, '%')}
          </div>
          <span className="text-xs text-content-secondary mt-1 block">{latest ? 'Faixa sugerida: < 15%' : 'Sem dados para a data'}</span>
        </div>

        <div className="surface-card p-4 rounded-radius-lg border border-amber-500/20 bg-slate-50 dark:bg-slate-900/60 shadow-sm">
          <span className="text-xs uppercase font-semibold text-slate-500 dark:text-slate-400">Total de leituras</span>
          <div className={`text-2xl font-extrabold tabular-nums mt-1 ${latest ? 'text-slate-900 dark:text-slate-200' : 'text-slate-500 dark:text-slate-300'}`}>
            {metric(latest?.total_readings, '')}
          </div>
          <span className="text-xs text-content-secondary mt-1 block">{latest ? 'Cobertura horária não informada' : 'Sem dados para a data'}</span>
        </div>
      </div>
    </div>
  )
}
