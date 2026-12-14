from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import date, datetime

from backend.app.config import get_db_path
from backend.app.routers.ai import AnalyzeSupplementsInput, analyze_supplements
from longevidade.context.events import get_user_timezone
from longevidade.db.schema import initialize_db
from longevidade.db.repository import LongevityRepository, RoutinePauseConflict

router = APIRouter(prefix="/api/supplements", tags=["Supplements"])

class SupplementInput(BaseModel):
    name: str
    dosage: str
    category: Optional[str] = "Suplemento"
    frequency: Optional[str] = "Diário"
    timing: Optional[str] = "Manhã"
    start_date: Optional[str] = None
    notes: Optional[str] = None
    is_custom_item: Optional[bool] = False
    save_to_catalog: Optional[bool] = True


class CatalogItemInput(BaseModel):
    name: str
    category: Optional[str] = "Suplemento"
    subcategory: Optional[str] = "Personalizado"
    default_dosage: Optional[str] = None
    common_dosages: Optional[List[str]] = None
    default_frequency: Optional[str] = "Diário"
    default_timing: Optional[str] = "Manhã"
    default_notes: Optional[str] = None

class SupplementUpdateInput(BaseModel):
    supplement_id: int
    name: Optional[str] = None
    dosage: Optional[str] = None
    category: Optional[str] = None
    frequency: Optional[str] = None
    timing: Optional[str] = None
    notes: Optional[str] = None

class ToggleLogInput(BaseModel):
    supplement_id: int
    date_ref: date | None = None

class PauseSupplementInput(BaseModel):
    resume_on: date | None = None

class DeleteSupplementInput(BaseModel):
    supplement_id: int

@router.get("", response_model=List[Dict[str, Any]])
def get_supplements(date_ref: date | None = None):
    db_path = get_db_path()
    try:
        repo = LongevityRepository(db_path)
        if date_ref is not None:
            return repo.get_routine_supplements(date_ref.isoformat())
        return repo.get_supplements(only_active=True)
    except FileNotFoundError:
        return []

def _routine_today(repo: LongevityRepository) -> date:
    profile = repo.get_user_profile()
    return datetime.now(get_user_timezone(profile.get("timezone"))).date()

def _set_pause(
    supplement_id: int, *, pause: bool, resume_on: date | None = None,
) -> dict[str, str]:
    repo = LongevityRepository(get_db_path())
    try:
        repo.set_routine_pause(supplement_id, _routine_today(repo), pause=pause, resume_on=resume_on)
    except (FileNotFoundError, LookupError):
        raise HTTPException(status_code=404, detail="Item da rotina não encontrado.") from None
    except RoutinePauseConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"status": "ok"}

@router.post("/{supplement_id}/pause")
def pause_supplement(supplement_id: int, input_data: PauseSupplementInput):
    return _set_pause(supplement_id, pause=True, resume_on=input_data.resume_on)

@router.post("/{supplement_id}/resume")
def resume_supplement(supplement_id: int):
    return _set_pause(supplement_id, pause=False)

@router.post("")
def add_supplement(input_data: SupplementInput):
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    data = input_data.model_dump()
    is_custom_item = bool(data.pop("is_custom_item", False))
    save_to_catalog = bool(data.pop("save_to_catalog", True))
    if not data.get("start_date"):
        data["start_date"] = date.today().isoformat()
    supp_id = repo.add_supplement(data)
    catalog_item_id: Optional[int] = None
    if is_custom_item and save_to_catalog and str(data.get("name") or "").strip():
        catalog_item_id = repo.upsert_custom_supplement_catalog_item(
            {
                "name": data["name"],
                "category": data.get("category") or "Suplemento",
                "subcategory": "Personalizado",
                "default_dosage": data.get("dosage"),
                "common_dosages": [data["dosage"]] if data.get("dosage") else [],
                "default_frequency": data.get("frequency") or "Diário",
                "default_timing": data.get("timing") or "Manhã",
                "default_notes": data.get("notes"),
            }
        )
    return {
        "status": "ok",
        "id": supp_id,
        "catalog_item_id": catalog_item_id,
        "message": "Suplemento cadastrado com sucesso",
    }

def _update_supplement_impl(input_data: SupplementUpdateInput):
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    data = input_data.model_dump(exclude_unset=True)
    supp_id = data.pop("supplement_id")
    repo.update_supplement(supp_id, data)
    return {"status": "ok", "message": "Suplemento/Hormônio atualizado com sucesso"}


@router.post("/update", operation_id="update_supplement_post")
def update_supplement_post(input_data: SupplementUpdateInput):
    return _update_supplement_impl(input_data)


@router.put("/update", operation_id="update_supplement_put")
def update_supplement_put(input_data: SupplementUpdateInput):
    return _update_supplement_impl(input_data)

@router.get("/audit-logs", response_model=List[Dict[str, Any]])
def get_audit_logs(limit: int = 50):
    db_path = get_db_path()
    try:
        repo = LongevityRepository(db_path)
        return repo.get_supplement_audit_logs(limit=limit)
    except FileNotFoundError:
        return []

@router.get("/catalog", response_model=List[Dict[str, Any]])
def get_supplement_catalog():
    db_path = get_db_path()
    try:
        repo = LongevityRepository(db_path)
        return repo.get_custom_supplement_catalog()
    except FileNotFoundError:
        return []

@router.post("/catalog")
def upsert_supplement_catalog_item(input_data: CatalogItemInput):
    if not input_data.name.strip():
        raise HTTPException(status_code=400, detail="Nome do item é obrigatório.")
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    item_id = repo.upsert_custom_supplement_catalog_item(input_data.model_dump())
    return {"status": "ok", "id": item_id, "message": "Item salvo no catálogo com sucesso"}

@router.delete("/catalog/{item_id}")
def delete_supplement_catalog_item(item_id: int):
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    deleted = repo.delete_custom_supplement_catalog_item(item_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Item personalizado não encontrado no catálogo.")
    return {"status": "ok", "message": "Item removido do catálogo com sucesso"}

@router.get("/logs/{date_str}", response_model=List[int])
def get_logs_for_date(date_str: str):
    db_path = get_db_path()
    try:
        repo = LongevityRepository(db_path)
        return repo.get_supplement_logs_for_date(date_str)
    except FileNotFoundError:
        return []

@router.post("/toggle")
def toggle_supplement_log(input_data: ToggleLogInput):
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    target_date = (input_data.date_ref or _routine_today(repo)).isoformat()
    try:
        repo.toggle_supplement_log(input_data.supplement_id, target_date)
    except RoutinePauseConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"status": "ok", "message": "Status do suplemento alterado"}

@router.post("/analyze-ai")
def analyze_supplements_ai(payload: Optional[AnalyzeSupplementsInput] = None):
    return analyze_supplements(payload=payload)

@router.delete("/{supplement_id}")
def delete_supplement(supplement_id: int):
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    repo.delete_supplement(supplement_id)
    return {"status": "ok", "message": "Suplemento removido com sucesso"}

@router.post("/delete")
def delete_supplement_post(input_data: DeleteSupplementInput):
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    repo.delete_supplement(input_data.supplement_id)
    return {"status": "ok", "message": "Suplemento removido com sucesso"}
