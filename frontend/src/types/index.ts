export interface WorkoutSet {
  id: string
  exercise_id: string
  workout_id: string
  set_index: number
  set_type: 'warmup' | 'normal' | 'drop_set' | 'failure' | string
  weight_kg: number
  reps: number
  distance_meters?: number | null
  duration_seconds?: number | null
  rpe?: number | null
}

export interface ExerciseMedia {
  catalog_id: string
  name: string
  category?: string
  body_part?: string
  body_part_pt?: string
  target?: string
  target_pt?: string
  equipment?: string
  equipment_pt?: string
  secondary_muscles?: string[]
  instructions?: Record<string, string[] | string>
  image_url?: string
  image_fallback?: string
  gif_url?: string
  gif_fallback?: string
  media_id?: string
}

export interface WorkoutExercise {
  id: string
  workout_id: string
  exercise_index: number
  title: string
  exercise_template_id?: string | null
  notes?: string | null
  sets?: WorkoutSet[]
  media?: ExerciseMedia | null
}

export interface WorkoutSession {
  id: string
  workout_date: string
  workout_time: string
  category: string
  activity_type: string
  duration_min: number
  calories: number
  distance_km: number
  avg_hr?: number | null
  max_hr?: number | null
  training_effect?: number | null
  steps?: number | null
  city?: string | null
  device?: string | null
  raw_json?: string | null
  zepp_detail?: unknown
  zepp_detail_status?: string | null
  zepp_detail_decoded?: ZeppWorkoutDecoded | null
  zepp_summary?: Record<string, number>
  zepp_heart_zones?: ZeppHeartZonesSummary | null
  zepp_strength?: ZeppStrengthSummary | null
  source?: string | null
  title?: string | null
  volume_kg?: number | null
  sets_count?: number | null
  reps_count?: number | null
  exercises?: WorkoutExercise[]
}

export interface ZeppWorkoutPoint {
  timestamp: string
  value: number
  min?: number
  mean?: number
  max?: number
  count?: number
}

export interface ZeppHeartZone {
  zone_index: number
  zone_number: number
  zone_label: string
  lower_bpm: number
  upper_bpm: number
  seconds: number
  percent: number
}

export interface ZeppHeartZonesSummary {
  total_seconds: number
  zone_count: number
  zones: ZeppHeartZone[]
}

export interface ZeppStrengthExerciseGroup {
  action_code: number
  exercise_key?: string | null
  action_name_pt: string
  muscle_group?: string | null
  muscle_group_pt?: string | null
  sets: number
  total_reps: number
  volume_kg?: number | null
  max_weight_kg?: number | null
}

export interface ZeppStrengthSetRow {
  set_index: number
  action_code: number
  exercise_key?: string | null
  action_name_pt?: string
  muscle_group?: string | null
  muscle_group_pt?: string | null
  reps: number
  weight_value?: number | null
  weight_unit: string
  weight_kg?: number | null
  duration_ms?: number | null
  avg_hr?: number | null
  calories_kcal?: number | null
}

export interface ZeppStrengthSummary {
  total_sets: number
  zepp_total_sets?: number | null
  total_reps: number
  total_volume_kg?: number | null
  rest_seconds?: number | null
  exercise_groups: ZeppStrengthExerciseGroup[]
  sets: ZeppStrengthSetRow[]
}

export interface ZeppWorkoutDecoded {
  schema_version: number
  decoder: string
  start_time: string
  end_time?: string | null
  duration_seconds?: number | null
  series: Record<string, { unit: string; points: ZeppWorkoutPoint[] }>
  route: { timestamp: string; latitude: number; longitude: number; altitude_m?: number }[]
  route_dropped_points: number
  laps: { index: number; start_time: string; end_time: string; distance_m: number; duration_seconds: number; avg_hr?: number | null }[]
  strength_sets: ZeppStrengthSetRow[]
  coverage: Record<string, number>
}

export interface WorkoutsSummary {
  total_workouts: number
  hevy_workouts: number
  zepp_workouts: number
  total_volume_kg: number
  total_duration_min: number
  total_calories: number
  total_sets: number
  total_reps: number
  avg_hr: number
}

export interface HevyUser {
  id: string
  name: string
  url?: string
}

export interface HevyStatus {
  connected: boolean
  has_api_key: boolean
  masked_api_key?: string | null
  user?: HevyUser | null
  error?: string | null
}

export interface ZeppStatus {
  configured: boolean
  connected?: boolean
  user_id?: string | null
  host?: string
  masked_app_token?: string | null
  has_app_token?: boolean
  error?: string | null
}
