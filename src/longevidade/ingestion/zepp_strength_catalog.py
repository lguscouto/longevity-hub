"""Catálogo de exercícios de força do Zepp (`actionType` -> nomes PT-BR/EN e grupos musculares).

Cobre os 125 códigos padrão (`0..130`) verificados no protocolo Huami/Zepp e
oferece carregamento opcional de cache dinâmico local gerado por
`/sport/config/muscle` (`strength-catalog-pt_BR.json`) para códigos estendidos (`1001+`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

STRENGTH_MUSCLE_GROUP_LABELS_PT: dict[str, str] = {
    "chest": "Peitoral",
    "back": "Costas",
    "shoulders": "Ombros",
    "biceps": "Bíceps",
    "triceps": "Tríceps",
    "forearms": "Antebraços",
    "core": "Core",
    "glutes": "Glúteos",
    "legs": "Pernas",
}

_POSITION_TO_MUSCLE_GROUP: dict[int, str] = {
    **{p: "core" for p in (1, 2, 7, 8)},
    **{p: "shoulders" for p in (3, 4, 38, 39, 40, 41)},
    **{p: "chest" for p in (5, 6)},
    **{p: "biceps" for p in (10, 11)},
    **{p: "triceps" for p in (22, 23)},
    **{p: "forearms" for p in (12, 13, 24, 25)},
    **{p: "back" for p in (19, 20, 34, 35, 36, 37)},
    **{p: "glutes" for p in (26, 27)},
    **{p: "legs" for p in (14, 15, 16, 17, 28, 29, 30, 31, 32, 33, 42, 43, 44, 45, 46, 47)},
}

# (exercise_key, name_pt, muscle_group)
STRENGTH_ACTION_CATALOG: dict[int, tuple[str, str, str | None]] = {
    0: ("free_exercise", "Exercício Livre", None),
    1: ("bodyweight_squats", "Agachamento Livre", "legs"),
    2: ("straight_arm_front_squats", "Agachamento Frontal com Braços Estendidos", "legs"),
    3: ("barbell_squats", "Agachamento com Barra", "legs"),
    4: ("triceps_pushdowns", "Tríceps na Polia", "triceps"),
    5: ("bent_over_row", "Remada Curvada", "back"),
    6: ("bench_press", "Supino Reto", "chest"),
    7: ("sit_up_holds", "Abdominal Isométrico", "core"),
    8: ("knee_touch_sit_ups", "Abdominal Tocando os Joelhos", "core"),
    9: ("dumbbell_flys", "Crucifixo com Halteres", "chest"),
    10: ("burpee_jumps", "Burpee com Salto", "legs"),
    11: ("burpees", "Burpee", "legs"),
    12: ("overhead_tricep_extensions", "Tríceps Francês Acima da Cabeça", "triceps"),
    13: ("lying_tricep_extensions", "Tríceps Testa", "triceps"),
    14: ("lateral_raises", "Elevação Lateral", "shoulders"),
    15: ("jumping_jacks", "Polichinelo", "legs"),
    16: ("incline_dumbbell_row", "Remada Inclinada com Halteres", "back"),
    17: ("bent_over_dumbbell_row", "Remada Curvada com Halteres", "back"),
    18: ("bent_over_barbell_row", "Remada Curvada com Barra", "back"),
    19: ("single_arm_dumbbell_row_left", "Remada Unilateral com Halter (Esq.)", "back"),
    20: ("single_arm_dumbbell_row_right", "Remada Unilateral com Halter (Dir.)", "back"),
    21: ("dumbbell_supine_triceps_extensions", "Tríceps Testa com Halteres", "triceps"),
    22: ("supine_triceps_extensions", "Extensão de Tríceps Deitado", "triceps"),
    23: ("dumbbell_single_arm_triceps_extensions_left", "Tríceps Unilateral com Halter (Esq.)", "triceps"),
    24: ("seated_bent_over_dumbbell_triceps_extensions", "Coice de Tríceps Sentado com Halteres", "triceps"),
    25: ("seated_triceps_press", "Tríceps Francês Sentado", "triceps"),
    26: ("smith_machine_squats", "Agachamento no Smith", "legs"),
    30: ("dumbbell_bench_press", "Supino Reto com Halteres", "chest"),
    32: ("smith_machine_bench_press", "Supino Reto no Smith", "chest"),
    33: ("dumbbell_single_arm_triceps_extensions_right", "Tríceps Unilateral com Halter (Dir.)", "triceps"),
    34: ("incline_dumbbell_flys", "Crucifixo Inclinado com Halteres", "chest"),
    35: ("decline_dumbbell_flys", "Crucifixo Declinado com Halteres", "chest"),
    37: ("v_bar_tricep_pushdowns", "Tríceps na Polia com Barra V", "triceps"),
    38: ("rope_triceps_pushdowns", "Tríceps na Polia com Corda", "triceps"),
    39: ("elastic_band_lateral_raise", "Elevação Lateral com Elástico", "shoulders"),
    40: ("dumbbell_lateral_raise", "Elevação Lateral com Halteres", "shoulders"),
    41: ("dumbbell_front_raise", "Elevação Frontal com Halteres", "shoulders"),
    42: ("pectoral_muscles", "Peitoral (Livre)", "chest"),
    43: ("rectus_abdominis", "Reto Abdominal", "core"),
    44: ("external_oblique", "Oblíquo Externo", "core"),
    45: ("upper_back_muscles", "Costas Superiores", "back"),
    46: ("lower_back_muscles", "Lombar", "back"),
    47: ("lateral_back_muscles", "Dorsal", "back"),
    48: ("shoulder_muscles", "Ombros (Livre)", "shoulders"),
    49: ("neck_muscles", "Pescoço / Trapézio", "shoulders"),
    50: ("upper_arm_front_muscles", "Bíceps (Geral)", "biceps"),
    51: ("upper_arm_back_muscles", "Tríceps (Geral)", "triceps"),
    52: ("front_forearm_muscles", "Antebraço Anterior", "forearms"),
    53: ("back_forearm_muscles", "Antebraço Posterior", "forearms"),
    54: ("hip_muscles", "Glúteos / Quadril", "glutes"),
    55: ("quadriceps", "Quadríceps", "legs"),
    56: ("hamstrings", "Posteriores de Coxa", "legs"),
    57: ("front_calf_muscles", "Tibial Anterior", "legs"),
    58: ("back_calf_muscles", "Panturrilha", "legs"),
    60: ("lat_pulldowns", "Puxada Frontal (Pulldown)", "back"),
    61: ("deadlift", "Levantamento Terra", "legs"),
    62: ("push_up", "Flexão de Braço", "chest"),
    63: ("shoulder_press", "Desenvolvimento de Ombros", "shoulders"),
    64: ("pull_up", "Barra Fixa (Pronada)", "back"),
    65: ("biceps_curl", "Rosca Direta", "biceps"),
    66: ("seated_cable_row", "Remada Baixa na Polia", "back"),
    67: ("upright_row", "Remada Alta", "shoulders"),
    68: ("straight_arm_pulldown", "Pulldown com Braços Estendidos", "back"),
    69: ("russian_twist", "Rotação Russa", "core"),
    70: ("barbell_deadlift", "Levantamento Terra com Barra", "legs"),
    71: ("assisted_push_up", "Flexão de Braço Assistida", "chest"),
    72: ("dumbbell_push_press", "Push Press com Halteres", "shoulders"),
    73: ("dumbbell_upright_row", "Remada Alta com Halteres", "shoulders"),
    74: ("neck_pulldown", "Puxada Atrás da Nuca", "back"),
    75: ("chin_up", "Barra Fixa (Supinada)", "back"),
    76: ("dumbbell_biceps_curl", "Rosca Direta com Halteres", "biceps"),
    77: ("t_bar_row", "Remada Cavalinho (Barra T)", "back"),
    78: ("kettlebell_deadlift", "Levantamento Terra com Kettlebell", "legs"),
    79: ("kneeling_push_up", "Flexão de Joelhos", "chest"),
    80: ("rotational_dumbbell_push_press", "Push Press Rotacional com Halteres", "shoulders"),
    81: ("incline_barbell_upright_row", "Remada Alta Inclinada com Barra", "shoulders"),
    82: ("rope_straight_arm_pulldown", "Pulldown com Corda (Braços Estendidos)", "back"),
    83: ("standard_pull_up", "Barra Fixa Padrão", "back"),
    84: ("hammer_curl_to_press", "Rosca Martelo + Desenvolvimento", "biceps"),
    85: ("seated_row_machine", "Remada Sentada na Máquina", "back"),
    86: ("chest_flyes", "Crucifixo / Voador", "chest"),
    87: ("single_arm_kettlebell_swing_right", "Swing Unilateral com Kettlebell (Dir.)", "back"),
    88: ("barbell_push_press", "Push Press com Barra", "shoulders"),
    89: ("dumbbell_compound_push_press", "Desenvolvimento Push Press com Halteres", "shoulders"),
    90: ("barbell_biceps_curl", "Rosca Direta com Barra", "biceps"),
    91: ("single_arm_kettlebell_swing_left", "Swing Unilateral com Kettlebell (Esq.)", "back"),
    92: ("v_grip_cable_row", "Remada Sentada com Triângulo", "back"),
    93: ("dumbbell_front_raise_left", "Elevação Frontal com Halter (Esq.)", "shoulders"),
    94: ("dumbbell_front_raise_right", "Elevação Frontal com Halter (Dir.)", "shoulders"),
    95: ("bent_over_lateral_raise", "Elevação Lateral Curvada", "shoulders"),
    96: ("front_raise", "Elevação Frontal", "shoulders"),
    97: ("plank", "Prancha", "core"),
    98: ("barbell_hip_thrust", "Elevação Pélvica com Barra", "glutes"),
    99: ("barbell_snatch", "Arranco (Snatch) com Barra", "legs"),
    100: ("standing_calf_raise", "Panturrilha em Pé", "legs"),
    101: ("barbell_shrug", "Encolhimento com Barra", "back"),
    102: ("dumbbell_shrug", "Encolhimento com Halteres", "back"),
    103: ("farmers_walk_lunge", "Afundo com Carga (Farmer's Walk)", "legs"),
    104: ("v_up", "Abdominal Canivete (V-Up)", "core"),
    105: ("lateral_slide", "Deslocamento Lateral", "legs"),
    106: ("battle_rope", "Corda Naval", "shoulders"),
    107: ("kettlebell_swing", "Kettlebell Swing", "glutes"),
    108: ("walking_recovery", "Caminhada de Recuperação", None),
    109: ("incline_dumbbell_bench_press", "Supino Inclinado com Halteres", "chest"),
    110: ("incline_barbell_bench_press", "Supino Inclinado com Barra", "chest"),
    111: ("decline_dumbbell_bench_press", "Supino Declinado com Halteres", "chest"),
    112: ("decline_barbell_bench_press", "Supino Declinado com Barra", "chest"),
    113: ("pec_deck_fly", "Voador (Peck Deck)", "chest"),
    114: ("reverse_pec_deck_fly", "Voador Invertido", "shoulders"),
    115: ("trx_triceps_press", "Tríceps no TRX", "triceps"),
    116: ("trx_reverse_flys", "Crucifixo Invertido no TRX", "shoulders"),
    117: ("three_point_chest_push", "Empurrada Peitoral 3 Pontos", "chest"),
    118: ("incline_cable_flys", "Crucifixo Inclinado no Cabo", "chest"),
    119: ("incline_cable_chest_press", "Supino Inclinado no Cabo", "chest"),
    120: ("low_cable_crossover", "Crossover Polia Baixa", "chest"),
    121: ("cable_crossover", "Crossover na Polia", "chest"),
    122: ("reverse_grip_triceps_pushdown", "Tríceps na Polia (Pegada Supinada)", "triceps"),
    123: ("cable_crunch", "Abdominal na Polia", "core"),
    124: ("smith_machine_incline_bench_press", "Supino Inclinado no Smith", "chest"),
    125: ("smith_machine_decline_bench_press", "Supino Declinado no Smith", "chest"),
    126: ("chest_press_machine", "Supino Articulado na Máquina", "chest"),
    127: ("leverage_incline_chest_press", "Supino Inclinado Articulado", "chest"),
    128: ("leverage_decline_chest_press", "Supino Declinado Articulado", "chest"),
    129: ("leverage_chest_press", "Supino Reto Articulado", "chest"),
    130: ("machine_shoulder_press", "Desenvolvimento de Ombros na Máquina", "shoulders"),
}


def muscle_group_for_position(position: int) -> str | None:
    """Mapeia o identificador anatômico do Zepp (`mainPositions`/`subPositions`) para um dos 9 grupos musculares."""
    return _POSITION_TO_MUSCLE_GROUP.get(position)


def load_cached_strength_catalog(data_dir: str | Path | None = None) -> dict[int, dict[str, Any]]:
    """Carrega cache opcional gerado por `/sport/config/muscle` (`strength-catalog-*.json`)."""
    if data_dir is None:
        return {}
    base = Path(data_dir)
    if not base.is_dir():
        return {}
    candidates = [base / "strength-catalog-pt_BR.json", *sorted(base.glob("strength-catalog-*.json"))]
    for path in candidates:
        if not path.is_file():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        actions = payload.get("actions") if isinstance(payload, dict) else None
        if not isinstance(actions, list):
            continue
        out: dict[int, dict[str, Any]] = {}
        for item in actions:
            if not isinstance(item, dict):
                continue
            code = item.get("action_code")
            name = str(item.get("name") or "").strip()
            if not isinstance(code, int) or code < 0 or not name:
                continue
            primary = item.get("primary_groups") if isinstance(item.get("primary_groups"), list) else []
            out[code] = {
                "name": name,
                "muscle_group": primary[0] if primary else None,
                "secondary_muscle_groups": item.get("secondary_groups") if isinstance(item.get("secondary_groups"), list) else [],
            }
        if out:
            return out
    return {}


def resolve_strength_action(
    action_code: int,
    dynamic_catalog: dict[int, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Resolve um `actionType` numérico para nome legível em PT-BR, chave e grupo muscular."""
    static_entry = STRENGTH_ACTION_CATALOG.get(action_code)
    dynamic_entry = (dynamic_catalog or {}).get(action_code)

    exercise_key = static_entry[0] if static_entry else None
    muscle_group = (
        (static_entry[2] if static_entry else None)
        or (dynamic_entry.get("muscle_group") if dynamic_entry else None)
    )
    name_pt = (
        (static_entry[1] if static_entry else None)
        or (dynamic_entry.get("name") if dynamic_entry else None)
        or f"Exercício #{action_code}"
    )
    return {
        "action_code": action_code,
        "exercise_key": exercise_key,
        "action_name_pt": name_pt,
        "muscle_group": muscle_group,
        "muscle_group_pt": STRENGTH_MUSCLE_GROUP_LABELS_PT.get(muscle_group) if muscle_group else None,
        "secondary_muscle_groups": list(dynamic_entry.get("secondary_muscle_groups", [])) if dynamic_entry else [],
    }
