import React, { useState } from 'react'
import { Calculator, ChevronDown, ClipboardList, Dna, Sparkles } from 'lucide-react'
import { Modal, TermHelp, SourceTag, Button } from './ui'

type ModelStatus = 'complete' | 'incomplete'

type ModelPayload = Record<string, unknown>

interface PhenoAgeRecord extends ModelPayload {
  pheno_age?: number
  chronological_age?: number
  age_delta?: number
  calculated_at?: string
  status?: string
  missing?: unknown
  missing_biomarkers?: unknown
  phenoage?: unknown
  kdm?: unknown
}

interface KdmRecord extends ModelPayload {
  status?: string
  kdm_age?: number
  chronological_age?: number
  kdm_delta?: number
  calculated_at?: string
  biomarkers_used?: unknown
  missing?: unknown
  missing_biomarkers?: unknown
  kdm?: unknown
  result?: unknown
}

interface PhenoAgeWidgetProps {
  latestRecord?: PhenoAgeRecord | null
  latestKdmRecord?: KdmRecord | null
  onRecalculate: (inputData: any) => void
}

const BIOMARKER_LABELS: Record<string, string> = {
  glucose_mgdl: 'Glicose',
  fasting_glucose: 'Glicose',
  creatinine_mgdl: 'Creatinina',
  creatinine: 'Creatinina',
  albumin_gdl: 'Albumina',
  albumin: 'Albumina',
  hscrp_mgl: 'hs-CRP',
  hscrp: 'hs-CRP',
  lymphocyte_pct: 'Linfócitos',
  mcv_fl: 'MCV',
  mcv: 'MCV',
  rdw_pct: 'RDW',
  rdw: 'RDW',
  alk_phos_ul: 'Fosfatase Alcalina',
  alk_phos: 'Fosfatase Alcalina',
  wbc_1000ul: 'WBC',
  wbc: 'WBC',
  rhr_bpm: 'Frequência cardíaca de repouso',
  systolic_bp: 'Pressão sistólica',
  diastolic_bp: 'Pressão diastólica',
}

export interface RequiredLabExam {
  number: number
  name: string
  detail: string
}

export const REQUIRED_LAB_EXAMS: RequiredLabExam[] = [
  {
    number: 1,
    name: 'Hemograma completo com diferencial de leucócitos',
    detail: 'Linfócitos (%), VCM / MCV, RDW e Leucócitos / WBC',
  },
  {
    number: 2,
    name: 'Albumina sérica',
    detail: 'Albumina',
  },
  {
    number: 3,
    name: 'Creatinina sérica',
    detail: 'Creatinina',
  },
  {
    number: 4,
    name: 'Glicemia de jejum',
    detail: 'Glicose',
  },
  {
    number: 5,
    name: 'Proteína C reativa ultrassensível (PCR-us)',
    detail: 'hs-CRP',
  },
  {
    number: 6,
    name: 'Fosfatase alcalina',
    detail: 'Fosfatase Alcalina (FA)',
  },
]

function asRecord(value: unknown): ModelPayload | null {
  return value && typeof value === 'object' && !Array.isArray(value) ? (value as ModelPayload) : null
}

function nestedOrSelf(value: unknown, keys: string[]): ModelPayload | null {
  const root = asRecord(value)
  if (!root) return null

  for (const key of keys) {
    const nested = asRecord(root[key])
    if (nested) return nested
  }

  return root
}

function nestedOnly(value: unknown, keys: string[]): ModelPayload | null {
  const root = asRecord(value)
  if (!root) return null

  for (const key of keys) {
    const nested = nestedOrSelf(root[key], ['result', 'kdm', 'kdm_result'])
    if (nested) return nested
  }

  return null
}

function firstNumber(record: ModelPayload | null, keys: string[]): number | null {
  if (!record) return null
  for (const key of keys) {
    const value = record[key]
    if (typeof value === 'number' && Number.isFinite(value)) return value
    if (typeof value === 'string' && value.trim() !== '') {
      const parsed = Number(value)
      if (Number.isFinite(parsed)) return parsed
    }
  }
  return null
}

function firstString(record: ModelPayload | null, keys: string[]): string | undefined {
  if (!record) return undefined
  for (const key of keys) {
    const value = record[key]
    if (typeof value === 'string' && value.trim()) return value.trim()
  }
  return undefined
}

function normalizeStatus(value: unknown): ModelStatus | undefined {
  if (typeof value !== 'string') return undefined
  const normalized = value.toLowerCase().trim()
  if (['complete', 'ok', 'available', 'success'].includes(normalized)) return 'complete'
  if (['incomplete', 'insufficient', 'insufficient_data', 'missing', 'unavailable'].includes(normalized)) return 'incomplete'
  return undefined
}

