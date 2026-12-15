import React from 'react';
import {
  Scale,
  Plus,
  ArrowLeftRight,
  Eye,
  ShieldCheck,
  AlertCircle,
  RefreshCw,
  Copy,
  Check,
  ExternalLink,
  Microscope,
} from 'lucide-react';
import { Button, ConfirmDialog, useToast } from './ui';
import './BioIntelligenceTheme.css';
import { buildPersonalPortalShareUrl } from '../lib/shareUrl';
import {
  Photo,
  PhysicalAssessment,
  ComparisonManifest,
  PhotoLightbox,
  AssessmentHistory,
  AssessmentWizard,
  AssessmentDetails,
  AssessmentComparison,
  AssessmentScientificReport,
  AddPhotosModal,
  EditAssessmentModal,
  usePhysicalAssessments,
} from './physicalAssessments';

// Re-export types for backward compatibility
export type { Photo, PhysicalAssessment, ComparisonManifest };

export interface PhysicalAssessmentsViewProps {
  publicUrl?: string | null;
}

export const PhysicalAssessmentsView: React.FC<PhysicalAssessmentsViewProps> = ({ publicUrl }) => {
  const {
    assessments,
    loading,
    error,
    activeMode,
    setActiveMode,
    selectedAssessmentId,
    setSelectedAssessmentId,
    selectedAssessment,
    comparisonManifest,
    isNotesExpanded,
    setIsNotesExpanded,
    comparePrevId,
    setComparePrevId,
    compareCurrId,
    setCompareCurrId,
    compareLoading,
    compareError,
    handleRunComparison,
    reportIds,
    setReportIds,
    scientificReport,
    reportLoading,
    reportError,
    handleRunScientificReport,
    currentStep,
    setCurrentStep,
    hasDraftLoaded,
    handleClearDraft,
    createError,
    formDate,
    setFormDate,
    formTitle,
    setFormTitle,
    formWeight,
    setFormWeight,
    formBodyFat,
    setFormBodyFat,
    formWaist,
    setFormWaist,
    formAbdomen,
    setFormAbdomen,
    formHip,
    setFormHip,
    formNotes,
    setFormNotes,
    photoDrafts,
    setPhotoDrafts,
    handleFileSelect,
    handleDrop,
    removeDraft,
    submitting,
    handleCreateAssessment,
    lightboxPhoto,
    setLightboxPhoto,
    showAddPhotosModal,
    setShowAddPhotosModal,
    detailsPhotoDrafts,
    setDetailsPhotoDrafts,
    handleUploadDetailsPhotos,
    editingAssessment,
    setEditingAssessment,
    editDate,
    setEditDate,
    editTitle,
    setEditTitle,
    editWeight,
    setEditWeight,
    editBodyFat,
    setEditBodyFat,
    editWaist,
    setEditWaist,
    editAbdomen,
    setEditAbdomen,
    editHip,
    setEditHip,
    editNotes,
    setEditNotes,
    editSubmitting,
    editError,
    handleOpenEditModal,
    handleSaveEditAssessment,
    chartRefreshKey,
    deleteAssessmentConfirm,
    setDeleteAssessmentConfirm,
    executeDeleteAssessment,
    deletePhotoConfirm,
    setDeletePhotoConfirm,
    executeDeleteSinglePhoto,
  } = usePhysicalAssessments();

  const { showToast } = useToast();
  const [copiedPersonalLink, setCopiedPersonalLink] = React.useState(false);

  const handleCloseEditModal = React.useCallback(() => {
    setEditingAssessment(null);
  }, [setEditingAssessment]);

  // Se veio do Portal do Personal clicando em "Nova Avaliação", abre o wizard automaticamente
  React.useEffect(() => {
    if (sessionStorage.getItem('longevidade_open_new_assessment') === 'true') {
      sessionStorage.removeItem('longevidade_open_new_assessment');
      setActiveMode('create');
    }
  }, [setActiveMode]);

  const handleCopyPersonalLink = async () => {
    const shareUrl = buildPersonalPortalShareUrl(publicUrl);
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(shareUrl);
      } else {
        throw new Error('Clipboard API unavailable');
      }
      setCopiedPersonalLink(true);
      showToast({
        title: 'Link copiado!',
        message: `Link para o Portal do Personal copiado: ${shareUrl}`,
        type: 'success',
      });
      setTimeout(() => setCopiedPersonalLink(false), 2500);
    } catch {
      showToast({
        title: 'Não foi possível copiar',
        message: `Copie a URL: ${shareUrl}`,
        type: 'error',
      });
    }
  };

  return (
    <div className="bio-intelligence-theme bio-intelligence-assessments space-y-6">
      <header className="bio-assessment-header" data-bio-theme-surface>
        <h1><Scale aria-hidden="true" />Avaliações físicas e fotos corporais</h1>
        <nav aria-label="Área de avaliações físicas" className="bio-assessment-nav">
          <Button
            type="button"
            size="sm"
            variant="ghost"
            leftIcon={Eye}
            onClick={() => setActiveMode('history')}
            aria-pressed={activeMode === 'history' || activeMode === 'details'}
          >
            Histórico ({assessments.length})
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            leftIcon={Plus}
            onClick={() => setActiveMode('create')}
            aria-pressed={activeMode === 'create'}
          >
            Nova Avaliação
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            leftIcon={ArrowLeftRight}
            onClick={() => {
              setActiveMode('compare');
              if (assessments.length >= 2 && (!comparePrevId || !compareCurrId)) {
                setComparePrevId(assessments[assessments.length - 1].id);
                setCompareCurrId(assessments[0].id);
              }
            }}
            aria-pressed={activeMode === 'compare'}
          >
            Comparar Períodos
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            leftIcon={Microscope}
            onClick={() => {
              setActiveMode('report');
              if (assessments.length >= 2 && reportIds.length < 2) {
                const defaultIds = assessments
                  .slice(0, Math.min(3, assessments.length))
                  .map(a => a.id)
                  .reverse();
                setReportIds(defaultIds);
              }
            }}
            aria-pressed={activeMode === 'report'}
          >
            Relatório Científico
          </Button>
        </nav>
      </header>

      <aside className="bio-assessment-privacy" aria-label="Privacidade das fotos">
        <div>
          <ShieldCheck aria-hidden="true" />
          <p><strong>Fotos armazenadas localmente.</strong> O Hub não as envia automaticamente à IA. O compartilhamento usa o Portal do Personal autenticado.</p>
        </div>
        <div>
          <Button type="button" variant="outline" size="sm" onClick={handleCopyPersonalLink} leftIcon={copiedPersonalLink ? Check : Copy}>
            {copiedPersonalLink ? 'Link copiado!' : 'Copiar Link'}
          </Button>
          <Button type="button" variant="secondary" size="sm" onClick={() => { window.location.hash = 'personal'; }} rightIcon={ExternalLink}>
            Abrir Portal
          </Button>
        </div>
      </aside>

      {/* Loading & Error States */}
      {loading && (
        <div className="glass-panel p-12 text-center text-slate-400 rounded-2xl flex flex-col items-center gap-3">
          <RefreshCw className="h-8 w-8 animate-spin text-cyan-400" />
          <p>Carregando avaliações físicas...</p>
        </div>
      )}

      {error && (
        <div className="glass-panel p-6 rounded-2xl border border-rose-500/30 bg-rose-500/10 text-rose-300 flex items-center gap-3">
          <AlertCircle className="h-6 w-6 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* MODE 1: HISTÓRICO */}
      {!loading && !error && activeMode === 'history' && (
        <AssessmentHistory
          assessments={assessments}
          chartRefreshKey={chartRefreshKey}
          onSelectAssessment={(id) => {
            setSelectedAssessmentId(id);
            setIsNotesExpanded(false);
            setActiveMode('details');
          }}
          onOpenCreate={() => setActiveMode('create')}
          onOpenEdit={handleOpenEditModal}
          onDeleteAssessment={setDeleteAssessmentConfirm}
        />
      )}

      {/* MODE 2: NOVA AVALIAÇÃO (WIZARD STEPPER) */}
      {!loading && !error && activeMode === 'create' && (
        <AssessmentWizard
          currentStep={currentStep}
          setCurrentStep={setCurrentStep}
          hasDraftLoaded={hasDraftLoaded}
          onClearDraft={handleClearDraft}
          createError={createError}
          formDate={formDate}
          setFormDate={setFormDate}
          formTitle={formTitle}
          setFormTitle={setFormTitle}
          formWeight={formWeight}
          setFormWeight={setFormWeight}
          formBodyFat={formBodyFat}
          setFormBodyFat={setFormBodyFat}
          formWaist={formWaist}
          setFormWaist={setFormWaist}
          formAbdomen={formAbdomen}
          setFormAbdomen={setFormAbdomen}
          formHip={formHip}
          setFormHip={setFormHip}
          formNotes={formNotes}
          setFormNotes={setFormNotes}
          photoDrafts={photoDrafts}
          setPhotoDrafts={setPhotoDrafts}
          onFileSelect={e => handleFileSelect(e, false)}
          onDrop={e => handleDrop(e, false)}
          onRemoveDraft={idx => removeDraft(idx, false)}
          submitting={submitting}
          onSubmit={handleCreateAssessment}
          onCancel={() => setActiveMode('history')}
        />
      )}

      {/* MODE 3: DETALHES DA AVALIAÇÃO */}
      {!loading && !error && activeMode === 'details' && selectedAssessment && (
        <AssessmentDetails
          selectedAssessment={selectedAssessment}
          isNotesExpanded={isNotesExpanded}
          setIsNotesExpanded={setIsNotesExpanded}
          onBackToHistory={() => setActiveMode('history')}
          onOpenEdit={handleOpenEditModal}
          onOpenAddPhotos={() => setShowAddPhotosModal(true)}
          onDeleteAssessment={setDeleteAssessmentConfirm}
          onDeletePhoto={setDeletePhotoConfirm}
          onOpenLightbox={setLightboxPhoto}
        />
      )}

      {/* MODE 4: COMPARAR PERÍODOS */}
      {!loading && !error && activeMode === 'compare' && (
        <AssessmentComparison
          assessments={assessments}
          comparePrevId={comparePrevId}
          setComparePrevId={setComparePrevId}
          compareCurrId={compareCurrId}
          setCompareCurrId={setCompareCurrId}
          compareLoading={compareLoading}
          compareError={compareError}
          comparisonManifest={comparisonManifest}
          onRunComparison={handleRunComparison}
          onOpenLightbox={setLightboxPhoto}
        />
      )}

      {/* MODE 5: RELATÓRIO CIENTÍFICO & TRÍPTICOS */}
      {!loading && !error && activeMode === 'report' && (
        <AssessmentScientificReport
          assessments={assessments}
          reportIds={reportIds}
          setReportIds={setReportIds}
          scientificReport={scientificReport}
          reportLoading={reportLoading}
          reportError={reportError}
          onRunScientificReport={handleRunScientificReport}
          onOpenLightbox={setLightboxPhoto}
        />
      )}

      {/* ACCESSIBLE PHOTO LIGHTBOX */}
      <PhotoLightbox
        photo={lightboxPhoto}
        photos={
          activeMode === 'compare' && comparisonManifest
            ? comparisonManifest.matched_photos.flatMap(m =>
                [m.previous_photo, m.current_photo].filter((p): p is Photo => Boolean(p))
              )
            : activeMode === 'report' && scientificReport
            ? scientificReport.pose_triptychs.flatMap(p =>
                p.slots.map(s => s.photo).filter((ph): ph is Photo => Boolean(ph))
              )
            : selectedAssessment?.photos || []
        }
        onClose={() => setLightboxPhoto(null)}
        onSelectPhoto={setLightboxPhoto}
      />

      {/* ADD PHOTOS MODAL */}
      <AddPhotosModal
        isOpen={Boolean(showAddPhotosModal && selectedAssessmentId)}
        onClose={() => setShowAddPhotosModal(false)}
        submitting={submitting}
        detailsPhotoDrafts={detailsPhotoDrafts}
        setDetailsPhotoDrafts={setDetailsPhotoDrafts}
        onDrop={e => handleDrop(e, true)}
        onFileSelect={e => handleFileSelect(e, true)}
        onRemoveDraft={idx => removeDraft(idx, true)}
        onUpload={handleUploadDetailsPhotos}
      />

      {/* EDIT ASSESSMENT MODAL */}
      <EditAssessmentModal
        isOpen={Boolean(editingAssessment)}
        onClose={handleCloseEditModal}
        editError={editError}
        editDate={editDate}
        setEditDate={setEditDate}
        editTitle={editTitle}
        setEditTitle={setEditTitle}
        editWeight={editWeight}
        setEditWeight={setEditWeight}
        editBodyFat={editBodyFat}
        setEditBodyFat={setEditBodyFat}
        editWaist={editWaist}
        setEditWaist={setEditWaist}
        editAbdomen={editAbdomen}
        setEditAbdomen={setEditAbdomen}
        editHip={editHip}
        setEditHip={setEditHip}
        editNotes={editNotes}
        setEditNotes={setEditNotes}
        editSubmitting={editSubmitting}
        onSubmit={handleSaveEditAssessment}
      />

      {/* CONFIRM DIALOG: EXCLUIR AVALIAÇÃO */}
      <ConfirmDialog
        isOpen={Boolean(deleteAssessmentConfirm)}
        title="Excluir avaliação?"
        description="Deseja excluir esta avaliação? As fotos vinculadas também serão apagadas. Essa ação não pode ser desfeita."
        confirmLabel="Excluir avaliação"
        cancelLabel="Cancelar"
        isDestructive
        onConfirm={executeDeleteAssessment}
        onClose={() => setDeleteAssessmentConfirm(null)}
      />

      {/* CONFIRM DIALOG: EXCLUIR FOTO AVULSA */}
      <ConfirmDialog
        isOpen={Boolean(deletePhotoConfirm)}
        title="Remover foto?"
        description="Deseja remover esta foto? Essa ação não pode ser desfeita."
        confirmLabel="Remover foto"
        cancelLabel="Cancelar"
        isDestructive
        onConfirm={executeDeleteSinglePhoto}
        onClose={() => setDeletePhotoConfirm(null)}
      />
    </div>
  );
};
