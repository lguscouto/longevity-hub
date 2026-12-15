import React from 'react';
import {
  Calendar,
  Camera,
  Eye,
  Download,
  Pencil,
  Trash2,
} from 'lucide-react';
import { BodyCompositionChart } from '../BodyCompositionChart';
import { Button, EmptyState, IconButton } from '../ui';
import { formatIsoDatePtBr } from '../../lib/formatters';
import { AssessmentMeasurements } from './AssessmentMeasurements';
import { PhysicalAssessment } from './types';

interface AssessmentHistoryProps {
  assessments: PhysicalAssessment[];
  chartRefreshKey: number;
  onSelectAssessment: (id: string) => void;
  onOpenCreate: () => void;
  onOpenEdit: (assessment: PhysicalAssessment) => void;
  onDeleteAssessment: (assessment: { id: string; title?: string; date: string }) => void;
}

export const AssessmentHistory: React.FC<AssessmentHistoryProps> = ({
  assessments,
  chartRefreshKey,
  onSelectAssessment,
  onOpenCreate,
  onOpenEdit,
  onDeleteAssessment,
}) => {
  return (
    <div className="space-y-6">
      <BodyCompositionChart
        refreshKey={chartRefreshKey}
        onSelectAssessment={onSelectAssessment}
      />

      {assessments.length === 0 ? (
        <EmptyState
          title="Nenhuma avaliação física cadastrada"
          description="Registre sua primeira avaliação física para acompanhar fotos de frente, costas e lados, peso e percentual de gordura."
          action={{
            label: 'Registrar Primeira Avaliação',
            onClick: onOpenCreate,
          }}
        />
      ) : (
        <section aria-labelledby="assessment-history-heading">
          <h2 id="assessment-history-heading" className="bio-assessment-history-title">Histórico de avaliações</h2>
          <div className="bio-assessment-history">
            {assessments.map(assessment => {
              const photo = assessment.photos.find(item => item.angle === 'front') || assessment.photos[0];
              const date = formatIsoDatePtBr(assessment.assessment_date);
              return (
                <article key={assessment.id} className="bio-assessment-record">
                  <div className="bio-assessment-record-meta">
                    <time dateTime={assessment.assessment_date}><Calendar aria-hidden="true" />{date}</time>
                    <span><Camera aria-hidden="true" />{photo ? `${assessment.photos.length} ${assessment.photos.length === 1 ? 'foto' : 'fotos'}` : 'Sem fotos'}</span>
                  </div>
                  <h3>{assessment.title || `Avaliação de ${date}`}</h3>
                  <AssessmentMeasurements assessment={assessment} compact />
                  {photo && (
                    <img
                      src={photo.content_url}
                      alt={`Foto da avaliação de ${date}`}
                      className="bio-assessment-thumbnail"
                      loading="lazy"
                    />
                  )}
                  {assessment.notes && <p className="bio-assessment-note line-clamp-2">{assessment.notes}</p>}
                  <div className="bio-assessment-record-actions">
                    <Button type="button" variant="secondary" size="sm" leftIcon={Eye} onClick={() => onSelectAssessment(assessment.id)}>
                      Ver Detalhes
                    </Button>
                    {photo && (
                      <a
                        href={`/api/physical-assessments/${assessment.id}/photos/download`}
                        download
                        aria-label={`Baixar fotos da avaliação de ${date}`}
                        title="Baixar fotos"
                      ><Download aria-hidden="true" /></a>
                    )}
                    <IconButton variant="ghost" size="sm" onClick={() => onOpenEdit(assessment)} icon={Pencil} aria-label="Editar avaliação" />
                    <IconButton variant="ghost" size="sm" onClick={() => onDeleteAssessment({ id: assessment.id, title: assessment.title, date: assessment.assessment_date })} icon={Trash2} aria-label="Excluir avaliação" />
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
};
