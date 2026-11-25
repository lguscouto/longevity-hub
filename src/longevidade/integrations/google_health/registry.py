"""
Registry centralizado de Data Types para a Google Health API v4 e Health Connect.
Conforme especificação Longevidade Hub Codex (P1.4):
- Centraliza nome oficial do data type, filter_name, endpoint_name, escopo, operações suportadas e disponibilidade.
- Identifica recursos ativos vs. recursos de roadmap (ex.: BMR e Skin Temperature).
- Diferencia suporte nativo Google Health API vs. Health Connect (ex.: Pressão Arterial).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set


SCOPE_ACTIVITY = "https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly"
SCOPE_HEALTH_METRICS = "https://www.googleapis.com/auth/googlehealth.health_metrics_and_measurements.readonly"
SCOPE_SLEEP = "https://www.googleapis.com/auth/googlehealth.sleep.readonly"
SCOPE_NUTRITION = "https://www.googleapis.com/auth/googlehealth.nutrition.readonly"
SCOPE_ECG = "https://www.googleapis.com/auth/googlehealth.ecg.readonly"
SCOPE_IRN = "https://www.googleapis.com/auth/googlehealth.irn.readonly"

SCOPE_CATEGORY_MAP: Dict[str, str] = {
    "activity": SCOPE_ACTIVITY,
    "activity_and_fitness": SCOPE_ACTIVITY,
    "health_metrics": SCOPE_HEALTH_METRICS,
    "health_metrics_and_measurements": SCOPE_HEALTH_METRICS,
    "sleep": SCOPE_SLEEP,
    "nutrition": SCOPE_NUTRITION,
    "ecg": SCOPE_ECG,
    "irn": SCOPE_IRN,
    "irregular_rhythm_notification": SCOPE_IRN,
}

SYSTEM_EVENTS: Set[str] = {
    "user-deleted",
    "user-revoked-access",
}

ROLLUP_14D_DATA_TYPES: Set[str] = {
    "calories-in-heart-rate-zone",
    "heart-rate",
    "active-minutes",
    "total-calories",
}


@dataclass(frozen=True)
class DataTypeConfig:
    data_type: str
    filter_name: str
    scope: str
    operations: List[str]
    webhook_supported: bool
    is_active: bool
    is_roadmap: bool = False
    provider: str = "google_health"
    unit: Optional[str] = None
    metric_fields: List[str] = field(default_factory=list)
    description: str = ""
    official_name: Optional[str] = None
    endpoint_name: Optional[str] = None
    supported_operations: Optional[List[str]] = None
    normalizer: Optional[str] = None
    enabled: Optional[bool] = None
    status: str = "stable"
    time_model: str = "interval"
    max_page_size: int = 1000
    max_rollup_days: Optional[int] = None
    max_daily_rollup_page_size: Optional[int] = None

    def __post_init__(self):
        if self.official_name is None:
            object.__setattr__(self, "official_name", self.data_type)
        if self.endpoint_name is None:
            object.__setattr__(self, "endpoint_name", self.data_type)
        if self.supported_operations is None:
            object.__setattr__(self, "supported_operations", list(self.operations))
        if self.enabled is None:
            object.__setattr__(self, "enabled", self.is_active and not self.is_roadmap)
        if self.is_roadmap and self.status == "stable":
            object.__setattr__(self, "status", "roadmap")
        if self.provider == "health_connect" and self.status == "stable":
            object.__setattr__(self, "status", "health_connect_only")

        ops = self.supported_operations if self.supported_operations is not None else self.operations
        has_rollup = any(op in ("rollUp", "dailyRollUp") for op in ops)
        has_daily_rollup = "dailyRollUp" in ops
        if self.max_rollup_days is None and has_rollup:
            object.__setattr__(
                self,
                "max_rollup_days",
                14 if self.data_type in ROLLUP_14D_DATA_TYPES else 90,
            )
        if self.max_daily_rollup_page_size is None and has_daily_rollup:
            object.__setattr__(
                self,
                "max_daily_rollup_page_size",
                14 if self.data_type in ROLLUP_14D_DATA_TYPES else 90,
            )


# Registry com mapeamento completo e verificado de data types
DATA_TYPES: Dict[str, DataTypeConfig] = {
    # ── Atividade & Treino ──────────────────────────────────────────────
    "steps": DataTypeConfig(
        data_type="steps",
        filter_name="steps",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="count",
        metric_fields=["steps"],
        description="Passos diários e intradiários.",
        time_model="interval",
    ),
    "active-energy-burned": DataTypeConfig(
        data_type="active-energy-burned",
        filter_name="active_energy_burned",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=False,
        is_active=True,
        unit="kilocalories",
        metric_fields=["calories"],
        description="Calorias ativas gastas.",
        time_model="interval",
    ),
    "distance": DataTypeConfig(
        data_type="distance",
        filter_name="distance",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="meters",
        metric_fields=[],
        description="Distância percorrida.",
        time_model="interval",
    ),
    "vo2-max": DataTypeConfig(
        data_type="vo2-max",
        filter_name="vo2_max",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile"],
        webhook_supported=False,
        is_active=True,
        unit="ml/kg/min",
        metric_fields=["vo2_max"],
        description="Capacidade cardiorrespiratória máxima.",
        time_model="sample",
    ),
    "active-zone-minutes": DataTypeConfig(
        data_type="active-zone-minutes",
        filter_name="active_zone_minutes",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="minutes",
        metric_fields=["active_zone_minutes"],
        description="Minutos em zonas ativas de frequência cardíaca.",
        time_model="interval",
    ),
    "calories-in-heart-rate-zone": DataTypeConfig(
        data_type="calories-in-heart-rate-zone",
        filter_name="calories_in_heart_rate_zone",
        scope=SCOPE_ACTIVITY,
        operations=["rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="kilocalories",
        metric_fields=[],
        description="Calorias gastas por zona de intensidade cardíaca.",
        time_model="rollup_only",
    ),
    "daily-vo2-max": DataTypeConfig(
        data_type="daily-vo2-max",
        filter_name="daily_vo2_max",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile"],
        webhook_supported=False,
        is_active=True,
        unit="ml/kg/min",
        metric_fields=["vo2_max"],
        description="VO2 máximo diário estimado.",
        time_model="daily",
    ),
    "run-vo2-max": DataTypeConfig(
        data_type="run-vo2-max",
        filter_name="run_vo2_max",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="ml/kg/min",
        metric_fields=["run_vo2_max"],
        description="VO2 máximo aferido em sessões de corrida.",
        time_model="sample",
    ),
    "exercise": DataTypeConfig(
        data_type="exercise",
        filter_name="exercise",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="session",
        metric_fields=["activity_name", "duration_minutes", "calories"],
        description="Sessões registradas de treino e exercícios.",
        time_model="session_civil",
        max_page_size=25,
    ),
    "sedentary-period": DataTypeConfig(
        data_type="sedentary-period",
        filter_name="sedentary_period",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="minutes",
        metric_fields=["sedentary_minutes"],
        description="Períodos contínuos de sedentarismo e inatividade.",
        time_model="interval",
    ),
    "time-in-heart-rate-zone": DataTypeConfig(
        data_type="time-in-heart-rate-zone",
        filter_name="time_in_heart_rate_zone",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="minutes",
        metric_fields=["zone_name", "minutes"],
        description="Tempo acumulado em faixas específicas de frequência cardíaca.",
        time_model="interval",
    ),
    "active-minutes": DataTypeConfig(
        data_type="active-minutes",
        filter_name="active_minutes",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="minutes",
        metric_fields=["active_minutes"],
        description="Minutos ativos em atividades físicas moderadas a vigorosas.",
        time_model="interval",
    ),
    "total-calories": DataTypeConfig(
        data_type="total-calories",
        filter_name="total_calories",
        scope=SCOPE_ACTIVITY,
        operations=["rollUp", "dailyRollUp"],
        webhook_supported=False,
        is_active=True,
        unit="kilocalories",
        metric_fields=["total_calories"],
        description="Gasto calórico total diário (basal + ativo).",
        time_model="rollup_only",
    ),
    "swim-lengths-data": DataTypeConfig(
        data_type="swim-lengths-data",
        filter_name="swim_lengths_data",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=False,
        is_active=True,
        unit="count",
        metric_fields=["lengths_count", "strokes_count"],
        description="Métricas de natação (voltas e braçadas).",
        time_model="interval",
    ),
    "ground-contact-time": DataTypeConfig(
        data_type="ground-contact-time",
        filter_name="ground_contact_time",
        scope=SCOPE_ACTIVITY,
        operations=[],
        supported_operations=[],
        webhook_supported=False,
        is_active=False,
        enabled=False,
        status="embedded_in_exercise",
        unit="milliseconds",
        metric_fields=["ground_contact_time_ms"],
        description="Tempo de contato com o solo (subcampo de exercise.metricsSummary.mobilityMetrics, não é endpoint standalone).",
        time_model="none",
    ),
    "step-cadence": DataTypeConfig(
        data_type="step-cadence",
        filter_name="step_cadence",
        scope=SCOPE_ACTIVITY,
        operations=[],
        supported_operations=[],
        webhook_supported=False,
        is_active=False,
        enabled=False,
        status="embedded_in_exercise",
        unit="steps_per_minute",
        metric_fields=["cadence_spm"],
        description="Cadência de passos por minuto (subcampo de exercise.metricsSummary.mobilityMetrics, não é endpoint standalone).",
        time_model="none",
    ),
    "stride-length": DataTypeConfig(
        data_type="stride-length",
        filter_name="stride_length",
        scope=SCOPE_ACTIVITY,
        operations=[],
        supported_operations=[],
        webhook_supported=False,
        is_active=False,
        enabled=False,
        status="embedded_in_exercise",
        unit="meters",
        metric_fields=["stride_length_m"],
        description="Comprimento médio da passada (subcampo de exercise.metricsSummary.mobilityMetrics, não é endpoint standalone).",
        time_model="none",
    ),
    "activity-level": DataTypeConfig(
        data_type="activity-level",
        filter_name="activity_level",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="level",
        metric_fields=["activity_level"],
        description="Nível de intensidade de atividade (sedentary, lightly_active, moderately_active, very_active).",
        time_model="interval",
    ),
    "altitude": DataTypeConfig(
        data_type="altitude",
        filter_name="altitude",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="meters",
        metric_fields=["altitude_gain_m"],
        description="Elevação e altitude acumulada em atividades (resolução de 1 minuto).",
        time_model="interval",
    ),
    "floors": DataTypeConfig(
        data_type="floors",
        filter_name="floors",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="count",
        metric_fields=["floors"],
        description="Andares e lances de escada subidos.",
        time_model="interval",
    ),

    # ── Métricas Vitais & Fisiológicas ──────────────────────────────────
    "heart-rate": DataTypeConfig(
        data_type="heart-rate",
        filter_name="heart_rate",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="bpm",
        metric_fields=["avg_hr_bpm", "max_hr_bpm"],
        description="Frequência cardíaca contínua e intradiária.",
        time_model="sample",
    ),
    "daily-resting-heart-rate": DataTypeConfig(
        data_type="daily-resting-heart-rate",
        filter_name="daily_resting_heart_rate",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="bpm",
        metric_fields=["rhr_bpm"],
        description="Frequência cardíaca de repouso diária oficial.",
        time_model="daily",
    ),
    "daily-heart-rate-variability": DataTypeConfig(
        data_type="daily-heart-rate-variability",
        filter_name="daily_heart_rate_variability",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="rmssd_ms",
        metric_fields=["hrv_ms"],
        description="Variabilidade da frequência cardíaca diária (RMSSD).",
        time_model="daily",
    ),
    "heart-rate-variability": DataTypeConfig(
        data_type="heart-rate-variability",
        filter_name="heart_rate_variability",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="rmssd_ms",
        metric_fields=["hrv_ms"],
        description="Variabilidade da frequência cardíaca (amostras).",
        time_model="sample",
    ),
    "daily-oxygen-saturation": DataTypeConfig(
        data_type="daily-oxygen-saturation",
        filter_name="daily_oxygen_saturation",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="percentage",
        metric_fields=["spo2_avg_pct", "spo2_min_pct"],
        description="Saturação diária de oxigênio periférico (SpO2 resumo de sono).",
        time_model="daily",
    ),
    "oxygen-saturation": DataTypeConfig(
        data_type="oxygen-saturation",
        filter_name="oxygen_saturation",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=False,
        is_active=True,
        unit="percentage",
        metric_fields=["spo2_avg_pct", "spo2_min_pct"],
        description="Amostras intradiárias de saturação de oxigênio (SpO2).",
        time_model="sample",
    ),
    "respiratory-rate": DataTypeConfig(
        data_type="respiratory-rate",
        filter_name="respiratory_rate",
        scope=SCOPE_HEALTH_METRICS,
        operations=[],
        supported_operations=[],
        webhook_supported=False,
        is_active=False,
        enabled=False,
        status="unsupported_v4",
        unit="rpm",
        metric_fields=["respiratory_rate_rpm"],
        description="Identificador legado inexistente como endpoint standalone na Google Health API v4 (usar daily-respiratory-rate ou respiratory-rate-sleep-summary).",
        time_model="none",
    ),
    "daily-respiratory-rate": DataTypeConfig(
        data_type="daily-respiratory-rate",
        filter_name="daily_respiratory_rate",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="rpm",
        metric_fields=["respiratory_rate_rpm"],
        description="Taxa respiratória média diária durante o sono.",
        time_model="daily",
    ),
    "daily-heart-rate-zones": DataTypeConfig(
        data_type="daily-heart-rate-zones",
        filter_name="daily_heart_rate_zones",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="minutes",
        metric_fields=["out_of_range_min", "fat_burn_min", "cardio_min", "peak_min"],
        description="Tempo diário em cada zona de frequência cardíaca.",
        time_model="daily",
    ),
    "daily-sleep-temperature-derivations": DataTypeConfig(
        data_type="daily-sleep-temperature-derivations",
        filter_name="daily_sleep_temperature_derivations",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="celsius",
        metric_fields=["temperature_delta_c"],
        description="Derivações de temperatura durante o sono em relação à média basal.",
        time_model="daily",
    ),
    "core-body-temperature": DataTypeConfig(
        data_type="core-body-temperature",
        filter_name="core_body_temperature",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=False,
        is_active=True,
        unit="celsius",
        metric_fields=["temperature_c"],
        description="Temperatura corporal central aferida.",
        time_model="sample",
    ),
    "respiratory-rate-sleep-summary": DataTypeConfig(
        data_type="respiratory-rate-sleep-summary",
        filter_name="respiratory_rate_sleep_summary",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="rpm",
        metric_fields=["respiratory_rate_rpm"],
        description="Resumo de frequência respiratória durante períodos de sono.",
        time_model="sample",
    ),

    # ── Sono ────────────────────────────────────────────────────────────
    "sleep": DataTypeConfig(
        data_type="sleep",
        filter_name="sleep",
        scope=SCOPE_SLEEP,
        operations=["list", "reconcile"],
        webhook_supported=True,
        is_active=True,
        unit="minutes",
        metric_fields=["sleep_minutes", "sleep_deep_min", "sleep_light_min", "sleep_rem_min", "sleep_awake_min"],
        description="Sessões e estágios de sono (profundo, REM, leve, acordado).",
        time_model="sleep_session",
        max_page_size=25,
    ),

    # ── Medições Corporais ──────────────────────────────────────────────
    "weight": DataTypeConfig(
        data_type="weight",
        filter_name="weight",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="grams_or_kg",
        metric_fields=["weight_kg", "bmi"],
        description="Peso corporal.",
        time_model="sample",
    ),
    "body-fat": DataTypeConfig(
        data_type="body-fat",
        filter_name="body_fat",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="percentage",
        metric_fields=["body_fat_pct"],
        description="Percentual de gordura corporal.",
        time_model="sample",
    ),
    "height": DataTypeConfig(
        data_type="height",
        filter_name="height",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "get", "reconcile", "create", "update", "batchDelete"],
        webhook_supported=True,
        is_active=True,
        unit="centimeters_or_meters",
        metric_fields=["height_cm"],
        description="Estatura corporal oficial aferida.",
        time_model="sample",
    ),
    "blood-glucose": DataTypeConfig(
        data_type="blood-glucose",
        filter_name="blood_glucose",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "get", "reconcile", "rollUp", "dailyRollUp"],
        webhook_supported=True,
        is_active=True,
        unit="mg/dL_or_mmol/L",
        metric_fields=["glucose_level"],
        description="Glicemia e medições de glicose no sangue.",
        time_model="sample",
    ),

    # ── Nutrição & Hidratação ──────────────────────────────────────────
    "food": DataTypeConfig(
        data_type="food",
        filter_name="food",
        scope=SCOPE_NUTRITION,
        operations=["list", "get"],
        webhook_supported=False,
        is_active=True,
        description="Itens alimentares de referência.",
        time_model="reference",
    ),
    "food-measurement-unit": DataTypeConfig(
        data_type="food-measurement-unit",
        filter_name="food_measurement_unit",
        scope=SCOPE_NUTRITION,
        operations=["list", "get"],
        webhook_supported=False,
        is_active=True,
        description="Unidades de medida para alimentos e porções.",
        time_model="reference",
    ),
    "hydration-log": DataTypeConfig(
        data_type="hydration-log",
        filter_name="hydration_log",
        scope=SCOPE_NUTRITION,
        operations=["list", "get", "reconcile", "rollUp", "dailyRollUp", "create", "update", "batchDelete"],
        webhook_supported=True,
        is_active=True,
        unit="milliliters",
        metric_fields=["volume_ml"],
        description="Registros de consumo de líquidos e hidratação.",
        time_model="session_civil",
    ),
    "nutrition-log": DataTypeConfig(
        data_type="nutrition-log",
        filter_name="nutrition_log",
        scope=SCOPE_NUTRITION,
        operations=["list", "get", "reconcile", "rollUp", "dailyRollUp", "create", "update", "batchDelete"],
        webhook_supported=True,
        is_active=True,
        unit="kilocalories",
        metric_fields=["calories", "protein_g", "carbs_g", "fat_g"],
        description="Registros de ingestão nutricional e refeições diárias.",
        time_model="session_civil",
    ),

    # ── Recursos Opcionais / Opt-In (ECG, IRN & Sensores v4beta) ────────
    "electrocardiogram": DataTypeConfig(
        data_type="electrocardiogram",
        filter_name="electrocardiogram",
        scope=SCOPE_ECG,
        operations=["list"],
        webhook_supported=False,
        is_active=False,
        is_roadmap=False,
        status="opt_in",
        enabled=False,
        unit="microvolts",
        metric_fields=["ecg_voltage", "classification"],
        description="Eletrocardiograma de derivação única (ECG) - Opt-in.",
        time_model="ecg_session",
    ),
    "irregular-rhythm-notification": DataTypeConfig(
        data_type="irregular-rhythm-notification",
        filter_name="irregular_rhythm_notification",
        scope=SCOPE_IRN,
        operations=["list"],
        webhook_supported=False,
        is_active=False,
        is_roadmap=False,
        status="opt_in",
        enabled=False,
        unit="event",
        metric_fields=["event_type", "device_info"],
        description="Notificações passivas de ritmo cardíaco irregular (IRN/AFib) - Opt-in.",
        time_model="session_civil",
    ),
    "skin-temperature-sensors": DataTypeConfig(
        data_type="skin-temperature-sensors",
        filter_name="skin_temperature_sensors",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=False,
        is_active=False,
        is_roadmap=False,
        status="opt_in",
        enabled=False,
        unit="celsius",
        metric_fields=["skin_temp_sensor_c"],
        description="Telemetria bruta de sensores de temperatura cutânea (v4beta / Opt-in).",
        time_model="sample",
    ),

    # ── Itens de Roadmap (Não ativados em produção até confirmação oficial) ──
    "basal-metabolic-rate": DataTypeConfig(
        data_type="basal-metabolic-rate",
        filter_name="basal_metabolic_rate",
        scope=SCOPE_ACTIVITY,
        operations=["list", "reconcile"],
        webhook_supported=False,
        is_active=False,
        is_roadmap=True,
        status="roadmap",
        enabled=False,
        unit="kcal/day",
        description="Taxa metabólica basal (Roadmap Google Health Q4 2026).",
        time_model="none",
    ),
    "skin-temperature": DataTypeConfig(
        data_type="skin-temperature",
        filter_name="skin_temperature",
        scope=SCOPE_HEALTH_METRICS,
        operations=["list", "reconcile"],
        webhook_supported=False,
        is_active=False,
        is_roadmap=True,
        status="roadmap",
        enabled=False,
        unit="celsius",
        metric_fields=["skin_temp_c"],
        description="Temperatura da pele granular/variação (Roadmap Google Health Q4 2026).",
        time_model="none",
    ),

    # ── Health Connect (Independente da API REST direta) ────────────────
    "blood-pressure": DataTypeConfig(
        data_type="blood-pressure",
        filter_name="blood_pressure",
        scope="android.permission.health.READ_BLOOD_PRESSURE",
        operations=["read"],
        webhook_supported=False,
        is_active=True,
        is_roadmap=False,
        provider="health_connect",
        status="health_connect_only",
        unit="mmHg",
        metric_fields=["systolic_bp", "diastolic_bp"],
        description="Pressão Arterial suportada via Health Connect (BloodPressureRecord).",
        time_model="none",
    ),
    "basal-energy-burned": DataTypeConfig(
        data_type="basal-energy-burned",
        filter_name="basal_energy_burned",
        scope="android.permission.health.READ_BASAL_METABOLIC_RATE",
        operations=["read"],
        webhook_supported=False,
        is_active=True,
        is_roadmap=False,
        provider="health_connect",
        status="health_connect_only",
        unit="kilocalories",
        metric_fields=["basal_calories"],
        description="Energia basal suportada via Health Connect (BasalMetabolicRateRecord).",
        time_model="none",
    ),
}


class GoogleHealthDataTypeRegistry:
    """Interface de consulta e validação do registry de data types."""

    @staticmethod
    def get(data_type: str) -> Optional[DataTypeConfig]:
        return DATA_TYPES.get(data_type)

    @staticmethod
    def is_active(data_type: str) -> bool:
        cfg = DATA_TYPES.get(data_type)
        return bool(cfg and cfg.is_active and not cfg.is_roadmap and cfg.provider == "google_health")

    @staticmethod
    def get_active_google_health_types() -> List[str]:
        return [
            dt for dt, cfg in DATA_TYPES.items()
            if cfg.is_active and not cfg.is_roadmap and cfg.provider == "google_health"
        ]

    @staticmethod
    def is_scope_authorized_for_type(data_type: str, authorized_scopes: Set[str] | List[str]) -> bool:
        cfg = DATA_TYPES.get(data_type)
        if not cfg or not cfg.scope:
            return False
        auth_set = set(authorized_scopes)
        return cfg.scope in auth_set

    @staticmethod
    def filter_types_by_scopes(types: List[str] | Set[str], authorized_scopes: List[str] | Set[str]) -> List[str]:
        """Filtra uma lista de tipos retornando apenas aqueles para os quais o usuário concedeu escopo."""
        auth_set = set(authorized_scopes)
        result = []
        for t in types:
            cfg = DATA_TYPES.get(t)
            if cfg and cfg.scope in auth_set:
                result.append(t)
        return result

    @staticmethod
    def supports_operation(data_type: str, operation: str) -> bool:
        cfg = DATA_TYPES.get(data_type)
        if not cfg:
            return False
        op_norm = operation.lower()
        ops = [o.lower() for o in cfg.operations]
        supp_ops = [o.lower() for o in (cfg.supported_operations or [])]
        return op_norm in ops or op_norm in supp_ops

    @staticmethod
    def get_max_page_size(data_type: str, default: int = 10000) -> int:
        """Retorna o pageSize máximo suportado pela API v4 para list/reconcile do data type."""
        cfg = DATA_TYPES.get(data_type)
        if cfg and cfg.max_page_size:
            return cfg.max_page_size
        return default

    @staticmethod
    def get_max_rollup_days(data_type: str, default: int = 90) -> int:
        """Retorna o intervalo máximo (em dias) suportado pela API v4 para rollUp/dailyRollUp."""
        cfg = DATA_TYPES.get(data_type)
        if cfg and cfg.max_rollup_days is not None:
            return cfg.max_rollup_days
        if data_type in ROLLUP_14D_DATA_TYPES:
            return 14
        return default

    @staticmethod
    def get_max_daily_rollup_page_size(data_type: str, default: int = 90) -> int:
        """Retorna o pageSize máximo suportado pela API v4 para dailyRollUp."""
        cfg = DATA_TYPES.get(data_type)
        if cfg and cfg.max_daily_rollup_page_size is not None:
            return cfg.max_daily_rollup_page_size
        if data_type in ROLLUP_14D_DATA_TYPES:
            return 14
        return default

    @staticmethod
    def get_by_status(status: str) -> List[DataTypeConfig]:
        """Retorna todos os tipos de dados com o status especificado (stable, available, roadmap, health_connect_only)."""
        return [cfg for cfg in DATA_TYPES.values() if cfg.status == status]

    @staticmethod
    def get_by_operation(operation: str) -> List[DataTypeConfig]:
        """Retorna todos os tipos de dados que suportam determinada operação (list, reconcile, rollUp, dailyRollUp)."""
        op_norm = operation.lower()
        return [
            cfg for cfg in DATA_TYPES.values()
            if op_norm in [o.lower() for o in cfg.operations]
            or (cfg.supported_operations is not None and op_norm in [o.lower() for o in cfg.supported_operations])
        ]

    @staticmethod
    def is_webhook_supported(data_type: str) -> bool:
        """Verifica se o data type suporta notificações via webhook."""
        cfg = DATA_TYPES.get(data_type)
        return bool(cfg and cfg.webhook_supported)

    @staticmethod
    def get_webhook_supported_types() -> List[str]:
        """Retorna a lista de data types que suportam notificações via webhook."""
        return [dt for dt, cfg in DATA_TYPES.items() if cfg.webhook_supported]

    @staticmethod
    def is_system_event(event_name: str) -> bool:
        """Verifica se o identificador de evento é um evento oficial de ciclo de vida/sistema."""
        return event_name in SYSTEM_EVENTS

    @staticmethod
    def get_system_events() -> Set[str]:
        """Retorna o conjunto de eventos oficiais de sistema/ciclo de vida."""
        return set(SYSTEM_EVENTS)

