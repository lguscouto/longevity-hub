import React, { useEffect, useMemo, useState } from 'react';
import { Pill, Edit3, Info } from 'lucide-react';
import {
  Modal,
  ConfirmDialog,
  FormField,
  Input,
  Select,
  Button,
  Checkbox,
  CompoundCombobox,
  DosageChips,
} from '../ui';
import { Supplement } from './types';
import {
  CatalogCompound,
  CustomCatalogApiItem,
  SUPPLEMENT_CATEGORIES,
  SUPPLEMENT_FREQUENCIES,
  SUPPLEMENT_TIMINGS,
  SupplementCategory,
  findCatalogCompoundByName,
  mergeCatalogItems,
} from './catalogData';

export interface SupplementFormData {
  name: string;
  dosage: string;
  category: string;
  frequency: string;
  timing: string;
  notes: string;
  isCustomItem: boolean;
  saveToCatalog: boolean;
}

export interface EditSupplementFormData {
  dosage: string;
  category: string;
  frequency: string;
  timing: string;
  notes: string;
}

export interface SupplementModalsProps {
  showAddModal: boolean;
  onCloseAddModal: () => void;
  onAddSupplement: (e: React.FormEvent) => void;
  formData: SupplementFormData;
  setFormData: React.Dispatch<React.SetStateAction<SupplementFormData>>;
  customCatalogItems?: CustomCatalogApiItem[];
  editingSupp: Supplement | null;
  onCloseEditModal: () => void;
  onUpdateSupplement: (e: React.FormEvent) => void;
  editFormData: EditSupplementFormData;
  setEditFormData: React.Dispatch<React.SetStateAction<EditSupplementFormData>>;
  deleteConfirmSupp: { id: number; name: string } | null;
  onCloseDeleteConfirm: () => void;
  onConfirmDelete: () => void;
}

