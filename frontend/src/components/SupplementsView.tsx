import React, { useState, useEffect } from 'react';
import { Pill, Plus, Sparkles, History, Calendar, Layers } from 'lucide-react';
import { ApiError, requestJson } from '../lib/api';
import { formatIsoDatePtBr } from '../lib/formatters';
import { useToast, Button } from './ui';
import './BioIntelligenceTheme.css';
import { RoutinePauseDialog } from './supplements/RoutinePauseDialog';
import { AIPrivacyDialog } from './ai/AIPrivacyDialog';
import { useAIContextReview } from './ai/useAIContextReview';
import {
  Supplement,
  AuditLog,
  SupplementsViewProps,
  SupplementTab,
  CustomCatalogApiItem,
  SupplementFormData,
  EditSupplementFormData,
  RoutineTodayView,
  ProtocolCatalogView,
  AuditHistoryView,
  SupplementAnalysisView,
  SupplementModals,
} from './supplements';

// Re-export types and subcomponents for full compatibility
export * from './supplements';

const INITIAL_FORM_DATA: SupplementFormData = {
  name: '',
  dosage: '',
  category: 'Suplemento',
  frequency: 'Diário',
  timing: 'Manhã',
  notes: '',
  isCustomItem: false,
  saveToCatalog: true,
};

