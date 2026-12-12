from datetime import date
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.app.config import get_db_path
from backend.app.readiness_data import profile_local_date
from longevidade.context.experiments import evaluate_experiment, experiment_details, pack_experiment_notes
from longevidade.db.schema import initialize_db
from longevidade.db.repository import LongevityRepository

router = APIRouter(prefix="/api/n-of-1", tags=["N-of-1 Experiments"])

class NOf1ExperimentInput(BaseModel):
    title: str
    hypothesis: Optional[str] = None
    metric_key: str
    control_start: date
    control_end: date
    treatment_start: date
    treatment_end: date
    status: Optional[str] = "em_andamento"
    notes: Optional[str] = None
    adherence: Optional[str] = None
    simultaneous_changes: Optional[str] = None
    save_incomplete: bool = False


@router.get("", response_model=List[Dict[str, Any]])
def get_experiments():
    db_path = get_db_path()
    try:
        repo = LongevityRepository(db_path)
        experiments = repo.get_n_of_1_experiments()
        today, _ = profile_local_date(repo.get_user_profile() or {})
        for experiment in experiments:
            stats, coverage = evaluate_experiment(repo, experiment, today)
            experiment.update(experiment_details(experiment))
            experiment.update(stats)
            experiment.update(coverage)
        return experiments
    except FileNotFoundError:
        return []

@router.post("")
def create_experiment(input_data: NOf1ExperimentInput):
    if input_data.control_start > input_data.control_end:
        raise HTTPException(status_code=400, detail="Data de início do controle deve ser anterior ou igual à data de fim.")
    if input_data.treatment_start > input_data.treatment_end:
        raise HTTPException(status_code=400, detail="Data de início do tratamento deve ser anterior ou igual à data de fim.")
    if max(input_data.control_start, input_data.treatment_start) <= min(input_data.control_end, input_data.treatment_end):
        raise HTTPException(status_code=400, detail="Períodos de controle e tratamento não podem se sobrepor.")

    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)

    data = input_data.model_dump(mode="json")
    today, _ = profile_local_date(repo.get_user_profile() or {})
    stats, coverage = evaluate_experiment(repo, data, today)
    insufficient = min(coverage["control_observations"], coverage["treatment_observations"]) < 3
    if insufficient and not input_data.save_incomplete:
        return {
            "status": "insufficient_data",
            "id": None,
            "saved": False,
            "message": "Amostras insuficientes (< 3 observações por período). O experimento não foi salvo.",
            "stats": stats,
            **coverage,
        }

    data["notes"] = pack_experiment_notes(data)
    data.update(stats)
    exp_id = repo.add_n_of_1_experiment(data)
    return {"status": "insufficient_data" if insufficient else "ok", "id": exp_id, "saved": True,
            "stats": stats, **coverage}
