"""Serviços MCP para avaliações físicas, composição corporal e fotos/trípticos."""

from __future__ import annotations

from datetime import timedelta
import io
from typing import Any

from PIL import Image as PILImage
from PIL import ImageOps

from longevidade.assessments.service import PhysicalAssessmentService
from longevidade.mcp.config import McpRuntimeConfig, get_repository
from longevidade.mcp.formatting import McpDomainError, parse_iso_date, sanitize_json_value
from longevidade.metrics.dashboard_service import profile_local_date


def _service(config: McpRuntimeConfig) -> PhysicalAssessmentService:
    repo = get_repository(config)
    return PhysicalAssessmentService(repo, config.data_dir)


def get_physical_assessments(
    config: McpRuntimeConfig,
    *,
    assessment_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
    start_date: str | None = None,
    end_date: str | None = None,
    scientific_report: bool = False,
    scientific_report_ids: list[str] | None = None,
    scientific_report_count: int = 3,
) -> dict[str, Any]:
    """Lista avaliações físicas, consulta uma avaliação por ID ou gera relatório científico."""
    if not 1 <= limit <= 200:
        raise McpDomainError("limit deve estar entre 1 e 200.")
    if offset < 0:
        raise McpDomainError("offset deve ser >= 0.")
    if not 2 <= scientific_report_count <= 4:
        raise McpDomainError("scientific_report_count deve estar entre 2 e 4.")
    resolved_start = parse_iso_date(start_date, "start_date").isoformat() if start_date else None
    resolved_end = parse_iso_date(end_date, "end_date").isoformat() if end_date else None

    if not config.db_path.is_file():
        return {"count": 0, "items": []}

    service = _service(config)
    if assessment_id:
        item = service.get_assessment(assessment_id.strip())
        if not item:
            raise McpDomainError(f"Avaliação física '{assessment_id}' não encontrada.")
        return sanitize_json_value({"assessment": item})

    if scientific_report:
        try:
            report = service.generate_scientific_report(
                assessment_ids=scientific_report_ids,
                count=scientific_report_count,
            )
        except ValueError as exc:
            raise McpDomainError(str(exc)) from exc
        return sanitize_json_value({"scientific_report": report})

    items = service.list_assessments(
        limit=limit,
        offset=offset,
        start_date=resolved_start,
        end_date=resolved_end,
    )
    return sanitize_json_value({
        "count": len(items),
        "items": items,
    })


