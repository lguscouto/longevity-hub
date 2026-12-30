"""Seleção de sessões nas consultas. Os registros originais continuam no histórico."""

_STRENGTH = (
    "treino força", "treino de força", "força", "musculação", "strength", "strength training",
    "strength_training", "treino de core", "cross training",
)
_CARDIO = (
    "corrida", "corrida em trilha", "esteira", "caminhada", "trilha", "ciclismo", "ciclismo indoor",
    "natação", "natação em piscina", "natação em águas abertas", "cardio", "aeróbico", "elíptico",
    "remo indoor", "pular corda", "hiit", "running", "walking", "cycling", "swimming", "treadmill",
)


def _rule(category: str, activity: str) -> str:
    # Só expressões internas e constantes entram neste SQL. Os filtros do usuário são parametrizados.
    def matches(values: tuple[str, ...]) -> str:
        names = ", ".join(f"'{value}'" for value in values)
        return f"({category} IN ({names}) OR {activity} IN ({names}))"

    # O Zepp também usa a categoria Treino Força para HIIT. Nesse caso prevalece a modalidade.
    return f"""(CASE
        WHEN {matches(_CARDIO)} THEN lower(trim(source)) = 'zepp'
        WHEN {matches(_STRENGTH)} THEN lower(trim(source)) = 'hevy'
        ELSE 1
    END)"""


WORKOUT_FILTER = _rule("lower(trim(workouts.category))", "lower(trim(workouts.activity_type))")

# Eventos projetados guardam modalidade e categoria nos metadados, inclusive em bancos antigos.
EVENT_FILTER = f"""(CASE WHEN event_type <> 'workout' OR NOT json_valid(metadata_json) THEN 1 ELSE {
    _rule("lower(trim(json_extract(metadata_json, '$.category')))",
          "lower(trim(json_extract(metadata_json, '$.activity_type')))")
} END)"""
