import React, { useEffect, useRef, useState } from 'react';
import { Stethoscope, Download, Copy, Check } from 'lucide-react';
import { Modal, Button, FormField, Textarea, Checkbox, Input } from './ui';
import { requestJson } from '../lib/api';

type BriefingOptions = { labs: Array<{ id: number; metric_name: string; collected_at: string; record_origin: string }>; labs_truncated?: boolean; events: Array<{ id: string; date_ref: string; title: string; source: string }> };

interface DoctorBriefingModalProps {
  isOpen: boolean;
  onClose: () => void;
  markdownContent: string;
}

export const DoctorBriefingModal: React.FC<DoctorBriefingModalProps> = ({
  isOpen,
  onClose,
  markdownContent,
}) => {
  const [copied, setCopied] = useState(false);
  const [questionsText, setQuestionsText] = useState('');
  const [downloading, setDownloading] = useState(false);
  const [actionError, setActionError] = useState('');
  const [selectionEnabled, setSelectionEnabled] = useState(false);
  const [options, setOptions] = useState<BriefingOptions | null>(null);
  const [selectedLabs, setSelectedLabs] = useState<number[]>([]);
  const [selectedEvents, setSelectedEvents] = useState<string[]>([]);
  const [selectedPreview, setSelectedPreview] = useState('');
  const [previewKey, setPreviewKey] = useState('');
  const previewRequest = useRef(0);
  const [search, setSearch] = useState({ q: '', collected_from: '', collected_until: '' });
  const [appliedSearch, setAppliedSearch] = useState('');
  const invalidRange = !!search.collected_from && !!search.collected_until && search.collected_from > search.collected_until;
  const questions = questionsText.split('\n').map(line => line.trim()).filter(Boolean);
  const questionsError = questions.length > 10 || questions.some(line => line.length > 300)
    ? 'Digite até 10 perguntas, com no máximo 300 caracteres por linha.'
    : '';

  useEffect(() => {
    if (!isOpen || !selectionEnabled) return;
    let active = true;
    requestJson<BriefingOptions>(`/api/reports/doctor-briefing/options${appliedSearch ? '?' + appliedSearch : ''}`)
      .then(value => { if (active) setOptions(value); })
      .catch(() => { if (active) setActionError('Não foi possível carregar os itens para seleção.'); });
    return () => { active = false; };
  }, [isOpen, selectionEnabled, appliedSearch]);

  const selectionPayload = () => selectionEnabled ? { selected_lab_ids: selectedLabs, selected_event_ids: selectedEvents } : {};
  const selectedKey = JSON.stringify({ questions, ...selectionPayload() });
  const currentPreview = selectedKey === previewKey ? selectedPreview : '';
  const findLabs = (event: React.FormEvent) => {
    event.preventDefault();
    if (invalidRange) return;
    const params = new URLSearchParams(Object.entries(search).filter(([, value]) => value.trim()));
    const next = params.toString();
    if (next !== appliedSearch) {
      setActionError('');
      setOptions(null);
      setAppliedSearch(next);
    }
  };
  const loadSelectedMarkdown = async () => {
    const request = ++previewRequest.current;
    const result = await requestJson<{ markdown: string }>('/api/reports/doctor-briefing', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: selectedKey,
    });
    if (request === previewRequest.current) {
      setPreviewKey(selectedKey);
      setSelectedPreview(result.markdown);
    }
    return result.markdown;
  };

  const handleCopy = async () => {
    setActionError('');
    const appendix = questions.length ? `\n\n## Perguntas para a consulta\n\n${questions.map(question => `- ${question}`).join('\n')}` : '';
    try {
      const text = selectionEnabled ? await loadSelectedMarkdown() : markdownContent + appendix;
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setActionError('Não foi possível copiar o resumo.');
    }
  };

  const handleDownload = async () => {
    setActionError('');
    setDownloading(true);
    try {
      const response = await fetch('/api/reports/doctor-briefing/pdf', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: selectedKey,
      });
      if (!response.ok || !response.headers.get('Content-Type')?.includes('application/pdf')) {
        throw new Error('PDF indisponível');
      }
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url;
      link.download = 'doctor_briefing_longevidade.pdf';
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setActionError('Não foi possível baixar o PDF. Tente novamente.');
    } finally {
      setDownloading(false);
    }
  };

  const downloadButton = <Button type="button" variant="secondary" size="sm" leftIcon={Download}
    disabled={downloading || !!questionsError || (selectionEnabled && !options)} onClick={handleDownload}>
    {downloading ? 'Gerando PDF…' : 'Baixar PDF'}
  </Button>;
  const copyButton = <Button type="button" variant="secondary" size="sm"
    disabled={!!questionsError || !markdownContent || (selectionEnabled && !options)} onClick={handleCopy} leftIcon={copied ? Check : Copy}>
    {copied ? 'Copiado!' : 'Copiar texto'}
  </Button>;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Resumo para consulta médica"
      description="Um resumo dos seus principais dados para você revisar e levar à consulta."
      icon={
        <div className="p-2.5 rounded-xl bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border border-cyan-500/20 shrink-0">
          <Stethoscope className="h-5 w-5" />
        </div>
      }
      size="3xl"
      closeButtonAriaLabel="Fechar"
      headerAction={
        <div className="hidden sm:flex flex-wrap items-center gap-2">
          {downloadButton}
          {copyButton}
        </div>
      }
      footer={
        <div className="flex flex-wrap items-center justify-between sm:justify-end gap-2 w-full">
          <div className="flex min-w-0 flex-wrap sm:hidden items-center gap-2">
            {downloadButton}
            {copyButton}
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onClose}
          >
            Fechar
          </Button>
        </div>
      }
    >
      <div className="space-y-4 [overflow-wrap:anywhere]">
        <div className="p-3.5 rounded-xl bg-cyan-500/10 border border-cyan-500/20 text-xs text-cyan-900 dark:text-cyan-200 flex flex-wrap items-start gap-2.5">
          <span className="font-bold shrink-0">Importante:</span>
          <span className="leading-relaxed">
            Este resumo organiza seus dados para facilitar sua conversa com o profissional de saúde. Ele não substitui avaliação, diagnóstico ou orientação médica.
          </span>
        </div>
        <FormField id="briefing-questions" label="Perguntas para a consulta"
          helperText="Uma por linha. As perguntas entram no texto copiado e no PDF." error={questionsError}>
          <Textarea id="briefing-questions" rows={3} maxLength={3010} value={questionsText}
            onChange={event => { setQuestionsText(event.target.value); setSelectedPreview(''); }} aria-invalid={!!questionsError}
            aria-describedby={questionsError ? 'briefing-questions-error' : 'briefing-questions-helper'} />
        </FormField>
        <label className="flex min-h-11 items-center gap-2 text-sm"><Checkbox checked={selectionEnabled} onChange={event => { setSelectionEnabled(event.target.checked); setSelectedPreview(''); setOptions(null); }} /> Selecionar exames e eventos para o resumo</label>
        {selectionEnabled && (
          <form onSubmit={findLabs} className="space-y-2">
            <div className="grid gap-2 sm:grid-cols-3">
              <FormField id="briefing-lab-query" label="Buscar exame">
                <Input id="briefing-lab-query" maxLength={100} value={search.q} onChange={event => setSearch({ ...search, q: event.target.value })} />
              </FormField>
              <FormField id="briefing-lab-from" label="Coletas a partir de">
                <Input id="briefing-lab-from" type="date" value={search.collected_from} onChange={event => setSearch({ ...search, collected_from: event.target.value })} />
              </FormField>
              <FormField id="briefing-lab-until" label="Coletas até" error={invalidRange ? 'A data final deve ser igual ou posterior à inicial.' : undefined}>
                <Input id="briefing-lab-until" type="date" value={search.collected_until} onChange={event => setSearch({ ...search, collected_until: event.target.value })} />
              </FormField>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button type="submit" variant="secondary" disabled={invalidRange}>Filtrar exames</Button>
              {!!options?.labs.length && (
                <Button type="button" variant="secondary" disabled={new Set([...selectedLabs, ...options.labs.map(lab => lab.id)]).size > 500}
                  onClick={() => setSelectedLabs(current => [...new Set([...current, ...options.labs.map(lab => lab.id)])])}>
                  Selecionar exames exibidos
                </Button>
              )}
              {!!selectedLabs.length && <Button type="button" variant="ghost" onClick={() => setSelectedLabs([])}>Limpar exames selecionados</Button>}
              <span role="status" className="text-xs text-content-secondary">{selectedLabs.length} exames selecionados</span>
            </div>
          </form>
        )}
        {selectionEnabled && options && <div className="space-y-3 text-sm">
          <p>As seleções permanecem ao trocar o filtro. As demais seções do resumo continuam disponíveis.</p>
          {options.labs_truncated && <p role="status">Mostrando os 500 resultados mais recentes. Refine o filtro para localizar outras coletas.</p>}
          {!options.labs.length && <p role="status">Nenhum exame encontrado para este filtro.</p>}
          <fieldset><legend>Exames (até 500 recentes)</legend>{options.labs.map(lab => <label className="flex min-h-11 items-center gap-2" key={lab.id}><Checkbox checked={selectedLabs.includes(lab.id)} disabled={selectedLabs.length >= 500 && !selectedLabs.includes(lab.id)} onChange={event => { setSelectedLabs(current => event.target.checked ? [...current, lab.id] : current.filter(id => id !== lab.id)); setSelectedPreview(''); }} /> {lab.collected_at} — {lab.metric_name} ({lab.record_origin || 'origem não informada'})</label>)}</fieldset>
          <fieldset><legend>Eventos (até 500 recentes)</legend>{options.events.map(item => <label className="flex min-h-11 items-center gap-2" key={item.id}><Checkbox checked={selectedEvents.includes(item.id)} onChange={event => { setSelectedEvents(current => event.target.checked ? [...current, item.id] : current.filter(id => id !== item.id)); setSelectedPreview(''); }} /> {item.date_ref} — {item.title} ({item.source || 'origem não informada'})</label>)}</fieldset>
          <Button type="button" variant="secondary" disabled={!!questionsError} onClick={() => { setActionError(''); loadSelectedMarkdown().catch(() => setActionError('Não foi possível atualizar a prévia.')); }}>Atualizar prévia selecionada</Button>
          {!currentPreview && <p>Atualize a prévia para visualizar a seleção; cópia e PDF também usam a seleção atual.</p>}
        </div>}
        {actionError && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{actionError}</p>}
        <div className="p-5 bg-slate-50 dark:bg-slate-950 rounded-2xl border border-slate-200 dark:border-slate-800 font-mono text-xs text-slate-800 dark:text-slate-300 leading-relaxed whitespace-pre-wrap">
          {selectionEnabled ? currentPreview || 'Prévia da seleção ainda não atualizada.' : markdownContent || 'Gerando resumo...'}
        </div>
      </div>
    </Modal>
  );
};