def get_body_composition_timeline(
    config: McpRuntimeConfig,
    *,
    days: int | None = None,
) -> dict[str, Any]:
    """Retorna linha do tempo consolidada de composição corporal (avaliações + wearables)."""
    if days is not None and not 1 <= days <= 3650:
        raise McpDomainError("days deve estar entre 1 e 3650.")
    if not config.db_path.is_file():
        return {
            "target_weight_kg": None,
            "points": [],
            "summary": {
                "latest_weight_kg": None,
                "weight_delta": None,
                "latest_body_fat_pct": None,
                "body_fat_delta": None,
                "latest_lean_mass_kg": None,
                "lean_mass_delta": None,
                "total_points": 0,
                "assessment_count": 0,
            },
        }

    service = _service(config)
    repo = service.repo
    profile = repo.get_user_profile()
    local_today, _ = profile_local_date(profile)
    cutoff_date = (local_today - timedelta(days=days)).isoformat() if days else None

    daily_metrics = repo.get_daily_metrics(days=days or 3650)
    assessments = service.list_assessments(limit=500, offset=0, start_date=cutoff_date)
    target_weight_kg = profile.get("target_weight_kg")

    merged: dict[str, dict[str, Any]] = {}
    for m in daily_metrics:
        date_str = str(m.get("date_ref") or "")[:10]
        if not date_str or (cutoff_date and date_str < cutoff_date):
            continue
        w = m.get("weight_kg")
        bf = m.get("body_fat_pct")
        waist = m.get("waist_cm")
        if w is not None or bf is not None or waist is not None:
            merged[date_str] = {
                "date": date_str,
                "weight_kg": w,
                "body_fat_pct": bf,
                "source": m.get("source") or "Wearable",
                "is_physical_assessment": False,
                "assessment_id": None,
                "assessment_title": None,
                "photo_count": 0,
                "waist_cm": waist,
                "abdomen_cm": None,
                "hip_cm": None,
            }

    for ass in assessments:
        date_str = str(ass.get("assessment_date") or "")[:10]
        if not date_str or (cutoff_date and date_str < cutoff_date):
            continue
        existing = merged.get(date_str, {})
        w = ass.get("weight_kg") if ass.get("weight_kg") is not None else existing.get("weight_kg")
        bf = (
            ass.get("body_fat_percentage")
            if ass.get("body_fat_percentage") is not None
            else existing.get("body_fat_pct")
        )
        waist = ass.get("waist_cm") if ass.get("waist_cm") is not None else existing.get("waist_cm")
        merged[date_str] = {
            "date": date_str,
            "weight_kg": w,
            "body_fat_pct": bf,
            "source": "Avaliação Física",
            "is_physical_assessment": True,
            "assessment_id": ass.get("id"),
            "assessment_title": ass.get("title"),
            "photo_count": len(ass.get("photos", [])),
            "waist_cm": waist,
            "abdomen_cm": ass.get("abdomen_cm"),
            "hip_cm": ass.get("hip_cm"),
        }

    points: list[dict[str, Any]] = []
    for d in sorted(merged.keys()):
        pt = merged[d]
        w = pt.get("weight_kg")
        bf = pt.get("body_fat_pct")
        if w is not None and bf is not None and w > 0 and 0 <= bf <= 100:
            fat_mass = round(float(w) * (float(bf) / 100.0), 2)
            lean_mass = round(float(w) - fat_mass, 2)
            pt["fat_mass_kg"] = fat_mass
            pt["lean_mass_kg"] = lean_mass
        else:
            pt["fat_mass_kg"] = None
            pt["lean_mass_kg"] = None
        points.append(pt)

    summary: dict[str, Any] = {
        "latest_weight_kg": None,
        "weight_delta": None,
        "latest_body_fat_pct": None,
        "body_fat_delta": None,
        "latest_lean_mass_kg": None,
        "lean_mass_delta": None,
        "total_points": len(points),
        "assessment_count": sum(1 for p in points if p.get("is_physical_assessment")),
    }
    weights = [p["weight_kg"] for p in points if p.get("weight_kg") is not None]
    if weights:
        summary["latest_weight_kg"] = weights[-1]
        summary["weight_delta"] = round(weights[-1] - weights[0], 2)
    fats = [p["body_fat_pct"] for p in points if p.get("body_fat_pct") is not None]
    if fats:
        summary["latest_body_fat_pct"] = fats[-1]
        summary["body_fat_delta"] = round(fats[-1] - fats[0], 2)
    leans = [p["lean_mass_kg"] for p in points if p.get("lean_mass_kg") is not None]
    if leans:
        summary["latest_lean_mass_kg"] = leans[-1]
        summary["lean_mass_delta"] = round(leans[-1] - leans[0], 2)

    return sanitize_json_value({
        "target_weight_kg": target_weight_kg,
        "points": points,
        "summary": summary,
    })


def compare_physical_assessments(
    config: McpRuntimeConfig,
    *,
    previous_id: str,
    current_id: str,
) -> dict[str, Any]:
    """Compara duas avaliações físicas por ID (deltas antropométricos e fotos pareadas)."""
    if not config.db_path.is_file():
        raise McpDomainError("Banco de dados do Longevidade Hub não encontrado.")
    service = _service(config)
    try:
        return sanitize_json_value(
            service.compare_assessments(previous_id.strip(), current_id.strip())
        )
    except ValueError as exc:
        raise McpDomainError(str(exc)) from exc