export const SupplementsView: React.FC<SupplementsViewProps> = ({ selectedDate, todayDate = selectedDate }) => {
  const { showToast } = useToast();
  const review = useAIContextReview();
  const cancelAnalysisReview = review.cancelReview;
  useEffect(() => cancelAnalysisReview, [selectedDate, cancelAnalysisReview]);
  const [supplements, setSupplements] = useState<Supplement[]>([]);
  const [customCatalogItems, setCustomCatalogItems] = useState<CustomCatalogApiItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [loadedDate, setLoadedDate] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [pauseItem, setPauseItem] = useState<Supplement | null>(null);
  const [pauseBusy, setPauseBusy] = useState(false);
  const [pauseError, setPauseError] = useState<string | null>(null);
  const [takenIds, setTakenIds] = useState<number[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [aiAnalysis, setAiAnalysis] = useState<string | null>(null);

  // Tab State
  const [activeTab, setActiveTab] = useState<SupplementTab>('today');

  // Modal States
  const [showAddModal, setShowAddModal] = useState(false);
  const [editingSupp, setEditingSupp] = useState<Supplement | null>(null);
  const [deleteConfirmSupp, setDeleteConfirmSupp] = useState<{ id: number; name: string } | null>(null);

  // Formulário Adicionar
  const [formData, setFormData] = useState<SupplementFormData>(INITIAL_FORM_DATA);

  // Formulário Editar
  const [editFormData, setEditFormData] = useState<EditSupplementFormData>({
    dosage: '',
    category: 'Suplemento',
    frequency: 'Diário',
    timing: '',
    notes: '',
  });

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      requestJson<Supplement[]>(`/api/supplements?date_ref=${encodeURIComponent(selectedDate)}`),
      requestJson<number[]>(`/api/supplements/logs/${selectedDate}`),
      requestJson<AuditLog[]>('/api/supplements/audit-logs'),
      requestJson<CustomCatalogApiItem[]>('/api/supplements/catalog').catch(() => []),
    ]).then(([resSupps, resLogs, resAudit, resCatalog]) => {
      if (cancelled) return;
      setSupplements(resSupps || []);
      setTakenIds(resLogs || []);
      setAuditLogs(resAudit || []);
      setCustomCatalogItems(Array.isArray(resCatalog) ? resCatalog : []);
      setLoadedDate(selectedDate);
      setLoadError(null);
    }).catch((caught) => {
      if (!cancelled) {
        setLoadError(caught instanceof ApiError ? caught.message : 'Não foi possível carregar os dados de suplementos.');
      }
    });
    return () => { cancelled = true; };
  }, [selectedDate, refresh]);

  const refreshRoutine = () => setRefresh((version) => version + 1);

  const handlePauseChange = async (item: Supplement, action: 'pause' | 'resume', resumeOn: string | null = null) => {
    if (pauseBusy || selectedDate !== todayDate || loadedDate !== selectedDate) return;
    setPauseBusy(true);
    setPauseError(null);
    try {
      await requestJson(`/api/supplements/${item.id}/${action}`, {
        method: 'POST',
        ...(action === 'pause' && {
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ resume_on: resumeOn }),
        }),
      });
      setPauseItem(null);
      showToast(action === 'pause' ? 'Item pausado.' : 'Item retomado.', 'success');
      refreshRoutine();
    } catch (caught) {
      const message = caught instanceof ApiError ? caught.message : 'Não foi possível alterar a pausa do item.';
      if (action === 'pause') setPauseError(message);
      else setLoadError(message);
    } finally {
      setPauseBusy(false);
    }
  };

  const handleToggleLog = async (id: number) => {
    const isNowTaken = !takenIds.includes(id);
    const supp = supplements.find((s) => s.id === id);
    const name = supp?.name ? ` de ${supp.name}` : '';

    setTakenIds((prev) => (prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]));

    try {
      await requestJson('/api/supplements/toggle', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ supplement_id: id, date_ref: selectedDate }),
      });
      showToast(isNowTaken ? `Dose${name} confirmada!` : `Dose${name} desmarcada!`, 'success');
    } catch (caught) {
      setLoadError(caught instanceof ApiError ? caught.message : 'Não foi possível registrar a tomada do item.');
      refreshRoutine();
    }
  };

  const handleAddSupplement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.name.trim() || !formData.dosage.trim()) return;

    try {
      await requestJson('/api/supplements', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: formData.name.trim(),
          dosage: formData.dosage.trim(),
          category: formData.category,
          frequency: formData.frequency,
          timing: formData.timing,
          notes: formData.notes,
          is_custom_item: formData.isCustomItem,
          save_to_catalog: formData.saveToCatalog,
        }),
      });
      setShowAddModal(false);
      setFormData(INITIAL_FORM_DATA);
      showToast('Item adicionado à rotina!', 'success');
      refreshRoutine();
    } catch (caught) {
      setLoadError(caught instanceof ApiError ? caught.message : 'Não foi possível adicionar o item.');
    }
  };

  const handleUpdateSupplement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingSupp) return;

    try {
      await requestJson('/api/supplements/update', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          supplement_id: editingSupp.id,
          dosage: editFormData.dosage,
          category: editFormData.category,
          frequency: editFormData.frequency,
          timing: editFormData.timing,
          notes: editFormData.notes,
        }),
      });
      setEditingSupp(null);
      refreshRoutine();
    } catch (caught) {
      setLoadError(caught instanceof ApiError ? caught.message : 'Não foi possível atualizar o item.');
    }
  };

  const handleDeleteSupplement = async () => {
    if (!deleteConfirmSupp) return;
    try {
      await requestJson('/api/supplements/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ supplement_id: deleteConfirmSupp.id }),
      });
      setDeleteConfirmSupp(null);
      refreshRoutine();
    } catch (caught) {
      setLoadError(caught instanceof ApiError ? caught.message : 'Não foi possível remover o item.');
    }
  };

  const handleAnalyzeWithAI = async () => {
    if (isAnalyzing) return;
    try {
      const outcome = await review.requestReview('analisar suplementos', { action: 'supplements', date_ref: selectedDate });
      if (!outcome || !('reviewHash' in outcome)) return;
      setIsAnalyzing(true);
      setLoadError(null);
      setAiAnalysis(null);
      const res = await requestJson<{ status: string; analysis?: string }>('/api/supplements/analyze-ai', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ date_ref: selectedDate, review_hash: outcome.reviewHash }),
      });
      if (res.analysis) {
        setAiAnalysis(res.analysis);
      }
    } catch (caught) {
      setLoadError(caught instanceof ApiError ? caught.message : 'Não foi possível analisar os suplementos com IA.');
    } finally {
      setIsAnalyzing(false);
    }
  };

  const openEditModal = (supp: Supplement) => {
    setEditingSupp(supp);
    setEditFormData({
      dosage: supp.dosage,
      category: supp.category || 'Suplemento',
      frequency: supp.frequency || 'Diário',
      timing: supp.timing,
      notes: supp.notes || '',
    });
  };

  const displayedItems = loadedDate === selectedDate ? supplements : [];
  const activeItems = displayedItems.filter(item => !item.routine_pause);
  const pausedItems = displayedItems.filter(item => item.routine_pause);
  const canManagePause = loadedDate === selectedDate && selectedDate === todayDate;
  const registeredIds = activeItems.filter(item => takenIds.includes(item.id)).map(item => item.id);
  const completionPct =
    activeItems.length > 0 ? Math.round((registeredIds.length / activeItems.length) * 100) : 0;
  const countSuplemento = activeItems.filter((s) => s.category !== 'Hormônio' && s.category !== 'Peptídeo').length;
  const countHormonio = activeItems.filter((s) => s.category === 'Hormônio').length;
  const countPeptideo = activeItems.filter((s) => s.category === 'Peptídeo').length;

  return (
    <div className="bio-intelligence-theme bio-intelligence-routine space-y-4">
      <header data-bio-theme-surface className="bio-routine-header">
        <div>
          <h2><Pill aria-hidden="true" />Suplementos e rotina</h2>
          <p>Data ativa <time dateTime={selectedDate}>{formatIsoDatePtBr(selectedDate)}</time></p>
        </div>
        <div className="bio-routine-actions">
          <Button variant="secondary" size="md" onClick={() => setShowAddModal(true)} leftIcon={Plus}>
            Adicionar item
          </Button>
          <Button
            variant="secondary"
            size="md"
            onClick={() => {
              setActiveTab('analysis');
              handleAnalyzeWithAI();
            }}
            disabled={isAnalyzing}
            loading={isAnalyzing}
            leftIcon={Sparkles}
          >
            Analisar com IA
          </Button>
        </div>
      </header>

      <nav className="bio-routine-tabs" aria-label="Área da rotina">
        {([
          { id: 'today', label: 'Hoje (Rotina)', icon: Calendar },
          { id: 'protocol', label: 'Minha rotina', icon: Layers },
          { id: 'audit', label: `Histórico de alterações (${auditLogs.length})`, icon: History },
          { id: 'analysis', label: 'Análise com IA', icon: Sparkles },
        ] as const).map(({ id, label, icon: Icon }) => (
          <button key={id} type="button" onClick={() => setActiveTab(id)} aria-pressed={activeTab === id}>
            <Icon aria-hidden="true" />{label}
          </button>
        ))}
      </nav>

      <dl className="bio-routine-overview">
        <div>
          <dt>Itens ativos</dt>
          <dd><strong>{activeItems.length}</strong> · {countSuplemento} sup., {countHormonio} horm.{countPeptideo > 0 ? `, ${countPeptideo} pept.` : ''}</dd>
        </div>
        <div><dt>Alterações registradas</dt><dd><strong>{auditLogs.length}</strong> no histórico</dd></div>
      </dl>

      {loadError && (
        <div role="alert" className="rounded-radius-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-800 dark:text-rose-300">
          {loadError}
        </div>
      )}

      {/* Conteúdo da Aba Ativa */}
      {activeTab === 'today' && (
        <RoutineTodayView
          selectedDate={selectedDate}
          supplements={activeItems}
          pausedItems={pausedItems}
          takenIds={registeredIds}
          allTakenIds={takenIds}
          completionPct={completionPct}
          onToggleLog={handleToggleLog}
          onOpenAddModal={() => setShowAddModal(true)}
        />
      )}

      {activeTab === 'protocol' && (
        <ProtocolCatalogView
          supplements={displayedItems}
          canManagePause={canManagePause}
          pauseBusy={pauseBusy}
          onPause={(item) => { setPauseError(null); setPauseItem(item); }}
          onResume={(item) => { void handlePauseChange(item, 'resume'); }}
          onOpenAddModal={() => setShowAddModal(true)}
          onOpenEditModal={openEditModal}
          onConfirmDelete={setDeleteConfirmSupp}
        />
      )}

      {activeTab === 'audit' && <AuditHistoryView auditLogs={auditLogs} />}

      {activeTab === 'analysis' && (
        <SupplementAnalysisView
          selectedDate={selectedDate}
          isAnalyzing={isAnalyzing}
          aiAnalysis={aiAnalysis}
          onAnalyzeWithAI={handleAnalyzeWithAI}
          onHideAnalysis={() => setAiAnalysis(null)}
        />
      )}

      {pauseItem && canManagePause && (
        <RoutinePauseDialog
          key={pauseItem.id}
          itemName={pauseItem.name}
          todayDate={todayDate}
          saving={pauseBusy}
          error={pauseError}
          onClose={() => setPauseItem(null)}
          onSave={(resumeOn) => { void handlePauseChange(pauseItem, 'pause', resumeOn); }}
        />
      )}

      <AIPrivacyDialog pending={review.pending} onDecision={review.finishReview} />

      {/* Modais Compartilhados */}
      <SupplementModals
        showAddModal={showAddModal}
        onCloseAddModal={() => setShowAddModal(false)}
        onAddSupplement={handleAddSupplement}
        formData={formData}
        setFormData={setFormData}
        customCatalogItems={customCatalogItems}
        editingSupp={editingSupp}
        onCloseEditModal={() => setEditingSupp(null)}
        onUpdateSupplement={handleUpdateSupplement}
        editFormData={editFormData}
        setEditFormData={setEditFormData}
        deleteConfirmSupp={deleteConfirmSupp}
        onCloseDeleteConfirm={() => setDeleteConfirmSupp(null)}
        onConfirmDelete={handleDeleteSupplement}
      />
    </div>
  );
};