export const SupplementModals: React.FC<SupplementModalsProps> = ({
  showAddModal,
  onCloseAddModal,
  onAddSupplement,
  formData,
  setFormData,
  customCatalogItems = [],
  editingSupp,
  onCloseEditModal,
  onUpdateSupplement,
  editFormData,
  setEditFormData,
  deleteConfirmSupp,
  onCloseDeleteConfirm,
  onConfirmDelete,
}) => {
  const [catalogCategoryFilter, setCatalogCategoryFilter] = useState<'Todos' | SupplementCategory>('Todos');
  const [isCustomMode, setIsCustomMode] = useState(false);
  const [hasAppliedSuggestion, setHasAppliedSuggestion] = useState(false);

  const mergedCatalog = useMemo(
    () => mergeCatalogItems(customCatalogItems),
    [customCatalogItems]
  );

  useEffect(() => {
    if (showAddModal) {
      setCatalogCategoryFilter('Todos');
      setIsCustomMode(false);
      setHasAppliedSuggestion(false);
    }
  }, [showAddModal]);

  const matchedAddCompound = useMemo(
    () => findCatalogCompoundByName(mergedCatalog, formData.name),
    [mergedCatalog, formData.name]
  );

  const matchedEditCompound = useMemo(
    () => (editingSupp ? findCatalogCompoundByName(mergedCatalog, editingSupp.name) : undefined),
    [mergedCatalog, editingSupp]
  );

  const handleSelectCatalogItem = (item: CatalogCompound) => {
    setIsCustomMode(false);
    setHasAppliedSuggestion(true);
    setFormData((prev) => ({
      ...prev,
      name: item.name,
      category: item.category,
      dosage: item.defaultDosage || prev.dosage,
      frequency: item.defaultFrequency || prev.frequency,
      timing: item.defaultTiming || prev.timing,
      notes: item.defaultNotes || '',
      isCustomItem: false,
      saveToCatalog: false,
    }));
  };

  const handleCreateCustomItem = (name: string) => {
    setIsCustomMode(true);
    setHasAppliedSuggestion(false);
    const targetCategory =
      catalogCategoryFilter !== 'Todos' ? catalogCategoryFilter : formData.category || 'Suplemento';
    setFormData((prev) => ({
      ...prev,
      name,
      category: targetCategory,
      isCustomItem: true,
      saveToCatalog: true,
    }));
  };

  const handleChangeName = (name: string) => {
    const exact = findCatalogCompoundByName(mergedCatalog, name);
    setHasAppliedSuggestion(false);
    setFormData((prev) => ({
      ...prev,
      name,
      isCustomItem: Boolean(name.trim()) && !exact,
      saveToCatalog: Boolean(name.trim()) && !exact ? true : prev.saveToCatalog,
    }));
  };

  const handleCategoryFilterChange = (cat: 'Todos' | SupplementCategory) => {
    setCatalogCategoryFilter(cat);
    if (cat !== 'Todos' && !matchedAddCompound) {
      setFormData((prev) => ({
        ...prev,
        category: cat,
      }));
    }
  };

  const handleToggleCustomMode = (custom: boolean) => {
    setIsCustomMode(custom);
    setHasAppliedSuggestion(false);
    setFormData((prev) => ({
      ...prev,
      isCustomItem: custom ? true : Boolean(prev.name.trim()) && !matchedAddCompound,
      saveToCatalog: custom ? true : prev.saveToCatalog,
    }));
  };

  const editCategories = useMemo(() => {
    if (editFormData.category && !SUPPLEMENT_CATEGORIES.includes(editFormData.category as SupplementCategory)) {
      return [...SUPPLEMENT_CATEGORIES, editFormData.category];
    }
    return SUPPLEMENT_CATEGORIES;
  }, [editFormData.category]);

  const editFrequencies = useMemo(() => {
    if (editFormData.frequency && !SUPPLEMENT_FREQUENCIES.includes(editFormData.frequency)) {
      return [...SUPPLEMENT_FREQUENCIES, editFormData.frequency];
    }
    return SUPPLEMENT_FREQUENCIES;
  }, [editFormData.frequency]);

  const editTimings = useMemo(() => {
    if (
      editFormData.timing &&
      !SUPPLEMENT_TIMINGS.some((t) => t.value === editFormData.timing)
    ) {
      return [...SUPPLEMENT_TIMINGS, { value: editFormData.timing, label: editFormData.timing }];
    }
    return SUPPLEMENT_TIMINGS;
  }, [editFormData.timing]);

  return (
    <>
      {/* Modal Adicionar Composto */}
      <Modal
        isOpen={showAddModal}
        onClose={onCloseAddModal}
        title="Adicionar item à rotina"
        description="Escolha um suplemento, hormônio ou peptídeo da lista sugerida ou cadastre um novo item personalizado."
        icon={<Pill className="h-5 w-5 text-cyan-600 dark:text-cyan-400" />}
        size="lg"
      >
        <form onSubmit={onAddSupplement} className="space-y-4 text-xs">
          <p className="text-content-secondary">O catálogo é educativo. Salvar organiza o plano e não registra uso. Se houver orientação profissional documentada, indique a fonte e a data nas notas.</p>
          <FormField
            id="supp-name"
            label="Nome do composto ou item"
            required
            helperText={
              isCustomMode
                ? 'Modo personalizado: informe o nome exato do item que deseja adicionar.'
                : 'Busque por nome ou sinônimo (ex.: Mounjaro, Deposteron, BPC-157, Creatina) ou crie um item novo.'
            }
          >
            <CompoundCombobox
              id="supp-name"
              value={formData.name}
              categoryFilter={catalogCategoryFilter}
              onCategoryFilterChange={handleCategoryFilterChange}
              items={mergedCatalog}
              isCustomMode={isCustomMode}
              onToggleCustomMode={handleToggleCustomMode}
              onChangeName={handleChangeName}
              onSelectItem={handleSelectCatalogItem}
              onCreateCustomItem={handleCreateCustomItem}
              required
            />
          </FormField>

          {hasAppliedSuggestion && (
            <div className="flex items-start gap-2 rounded-radius-md border border-cyan-500/25 bg-cyan-500/10 px-3 py-2 text-xs text-cyan-800 dark:text-cyan-200">
              <Info className="h-4 w-4 shrink-0 mt-0.5 text-cyan-600 dark:text-cyan-400" aria-hidden="true" />
              <span>
                Sugestão rápida preenchida para agilizar o cadastro — edite dosagem, frequência, horário e notas conforme sua prescrição ou protocolo.
              </span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <FormField id="supp-dosage" label="Dosagem" required>
              <Input
                id="supp-dosage"
                type="text"
                placeholder="Ex: 500mg, 250mcg, 100mg/semana"
                value={formData.dosage}
                onChange={(e) => setFormData({ ...formData, dosage: e.target.value })}
                required
              />
              {matchedAddCompound && (
                <DosageChips
                  dosages={matchedAddCompound.commonDosages}
                  currentValue={formData.dosage}
                  onSelect={(dose) => setFormData({ ...formData, dosage: dose })}
                />
              )}
            </FormField>

            <FormField id="supp-category" label="Categoria">
              <Select
                id="supp-category"
                value={formData.category}
                onChange={(e) => setFormData({ ...formData, category: e.target.value })}
              >
                {SUPPLEMENT_CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </Select>
            </FormField>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <FormField id="supp-frequency" label="Frequência planejada">
              <Select
                id="supp-frequency"
                value={formData.frequency}
                onChange={(e) => setFormData({ ...formData, frequency: e.target.value })}
              >
                {SUPPLEMENT_FREQUENCIES.map((freq) => (
                  <option key={freq} value={freq}>
                    {freq}
                  </option>
                ))}
              </Select>
            </FormField>

            <FormField id="supp-timing" label="Horário planejado">
              <Select
                id="supp-timing"
                value={formData.timing}
                onChange={(e) => setFormData({ ...formData, timing: e.target.value })}
              >
                {SUPPLEMENT_TIMINGS.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </Select>
            </FormField>
          </div>

          <FormField id="supp-notes" label="Notas de uso">
            <Input
              id="supp-notes"
              type="text"
              placeholder="Ex.: Tomar com água ou refeição, via subcutânea, ciclo 8 sem ON"
              value={formData.notes}
              onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
            />
          </FormField>

          {formData.isCustomItem && formData.name.trim() && (
            <label
              htmlFor="supp-save-catalog"
              className="flex items-center gap-2.5 rounded-radius-md border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 px-3 py-2.5 cursor-pointer select-none"
            >
              <Checkbox
                id="supp-save-catalog"
                checked={formData.saveToCatalog}
                onChange={(e) =>
                  setFormData({ ...formData, saveToCatalog: e.target.checked })
                }
              />
              <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
                Salvar este item personalizado na minha lista para próximos cadastros
              </span>
            </label>
          )}

          <div className="flex justify-end gap-2 border-t border-slate-200 dark:border-slate-800 pt-4 mt-4">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={onCloseAddModal}
            >
              Cancelar
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
            >
              Salvar
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal Editar Composto */}
      <Modal
        isOpen={Boolean(editingSupp)}
        onClose={onCloseEditModal}
        title={editingSupp ? `Editar ${editingSupp.name}` : ''}
        description="Editar altera o plano e mantém os registros de uso anteriores."
        icon={<Edit3 className="h-5 w-5 text-cyan-600 dark:text-cyan-400" />}
        size="md"
      >
        {editingSupp && (
          <form onSubmit={onUpdateSupplement} className="space-y-4 text-xs">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <FormField id="edit-supp-dosage" label="Nova Dosagem" required>
                <Input
                  id="edit-supp-dosage"
                  type="text"
                  value={editFormData.dosage}
                  onChange={(e) => setEditFormData({ ...editFormData, dosage: e.target.value })}
                  required
                />
                {matchedEditCompound && (
                  <DosageChips
                    dosages={matchedEditCompound.commonDosages}
                    currentValue={editFormData.dosage}
                    onSelect={(dose) => setEditFormData({ ...editFormData, dosage: dose })}
                  />
                )}
              </FormField>

              <FormField id="edit-supp-category" label="Categoria">
                <Select
                  id="edit-supp-category"
                  value={editFormData.category}
                  onChange={(e) => setEditFormData({ ...editFormData, category: e.target.value })}
                >
                  {editCategories.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </Select>
              </FormField>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <FormField id="edit-supp-frequency" label="Frequência planejada">
                <Select
                  id="edit-supp-frequency"
                  value={editFormData.frequency}
                  onChange={(e) => setEditFormData({ ...editFormData, frequency: e.target.value })}
                >
                  {editFrequencies.map((freq) => (
                    <option key={freq} value={freq}>
                      {freq}
                    </option>
                  ))}
                </Select>
              </FormField>

              <FormField id="edit-supp-timing" label="Novo horário de uso">
                <Select
                  id="edit-supp-timing"
                  value={editFormData.timing}
                  onChange={(e) => setEditFormData({ ...editFormData, timing: e.target.value })}
                >
                  {editTimings.map((t) => (
                    <option key={t.value} value={t.value}>
                      {t.label}
                    </option>
                  ))}
                </Select>
              </FormField>
            </div>

            <FormField id="edit-supp-notes" label="Observações">
              <Input
                id="edit-supp-notes"
                type="text"
                value={editFormData.notes}
                onChange={(e) => setEditFormData({ ...editFormData, notes: e.target.value })}
              />
            </FormField>

            <div className="flex justify-end gap-2 border-t border-slate-200 dark:border-slate-800 pt-4 mt-4">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={onCloseEditModal}
              >
                Cancelar
              </Button>
              <Button
                type="submit"
                variant="primary"
                size="sm"
              >
                Salvar Alterações
              </Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Diálogo de Confirmação para Remoção de Composto */}
      <ConfirmDialog
        isOpen={Boolean(deleteConfirmSupp)}
        title="Remover item da rotina?"
        description={`Deseja remover ${
          deleteConfirmSupp?.name || 'este item'
        } da sua rotina? Essa ação será registrada no seu histórico.`}
        confirmLabel="Remover"
        cancelLabel="Cancelar"
        isDestructive
        onConfirm={onConfirmDelete}
        onClose={onCloseDeleteConfirm}
      />
    </>
  );
};