def _encode_bounded_image(raw_bytes: bytes, *, max_dimension: int) -> tuple[bytes, str, int, int]:
    """Redimensiona proporcionalmente se exceder max_dimension e retorna (bytes, mime, w, h)."""
    with PILImage.open(io.BytesIO(raw_bytes)) as img:
        transposed = ImageOps.exif_transpose(img)
        if max(transposed.width, transposed.height) > max_dimension:
            transposed.thumbnail((max_dimension, max_dimension), PILImage.Resampling.LANCZOS)
        has_alpha = transposed.mode in {"RGBA", "LA"} or (
            transposed.mode == "P" and "transparency" in transposed.info
        )
        out = io.BytesIO()
        if has_alpha:
            transposed.save(out, format="PNG", optimize=True)
            return out.getvalue(), "image/png", transposed.width, transposed.height
        rgb = transposed.convert("RGB") if transposed.mode != "RGB" else transposed
        rgb.save(out, format="JPEG", quality=88, optimize=True)
        return out.getvalue(), "image/jpeg", rgb.width, rgb.height


def load_assessment_photo(
    config: McpRuntimeConfig,
    *,
    assessment_id: str | None = None,
    photo_id: str | None = None,
    triptych_assessment_ids: list[str] | None = None,
    angle: str = "front",
    body_state: str = "relaxed",
    max_dimension: int = 1280,
) -> tuple[dict[str, Any], bytes, str]:
    """Carrega uma foto corporal ou gera tríptico comparativo de pose para ImageContent."""
    if not 256 <= max_dimension <= 4096:
        raise McpDomainError("max_dimension deve estar entre 256 e 4096 pixels.")
    if not config.db_path.is_file():
        raise McpDomainError("Banco de dados do Longevidade Hub não encontrado.")

    service = _service(config)

    if triptych_assessment_ids:
        clean_ids = [item.strip() for item in triptych_assessment_ids if item and item.strip()]
        if not 2 <= len(clean_ids) <= 4:
            raise McpDomainError("triptych_assessment_ids deve conter entre 2 e 4 IDs de avaliações.")
        try:
            jpeg_bytes, filename = service.render_pose_triptych_jpeg(
                assessment_ids=clean_ids,
                angle=angle,
                body_state=body_state,
            )
        except ValueError as exc:
            raise McpDomainError(str(exc)) from exc
        img_bytes, mime_type, width, height = _encode_bounded_image(
            jpeg_bytes, max_dimension=max_dimension
        )
        metadata = sanitize_json_value({
            "mode": "triptych",
            "assessment_ids": clean_ids,
            "angle": angle,
            "body_state": body_state,
            "filename": filename,
            "width": width,
            "height": height,
            "mime_type": mime_type,
        })
        return metadata, img_bytes, mime_type

    if not assessment_id or not photo_id:
        raise McpDomainError(
            "Informe assessment_id e photo_id (para foto única) ou triptych_assessment_ids (para tríptico)."
        )

    try:
        file_path = service.get_photo_file_path(assessment_id.strip(), photo_id.strip())
    except (ValueError, FileNotFoundError) as exc:
        raise McpDomainError(str(exc)) from exc

    photo_record = service.repo.get_physical_assessment_photo(photo_id.strip()) or {}
    raw_bytes = file_path.read_bytes()
    img_bytes, mime_type, width, height = _encode_bounded_image(
        raw_bytes, max_dimension=max_dimension
    )
    metadata = sanitize_json_value({
        "mode": "single_photo",
        "assessment_id": assessment_id.strip(),
        "photo_id": photo_id.strip(),
        "angle": photo_record.get("angle"),
        "body_state": photo_record.get("body_state"),
        "description": photo_record.get("description"),
        "width": width,
        "height": height,
        "mime_type": mime_type,
    })
    return metadata, img_bytes, mime_type