function firstStatus(record: ModelPayload | null, keys: string[]): ModelStatus | undefined {
  if (!record) return undefined
  for (const key of keys) {
    const status = normalizeStatus(record[key])
    if (status) return status
  }
  return undefined
}

function parseMarkerList(value: unknown): string[] {
  if (Array.isArray(value)) {
    return value
      .map((item) => String(item).trim())
      .filter(Boolean)
  }

  if (typeof value === 'string') {
    const trimmed = value.trim()
    if (!trimmed) return []

    if (trimmed.startsWith('[')) {
      try {
        return parseMarkerList(JSON.parse(trimmed) as unknown)
      } catch {
        // Fall back to comma splitting below.
      }
    }

    return trimmed
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)
  }

  return []
}

function firstMarkerList(record: ModelPayload | null, keys: string[]): string[] {
  if (!record) return []
  for (const key of keys) {
    const list = parseMarkerList(record[key])
    if (list.length > 0) return list
  }
  return []
}

function markerLabel(marker: string): string {
  const normalized = marker.toLowerCase().trim()
  return BIOMARKER_LABELS[normalized] ?? marker
}

function formatMarkerList(markers: string[]): string {
  return markers.map(markerLabel).join(', ')
}

function formatAge(value: number): string {
  return `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)} anos`
}

function formatDelta(delta: number): string {
  const formatted = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(delta)
  return `${delta > 0 ? '+' : ''}${formatted} anos vs. cronológica`
}

interface ModelScoreProps {
  title: string
  termKey?: string
  titleClassName: string
  unavailableLabel: string
  emptyDetail: string
  age: number | null
  chronologicalAge: number | null
  delta: number | null
  complete: boolean
  calculatedAt?: string
  missingMarkers: string[]
  usedMarkers: string[]
  className?: string
}

const ModelScore: React.FC<ModelScoreProps> = ({
  title,
  termKey,
  titleClassName,
  unavailableLabel,
  emptyDetail,
  age,
  delta,
  chronologicalAge,
  complete,
  calculatedAt,
  missingMarkers,
  usedMarkers,
  className = '',
}) => (
  <div className={`text-center space-y-1 ${className}`}>
    <div className="flex items-center justify-center gap-1.5 mb-0.5 flex-wrap">
      <span className={`text-xs uppercase font-bold ${titleClassName}`}>{title}</span>
      {termKey && <TermHelp termKey={termKey} />}
      <SourceTag kind="model" compact />
    </div>
    {complete && age !== null ? (
      <>
        <span className="text-xl font-extrabold tabular-nums text-slate-900 dark:text-white block">{formatAge(age)}</span>
        <span className="block text-xs text-content-secondary">
            Idade cronológica de referência · {chronologicalAge == null ? 'não informada' : formatAge(chronologicalAge)}
          </span>
          {delta !== null && (
          <span className="block text-xs font-medium text-slate-600 dark:text-slate-400">
            {formatDelta(delta)}
          </span>
        )}
        <span className="text-xs text-content-secondary block">{calculatedAt ? `Calculado em ${calculatedAt}` : 'Data de cálculo não informada'}</span>
        {usedMarkers.length > 0 && (
          <span className="text-xs text-slate-500 block">Insumos: {formatMarkerList(usedMarkers)}</span>
        )}
        {usedMarkers.length === 0 && <span className="text-xs text-slate-500 block">Insumos não informados neste registro.</span>}
      </>
    ) : (
      <>
        <span className="text-sm font-extrabold text-slate-800 dark:text-slate-200 block">{unavailableLabel}</span>
        <span className="text-xs text-slate-500 block">{emptyDetail}</span>
        {calculatedAt && <span className="text-xs text-slate-500 block">Última tentativa em {calculatedAt}</span>}
        {missingMarkers.length > 0 && (
          <span className="text-xs text-amber-600 dark:text-amber-300 font-medium block">Faltam: {formatMarkerList(missingMarkers)}</span>
        )}
      </>
    )}
  </div>
)

