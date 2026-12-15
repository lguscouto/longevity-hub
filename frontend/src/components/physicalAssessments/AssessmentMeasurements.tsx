import { PhysicalAssessment } from './types';

const MEASUREMENTS = [
  { key: 'weight_kg', label: 'Peso', unit: 'kg' },
  { key: 'body_fat_percentage', label: 'Gordura corporal', unit: '%' },
  { key: 'waist_cm', label: 'Cintura', unit: 'cm' },
  { key: 'abdomen_cm', label: 'Abdômen', unit: 'cm' },
  { key: 'hip_cm', label: 'Quadril', unit: 'cm' },
] as const;

export function AssessmentMeasurements({ assessment, compact = false }: {
  assessment: PhysicalAssessment;
  compact?: boolean;
}) {
  const present = MEASUREMENTS
    .slice(0, compact ? 3 : MEASUREMENTS.length)
    .filter(({ key }) => typeof assessment[key] === 'number' && Number.isFinite(assessment[key]));

  if (!present.length) return <p className="bio-assessment-note">{compact ? 'Sem peso, gordura ou cintura registrados' : 'Sem medições registradas'}</p>;

  return (
    <dl className="bio-assessment-measures" aria-label="Medições registradas">
      {present.map(({ key, label, unit }) => (
        <div key={key}>
          <dt>{label}</dt>
          <dd>{assessment[key]?.toLocaleString('pt-BR', { maximumFractionDigits: 20 })}{unit === '%' ? unit : ` ${unit}`}</dd>
        </div>
      ))}
    </dl>
  );
}
