import React, { useState, useEffect } from 'react';
import {
  Calendar,
  Ruler,
  Scale,
  Target,
} from 'lucide-react';
import { Button } from '../ui';
import { ProfileData } from './ProfileTypes';
import { formatIsoDatePtBr } from '../../lib/formatters';
import { ProfileHeroCard } from './ProfileHeroCard';
import { BiologicalAgeSnapshotCard } from './BiologicalAgeSnapshotCard';
import { GoldenBiomarkersGrid } from './GoldenBiomarkersGrid';
import { MedicalIdCard } from './MedicalIdCard';
import { LifestyleArchitectureCard } from './LifestyleArchitectureCard';
import { EditProfileModal } from './EditProfileModal';

export interface ProfilePersonalSectionProps {
  profile: ProfileData;
  onUpdateProfile: (updated: any) => void;
  onOpenDoctorBriefing?: () => void;
}

export const ProfilePersonalSection: React.FC<ProfilePersonalSectionProps> = ({
  profile,
  onUpdateProfile,
  onOpenDoctorBriefing,
}) => {
  const [isEditing, setIsEditing] = useState(false);

  const heightInMeters = profile.height_cm
    ? (profile.height_cm / 100).toFixed(2)
    : null;
  const target = profile.target_weight_kg;
  const hasTarget = typeof target === 'number' && Number.isFinite(target) && target > 0;
  const currentWeight = profile.current_weight_kg;

  return (
    <div className="profile-personal space-y-4" role="region" aria-label="Dados do Perfil">
      {/* Banner Card Header com Protocolo e Metas */}
      <ProfileHeroCard
        profile={profile}
        isEditing={isEditing}
        onToggleEdit={() => setIsEditing(!isEditing)}
        onOpenDoctorBriefing={onOpenDoctorBriefing}
      />

      <dl className="profile-summary" aria-label="Medidas e metas pessoais">
        <div className="profile-summary-item">
          <dt><Calendar aria-hidden="true" /> Idade cronológica</dt>
          <dd>
            <strong>{profile.chronological_age ?? '—'}</strong>
            {profile.chronological_age != null && <> anos</>}
          </dd>
          <dd className="profile-summary-detail">
            Nascimento: {profile.birthdate ? formatIsoDatePtBr(profile.birthdate) : 'Não informado'}
          </dd>
        </div>

        <div className="profile-summary-item">
          <dt><Ruler aria-hidden="true" /> Altura</dt>
          <dd>
            <strong>{profile.height_cm ?? '—'}</strong>
            {heightInMeters && <> cm ({heightInMeters} m)</>}
          </dd>
          <dd className="profile-summary-detail">Sexo: {profile.gender || 'Não informado'}</dd>
        </div>

        <div className="profile-summary-item">
          <dt><Scale aria-hidden="true" /> Peso atual</dt>
          <dd><strong>{currentWeight || '—'}</strong>{currentWeight ? <> kg</> : null}</dd>
          <dd className="profile-summary-detail">
            {profile.bmi ? `IMC: ${profile.bmi} kg/m²` : currentWeight ? 'Sem IMC calculado' : 'Peso não registrado'}
          </dd>
        </div>

        <div className="profile-summary-item profile-summary-goal">
          <dt><Target aria-hidden="true" /> Meta de peso</dt>
          {hasTarget ? (
            <>
              <dd><strong>{target}</strong> kg</dd>
              <dd className="profile-summary-detail">Meta pessoal configurada</dd>
            </>
          ) : (
            <>
              <dd><span>Sem meta de peso</span></dd>
              <dd><Button type="button" size="sm" variant="ghost" onClick={() => setIsEditing(true)}>Configurar meta</Button></dd>
            </>
          )}
        </div>
      </dl>

      {/* Snapshot de Idade Biológica (PhenoAge) */}
      <BiologicalAgeSnapshotCard
        biologicalAge={profile.biological_age}
        chronologicalAge={profile.chronological_age}
      />

      {/* Grade de Biomarcadores Padrão-Ouro (Pilares de Longevidade) */}
      <GoldenBiomarkersGrid
        goldenMetrics={profile.golden_metrics}
        heightCm={profile.height_cm}
        currentWeightKg={profile.current_weight_kg}
      />

      {/* Grade Dupla: Ficha Médica (Medical ID) e Estilo de Vida */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <MedicalIdCard
          medicalId={profile.medical_id}
          bloodTypeDirect={profile.blood_type}
          allergiesDirect={profile.allergies}
        />
        <LifestyleArchitectureCard
          lifestyle={profile.lifestyle}
          fastingWindowDirect={profile.fasting_window}
          chronotypeDirect={profile.chronotype}
          waterTargetDirect={profile.daily_water_target_ml}
          sleepTargetDirect={profile.target_sleep_hours}
          targetBodyFatDirect={profile.target_body_fat_pct}
        />
      </div>

      {/* Modal de Edição Estruturado em Abas */}
      {isEditing && (
        <EditProfileModal
          isOpen={isEditing}
          onClose={() => setIsEditing(false)}
          profile={profile}
          onUpdateProfile={onUpdateProfile}
        />
      )}
    </div>
  );
};
