import React, { useState } from 'react'
import { PlusCircle } from 'lucide-react'

import { ApiError } from '../lib/api'
import { formatIsoDatePtBr } from '../lib/formatters'
import { Checkbox, Modal, FormField, Input } from './ui'

interface ManualEntryModalProps {
  isOpen: boolean
  initialDate: string
  todayDate: string
  onClose: () => void
  onSaveMetric: (metricData: ManualMetricEntry) => Promise<void>
}

export type ManualMetricEntry = { date_ref: string; rhr_protocol?: 'awake_resting' } & Record<string, string | number>

export const ManualEntryModal: React.FC<ManualEntryModalProps> = ({
  isOpen,
  initialDate,
  todayDate,
  onClose,
  onSaveMetric,
}) => {
  const [dateRef, setDateRef] = useState(initialDate)
  const [measurements, setMeasurements] = useState({
    systolic_bp: '',
    diastolic_bp: '',
    waist_cm: '',
    grip_strength_kg: '',
    weight_kg: '',
    vo2_max: '',
    spo2_avg_pct: '',
    respiratory_rate_rpm: '',
    rhr_bpm: '',
  })
  const [awakeResting, setAwakeResting] = useState(false)
  const filledMeasurements = Object.entries(measurements).filter(([, value]) => value !== '')
  const [error, setError] = useState<string | null>(null)
  const [isSaving, setIsSaving] = useState(false)

  if (!isOpen) return null

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()
    if (isSaving || !filledMeasurements.length) return
    setError(null)
    setIsSaving(true)

    try {
      await onSaveMetric({
        date_ref: dateRef,
        ...Object.fromEntries(filledMeasurements.map(([key, value]) => [key, Number(value)])),
        ...(awakeResting && measurements.rhr_bpm && { rhr_protocol: 'awake_resting' }),
      })
      onClose()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Não foi possível salvar a medição. Confira os dados e tente novamente.')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Registrar medição"
      ariaLabel="Registrar medição"
      icon={<PlusCircle className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />}
      size="md"
      closeButtonAriaLabel="Fechar modal"
    >
      <form onSubmit={handleSubmit} className="space-y-3.5 text-xs">
        <FormField id="manual-entry-date" label="Data da medição" helperText={dateRef ? `O registro será salvo em ${formatIsoDatePtBr(dateRef)}, no fuso do perfil.` : undefined}>
          <Input
            id="manual-entry-date"
            type="date"
            required
            max={todayDate}
            value={dateRef}
            onChange={(event) => setDateRef(event.target.value)}
          />
        </FormField>

        <div className="grid gap-3 sm:grid-cols-2">
          <FormField id="manual-entry-rhr" label="Frequência cardíaca em repouso (bpm)" helperText="Registre após alguns minutos sentado ou deitado, em calma.">
            <Input
              id="manual-entry-rhr"
              type="number"
              min="20"
              max="250"
              step="1"
              inputMode="numeric"
              value={measurements.rhr_bpm}
              onChange={(event) => {
                setMeasurements({ ...measurements, rhr_bpm: event.target.value })
                if (!event.target.value) setAwakeResting(false)
              }}
            />
          </FormField>
          <label htmlFor="manual-entry-rhr-awake" className="flex items-center gap-2 self-center text-xs leading-relaxed text-slate-700 dark:text-slate-300">
            <Checkbox
              id="manual-entry-rhr-awake"
              checked={awakeResting}
              disabled={!measurements.rhr_bpm}
              onChange={(event) => setAwakeResting(event.target.checked)}
            />
            Medição acordado, em repouso
          </label>
        </div>

        <div className="grid grid-cols-1 min-[360px]:grid-cols-2 gap-3">
          <FormField id="manual-entry-systolic" label="Pressão Sistólica (mmHg)">
            <Input
              id="manual-entry-systolic"
              type="number"
              inputMode="decimal"
              value={measurements.systolic_bp}
              onChange={(event) => setMeasurements({ ...measurements, systolic_bp: event.target.value })}
            />
          </FormField>
          <FormField id="manual-entry-diastolic" label="Pressão Diastólica (mmHg)">
            <Input
              id="manual-entry-diastolic"
              type="number"
              inputMode="decimal"
              value={measurements.diastolic_bp}
              onChange={(event) => setMeasurements({ ...measurements, diastolic_bp: event.target.value })}
            />
          </FormField>
        </div>

        <div className="grid grid-cols-1 min-[360px]:grid-cols-2 gap-3">
          <FormField id="manual-entry-waist" label="Circunferência da Cintura (cm)">
            <Input
              id="manual-entry-waist"
              type="number"
              step="0.5"
              inputMode="decimal"
              value={measurements.waist_cm}
              onChange={(event) => setMeasurements({ ...measurements, waist_cm: event.target.value })}
            />
          </FormField>
          <FormField id="manual-entry-grip" label="Força de preensão (kg)">
            <Input
              id="manual-entry-grip"
              type="number"
              step="0.5"
              inputMode="decimal"
              value={measurements.grip_strength_kg}
              onChange={(event) => setMeasurements({ ...measurements, grip_strength_kg: event.target.value })}
            />
          </FormField>
        </div>

        <div className="grid grid-cols-1 min-[360px]:grid-cols-2 gap-3">
          <FormField id="manual-entry-weight" label="Peso (kg)">
            <Input
              id="manual-entry-weight"
              type="number"
              step="0.1"
              inputMode="decimal"
              value={measurements.weight_kg}
              onChange={(event) => setMeasurements({ ...measurements, weight_kg: event.target.value })}
            />
          </FormField>
          <FormField id="manual-entry-vo2" label="VO₂ máx. estimado">
            <Input
              id="manual-entry-vo2"
              type="number"
              step="0.1"
              inputMode="decimal"
              value={measurements.vo2_max}
              onChange={(event) => setMeasurements({ ...measurements, vo2_max: event.target.value })}
            />
          </FormField>
        </div>

        <div className="grid grid-cols-1 min-[360px]:grid-cols-2 gap-3">
          <FormField id="manual-entry-spo2" label="Saturação de oxigênio (SpO₂, %)">
            <Input
              id="manual-entry-spo2"
              type="number"
              step="0.1"
              inputMode="decimal"
              placeholder="Ex: 98.5"
              value={measurements.spo2_avg_pct}
              onChange={(event) => setMeasurements({ ...measurements, spo2_avg_pct: event.target.value })}
            />
          </FormField>
          <FormField id="manual-entry-resp" label="Frequência respiratória (rpm)">
            <Input
              id="manual-entry-resp"
              type="number"
              step="0.5"
              inputMode="decimal"
              placeholder="Ex: 14"
              value={measurements.respiratory_rate_rpm}
              onChange={(event) => setMeasurements({ ...measurements, respiratory_rate_rpm: event.target.value })}
            />
          </FormField>
        </div>

        {error && <p role="alert" className="text-xs text-rose-600 dark:text-rose-400 font-medium">{error}</p>}

        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2 border-t border-slate-200 dark:border-slate-800 pt-4 mt-4">
          <button type="button" onClick={onClose} className="w-full sm:w-auto px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 font-semibold border border-slate-200 dark:border-slate-700 transition text-center min-h-[44px]">
            Cancelar
          </button>
          <button type="submit" className="w-full sm:w-auto px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold transition shadow-md text-center min-h-[44px]" disabled={isSaving || !filledMeasurements.length}>
            {isSaving ? 'Salvando…' : 'Salvar Registro'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
