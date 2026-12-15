import React from 'react';
import { CardiovascularRatios } from './CardiovascularRatios';
import { DerivedBiomarkersPanel } from './DerivedBiomarkersPanel';
import { isClinicallyEligibleLab, type LabResult } from './labMarkers';
import '../BioIntelligenceTheme.css';

export const BiomarkersView: React.FC<{
  labs: LabResult[];
  labsLoadError?: boolean;
  onRefreshData?: () => void;
}> = ({ labs, labsLoadError = false, onRefreshData }) => {
  const clinicalLabs = labs.filter(isClinicallyEligibleLab);
  const excludedCount = labs.length - clinicalLabs.length;

  return (
    <section className="bio-intelligence-theme bio-intelligence-biomarkers space-y-4" aria-label="Biomarcadores">
      <DerivedBiomarkersPanel onRefreshData={onRefreshData}>
        <details className="rounded-radius-lg border border-border-subtle bg-surface-card px-4">
          <summary className="cursor-pointer py-3 text-sm font-semibold text-content-primary">Cálculos cardiovasculares · 3 fora da busca e dos contadores</summary>
          <div className="space-y-2 pb-4">
            {labsLoadError ? (
              <p role="status" className="text-sm text-rose-700 dark:text-rose-300">Não foi possível carregar os exames para as razões cardiovasculares.</p>
            ) : (
              <>
                {excludedCount > 0 && (
                  <p role="status" className="rounded-radius-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-800 dark:text-amber-200">
                    {excludedCount} resultado(s) sem origem verificável não entram nos cálculos.
                  </p>
                )}
                <CardiovascularRatios clinicalLabs={clinicalLabs} />
              </>
            )}
          </div>
        </details>
      </DerivedBiomarkersPanel>
    </section>
  );
};
