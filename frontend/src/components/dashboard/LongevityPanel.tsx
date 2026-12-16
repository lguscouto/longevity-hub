import { useState } from 'react'
import { Calculator, Dna, Wind } from 'lucide-react'
import { Button, Modal, SourceTag, TermHelp } from '../ui'
import { REQUIRED_LAB_EXAMS } from '../PhenoAgeWidget'
import { displayMeasurement, formatFullDatePtBr } from './dailyMeasurements'
import { LongevityHistory } from './FormaViva'

type ModelPayload = Record<string, unknown>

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

function normalizeStatus(value: unknown): 'complete' | 'incomplete' | undefined {
  if (typeof value !== 'string') return undefined
  const normalized = value.toLowerCase().trim()
  if (['complete', 'ok', 'available', 'success'].includes(normalized)) return 'complete'
  if (['incomplete', 'insufficient', 'insufficient_data', 'missing', 'unavailable'].includes(normalized)) return 'incomplete'
  return undefined
}

function firstStatus(record: ModelPayload | null, keys: string[]): 'complete' | 'incomplete' | undefined {
  if (!record) return undefined
  for (const key of keys) {
    const status = normalizeStatus(record[key])
    if (status) return status
  }
  return undefined
}

function parseMarkerList(value: unknown): string[] {
  if (Array.isArray(value)) return value.map(item => String(item).trim()).filter(Boolean)
  if (typeof value === 'string') {
    const trimmed = value.trim()
    if (!trimmed) return []
    if (trimmed.startsWith('[')) {
      try {
        return parseMarkerList(JSON.parse(trimmed) as unknown)
      } catch {
        // fallback abaixo
      }
    }
    return trimmed.split(',').map(item => item.trim()).filter(Boolean)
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

function formatMarkerList(markers: string[]): string {
  return markers.map(marker => BIOMARKER_LABELS[marker.toLowerCase().trim()] ?? marker).join(', ')
}

function formatAgeNumber(value: number): string {
  return new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(value)
}

function formatNeutralDelta(delta: number): string {
  const formatted = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(Math.abs(delta))
  const sign = delta > 0 ? '+' : delta < 0 ? '−' : ''
  return `${sign}${formatted} anos vs. cronológica`
}

function AgeMedallion({
  label,
  value,
  tone,
  termKey,
  delta,
  unavailableHint,
  dateText,
}: {
  label: string
  value: number | null
  tone: 'chronological' | 'pheno' | 'kdm'
  termKey?: string
  delta?: number | null
  unavailableHint?: string
  dateText?: string | null
}) {
  const hasValue = value != null && Number.isFinite(value)
  const ariaLabel = hasValue
    ? `${label}: ${formatAgeNumber(value)} anos${delta != null ? `, ${formatNeutralDelta(delta)}` : ''}`
    : `${label}: indisponível`

  return (
    <div className={`fv-age-medallion is-${tone}`}>
      <div className="fv-age-ring" role="img" aria-label={ariaLabel}>
        <svg viewBox="0 0 160 160" aria-hidden="true">
          <circle
            cx="80"
            cy="80"
            r="70"
            className={hasValue ? 'fv-age-ring-outer' : 'fv-age-ring-outer is-empty'}
          />
          <circle cx="80" cy="80" r="57" className="fv-age-ring-inner" />
        </svg>
        <div className="fv-age-ring-center" aria-hidden="true">
          {hasValue ? (
            <>
              <strong>{formatAgeNumber(value)}</strong>
              <span>anos</span>
            </>
          ) : (
            <strong className="fv-age-empty-val">—</strong>
          )}
        </div>
      </div>

      <div className="fv-age-caption">
        <div className="fv-age-label-row">
          <span className="fv-age-label">{label}</span>
          {termKey && <TermHelp termKey={termKey} />}
        </div>
        {hasValue && delta != null && (
          <p className="fv-age-delta">{formatNeutralDelta(delta)}</p>
        )}
        {hasValue && dateText && (
          <p className="fv-age-date">{formatFullDatePtBr(dateText)}</p>
        )}
        {!hasValue && unavailableHint && (
          <p className="fv-age-date">{unavailableHint}</p>
        )}
      </div>
    </div>
  )
}

export interface LongevityPanelProps {
  chronologicalAge: number | null
  latestRecord?: ModelPayload | null
  latestKdmRecord?: ModelPayload | null
  phenoHistory: unknown[]
  vo2Max: number | null
  vo2MaxDate?: string | null
  vo2MaxSource?: string | null
  selectedDate: string
  todayDate: string
  hasModuleError?: boolean
  onRecalculate: (inputData: Record<string, unknown>) => void
}

export function LongevityPanel({
  chronologicalAge,
  latestRecord,
  latestKdmRecord,
  phenoHistory,
  vo2Max,
  vo2MaxDate,
  vo2MaxSource,
  selectedDate,
  todayDate,
  hasModuleError = false,
  onRecalculate,
}: LongevityPanelProps) {
  const [showModal, setShowModal] = useState(false)

  const phenoRecord = nestedOrSelf(latestRecord, ['phenoage', 'phenoage_result', 'result'])
  const phenoAge = firstNumber(phenoRecord, ['pheno_age', 'biological_age'])
  const phenoChrono = firstNumber(phenoRecord, ['chronological_age'])
  const phenoStatus = firstStatus(phenoRecord, ['status', 'phenoage_status', 'calculation_status'])
  const phenoComplete = (phenoStatus === 'complete' || phenoStatus === undefined) && phenoAge !== null
  const phenoDelta = phenoComplete
    ? (firstNumber(phenoRecord, ['age_delta', 'pheno_delta']) ?? (phenoAge !== null && phenoChrono !== null ? phenoAge - phenoChrono : null))
    : null
  const phenoDate = firstString(phenoRecord, ['calculated_at', 'date', 'created_at'])
  const phenoMissing = firstMarkerList(phenoRecord, ['missing', 'missing_biomarkers', 'missing_markers'])
  const phenoUsed = firstMarkerList(phenoRecord, ['biomarkers_used', 'used_biomarkers', 'markers_used'])
  const phenoRecordedInputs = [
    'glucose_mgdl', 'creatinine_mgdl', 'albumin_gdl', 'hscrp_mgl',
    'lymphocyte_pct', 'mcv_fl', 'rdw_pct', 'alk_phos_ul', 'wbc_1000ul',
  ].filter(key => firstNumber(phenoRecord, [key]) !== null)
  const effectivePhenoUsed = phenoUsed.length ? phenoUsed : phenoRecordedInputs

  const kdmRecord = nestedOrSelf(latestKdmRecord, ['kdm', 'kdm_result', 'result']) ?? nestedOnly(latestRecord, ['kdm', 'kdm_result'])
  const kdmAge = firstNumber(kdmRecord, ['kdm_age', 'biological_age'])
  const kdmChrono = firstNumber(kdmRecord, ['chronological_age'])
  const kdmStatus = firstStatus(kdmRecord, ['status', 'kdm_status', 'calculation_status'])
  const kdmComplete = (kdmStatus === 'complete' || kdmStatus === undefined) && kdmAge !== null
  const kdmDelta = kdmComplete
    ? (firstNumber(kdmRecord, ['kdm_delta', 'age_delta']) ?? (kdmAge !== null && kdmChrono !== null ? kdmAge - kdmChrono : null))
    : null
  const kdmDate = firstString(kdmRecord, ['calculated_at', 'date', 'created_at'])
  const kdmMissing = firstMarkerList(kdmRecord, ['missing_biomarkers', 'missing', 'missing_markers'])
  const kdmUsed = firstMarkerList(kdmRecord, ['biomarkers_used', 'used_biomarkers', 'markers_used'])

  const resolvedChrono = chronologicalAge ?? phenoChrono ?? kdmChrono
  const hasVo2 = typeof vo2Max === 'number' && Number.isFinite(vo2Max)
  // Posição puramente ilustrativa em faixa fisiológica observada (15–70 mL/kg/min), sem atribuir percentil populacional.
  const vo2FillPct = hasVo2 ? Math.max(6, Math.min(100, ((vo2Max - 15) / 55) * 100)) : 0
  const showHistoricalNotice = selectedDate !== todayDate && (phenoDate || kdmDate)

  return (
    <>
      <section aria-label="Painel de longevidade" className="fv-longevity-panel">
        <header className="fv-longevity-head">
          <div className="fv-longevity-title">
            <Dna aria-hidden="true" />
            <h3>Longevidade</h3>
            <SourceTag kind="model" compact />
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            leftIcon={Calculator}
            onClick={() => setShowModal(true)}
          >
            Calcular
          </Button>
        </header>

        {hasModuleError ? (
          <p role="status" className="fv-muted text-sm">Não foi possível carregar as estimativas de idade biológica.</p>
        ) : (
          <>
            {showHistoricalNotice && (
              <p className="fv-muted text-xs">
                Estimativas mais recentes, fora do filtro histórico.
                {phenoDate ? ` PhenoAge · ${formatFullDatePtBr(phenoDate)}` : ''}
                {kdmDate ? ` · KDM · ${formatFullDatePtBr(kdmDate)}` : ''}
              </p>
            )}

            <div className="fv-longevity-rings">
              <AgeMedallion
                label="Cronológica"
                value={resolvedChrono}
                tone="chronological"
                unavailableHint="Informe a data de nascimento no Perfil"
              />
              <AgeMedallion
                label="PhenoAge"
                value={phenoComplete ? phenoAge : null}
                tone="pheno"
                termKey="phenoage"
                delta={phenoDelta}
                dateText={phenoComplete ? phenoDate : null}
                unavailableHint={phenoMissing.length ? `Faltam: ${formatMarkerList(phenoMissing)}` : 'Dados insuficientes'}
              />
              <AgeMedallion
                label="KDM"
                value={kdmComplete ? kdmAge : null}
                tone="kdm"
                termKey="kdm"
                delta={kdmDelta}
                dateText={kdmComplete ? kdmDate : null}
                unavailableHint={kdmMissing.length ? `Faltam: ${formatMarkerList(kdmMissing)}` : 'Dados insuficientes'}
              />
            </div>

            <p className="fv-longevity-note">
              Estimativas matemáticas independentes, com metodologias e limitações distintas.
            </p>
          </>
        )}

        <div className="fv-longevity-vo2">
          <div className="fv-longevity-vo2-row">
            <div className="fv-longevity-vo2-label">
              <Wind aria-hidden="true" />
              <div>
                <span>Capacidade cardiorrespiratória</span>
                {hasVo2 && (
                  <p className="fv-longevity-vo2-meta">
                    {vo2MaxDate ? formatFullDatePtBr(vo2MaxDate) : 'Data não informada'}
                    {vo2MaxSource ? ` · ${vo2MaxSource}` : ''}
                  </p>
                )}
              </div>
            </div>
            <strong className="fv-longevity-vo2-val">
              {hasVo2 ? `VO₂ máx. ${displayMeasurement(vo2Max, 'mL/kg/min')}` : 'VO₂ máx. sem registro'}
            </strong>
          </div>
          {hasVo2 && (
            <div className="fv-vo2-track" aria-hidden="true">
              <span style={{ width: `${vo2FillPct}%` }} />
            </div>
          )}
        </div>

        <div className="fv-longevity-disclosures">
          <details className="fv-inline-disclosure">
            <summary>Insumos, metodologia e exames necessários (6)</summary>
            <div className="fv-longevity-details-body">
              <div className="fv-longevity-inputs-grid">
                <div>
                  <h4>PhenoAge (Morgan Levine, 2018)</h4>
                  <p>
                    {phenoComplete
                      ? `Calculado em ${phenoDate ? formatFullDatePtBr(phenoDate) : 'data não informada'}.`
                      : 'Cálculo incompleto ou indisponível.'}
                  </p>
                  {effectivePhenoUsed.length > 0 && (
                    <p>Insumos: {formatMarkerList(effectivePhenoUsed)}.</p>
                  )}
                  {phenoMissing.length > 0 && (
                    <p className="fv-longevity-missing">Faltam: {formatMarkerList(phenoMissing)}.</p>
                  )}
                </div>
                <div>
                  <h4>KDM Biological Age (Klemera-Doubal)</h4>
                  <p>
                    {kdmComplete
                      ? `Calculado em ${kdmDate ? formatFullDatePtBr(kdmDate) : 'data não informada'}.`
                      : 'Cálculo incompleto ou indisponível.'}
                  </p>
                  {kdmUsed.length > 0 && <p>Insumos: {formatMarkerList(kdmUsed)}.</p>}
                  {kdmMissing.length > 0 && (
                    <p className="fv-longevity-missing">Faltam: {formatMarkerList(kdmMissing)}.</p>
                  )}
                </div>
              </div>

              <div className="fv-longevity-exams">
                <h4>Exames necessários para o cálculo completo</h4>
                <ol>
                  {REQUIRED_LAB_EXAMS.map(exam => (
                    <li key={exam.number}>
                      <strong>{exam.name}</strong> — <span>{exam.detail}</span>
                    </li>
                  ))}
                </ol>
              </div>

              <p className="fv-muted text-xs">
                Uma estimativa isolada não mostra evolução no tempo. Compare apenas registros do mesmo modelo com dados compatíveis. Não medem anos de vida ganhos, envelhecimento celular ou velocidade individual de envelhecimento e não substituem avaliação médica.
              </p>
            </div>
          </details>

          <LongevityHistory history={phenoHistory} selectedDate={selectedDate} />
        </div>
      </section>

      <Modal
        isOpen={showModal}
        onClose={() => setShowModal(false)}
        title="Calcular PhenoAge"
        size="lg"
        icon={<Calculator className="h-5 w-5 text-brand" aria-hidden="true" />}
      >
        <form
          onSubmit={event => {
            event.preventDefault()
            onRecalculate({})
            setShowModal(false)
          }}
          className="space-y-4 text-sm"
        >
          <p className="rounded-radius-md border border-border-default bg-surface-canvas p-3 text-content-primary leading-relaxed">
            O cálculo usa exclusivamente os exames clínicos registrados com origem verificável. Para incluir um novo marcador, cadastre-o primeiro em <strong>Exames Laboratoriais</strong> a partir do seu laudo.
          </p>
          <div className="rounded-radius-md border border-border-default bg-surface-canvas p-3 space-y-2">
            <span className="font-semibold text-content-primary block">Todos os exames necessários:</span>
            <ol className="list-decimal list-inside space-y-1 text-content-secondary">
              {REQUIRED_LAB_EXAMS.map(exam => (
                <li key={exam.number}>
                  <span className="font-medium text-content-primary">{exam.name}</span>
                </li>
              ))}
            </ol>
          </div>
          <p className="text-xs text-content-secondary leading-relaxed">
            Esta ação não preenche valores de exemplo, não cria exames e não usa dados sintéticos, manuais ou não verificados.
          </p>
          <div className="pt-2 flex justify-end gap-2">
            <Button type="button" variant="secondary" size="sm" onClick={() => setShowModal(false)}>
              Cancelar
            </Button>
            <Button type="submit" variant="primary" size="sm">
              Calcular com exames registrados
            </Button>
          </div>
        </form>
      </Modal>
    </>
  )
}
