import React, { useState, useEffect } from 'react';
import { Pill, CheckCircle2, Plus, Sparkles, History, Calendar, Layers } from 'lucide-react';
import { ApiError, requestJson } from '../lib/api';
import { formatIsoDatePtBr } from '../lib/formatters';
import { useToast, Button } from './ui';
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
    <div className="space-y-6">
      {/* Banner Principal */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 shadow-sm relative overflow-hidden">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="px-2.5 py-0.5 rounded-full bg-cyan-500/10 text-cyan-700 dark:text-cyan-400 border border-cyan-500/20 text-xs font-bold uppercase tracking-wider flex items-center gap-1">
                <Pill className="h-3.5 w-3.5" /> Rotina diária
              </span>
              <span className="text-xs text-slate-600 dark:text-slate-400">
                Data ativa: <strong className="text-slate-900 dark:text-white">{formatIsoDatePtBr(selectedDate)}</strong>
              </span>
            </div>
            <h2 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
              Suplementos e rotina
            </h2>
            <p className="text-sm text-slate-600 dark:text-slate-400 max-w-2xl">
              Acompanhe seus suplementos e medicamentos por horário, marque o que já tomou e veja o histórico das suas alterações.
            </p>
          </div>

          <div className="flex items-center gap-2.5 shrink-0 flex-wrap">
            <Button
              variant="secondary"
              size="md"
              onClick={() => setShowAddModal(true)}
              leftIcon={Plus}
            >
              Adicionar item
            </Button>
            <Button
              variant="primary"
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
        </div>
      </div>

      {/* Cards de Métricas Rápidas */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-4 rounded-2xl flex items-center justify-between shadow-sm">
          <div>
            <span className="text-xs uppercase font-bold text-slate-500 dark:text-slate-400 block">Itens ativos</span>
            <div className="flex items-baseline gap-2">
              <span className="text-2xl font-black text-slate-900 dark:text-white">{activeItems.length}</span>
              <span className="text-xs text-slate-500 font-medium">
                {countPeptideo > 0
                  ? `(${countSuplemento} sup., ${countHormonio} horm., ${countPeptideo} pept.)`
                  : `(${countSuplemento} sup., ${countHormonio} horm.)`}
              </span>
            </div>
          </div>
          <div className="p-3 rounded-xl bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border border-cyan-500/20">
            <Pill className="h-5 w-5" />
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-4 rounded-2xl flex items-center justify-between shadow-sm">
          <div>
            <span className="text-xs uppercase font-bold text-slate-500 dark:text-slate-400 block">Registros do dia ({formatIsoDatePtBr(selectedDate)})</span>
            <div className="flex items-baseline gap-2">
              <span className="text-2xl font-black text-emerald-600 dark:text-emerald-400">
                {activeItems.length ? `${completionPct}%` : '—'}
              </span>
              <span className="text-xs text-slate-500 font-medium">({registeredIds.length}/{activeItems.length} itens ativos)</span>
            </div>
          </div>
          <div className="p-3 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
            <CheckCircle2 className="h-5 w-5" />
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-4 rounded-2xl flex items-center justify-between shadow-sm">
          <div>
            <span className="text-xs uppercase font-bold text-slate-500 dark:text-slate-400 block">Alterações registradas</span>
            <div className="flex items-baseline gap-2">
              <span className="text-2xl font-black text-indigo-600 dark:text-indigo-400">{auditLogs.length}</span>
              <span className="text-xs text-slate-500 font-medium">no histórico</span>
            </div>
          </div>
          <div className="p-3 rounded-xl bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border border-indigo-500/20">
            <History className="h-5 w-5" />
          </div>
        </div>
      </div>

      {loadError && (
        <div role="alert" className="rounded-2xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-800 dark:text-rose-300">
          {loadError}
        </div>
      )}

      {/* Segmented Control / Navegação de Tarefas */}
      <div className="flex items-center gap-1.5 p-1.5 bg-slate-100 dark:bg-slate-900/80 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-x-auto">
        <button
          onClick={() => setActiveTab('today')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl font-bold text-xs whitespace-nowrap transition-all ${
            activeTab === 'today'
              ? 'bg-white dark:bg-slate-800 text-cyan-600 dark:text-cyan-300 shadow-sm border border-slate-200/80 dark:border-slate-700'
              : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
          }`}
        >
          <Calendar className="h-4 w-4" />
          Hoje (Rotina)
        </button>

        <button
          onClick={() => setActiveTab('protocol')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl font-bold text-xs whitespace-nowrap transition-all ${
            activeTab === 'protocol'
              ? 'bg-white dark:bg-slate-800 text-cyan-600 dark:text-cyan-300 shadow-sm border border-slate-200/80 dark:border-slate-700'
              : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
          }`}
        >
          <Layers className="h-4 w-4" />
          Minha rotina
        </button>

        <button
          onClick={() => setActiveTab('audit')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl font-bold text-xs whitespace-nowrap transition-all ${
            activeTab === 'audit'
              ? 'bg-white dark:bg-slate-800 text-cyan-600 dark:text-cyan-300 shadow-sm border border-slate-200/80 dark:border-slate-700'
              : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
          }`}
        >
          <History className="h-4 w-4" />
          Histórico de alterações ({auditLogs.length})
        </button>

        <button
          onClick={() => setActiveTab('analysis')}
          className={`flex items-center gap-2 px-4 py-2.5 rounded-xl font-bold text-xs whitespace-nowrap transition-all ${
            activeTab === 'analysis'
              ? 'bg-white dark:bg-slate-800 text-cyan-600 dark:text-cyan-300 shadow-sm border border-slate-200/80 dark:border-slate-700'
              : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
          }`}
        >
          <Sparkles className="h-4 w-4" />
          Análise com IA
        </button>
      </div>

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
