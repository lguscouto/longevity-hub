import React, { useEffect, useMemo, useState } from 'react'
import { formatIsoDatePtBr } from '../../lib/formatters'
import { Button, Modal, Select } from '../ui'
import { getMetricDisplayName, normalizeLabMetricKey, recordOriginLabel, type LabResult } from './labMarkers'

export const LabCompareModal: React.FC<{ isOpen: boolean; dates: string[]; labs: LabResult[]; onClose: () => void }> = ({ isOpen, dates, labs, onClose }) => {
  const [first, setFirst] = useState('')
  const [second, setSecond] = useState('')
  useEffect(() => { if (isOpen) { setFirst(dates[0] || ''); setSecond(dates[1] || '') } }, [isOpen])
  const rows = useMemo(() => {
    const grouped = new Map<string, { name: string; a: LabResult[]; b: LabResult[] }>()
    for (const lab of labs) {
      if (lab.collected_at !== first && lab.collected_at !== second) continue
      const key = normalizeLabMetricKey(lab.metric_key)
      const row = grouped.get(key) || { name: getMetricDisplayName(lab), a: [], b: [] }
      if (lab.collected_at === first) row.a.push(lab)
      if (lab.collected_at === second) row.b.push(lab)
      grouped.set(key, row)
    }
    return Array.from(grouped.entries()).sort((a, b) => a[1].name.localeCompare(b[1].name))
  }, [labs, first, second])
  return <Modal isOpen={isOpen} onClose={onClose} title="Comparar coletas" description="Cada coleta mantém a própria unidade e referência registrada." size="4xl" className="bio-intelligence-theme bio-lab-compare" footer={<Button onClick={onClose} variant="secondary">Fechar</Button>}>
    <div className="bio-lab-compare-grid">
      <div>
        <label htmlFor="lab-compare-first">Primeira coleta</label>
        <Select id="lab-compare-first" value={first} onChange={event => setFirst(event.target.value)}>
          <option value="">Selecione</option>
          {dates.map(date => <option key={date} value={date}>{formatIsoDatePtBr(date)}</option>)}
        </Select>
      </div>
      <div>
        <label htmlFor="lab-compare-second">Segunda coleta</label>
        <Select id="lab-compare-second" value={second} onChange={event => setSecond(event.target.value)}>
          <option value="">Selecione</option>
          {dates.map(date => <option key={date} value={date}>{formatIsoDatePtBr(date)}</option>)}
        </Select>
      </div>
    </div>
    {!first || !second || first === second ? <p>Selecione duas datas diferentes.</p> : (
      <ul className="bio-lab-compare-markers" aria-label="Marcadores comparados">
        {rows.map(([key, row]) => (
          <li key={key}>
            <h3>{row.name}</h3>
            <div className="bio-lab-compare-grid">
              <LabCollection date={first} results={row.a} />
              <LabCollection date={second} results={row.b} />
            </div>
          </li>
        ))}
      </ul>
    )}
  </Modal>
}

function LabCollection({ date, results }: { date: string; results: LabResult[] }) {
  return <div className="bio-lab-collection">
    <h4><time dateTime={date}>{formatIsoDatePtBr(date)}</time></h4>
    {results.length === 0 ? <p>Sem resultado nesta coleta</p> : results.map((result, index) => (
      <div key={result.id || index} className="bio-lab-collection-result">
        <strong>{result.value} {result.unit}</strong>
        <dl>
          <dt>Referência</dt>
          <dd>{result.ref_min ?? '—'} a {result.ref_max ?? '—'} {result.unit}</dd>
          <dt>Origem</dt>
          <dd>{recordOriginLabel(result.record_origin)}</dd>
        </dl>
      </div>
    ))}
  </div>
}
