import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Check, ChevronDown, Plus, Search, Sparkles, X } from 'lucide-react';
import {
  CatalogCompound,
  SUPPLEMENT_CATEGORIES,
  SupplementCategory,
  filterCatalogCompounds,
  normalizeCompoundText,
} from '../supplements/catalogData';

export interface CompoundComboboxProps {
  id?: string;
  value: string;
  categoryFilter: 'Todos' | SupplementCategory;
  onCategoryFilterChange: (cat: 'Todos' | SupplementCategory) => void;
  items: CatalogCompound[];
  isCustomMode: boolean;
  onToggleCustomMode: (custom: boolean) => void;
  onChangeName: (name: string) => void;
  onSelectItem: (item: CatalogCompound) => void;
  onCreateCustomItem: (name: string) => void;
  placeholder?: string;
  required?: boolean;
}

const getCategoryBadgeStyle = (category: SupplementCategory): string => {
  if (category === 'Peptídeo') {
    return 'bg-violet-500/15 text-violet-700 dark:text-violet-300 border-violet-500/30';
  }
  if (category === 'Hormônio') {
    return 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30';
  }
  return 'bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 border-cyan-500/30';
};

export const CompoundCombobox: React.FC<CompoundComboboxProps> = ({
  id = 'supp-name',
  value,
  categoryFilter,
  onCategoryFilterChange,
  items,
  isCustomMode,
  onToggleCustomMode,
  onChangeName,
  onSelectItem,
  onCreateCustomItem,
  placeholder = 'Buscar suplemento, hormônio ou peptídeo...',
  required = false,
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [highlightedIndex, setHighlightedIndex] = useState(0);
  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const listboxId = useId();

  const filteredItems = useMemo(
    () => filterCatalogCompounds(items, value, categoryFilter),
    [items, value, categoryFilter]
  );

  const trimmedValue = value.trim();
  const hasExactMatch = useMemo(() => {
    const norm = normalizeCompoundText(trimmedValue);
    if (!norm) return false;
    return items.some((item) => normalizeCompoundText(item.name) === norm);
  }, [items, trimmedValue]);

  const showCustomOption = Boolean(trimmedValue) && !hasExactMatch;
  const totalOptions = filteredItems.length + (showCustomOption ? 1 : 0);

  useEffect(() => {
    setHighlightedIndex(0);
  }, [value, categoryFilter, isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const handlePointerDown = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handlePointerDown);
    return () => document.removeEventListener('mousedown', handlePointerDown);
  }, [isOpen]);

  const selectByIndex = (index: number) => {
    if (showCustomOption && index === 0) {
      onCreateCustomItem(trimmedValue);
      setIsOpen(false);
      return;
    }
    const itemIndex = showCustomOption ? index - 1 : index;
    const target = filteredItems[itemIndex];
    if (target) {
      onSelectItem(target);
      setIsOpen(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
        return;
      }
      if (totalOptions > 0) {
        setHighlightedIndex((prev) => (prev + 1) % totalOptions);
      }
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
        return;
      }
      if (totalOptions > 0) {
        setHighlightedIndex((prev) => (prev - 1 + totalOptions) % totalOptions);
      }
    } else if (e.key === 'Enter' && isOpen && totalOptions > 0) {
      e.preventDefault();
      selectByIndex(highlightedIndex);
    } else if (e.key === 'Escape' && isOpen) {
      e.preventDefault();
      e.stopPropagation();
      setIsOpen(false);
    }
  };

  const activeDescendantId =
    isOpen && totalOptions > 0 ? `${listboxId}-opt-${highlightedIndex}` : undefined;

  return (
    <div ref={containerRef} className="space-y-2 relative">
      {/* Filtro rápido de categoria + alternância de modo personalizado */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div
          className="flex flex-wrap items-center gap-1"
          role="group"
          aria-label="Filtrar lista por categoria"
        >
          {(['Todos', ...SUPPLEMENT_CATEGORIES] as const).map((cat) => {
            const active = categoryFilter === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => {
                  onCategoryFilterChange(cat);
                  if (!isCustomMode) {
                    setIsOpen(true);
                    inputRef.current?.focus();
                  }
                }}
                aria-pressed={active}
                className={`px-2.5 py-1 rounded-pill text-xs font-semibold border transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 ${
                  active
                    ? 'bg-emerald-600 text-white border-emerald-600 dark:bg-emerald-500 dark:text-slate-950 dark:border-emerald-500'
                    : 'bg-slate-100 dark:bg-slate-800/80 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-200 dark:hover:bg-slate-700'
                }`}
              >
                {cat === 'Todos'
                  ? 'Todos'
                  : cat === 'Suplemento'
                  ? 'Suplementos'
                  : cat === 'Hormônio'
                  ? 'Hormônios'
                  : 'Peptídeos'}
              </button>
            );
          })}
        </div>

        <button
          type="button"
          onClick={() => {
            const nextMode = !isCustomMode;
            onToggleCustomMode(nextMode);
            setIsOpen(!nextMode);
            inputRef.current?.focus();
          }}
          className="inline-flex items-center gap-1 text-xs font-semibold text-cyan-700 dark:text-cyan-400 hover:text-cyan-800 dark:hover:text-cyan-300 px-2 py-1 rounded-radius-sm hover:bg-cyan-500/10 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-500"
        >
          {isCustomMode ? (
            <>
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Buscar na lista sugerida
            </>
          ) : (
            <>
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Cadastrar item fora da lista
            </>
          )}
        </button>
      </div>

      {/* Campo de busca / entrada */}
      <div className="relative flex items-center w-full">
        <div className="absolute left-3 z-10 pointer-events-none text-slate-400 dark:text-slate-500">
          {isCustomMode ? (
            <Plus className="h-4 w-4 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
          ) : (
            <Search className="h-4 w-4" aria-hidden="true" />
          )}
        </div>
        <input
          ref={inputRef}
          id={id}
          type="text"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={!isCustomMode && isOpen}
          aria-controls={!isCustomMode ? listboxId : undefined}
          aria-activedescendant={!isCustomMode ? activeDescendantId : undefined}
          autoComplete="off"
          required={required}
          value={value}
          placeholder={
            isCustomMode
              ? 'Digite o nome do novo item personalizado...'
              : placeholder
          }
          onFocus={() => {
            if (!isCustomMode) setIsOpen(true);
          }}
          onChange={(e) => {
            onChangeName(e.target.value);
            if (!isCustomMode) setIsOpen(true);
          }}
          onKeyDown={!isCustomMode ? handleKeyDown : undefined}
          className="w-full min-h-[42px] pl-9 pr-16 py-2 rounded-radius-md text-xs sm:text-sm font-medium transition-colors bg-white dark:bg-slate-900 text-slate-900 dark:text-white placeholder:text-slate-400 dark:placeholder:text-slate-500 border border-slate-200 dark:border-slate-800 focus:border-emerald-500 dark:focus:border-emerald-500 focus-visible:ring-2 focus-visible:ring-emerald-500/20 focus-visible:outline-none"
        />
        <div className="absolute right-2 flex items-center gap-1">
          {value && (
            <button
              type="button"
              aria-label="Limpar nome"
              onClick={() => {
                onChangeName('');
                if (!isCustomMode) setIsOpen(true);
                inputRef.current?.focus();
              }}
              className="p-1 rounded-radius-sm text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          )}
          {!isCustomMode && (
            <button
              type="button"
              aria-label={isOpen ? 'Fechar lista de sugestões' : 'Abrir lista de sugestões'}
              onClick={() => {
                setIsOpen((prev) => !prev);
                inputRef.current?.focus();
              }}
              className="p-1 rounded-radius-sm text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
            >
              <ChevronDown
                className={`h-4 w-4 transition-transform ${isOpen ? 'rotate-180' : ''}`}
                aria-hidden="true"
              />
            </button>
          )}
        </div>
      </div>

      {/* Dropdown de sugestões */}
      {!isCustomMode && isOpen && (
        <div
          id={listboxId}
          role="listbox"
          aria-label="Sugestões de suplementos, hormônios e peptídeos"
          className="absolute left-0 right-0 z-dropdown mt-1 max-h-64 overflow-y-auto rounded-radius-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 shadow-elevation-3 divide-y divide-slate-100 dark:divide-slate-800"
        >
          {showCustomOption && (
            <button
              id={`${listboxId}-opt-0`}
              type="button"
              role="option"
              aria-selected={highlightedIndex === 0}
              onMouseEnter={() => setHighlightedIndex(0)}
              onClick={() => {
                onCreateCustomItem(trimmedValue);
                setIsOpen(false);
              }}
              className={`w-full text-left px-3 py-2.5 flex items-center justify-between gap-2 text-xs transition-colors cursor-pointer ${
                highlightedIndex === 0
                  ? 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-800 dark:text-emerald-200'
                  : 'bg-emerald-50/50 dark:bg-emerald-950/20 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-50 dark:hover:bg-emerald-950/40'
              }`}
            >
              <span className="flex items-center gap-2 font-bold min-w-0">
                <Plus className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="truncate">
                  Usar novo item personalizado: &ldquo;{trimmedValue}&rdquo;
                </span>
              </span>
              <span className="text-xs font-semibold px-2 py-0.5 rounded-pill border border-emerald-500/30 bg-emerald-500/10 shrink-0">
                Novo item
              </span>
            </button>
          )}

          {filteredItems.length === 0 ? (
            <div className="px-3 py-4 text-center text-xs text-slate-500 dark:text-slate-400">
              {trimmedValue
                ? 'Nenhum item da lista corresponde à busca. Selecione acima para cadastrar como item personalizado.'
                : 'Nenhum item encontrado para esta categoria.'}
            </div>
          ) : (
            filteredItems.map((item, idx) => {
              const optionIndex = showCustomOption ? idx + 1 : idx;
              const isHighlighted = highlightedIndex === optionIndex;
              const isSelected =
                normalizeCompoundText(value) === normalizeCompoundText(item.name);

              return (
                <button
                  key={item.id}
                  id={`${listboxId}-opt-${optionIndex}`}
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  onMouseEnter={() => setHighlightedIndex(optionIndex)}
                  onClick={() => {
                    onSelectItem(item);
                    setIsOpen(false);
                  }}
                  className={`w-full text-left px-3 py-2.5 flex items-start justify-between gap-3 text-xs transition-colors cursor-pointer ${
                    isHighlighted
                      ? 'bg-slate-100 dark:bg-slate-800'
                      : 'hover:bg-slate-50 dark:hover:bg-slate-800/60'
                  }`}
                >
                  <div className="min-w-0 space-y-0.5">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="font-bold text-slate-900 dark:text-white">
                        {item.name}
                      </span>
                      <span
                        className={`text-xs font-bold px-1.5 py-0.5 rounded-radius-sm border ${getCategoryBadgeStyle(
                          item.category
                        )}`}
                      >
                        {item.category}
                      </span>
                      {item.isCustom && (
                        <span className="text-xs font-semibold px-1.5 py-0.5 rounded-radius-sm border border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
                          Personalizado
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400 truncate">
                      {item.subcategory}
                      {item.defaultDosage ? ` • ${item.defaultDosage}` : ''}
                      {item.defaultFrequency ? ` • ${item.defaultFrequency}` : ''}
                    </div>
                  </div>
                  {isSelected && (
                    <Check
                      className="h-4 w-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5"
                      aria-hidden="true"
                    />
                  )}
                </button>
              );
            })
          )}
        </div>
      )}
    </div>
  );
};

export interface DosageChipsProps {
  dosages: string[];
  currentValue: string;
  onSelect: (dosage: string) => void;
}

export const DosageChips: React.FC<DosageChipsProps> = ({
  dosages,
  currentValue,
  onSelect,
}) => {
  if (!dosages || dosages.length === 0) return null;
  const normalizedCurrent = currentValue.trim().toLowerCase();

  return (
    <div className="flex flex-wrap items-center gap-1.5 pt-1" role="group" aria-label="Sugestões rápidas de dosagem">
      <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">
        Doses comuns:
      </span>
      {dosages.map((dose) => {
        const isActive = normalizedCurrent === dose.trim().toLowerCase();
        return (
          <button
            key={dose}
            type="button"
            onClick={() => onSelect(dose)}
            aria-pressed={isActive}
            className={`px-2 py-0.5 rounded-pill text-xs font-semibold border transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-500 ${
              isActive
                ? 'bg-cyan-600 text-white border-cyan-600 dark:bg-cyan-500 dark:text-slate-950 dark:border-cyan-500'
                : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-200 dark:hover:bg-slate-700'
            }`}
          >
            {dose}
          </button>
        );
      })}
    </div>
  );
};
