import { LucideIcon, Calendar, Ruler, Percent, Camera, CheckCircle2 } from 'lucide-react';

export interface Photo {
  id: string;
  assessment_id: string;
  angle: 'front' | 'back' | 'left_side' | 'right_side' | 'other';
  body_state?: 'relaxed' | 'flexed' | 'unspecified';
  description?: string;
  original_filename?: string;
  stored_filename: string;
  relative_path: string;
  mime_type: string;
  file_size: number;
  sha256: string;
  width?: number;
  height?: number;
  display_order: number;
  created_at: string;
  content_url: string;
}

export interface PhysicalAssessment {
  id: string;
  assessment_date: string;
  title?: string;
  weight_kg?: number;
  body_fat_percentage?: number;
  waist_cm?: number;
  abdomen_cm?: number;
  hip_cm?: number;
  notes?: string;
  created_at: string;
  updated_at: string;
  photos: Photo[];
}

export interface ComparisonManifest {
  previous_assessment: Partial<PhysicalAssessment>;
  current_assessment: Partial<PhysicalAssessment>;
  days_between: number;
  deltas: {
    weight_kg?: number | null;
    body_fat_percentage?: number | null;
    waist_cm?: number | null;
    abdomen_cm?: number | null;
    hip_cm?: number | null;
  };
  matched_photos: {
    angle: string;
    body_state?: string | null;
    previous_photo?: Photo | null;
    current_photo?: Photo | null;
  }[];
}

export interface NewPhotoDraft {
  file: File;
  previewUrl: string;
  angle: 'front' | 'back' | 'left_side' | 'right_side' | 'other';
  body_state: 'relaxed' | 'flexed' | 'unspecified';
  description: string;
}

export const DRAFT_STORAGE_KEY = 'longevidade_physical_assessment_draft';

export const ANGLE_LABELS: Record<string, string> = {
  front: 'Frente',
  back: 'Costas',
  left_side: 'Lado Esquerdo',
  right_side: 'Lado Direito',
  other: 'Outro',
};

export const BODY_STATE_LABELS: Record<string, string> = {
  relaxed: 'Relaxado',
  flexed: 'Contraído',
  unspecified: 'Não informado',
};

export interface WizardStep {
  id: number;
  label: string;
  icon: LucideIcon;
  description: string;
}

export const WIZARD_STEPS: WizardStep[] = [
  { id: 1, label: 'Dados Básicos', icon: Calendar, description: 'Data, título e peso' },
  { id: 2, label: 'Medidas', icon: Ruler, description: 'Cintura, abdômen e quadril' },
  { id: 3, label: 'Composição', icon: Percent, description: '% Gordura corporal' },
  { id: 4, label: 'Fotos', icon: Camera, description: 'Registro fotográfico' },
  { id: 5, label: 'Revisão', icon: CheckCircle2, description: 'Notas e conferência final' },
];

export interface SegmentalPartMetrics {
  fat_pct?: number | null;
  muscle_kg?: number | null;
}

export interface ScientificPointMetrics {
  bmi?: number | null;
  muscle_rate_pct?: number | null;
  ffm_kg?: number | null;
  subcutaneous_fat_pct?: number | null;
  visceral_fat?: number | null;
  body_water_pct?: number | null;
  skeletal_muscle_pct?: number | null;
  muscle_mass_kg?: number | null;
  bone_mass_kg?: number | null;
  protein_pct?: number | null;
  bmr_kcal?: number | null;
  metabolic_age?: number | null;
  fat_mass_kg?: number | null;
  ffm_calc_kg?: number | null;
  tbw_liters?: number | null;
  skeletal_muscle_kg?: number | null;
  protein_kg?: number | null;
  dry_lean_mass_kg?: number | null;
  ffm_hydration_pct?: number | null;
  segmental?: Record<string, SegmentalPartMetrics>;
  weight_kg?: number | null;
  body_fat_percentage?: number | null;
  waist_cm?: number | null;
  abdomen_cm?: number | null;
  hip_cm?: number | null;
  ffmi?: number | null;
  ffmi_normalized?: number | null;
  fmi?: number | null;
  mfr?: number | null;
  smm_to_fm_ratio?: number | null;
  whtr?: number | null;
}

export interface ScientificReportAssessmentPoint {
  id: string;
  assessment_date: string;
  title?: string | null;
  weight_kg?: number | null;
  body_fat_percentage?: number | null;
  waist_cm?: number | null;
  abdomen_cm?: number | null;
  hip_cm?: number | null;
  notes?: string | null;
  metrics: ScientificPointMetrics;
  photos: Photo[];
}

export interface ScientificStepDelta {
  from_id: string;
  to_id: string;
  from_date: string;
  to_date: string;
  deltas: Record<string, number | null | undefined>;
}

export interface ScientificIntervalActivity {
  label?: string;
  start_date: string;
  end_date: string;
  avg_steps?: number | null;
  total_steps?: number | null;
  avg_sleep_minutes?: number | null;
  workouts_count: number;
  workout_duration_min: number;
  total_volume_kg: number;
  total_sets: number;
  total_reps: number;
  total_calories: number;
}

export interface ScientificReportVerdict {
  status: 'recomposition' | 'improved' | 'hydration_noise' | 'stable' | 'regressed';
  headline: string;
  summary: string;
  hydration_artifact_detected: boolean;
  hydration_explanation?: string | null;
}

export interface ScientificGoalProjection {
  target_body_fat_pct: number;
  target_weight_kg?: number | null;
  current_ffm_kg?: number | null;
  current_fat_mass_kg?: number | null;
  weight_at_target_bf_keeping_ffm?: number | null;
  fat_to_lose_keeping_ffm?: number | null;
  ffm_needed_at_target_weight?: number | null;
  ffm_to_gain_for_target_weight?: number | null;
}

export interface PoseTriptychSlot {
  assessment_id: string;
  assessment_date: string;
  title?: string | null;
  photo?: Photo | null;
}

export interface PoseTriptychItem {
  angle: string;
  body_state: string;
  title: string;
  anatomical_focus: string;
  technical_observation: string;
  slots: PoseTriptychSlot[];
}

export interface ScientificReportData {
  athlete: {
    height_cm: number;
    profile_height_cm?: number | null;
    height_assumed: boolean;
    chronological_age?: number | null;
    target_weight_kg?: number | null;
    target_body_fat_pct: number;
  };
  assessments: ScientificReportAssessmentPoint[];
  step_deltas: ScientificStepDelta[];
  total_deltas: Record<string, number | null | undefined>;
  thermodynamics: {
    days: number;
    fm_energy_kcal?: number | null;
    ffm_energy_kcal?: number | null;
    net_energy_kcal?: number | null;
    daily_net_kcal?: number | null;
  };
  macro_context?: {
    start_date: string;
    end_date: string;
    total_days: number;
    start_weight_kg?: number | null;
    end_weight_kg?: number | null;
    weight_delta_kg?: number | null;
    start_bf_pct?: number | null;
    end_bf_pct?: number | null;
    start_fat_mass_kg?: number | null;
    end_fat_mass_kg?: number | null;
    fat_mass_delta_kg?: number | null;
    partition_efficiency_pct?: number | null;
  } | null;
  intervals_context: {
    steps: ScientificIntervalActivity[];
    overall: ScientificIntervalActivity;
  };
  verdict: ScientificReportVerdict;
  goal_projection: ScientificGoalProjection;
  pose_triptychs: PoseTriptychItem[];
}