export const PhenoAgeWidget: React.FC<PhenoAgeWidgetProps> = ({ latestRecord, latestKdmRecord, onRecalculate }) => {
  const [showModal, setShowModal] = useState(false)
  const [showExamsList, setShowExamsList] = useState(true)

  const phenoRecord = nestedOrSelf(latestRecord, ['phenoage', 'phenoage_result', 'result'])
  const phenoAge = firstNumber(phenoRecord, ['pheno_age', 'biological_age'])
  const phenoChronologicalAge = firstNumber(phenoRecord, ['chronological_age'])
  const phenoDelta = firstNumber(phenoRecord, ['age_delta', 'pheno_delta']) ?? (phenoAge !== null && phenoChronologicalAge !== null ? phenoAge - phenoChronologicalAge : null)
  const phenoStatus = firstStatus(phenoRecord, ['status', 'phenoage_status', 'calculation_status'])
  const phenoComplete = (phenoStatus === 'complete' || phenoStatus === undefined) && phenoAge !== null
  const phenoMissing = firstMarkerList(phenoRecord, ['missing', 'missing_biomarkers', 'missing_markers'])
  const phenoCalculatedAt = firstString(phenoRecord, ['calculated_at', 'date', 'created_at'])
  const phenoUsed = firstMarkerList(phenoRecord, ['biomarkers_used', 'used_biomarkers', 'markers_used'])
  const phenoRecordedInputs = ['glucose_mgdl', 'creatinine_mgdl', 'albumin_gdl', 'hscrp_mgl', 'lymphocyte_pct', 'mcv_fl', 'rdw_pct', 'alk_phos_ul', 'wbc_1000ul'].filter(key => firstNumber(phenoRecord, [key]) !== null)

  const kdmRecord = nestedOrSelf(latestKdmRecord, ['kdm', 'kdm_result', 'result']) ?? nestedOnly(latestRecord, ['kdm', 'kdm_result'])
  const kdmAge = firstNumber(kdmRecord, ['kdm_age', 'biological_age'])
  const kdmChronologicalAge = firstNumber(kdmRecord, ['chronological_age'])
  const kdmDelta = firstNumber(kdmRecord, ['kdm_delta', 'age_delta']) ?? (kdmAge !== null && kdmChronologicalAge !== null ? kdmAge - kdmChronologicalAge : null)
  const kdmStatus = firstStatus(kdmRecord, ['status', 'kdm_status', 'calculation_status'])
  const kdmComplete = (kdmStatus === 'complete' || kdmStatus === undefined) && kdmAge !== null
  const kdmMissing = firstMarkerList(kdmRecord, ['missing_biomarkers', 'missing', 'missing_markers'])
  const kdmUsed = firstMarkerList(kdmRecord, ['biomarkers_used', 'used_biomarkers', 'markers_used'])
  const kdmCalculatedAt = firstString(kdmRecord, ['calculated_at', 'date', 'created_at'])

  return (
    <>
      <div className="p-6 rounded-2xl glass-panel border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col justify-between space-y-5 h-full">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 flex-[1_1_16rem] items-start gap-3">
            <div className="p-2.5 rounded-xl bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border border-cyan-500/20">
              <Dna className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Idade Biológica</h3>
                <SourceTag kind="model" />
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-400">Modelos Morgan Levine (2018) e Klemera-Doubal quando o backend envia cálculo completo</p>
            </div>
          </div>

          <button
            onClick={() => setShowModal(true)}
            className="min-h-11 shrink-0 px-3 py-2 rounded-xl text-xs font-bold bg-cyan-500 hover:bg-cyan-400 text-slate-950 flex items-center gap-1 transition shadow-xs"
          >
            <Calculator className="h-3.5 w-3.5" /> Calcular
          </button>
        </div>

        {/* Display Score Box (somente dados calculados pelo backend) */}
        <div className="grid grid-cols-2 gap-3 bg-slate-100/90 dark:bg-slate-950/70 p-4 rounded-2xl border border-slate-200 dark:border-slate-800/80">
          <ModelScore
            title="Morgan Levine PhenoAge"
            termKey="phenoage"
            titleClassName="text-cyan-600 dark:text-cyan-400"
            unavailableLabel="PhenoAge indisponível"
            emptyDetail="Dados insuficientes para publicar idade biológica."
            age={phenoAge}
            chronologicalAge={phenoChronologicalAge}
            delta={phenoDelta}
            complete={phenoComplete}
            calculatedAt={phenoCalculatedAt}
            missingMarkers={phenoMissing}
            usedMarkers={phenoUsed.length ? phenoUsed : phenoRecordedInputs}
          />

          <ModelScore
            title="KDM Biological Age"
            termKey="kdm"
            titleClassName="text-indigo-600 dark:text-indigo-400"
            unavailableLabel="KDM indisponível"
            emptyDetail="Sem cálculo KDM completo enviado pelo backend."
            age={kdmAge}
            chronologicalAge={kdmChronologicalAge}
            delta={kdmDelta}
            complete={kdmComplete}
            calculatedAt={kdmCalculatedAt}
            missingMarkers={kdmMissing}
            usedMarkers={kdmUsed}
            className="border-l border-slate-200 dark:border-slate-800 pl-2"
          />
        </div>

        {/* Informação dos Exames Necessários */}
        <div className="rounded-2xl border border-cyan-500/20 bg-cyan-500/5 dark:bg-cyan-950/20 p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ClipboardList className="h-4 w-4 text-cyan-600 dark:text-cyan-400 shrink-0" />
              <h4 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider">
                Exames Necessários para o Cálculo Completo
              </h4>
            </div>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setShowExamsList((prev) => !prev)}
              className="text-xs text-cyan-600 dark:text-cyan-400 font-semibold hover:underline flex items-center gap-1 cursor-pointer min-h-0 h-auto px-2 py-1"
              aria-expanded={showExamsList}
            >
              <span>{showExamsList ? 'Ocultar' : 'Ver todos (6)'}</span>
              <ChevronDown className={`h-3.5 w-3.5 transition-transform duration-200 ${showExamsList ? 'rotate-180' : ''}`} />
            </Button>
          </div>

          {showExamsList && (
            <div className="space-y-2 pt-1 border-t border-cyan-500/10 dark:border-cyan-500/20">
              <ol className="list-decimal list-inside space-y-1.5 text-xs text-slate-700 dark:text-slate-300 font-medium">
                {REQUIRED_LAB_EXAMS.map((exam) => (
                  <li key={exam.number} className="leading-snug">
                    <span className="font-semibold text-slate-900 dark:text-slate-100">{exam.name}</span>
                    <span className="text-xs text-slate-500 dark:text-slate-400 block ml-4">{exam.detail}</span>
                  </li>
                ))}
              </ol>
              <p className="text-xs text-slate-500 dark:text-slate-400 pt-1 border-t border-cyan-500/10 dark:border-cyan-500/20">
                Estes 6 pedidos laboratoriais fornecem os 9 biomarcadores clínicos exigidos pelo modelo PhenoAge (Morgan Levine, 2018).
              </p>
            </div>
          )}
        </div>

        <div className="text-xs text-slate-600 dark:text-slate-400 flex items-start gap-1">
          <Sparkles className="h-3 w-3 text-cyan-600 dark:text-cyan-400 shrink-0 mt-0.5" />
          <span>
            Uma estimativa isolada não mostra evolução no tempo. Compare apenas registros do mesmo modelo com dados compatíveis. Não medem anos de vida ganhos, envelhecimento celular ou velocidade individual de envelhecimento e não substituem avaliação médica; utilidade clínica individual exige validação.
          </span>
        </div>
      </div>

      {/* Modal Calculator */}
      <Modal
        isOpen={showModal}
        onClose={() => setShowModal(false)}
        title="Calcular PhenoAge"
        size="lg"
        icon={
          <div className="p-2 rounded-xl bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border border-cyan-500/20 shrink-0">
            <Calculator className="h-5 w-5" />
          </div>
        }
      >
        <form
          onSubmit={(event) => {
            event.preventDefault()
            onRecalculate({})
            setShowModal(false)
          }}
          className="space-y-4 text-xs"
        >
          <p className="rounded-xl border border-cyan-500/20 bg-cyan-500/10 p-3 text-slate-700 dark:text-slate-200 leading-relaxed">
            O cálculo usa exclusivamente os exames clínicos registrados com origem verificável. Para incluir um novo marcador, cadastre-o primeiro em <strong>Exames Laboratoriais</strong> a partir do seu laudo.
          </p>
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 p-3 space-y-2">
            <span className="font-semibold text-slate-900 dark:text-slate-100 block">
              Todos os exames necessários:
            </span>
            <ol className="list-decimal list-inside space-y-1 text-slate-700 dark:text-slate-300">
              {REQUIRED_LAB_EXAMS.map((exam) => (
                <li key={exam.number}>
                  <span className="font-medium text-slate-800 dark:text-slate-200">{exam.name}</span>
                </li>
              ))}
            </ol>
          </div>
          <p className="text-slate-600 dark:text-slate-400 leading-relaxed">
            Esta ação não preenche valores de exemplo, não cria exames e não usa dados sintéticos, manuais ou não verificados.
          </p>

          <div className="pt-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowModal(false)}
              className="px-4 py-2 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 transition"
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold transition shadow-subtle"
            >
              Calcular com exames registrados
            </button>
          </div>
        </form>
      </Modal>
    </>
  )
}
