"""
Serviço de domínio para gerenciamento de Avaliações Físicas e Fotografias Corporais.
Manipula arquivos locais, sanitização de EXIF, hash SHA-256 e manifesto de comparação.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
import uuid
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from longevidade.db.repository import LongevityRepository
from longevidade.db.workout_policy import WORKOUT_FILTER

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_MIME_TYPES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB
MAX_PHOTOS_PER_ASSESSMENT = 20

VALID_ANGLES = {"front", "back", "left_side", "right_side", "other"}
VALID_BODY_STATES = {"relaxed", "flexed", "unspecified"}


def _get_image_metadata(data: bytes, filename: str) -> Tuple[str, str, int, int]:
    """Valida o conteúdo binário da imagem e retorna (mime_type, ext, width, height)."""
    # 1. Tenta usar Pillow (PIL) se disponível para validação completa e sanitização EXIF
    try:
        from PIL import Image, ImageOps

        image = Image.open(io.BytesIO(data))
        image.verify()  # Verifica integridade

        # Re-abre para extrair tamanho e formato (verify desativa métodos da instância)
        image = Image.open(io.BytesIO(data))
        fmt = (image.format or "").lower()
        width, height = image.width, image.height

        try:
            transposed = ImageOps.exif_transpose(image)
            width, height = transposed.width, transposed.height
        except Exception:
            pass

        if fmt in ("jpeg", "jpg"):
            mime_type = "image/jpeg"
            ext = ".jpg"
        elif fmt == "png":
            mime_type = "image/png"
            ext = ".png"
        elif fmt == "webp":
            mime_type = "image/webp"
            ext = ".webp"
        else:
            raise ValueError(f"Formato de imagem não suportado: {fmt}")

        return mime_type, ext, width, height
    except (ValueError, Exception) as err:
        if isinstance(err, ValueError) and "Formato de imagem não suportado" in str(err):
            raise err
        pass  # Fallback para validação por magic bytes se PIL falhar

    # 2. Fallback por magic bytes se Pillow não conseguir identificar
    if data.startswith(b"\xff\xd8\xff"):
        mime_type = "image/jpeg"
        ext = ".jpg"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime_type = "image/png"
        ext = ".png"
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        mime_type = "image/webp"
        ext = ".webp"
    else:
        raise ValueError("Arquivo de imagem inválido ou formato não suportado")

    return mime_type, ext, 0, 0


def _strip_exif_if_possible(data: bytes, ext: str) -> bytes:
    """Remove metadados sensíveis de EXIF (GPS, dispositivo) preservando os pixels."""
    try:
        from PIL import Image, ImageOps

        image = Image.open(io.BytesIO(data))
        try:
            image = ImageOps.exif_transpose(image)
        except Exception:
            pass

        output = io.BytesIO()
        # Salva limpo sem salvar exif original
        save_format = "JPEG" if ext == ".jpg" else ext[1:].upper()
        if save_format == "JPG":
            save_format = "JPEG"

        image.save(output, format=save_format, quality=92 if save_format == "JPEG" else None)
        return output.getvalue()
    except Exception:
        return data  # Retorna bytes originais se não conseguir reprocessar


class PhysicalAssessmentService:
    def __init__(self, repo: LongevityRepository, base_data_dir: str | Path):
        self.repo = repo
        self.base_data_dir = Path(base_data_dir)
        self.storage_dir = self.base_data_dir / "physical_assessments"
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def _assessment_dir(self, assessment_id: str) -> Path:
        base_resolved = self.storage_dir.resolve()
        target = (self.storage_dir / assessment_id).resolve()
        # Proteção contra path traversal
        if not target.is_relative_to(base_resolved) or target == base_resolved:
            raise ValueError("Tentativa de navegação fora do diretório de armazenamento permitido (path traversal)")
        return target

    def create_assessment(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if not data.get("assessment_date"):
            raise ValueError("A data da avaliação é obrigatória (assessment_date)")

        # Validação do formato de data
        try:
            date.fromisoformat(str(data["assessment_date"])[:10])
        except ValueError:
            raise ValueError("Data da avaliação inválida (formato esperado YYYY-MM-DD)")

        return self.repo.create_physical_assessment(data)

    def get_assessment(self, assessment_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get_physical_assessment(assessment_id)

    def list_assessments(
        self,
        limit: int = 50,
        offset: int = 0,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        return self.repo.list_physical_assessments(
            limit=limit, offset=offset, start_date=start_date, end_date=end_date
        )

    def update_assessment(self, assessment_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if "assessment_date" in data and data["assessment_date"]:
            try:
                date.fromisoformat(str(data["assessment_date"])[:10])
            except ValueError:
                raise ValueError("Data da avaliação inválida (formato esperado YYYY-MM-DD)")

        return self.repo.update_physical_assessment(assessment_id, data)

    def delete_assessment(self, assessment_id: str) -> bool:
        assessment = self.repo.get_physical_assessment(assessment_id)
        if not assessment:
            return False

        # 1. Apaga registros no banco
        success = self.repo.delete_physical_assessment(assessment_id)

        # 2. Apaga arquivos físicos da pasta interna
        target_dir = self._assessment_dir(assessment_id)
        if target_dir.exists():
            shutil.rmtree(target_dir, ignore_errors=True)

        return success

    def save_photo(
        self,
        assessment_id: str,
        file_bytes: bytes,
        original_filename: str,
        angle: str = "other",
        body_state: str = "unspecified",
        description: Optional[str] = None,
        display_order: int = 0,
    ) -> Dict[str, Any]:
        assessment = self.repo.get_physical_assessment(assessment_id)
        if not assessment:
            raise ValueError(f"Avaliação física {assessment_id} não encontrada")

        if len(file_bytes) == 0:
            raise ValueError("Arquivo de imagem vazio")

        if len(file_bytes) > MAX_FILE_SIZE:
            raise ValueError(f"Tamanho do arquivo excede o limite máximo permitido de 15 MB ({len(file_bytes)} bytes)")

        existing_photos = self.repo.list_physical_assessment_photos(assessment_id)
        if len(existing_photos) >= MAX_PHOTOS_PER_ASSESSMENT:
            raise ValueError(f"Limite máximo de {MAX_PHOTOS_PER_ASSESSMENT} fotos por avaliação atingido")

        if angle not in VALID_ANGLES:
            angle = "other"
        if body_state not in VALID_BODY_STATES:
            body_state = "unspecified"

        # Validação de formato e dimensão
        mime_type, ext, width, height = _get_image_metadata(file_bytes, original_filename)

        # Sanitização de EXIF
        clean_bytes = _strip_exif_if_possible(file_bytes, ext)
        sha256 = hashlib.sha256(clean_bytes).hexdigest()

        photo_id = str(uuid.uuid4())
        stored_filename = f"{photo_id}{ext}"
        target_dir = self._assessment_dir(assessment_id)
        target_dir.mkdir(parents=True, exist_ok=True)

        file_path = target_dir / stored_filename
        relative_path = f"data/physical_assessments/{assessment_id}/{stored_filename}"

        # 1. Salva arquivo físico temporariamente
        temp_path = target_dir / f"tmp_{stored_filename}"
        try:
            temp_path.write_bytes(clean_bytes)
            # Move para caminho definitivo
            temp_path.replace(file_path)
        except Exception as exc:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)
            raise IOError(f"Falha ao gravar arquivo de imagem no disco: {exc}")

        # 2. Salva no banco de dados
        try:
            photo_data = {
                "id": photo_id,
                "assessment_id": assessment_id,
                "angle": angle,
                "body_state": body_state,
                "description": description,
                "original_filename": original_filename,
                "stored_filename": stored_filename,
                "relative_path": relative_path,
                "mime_type": mime_type,
                "file_size": len(clean_bytes),
                "sha256": sha256,
                "width": width,
                "height": height,
                "display_order": display_order,
            }
            record = self.repo.add_physical_assessment_photo(photo_data)
            return record
        except Exception as exc:
            # Em caso de falha no banco, limpa o arquivo para evitar órfão
            if file_path.exists():
                file_path.unlink(missing_ok=True)
            raise exc

    def get_photo_file_path(self, assessment_id: str, photo_id: str) -> Path:
        photo = self.repo.get_physical_assessment_photo(photo_id)
        if not photo or photo["assessment_id"] != assessment_id:
            raise ValueError("Foto não encontrada")

        target_dir = self._assessment_dir(assessment_id)
        file_path = (target_dir / photo["stored_filename"]).resolve()

        if not file_path.is_relative_to(self.storage_dir.resolve()):
            raise ValueError("Path traversal detectado no acesso à foto")

        if not file_path.is_file():
            raise FileNotFoundError(f"Arquivo físico da foto não existe no disco: {file_path}")

        return file_path

    def update_photo(self, photo_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if "angle" in data and data["angle"] not in VALID_ANGLES:
            data["angle"] = "other"
        if "body_state" in data and data["body_state"] not in VALID_BODY_STATES:
            data["body_state"] = "unspecified"
        return self.repo.update_physical_assessment_photo(photo_id, data)

    def delete_photo(self, assessment_id: str, photo_id: str) -> bool:
        photo = self.repo.get_physical_assessment_photo(photo_id)
        if not photo or photo["assessment_id"] != assessment_id:
            return False

        # Remove do banco
        deleted = self.repo.delete_physical_assessment_photo(photo_id)

        # Remove arquivo do disco
        try:
            target_dir = self._assessment_dir(assessment_id)
            file_path = target_dir / photo["stored_filename"]
            if file_path.exists():
                file_path.unlink(missing_ok=True)

            # Limpa diretório se ficou vazio
            if target_dir.exists() and not any(target_dir.iterdir()):
                target_dir.rmdir()
        except Exception:
            pass

        return deleted

    def compare_assessments(self, previous_id: str, current_id: str) -> Dict[str, Any]:
        prev = self.repo.get_physical_assessment(previous_id)
        curr = self.repo.get_physical_assessment(current_id)

        if not prev:
            raise ValueError(f"Avaliação física anterior {previous_id} não encontrada")
        if not curr:
            raise ValueError(f"Avaliação física atual {current_id} não encontrada")

        prev_date = date.fromisoformat(str(prev["assessment_date"])[:10])
        curr_date = date.fromisoformat(str(curr["assessment_date"])[:10])

        days_between = (curr_date - prev_date).days

        def _calc_delta(val_curr: Any, val_prev: Any) -> Optional[float]:
            if isinstance(val_curr, (int, float)) and isinstance(val_prev, (int, float)):
                return round(float(val_curr) - float(val_prev), 2)
            return None

        matched_photos: List[Dict[str, Any]] = []
        prev_photos_by_angle: Dict[str, list[dict]] = {}
        curr_photos_by_angle: Dict[str, list[dict]] = {}

        for p in prev.get("photos", []):
            prev_photos_by_angle.setdefault(p["angle"], []).append(p)
        for c in curr.get("photos", []):
            curr_photos_by_angle.setdefault(c["angle"], []).append(c)

        for angle in ("front", "back", "left_side", "right_side", "other"):
            prev_remaining = list(prev_photos_by_angle.get(angle, []))
            curr_remaining = list(curr_photos_by_angle.get(angle, []))

            angle_pairs: List[Dict[str, Any]] = []
            while prev_remaining or curr_remaining:
                if prev_remaining and curr_remaining:
                    p = prev_remaining[0]
                    p_state = p.get("body_state") or "unspecified"

                    exact_idx = next(
                        (
                            idx
                            for idx, c in enumerate(curr_remaining)
                            if (c.get("body_state") or "unspecified") == p_state
                        ),
                        None,
                    )
                    if exact_idx is not None:
                        c = curr_remaining.pop(exact_idx)
                        prev_remaining.pop(0)
                        angle_pairs.append((p, c))
                        continue

                    c0 = curr_remaining[0]
                    c0_state = c0.get("body_state") or "unspecified"
                    c0_has_match_in_prev = any(
                        (pr.get("body_state") or "unspecified") == c0_state
                        for pr in prev_remaining[1:]
                    )
                    if not c0_has_match_in_prev and (
                        p_state == "unspecified" or c0_state == "unspecified"
                    ):
                        prev_remaining.pop(0)
                        curr_remaining.pop(0)
                        angle_pairs.append((p, c0))
                    elif c0_has_match_in_prev:
                        prev_remaining.pop(0)
                        angle_pairs.append((p, None))
                    else:
                        curr_remaining.pop(0)
                        angle_pairs.append((None, c0))
                elif prev_remaining:
                    angle_pairs.append((prev_remaining.pop(0), None))
                else:
                    angle_pairs.append((None, curr_remaining.pop(0)))

            state_rank = {"relaxed": 0, "flexed": 1, "unspecified": 2}
            for p_photo, c_photo in angle_pairs:
                c_state = (c_photo or {}).get("body_state")
                p_state = (p_photo or {}).get("body_state")
                resolved_state = (
                    (c_state if c_state not in (None, "unspecified") else None)
                    or (p_state if p_state not in (None, "unspecified") else None)
                    or c_state
                    or p_state
                    or "unspecified"
                )
                matched_photos.append({
                    "angle": angle,
                    "body_state": resolved_state,
                    "previous_photo": p_photo,
                    "current_photo": c_photo,
                    "_rank": state_rank.get(resolved_state, 2),
                })

        # Mantém a ordem dos ângulos e ordena relaxado -> contraído dentro de cada ângulo
        angle_order = {"front": 0, "back": 1, "left_side": 2, "right_side": 3, "other": 4}
        matched_photos.sort(key=lambda item: (angle_order.get(item["angle"], 99), item["_rank"]))
        for item in matched_photos:
            item.pop("_rank", None)

        return {
            "previous_assessment": {
                "id": prev["id"],
                "assessment_date": prev["assessment_date"],
                "title": prev.get("title"),
                "weight_kg": prev.get("weight_kg"),
                "body_fat_percentage": prev.get("body_fat_percentage"),
                "waist_cm": prev.get("waist_cm"),
                "abdomen_cm": prev.get("abdomen_cm"),
                "hip_cm": prev.get("hip_cm"),
                "notes": prev.get("notes"),
            },
            "current_assessment": {
                "id": curr["id"],
                "assessment_date": curr["assessment_date"],
                "title": curr.get("title"),
                "weight_kg": curr.get("weight_kg"),
                "body_fat_percentage": curr.get("body_fat_percentage"),
                "waist_cm": curr.get("waist_cm"),
                "abdomen_cm": curr.get("abdomen_cm"),
                "hip_cm": curr.get("hip_cm"),
                "notes": curr.get("notes"),
            },
            "days_between": days_between,
            "deltas": {
                "weight_kg": _calc_delta(curr.get("weight_kg"), prev.get("weight_kg")),
                "body_fat_percentage": _calc_delta(curr.get("body_fat_percentage"), prev.get("body_fat_percentage")),
                "waist_cm": _calc_delta(curr.get("waist_cm"), prev.get("waist_cm")),
                "abdomen_cm": _calc_delta(curr.get("abdomen_cm"), prev.get("abdomen_cm")),
                "hip_cm": _calc_delta(curr.get("hip_cm"), prev.get("hip_cm")),
            },
            "matched_photos": matched_photos,
        }

    def export_photos_zip(self, assessment_id: str) -> Tuple[io.BytesIO, str]:
        assessment = self.repo.get_physical_assessment(assessment_id)
        if not assessment:
            raise ValueError(f"Avaliação física {assessment_id} não encontrada")

        photos = assessment.get("photos", [])
        if not photos:
            raise ValueError("Esta avaliação não possui fotos para download")

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_STORED) as zf:
            used_names: set[str] = set()
            files_added = 0
            for idx, photo in enumerate(photos, 1):
                try:
                    file_path = self.get_photo_file_path(assessment_id, photo["id"])
                    if not file_path.exists():
                        continue

                    angle = photo.get("angle") or "foto"
                    raw_orig_name = photo.get("original_filename") or photo.get("stored_filename", f"foto_{idx}.jpg")
                    orig_name = Path(str(raw_orig_name)).name or f"foto_{idx}.jpg"
                    base_name = f"{idx:02d}_{angle}_{orig_name}"

                    clean_name = base_name
                    counter = 1
                    while clean_name in used_names:
                        clean_name = f"{idx:02d}_{angle}_{counter}_{orig_name}"
                        counter += 1
                    used_names.add(clean_name)

                    zf.write(file_path, arcname=clean_name)
                    files_added += 1
                except Exception:
                    continue

        if files_added == 0:
            raise ValueError("Nenhum arquivo físico de foto foi encontrado para esta avaliação")

        zip_buffer.seek(0)
        date_str = str(assessment.get("assessment_date", "fotos"))[:10]
        filename = f"fotos_avaliacao_{date_str}.zip"
        return zip_buffer, filename

    def generate_scientific_report(
        self, assessment_ids: Optional[List[str]] = None, count: int = 3
    ) -> Dict[str, Any]:
        """Gera relatório técnico-científico comparando 2 a 4 avaliações físicas em ordem cronológica."""
        if assessment_ids:
            clean_ids = [aid.strip() for aid in assessment_ids if aid and aid.strip()]
            if len(clean_ids) < 2:
                raise ValueError("Selecione pelo menos 2 avaliações para gerar o relatório científico")
            selected: List[Dict[str, Any]] = []
            seen: set[str] = set()
            for aid in clean_ids[:4]:
                if aid in seen:
                    raise ValueError("Selecione avaliações distintas para o relatório científico")
                seen.add(aid)
                found = self.get_assessment(aid)
                if not found:
                    raise ValueError(f"Avaliação física {aid} não encontrada")
                selected.append(found)
        else:
            limit = max(2, min(int(count or 3), 4))
            recent = self.list_assessments(limit=limit)
            if len(recent) < 2:
                raise ValueError("São necessárias pelo menos 2 avaliações físicas para gerar o relatório científico")
            selected = recent

        ordered = sorted(
            selected,
            key=lambda a: (str(a.get("assessment_date") or "")[:10], str(a.get("created_at") or "")),
        )

        profile = self.repo.get_user_profile() if hasattr(self.repo, "get_user_profile") else {}
        raw_height = profile.get("height_cm") if isinstance(profile, dict) else None
        height_assumed = not (isinstance(raw_height, (int, float)) and raw_height > 0)
        effective_height_cm = float(raw_height) if not height_assumed else 170.0
        height_m = effective_height_cm / 100.0
        h2 = height_m * height_m

        target_weight_kg = (
            float(profile["target_weight_kg"])
            if isinstance(profile, dict) and isinstance(profile.get("target_weight_kg"), (int, float))
            else None
        )
        target_bf_pct = (
            float(profile["target_body_fat_pct"])
            if isinstance(profile, dict) and isinstance(profile.get("target_body_fat_pct"), (int, float))
            else 15.0
        )

        enriched_points: List[Dict[str, Any]] = []
        for ass in ordered:
            w = ass.get("weight_kg")
            bf = ass.get("body_fat_percentage")
            waist = ass.get("waist_cm")
            parsed = _parse_fitdays_notes(ass.get("notes"), w, bf)

            ffm = parsed.get("ffm_calc_kg")
            fm = parsed.get("fat_mass_kg")
            mm = parsed.get("muscle_mass_kg")
            smm = parsed.get("skeletal_muscle_kg")

            ffmi = round(ffm / h2, 2) if ffm is not None and h2 > 0 else None
            ffmi_norm = round(ffmi + 6.1 * (1.80 - height_m), 2) if ffmi is not None else None
            fmi = round(fm / h2, 2) if fm is not None and h2 > 0 else None
            mfr = round(mm / fm, 2) if mm is not None and fm and fm > 0 else None
            smm_to_fm = round(smm / fm, 2) if smm is not None and fm and fm > 0 else None
            whtr = round(float(waist) / effective_height_cm, 3) if isinstance(waist, (int, float)) and effective_height_cm > 0 else None

            metrics = {
                **parsed,
                "weight_kg": w,
                "body_fat_percentage": bf,
                "waist_cm": waist,
                "abdomen_cm": ass.get("abdomen_cm"),
                "hip_cm": ass.get("hip_cm"),
                "ffmi": ffmi,
                "ffmi_normalized": ffmi_norm,
                "fmi": fmi,
                "mfr": mfr,
                "smm_to_fm_ratio": smm_to_fm,
                "whtr": whtr,
            }
            enriched_points.append(
                {
                    "id": ass["id"],
                    "assessment_date": str(ass["assessment_date"])[:10],
                    "title": ass.get("title"),
                    "weight_kg": w,
                    "body_fat_percentage": bf,
                    "waist_cm": waist,
                    "abdomen_cm": ass.get("abdomen_cm"),
                    "hip_cm": ass.get("hip_cm"),
                    "notes": ass.get("notes"),
                    "metrics": metrics,
                    "photos": list(ass.get("photos", [])),
                }
            )

        step_deltas: List[Dict[str, Any]] = []
        for idx in range(len(enriched_points) - 1):
            p_prev = enriched_points[idx]
            p_curr = enriched_points[idx + 1]
            d_prev = date.fromisoformat(p_prev["assessment_date"])
            d_curr = date.fromisoformat(p_curr["assessment_date"])
            step_deltas.append(
                {
                    "from_id": p_prev["id"],
                    "to_id": p_curr["id"],
                    "from_date": p_prev["assessment_date"],
                    "to_date": p_curr["assessment_date"],
                    "deltas": _compute_assessment_deltas(
                        p_curr["metrics"], p_prev["metrics"], (d_curr - d_prev).days
                    ),
                }
            )

        first_pt = enriched_points[0]
        last_pt = enriched_points[-1]
        d_first = date.fromisoformat(first_pt["assessment_date"])
        d_last = date.fromisoformat(last_pt["assessment_date"])
        total_days = max(1, (d_last - d_first).days)
        total_deltas = _compute_assessment_deltas(last_pt["metrics"], first_pt["metrics"], total_days)

        delta_fm = total_deltas.get("fat_mass_kg")
        delta_ffm = total_deltas.get("ffm_calc_kg")
        fm_energy = round(delta_fm * 9440.0) if delta_fm is not None else None
        ffm_energy = round(delta_ffm * 1800.0) if delta_ffm is not None else None
        net_energy = (
            fm_energy + ffm_energy
            if fm_energy is not None and ffm_energy is not None
            else (fm_energy if fm_energy is not None else ffm_energy)
        )
        daily_net_kcal = round(net_energy / total_days) if net_energy is not None else None

        # Contexto macro desde a primeira avaliação cadastrada no histórico
        all_assessments = self.list_assessments(limit=200)
        macro_context: Optional[Dict[str, Any]] = None
        if all_assessments:
            oldest = min(
                all_assessments,
                key=lambda a: (str(a.get("assessment_date") or "")[:10], str(a.get("created_at") or "")),
            )
            old_parsed = _parse_fitdays_notes(
                oldest.get("notes"), oldest.get("weight_kg"), oldest.get("body_fat_percentage")
            )
            old_date_str = str(oldest["assessment_date"])[:10]
            macro_days = (d_last - date.fromisoformat(old_date_str)).days
            w_delta_macro = _calc_delta_val(last_pt["weight_kg"], oldest.get("weight_kg"))
            fm_delta_macro = _calc_delta_val(
                last_pt["metrics"].get("fat_mass_kg"), old_parsed.get("fat_mass_kg")
            )
            part_eff = (
                round((abs(fm_delta_macro) / abs(w_delta_macro)) * 100.0, 1)
                if w_delta_macro is not None
                and fm_delta_macro is not None
                and w_delta_macro < 0
                and fm_delta_macro < 0
                else None
            )
            macro_context = {
                "start_date": old_date_str,
                "end_date": last_pt["assessment_date"],
                "total_days": macro_days,
                "start_weight_kg": oldest.get("weight_kg"),
                "end_weight_kg": last_pt["weight_kg"],
                "weight_delta_kg": w_delta_macro,
                "start_bf_pct": oldest.get("body_fat_percentage"),
                "end_bf_pct": last_pt["body_fat_percentage"],
                "start_fat_mass_kg": old_parsed.get("fat_mass_kg"),
                "end_fat_mass_kg": last_pt["metrics"].get("fat_mass_kg"),
                "fat_mass_delta_kg": fm_delta_macro,
                "partition_efficiency_pct": part_eff,
            }

        step_intervals = []
        for idx in range(len(enriched_points) - 1):
            s_d = enriched_points[idx]["assessment_date"]
            e_d = enriched_points[idx + 1]["assessment_date"]
            act = _fetch_interval_activity(self.repo, s_d, e_d, inclusive_end=False)
            act["label"] = f"{s_d[8:10]}/{s_d[5:7]} – {e_d[8:10]}/{e_d[5:7]}"
            step_intervals.append(act)
        overall_activity = _fetch_interval_activity(
            self.repo, first_pt["assessment_date"], last_pt["assessment_date"], inclusive_end=True
        )

        # Diagnóstico de artefato hídrico na BIA em sub-intervalos
        hydration_artifact = False
        hydration_explanation: Optional[str] = None
        for step in step_deltas:
            sd = step["deltas"]
            bf_up = (sd.get("body_fat_percentage") or 0) > 0
            water_down = (sd.get("tbw_liters") is not None and sd["tbw_liters"] <= -0.3) or (
                sd.get("body_water_pct") is not None and sd["body_water_pct"] <= -0.3
            )
            dry_stable = sd.get("dry_lean_mass_kg") is None or abs(sd["dry_lean_mass_kg"]) <= 0.25
            waist_down = sd.get("waist_cm") is not None and sd["waist_cm"] < 0
            if bf_up and water_down and (dry_stable or waist_down):
                hydration_artifact = True
                to_br = f"{step['to_date'][8:10]}/{step['to_date'][5:7]}/{step['to_date'][:4]}"
                tbw_txt = f"{sd['tbw_liters']} L" if sd.get("tbw_liters") is not None else f"{sd.get('body_water_pct')}%"
                dry_txt = (
                    f"A massa magra seca (Proteína + Osso) variou apenas {sd['dry_lean_mass_kg']:+.2f} kg."
                    if sd.get("dry_lean_mass_kg") is not None
                    else "A estrutura muscular seca permaneceu preservada."
                )
                waist_txt = (
                    f" Mesmo assim, a cintura real reduziu {sd['waist_cm']} cm."
                    if waist_down
                    else ""
                )
                hydration_explanation = (
                    f"Em {to_br}, a queda hídrica de {tbw_txt} elevou a impedância (Z = R + jXc) e "
                    f"inflou o BF% aparente em +{sd['body_fat_percentage']} p.p. {dry_txt}{waist_txt}"
                )
                break

        # Veredito clínico consolidado
        if delta_fm is not None and delta_ffm is not None:
            if delta_fm < -0.15 and delta_ffm > 0.15:
                v_status = "recomposition"
                v_headline = "Melhora Clara — Recomposição Corporal Positiva"
            elif delta_fm < -0.15 and delta_ffm >= -0.3:
                v_status = "improved"
                v_headline = "Melhora Consistente — Redução de Adiposidade"
            elif delta_ffm > 0.25 and abs(delta_fm) <= 0.25:
                v_status = "improved"
                v_headline = "Melhora Estrutural — Ganho de Massa Livre de Gordura"
            elif delta_fm > 0.25 and (total_deltas.get("tbw_liters") or 0) <= -0.3:
                v_status = "hydration_noise"
                v_headline = "Oscilação Influenciada por Hidratação na BIA"
            elif delta_fm > 0.25:
                v_status = "regressed"
                v_headline = "Alerta de Tendência — Aumento de Massa Gorda"
            else:
                v_status = "stable"
                v_headline = "Estabilidade Biométrica no Período"

            smm_d = total_deltas.get("skeletal_muscle_kg")
            smm_txt = f" e {smm_d:+.2f} kg de massa muscular esquelética" if smm_d is not None else ""
            waist_d = total_deltas.get("waist_cm")
            waist_sum = f" Cintura: {waist_d:+.1f} cm." if waist_d is not None else ""
            v_summary = (
                f"Entre {first_pt['assessment_date']} e {last_pt['assessment_date']} ({total_days} dias), "
                f"a massa gorda variou {delta_fm:+.2f} kg com variação de {delta_ffm:+.2f} kg na massa livre de gordura{smm_txt}."
                f"{waist_sum}"
            )
        else:
            v_status = "stable"
            v_headline = "Comparativo Multi-Período Disponível"
            v_summary = "Adicione peso e percentual de gordura às avaliações selecionadas para habilitar o diagnóstico de particionamento."

        # Projeção matemática para meta
        last_ffm = last_pt["metrics"].get("ffm_calc_kg")
        last_fm = last_pt["metrics"].get("fat_mass_kg")
        last_w = last_pt.get("weight_kg")
        w_at_target_bf = (
            round(last_ffm / (1.0 - target_bf_pct / 100.0), 2)
            if last_ffm is not None and 0 < target_bf_pct < 100
            else None
        )
        fat_to_lose = (
            round(last_w - w_at_target_bf, 2)
            if last_w is not None and w_at_target_bf is not None
            else None
        )
        ffm_at_target_w = (
            round(target_weight_kg * (1.0 - target_bf_pct / 100.0), 2)
            if target_weight_kg is not None
            else None
        )
        ffm_to_gain = (
            round(ffm_at_target_w - last_ffm, 2)
            if ffm_at_target_w is not None and last_ffm is not None
            else None
        )

        # Agrupamento por pose para Trípticos
        pose_triptychs: List[Dict[str, Any]] = []
        for angle, body_state, pose_title, anatomical_focus in _POSE_SPECIFICATIONS:
            slots = []
            has_any_photo = False
            for pt in enriched_points:
                matched = next(
                    (
                        p
                        for p in pt["photos"]
                        if p.get("angle") == angle
                        and (p.get("body_state") or "unspecified") == body_state
                    ),
                    None,
                )
                if matched:
                    has_any_photo = True
                slots.append(
                    {
                        "assessment_id": pt["id"],
                        "assessment_date": pt["assessment_date"],
                        "title": pt.get("title"),
                        "photo": matched,
                    }
                )
            if has_any_photo:
                pose_triptychs.append(
                    {
                        "angle": angle,
                        "body_state": body_state,
                        "title": pose_title,
                        "anatomical_focus": anatomical_focus,
                        "technical_observation": _build_pose_observation(
                            angle, body_state, total_deltas, last_pt["metrics"]
                        ),
                        "slots": slots,
                    }
                )

        return {
            "athlete": {
                "height_cm": effective_height_cm,
                "profile_height_cm": raw_height,
                "height_assumed": height_assumed,
                "chronological_age": profile.get("chronological_age") if isinstance(profile, dict) else None,
                "target_weight_kg": target_weight_kg,
                "target_body_fat_pct": target_bf_pct,
            },
            "assessments": enriched_points,
            "step_deltas": step_deltas,
            "total_deltas": total_deltas,
            "thermodynamics": {
                "days": total_days,
                "fm_energy_kcal": fm_energy,
                "ffm_energy_kcal": ffm_energy,
                "net_energy_kcal": net_energy,
                "daily_net_kcal": daily_net_kcal,
            },
            "macro_context": macro_context,
            "intervals_context": {
                "steps": step_intervals,
                "overall": overall_activity,
            },
            "verdict": {
                "status": v_status,
                "headline": v_headline,
                "summary": v_summary,
                "hydration_artifact_detected": hydration_artifact,
                "hydration_explanation": hydration_explanation,
            },
            "goal_projection": {
                "target_body_fat_pct": target_bf_pct,
                "target_weight_kg": target_weight_kg,
                "current_ffm_kg": last_ffm,
                "current_fat_mass_kg": last_fm,
                "weight_at_target_bf_keeping_ffm": w_at_target_bf,
                "fat_to_lose_keeping_ffm": fat_to_lose,
                "ffm_needed_at_target_weight": ffm_at_target_w,
                "ffm_to_gain_for_target_weight": ffm_to_gain,
            },
            "pose_triptychs": pose_triptychs,
        }

    def render_pose_triptych_jpeg(
        self, assessment_ids: List[str], angle: str, body_state: str
    ) -> Tuple[bytes, str]:
        """Renderiza painel comparativo lado a lado em JPEG de alta resolução com HUD biométrico."""
        from PIL import Image, ImageDraw

        report = self.generate_scientific_report(assessment_ids=assessment_ids)
        points = report["assessments"]
        pose_item = next(
            (
                item
                for item in report["pose_triptychs"]
                if item["angle"] == angle and item["body_state"] == body_state
            ),
            None,
        )

        pose_title = pose_item["title"] if pose_item else f"{angle} ({body_state})"
        pose_focus = pose_item["anatomical_focus"] if pose_item else ""

        col_w = 560
        photo_h = 980
        header_h = 84
        footer_h = 112
        col_gap = 16
        outer_pad = 24
        top_banner_h = 74

        n_cols = len(points)
        total_w = outer_pad * 2 + col_w * n_cols + col_gap * max(0, n_cols - 1)
        col_h = header_h + photo_h + footer_h
        total_h = outer_pad * 2 + top_banner_h + col_h

        bg_color = (11, 15, 25)
        card_bg = (17, 24, 39)
        border_color = (38, 49, 71)
        text_primary = (241, 245, 249)
        text_muted = (148, 163, 184)
        accents = [(56, 189, 248), (251, 191, 36), (52, 211, 153), (167, 139, 250)]

        canvas = Image.new("RGB", (total_w, total_h), bg_color)
        draw = ImageDraw.Draw(canvas)

        f_banner = _load_pil_font("segoeuib.ttf", 25)
        f_sub = _load_pil_font("segoeui.ttf", 16)
        f_date = _load_pil_font("segoeuib.ttf", 23)
        f_tag = _load_pil_font("segoeuib.ttf", 13)
        f_hud_lbl = _load_pil_font("segoeui.ttf", 14)
        f_hud_val = _load_pil_font("consolab.ttf", 16)
        f_hud_sm = _load_pil_font("segoeui.ttf", 14)
        f_ph_lg = _load_pil_font("segoeuib.ttf", 22)
        f_ph_sm = _load_pil_font("segoeui.ttf", 16)

        dates_chain = " -> ".join(
            f"{pt['assessment_date'][8:10]}/{pt['assessment_date'][5:7]}/{pt['assessment_date'][:4]}"
            for pt in points
        )
        draw.text((outer_pad, outer_pad), f"COMPARATIVO VISUAL  •  {pose_title.upper()}", font=f_banner, fill=text_primary)
        draw.text((outer_pad, outer_pad + 34), f"{pose_focus} ({dates_chain})", font=f_sub, fill=text_muted)

        y_col = outer_pad + top_banner_h
        for idx, pt in enumerate(points):
            x_col = outer_pad + idx * (col_w + col_gap)
            accent = accents[idx] if idx < len(accents) else accents[-1]
            if idx == n_cols - 1:
                accent = accents[2]

            draw.rounded_rectangle(
                (x_col, y_col, x_col + col_w, y_col + col_h),
                radius=12,
                fill=card_bg,
                outline=border_color,
                width=2,
            )
            draw.rectangle((x_col + 2, y_col + 2, x_col + col_w - 2, y_col + 7), fill=accent)

            tag_txt = f"AVALIAÇÃO {idx + 1}" + ("  •  BASELINE" if idx == 0 else ("  •  ATUAL" if idx == n_cols - 1 else ""))
            date_br = f"{pt['assessment_date'][8:10]}/{pt['assessment_date'][5:7]}/{pt['assessment_date'][:4]}"
            draw.text((x_col + 16, y_col + 16), tag_txt, font=f_tag, fill=accent)
            draw.text((x_col + 16, y_col + 36), date_br, font=f_date, fill=text_primary)

            y_photo = y_col + header_h
            slot_photo = pose_item["slots"][idx]["photo"] if pose_item and idx < len(pose_item["slots"]) else None
            photo_img = None
            if slot_photo:
                try:
                    file_path = self.get_photo_file_path(pt["id"], slot_photo["id"])
                    photo_img = _crop_and_fit_triptych_photo(file_path, angle, body_state, col_w, photo_h)
                except Exception:
                    photo_img = None

            if photo_img is None:
                photo_img = Image.new("RGB", (col_w, photo_h), (15, 22, 36))
                pdraw = ImageDraw.Draw(photo_img)
                pdraw.rectangle((48, 220, col_w - 48, photo_h - 220), outline=(51, 65, 85), width=2)
                for txt, fnt, col, y_off in (
                    ("POSE NÃO CAPTURADA", f_ph_lg, text_primary, photo_h // 2 - 36),
                    (f"Avaliação de {date_br}", f_ph_sm, accent, photo_h // 2 + 4),
                ):
                    bbox = pdraw.textbbox((0, 0), txt, font=fnt)
                    tw = bbox[2] - bbox[0]
                    pdraw.text(((col_w - tw) // 2, y_off), txt, font=fnt, fill=col)

            canvas.paste(photo_img, (x_col, y_photo))

            y_foot = y_photo + photo_h
            draw.line((x_col + 12, y_foot, x_col + col_w - 12, y_foot), fill=border_color, width=1)

            m = pt["metrics"]
            w_txt = f"{m['weight_kg']} kg" if m.get("weight_kg") is not None else "—"
            bf_txt = f"{m['body_fat_percentage']}%" if m.get("body_fat_percentage") is not None else "—"
            fm_txt = f"{m['fat_mass_kg']} kg" if m.get("fat_mass_kg") is not None else "—"
            mm_txt = f"{m['muscle_mass_kg']} kg" if m.get("muscle_mass_kg") is not None else (
                f"{m['ffm_calc_kg']} kg" if m.get("ffm_calc_kg") is not None else "—"
            )
            ffmi_txt = f"{m['ffmi']}" if m.get("ffmi") is not None else "—"
            extra_parts = []
            if m.get("waist_cm") is not None:
                extra_parts.append(f"Cintura: {m['waist_cm']} cm")
            if m.get("body_water_pct") is not None:
                extra_parts.append(f"Água: {m['body_water_pct']}%")
            if m.get("mfr") is not None:
                extra_parts.append(f"MFR: {m['mfr']}")
            extra_txt = f"FFMI: {ffmi_txt}" + (f"  •  {' | '.join(extra_parts[:2])}" if extra_parts else "")

            draw.text((x_col + 16, y_foot + 10), "Peso:", font=f_hud_lbl, fill=text_muted)
            draw.text((x_col + 62, y_foot + 8), w_txt, font=f_hud_val, fill=text_primary)
            draw.text((x_col + 290, y_foot + 10), "BF%:", font=f_hud_lbl, fill=text_muted)
            draw.text((x_col + 330, y_foot + 8), bf_txt, font=f_hud_val, fill=accent)

            draw.text((x_col + 16, y_foot + 40), "Gordura:", font=f_hud_lbl, fill=text_muted)
            draw.text((x_col + 82, y_foot + 38), fm_txt, font=f_hud_val, fill=text_primary)
            draw.text((x_col + 290, y_foot + 40), "MM:", font=f_hud_lbl, fill=text_muted)
            draw.text((x_col + 330, y_foot + 38), mm_txt, font=f_hud_val, fill=text_primary)

            draw.text((x_col + 16, y_foot + 72), extra_txt, font=f_hud_sm, fill=text_muted)

        buf = io.BytesIO()
        canvas.save(buf, format="JPEG", quality=90, optimize=True)
        filename = f"triptych_{angle}_{body_state}_{points[0]['assessment_date']}_{points[-1]['assessment_date']}.jpg"
        return buf.getvalue(), filename


_FITDAYS_PATTERNS: Tuple[Tuple[str, str, bool], ...] = (
    ("bmi", r"IMC:\s*([\d.,]+)", False),
    ("muscle_rate_pct", r"Taxa Muscular:\s*([\d.,]+)\s*%", False),
    ("ffm_kg", r"Massa Livre de Gordura:\s*([\d.,]+)\s*kg", False),
    ("subcutaneous_fat_pct", r"Gordura Subcut[aâ]nea:\s*([\d.,]+)\s*%", False),
    ("visceral_fat", r"Gordura Visceral:\s*([\d.,]+)", False),
    ("body_water_pct", r"[ÁA]gua Corporal:\s*([\d.,]+)\s*%", False),
    ("skeletal_muscle_pct", r"Massa Musc\.\s*Esquel[eé]tica:\s*([\d.,]+)\s*%", False),
    ("muscle_mass_kg", r"(?:^|\n)\s*-\s*Massa Muscular:\s*([\d.,]+)\s*kg", False),
    ("bone_mass_kg", r"Massa [ÓO]ssea:\s*([\d.,]+)\s*kg", False),
    ("protein_pct", r"Prote[íi]na:\s*([\d.,]+)\s*%", False),
    ("bmr_kcal", r"TMB:\s*([\d.,]+)\s*kcal", False),
    ("metabolic_age", r"Idade Metab[óo]lica:\s*(\d+)", True),
)

_SEGMENTAL_LABELS: Tuple[Tuple[str, str], ...] = (
    ("left_arm", r"Bra[çc]o E"),
    ("right_arm", r"Bra[çc]o D"),
    ("trunk", r"Tronco"),
    ("left_leg", r"Perna E"),
    ("right_leg", r"Perna D"),
)

_POSE_SPECIFICATIONS: Tuple[Tuple[str, str, str, str], ...] = (
    (
        "front",
        "relaxed",
        "Frente - Relaxado",
        "Contorno abdominal, linha alba supra-umbilical, preenchimento peitoral e vasto lateral.",
    ),
    (
        "front",
        "flexed",
        "Frente - Contraído (Duplo Bíceps)",
        "Abertura de grande dorsal (V-taper), separação deltopeitoral, pico de bíceps e abdômen superior.",
    ),
    (
        "back",
        "flexed",
        "Costas - Contraído (Duplo Bíceps)",
        "Densidade de trapézio médio/inferior, redondo maior, deltoide posterior e dobra lombar.",
    ),
    (
        "left_side",
        "relaxed",
        "Perfil Esquerdo - Relaxado",
        "Projeção abdominal anterior em relação à linha tangente do peitoral e alinhamento postural.",
    ),
    (
        "right_side",
        "relaxed",
        "Perfil Direito - Relaxado",
        "Simetria sagital da parede abdominal, região glútea e curvatura toracolombar.",
    ),
    (
        "back",
        "relaxed",
        "Costas - Relaxado",
        "Flancos posteriores acima da crista ilíaca, contorno escapular e simetria paravertebral.",
    ),
    (
        "other",
        "unspecified",
        "Relatório Bioimpedância Fitdays",
        "Captura original do aplicativo com tabela biométrica e análise segmentar (Limb Dados).",
    ),
)


def _to_float(raw: Optional[str]) -> Optional[float]:
    if not raw:
        return None
    try:
        return float(raw.strip().replace(",", "."))
    except ValueError:
        return None


def _calc_delta_val(
    curr: Optional[float], prev: Optional[float], digits: int = 2
) -> Optional[float]:
    if isinstance(curr, (int, float)) and isinstance(prev, (int, float)):
        return round(float(curr) - float(prev), digits)
    return None


def _parse_fitdays_notes(
    notes: Optional[str], weight_kg: Optional[float], bf_pct: Optional[float]
) -> Dict[str, Any]:
    """Extrai indicadores Fitdays do campo `notes` e calcula compartimentos corporais derivados."""
    parsed: Dict[str, Any] = {
        "bmi": None,
        "muscle_rate_pct": None,
        "ffm_kg": None,
        "subcutaneous_fat_pct": None,
        "visceral_fat": None,
        "body_water_pct": None,
        "skeletal_muscle_pct": None,
        "muscle_mass_kg": None,
        "bone_mass_kg": None,
        "protein_pct": None,
        "bmr_kcal": None,
        "metabolic_age": None,
        "fat_mass_kg": None,
        "ffm_calc_kg": None,
        "tbw_liters": None,
        "skeletal_muscle_kg": None,
        "protein_kg": None,
        "dry_lean_mass_kg": None,
        "ffm_hydration_pct": None,
        "segmental": {},
    }

    text = notes or ""
    if text:
        for key, pattern, is_int in _FITDAYS_PATTERNS:
            m = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
            if m:
                val = _to_float(m.group(1))
                if val is not None:
                    parsed[key] = int(round(val)) if is_int else round(val, 2)

        segmental: Dict[str, Dict[str, Optional[float]]] = {}
        for seg_key, label_rx in _SEGMENTAL_LABELS:
            seg_rx = (
                rf"{label_rx}:\s*Gordura\s*([\d.,]+)\s*%\s*\|\s*M\.\s*Muscular\s*([\d.,]+)\s*kg"
            )
            m = re.search(seg_rx, text, flags=re.IGNORECASE)
            if m:
                segmental[seg_key] = {
                    "fat_pct": _to_float(m.group(1)),
                    "muscle_kg": _to_float(m.group(2)),
                }
        parsed["segmental"] = segmental

    w = float(weight_kg) if isinstance(weight_kg, (int, float)) and weight_kg > 0 else None
    bf = (
        float(bf_pct)
        if isinstance(bf_pct, (int, float)) and 0 <= bf_pct <= 100
        else None
    )

    if w is not None and bf is not None:
        fat_mass = round(w * (bf / 100.0), 2)
        ffm_calc = round(w - fat_mass, 2)
        parsed["fat_mass_kg"] = fat_mass
        parsed["ffm_calc_kg"] = ffm_calc
    elif parsed["ffm_kg"] is not None:
        parsed["ffm_calc_kg"] = parsed["ffm_kg"]

    if w is not None and parsed["body_water_pct"] is not None:
        parsed["tbw_liters"] = round(w * (parsed["body_water_pct"] / 100.0), 2)

    if w is not None and parsed["skeletal_muscle_pct"] is not None:
        parsed["skeletal_muscle_kg"] = round(
            w * (parsed["skeletal_muscle_pct"] / 100.0), 2
        )

    if w is not None and parsed["protein_pct"] is not None:
        parsed["protein_kg"] = round(w * (parsed["protein_pct"] / 100.0), 2)

    if parsed["protein_kg"] is not None and parsed["bone_mass_kg"] is not None:
        parsed["dry_lean_mass_kg"] = round(
            parsed["protein_kg"] + parsed["bone_mass_kg"], 2
        )

    ffm_ref = parsed["ffm_calc_kg"] or parsed["ffm_kg"]
    if parsed["tbw_liters"] is not None and ffm_ref and ffm_ref > 0:
        parsed["ffm_hydration_pct"] = round((parsed["tbw_liters"] / ffm_ref) * 100.0, 2)

    return parsed


def _compute_assessment_deltas(curr_m: Dict[str, Any], prev_m: Dict[str, Any], days: int) -> Dict[str, Any]:
    fields = (
        ("weight_kg", 2),
        ("body_fat_percentage", 2),
        ("fat_mass_kg", 2),
        ("ffm_calc_kg", 2),
        ("muscle_mass_kg", 2),
        ("skeletal_muscle_kg", 2),
        ("skeletal_muscle_pct", 2),
        ("tbw_liters", 2),
        ("body_water_pct", 2),
        ("dry_lean_mass_kg", 2),
        ("ffm_hydration_pct", 2),
        ("ffmi", 2),
        ("ffmi_normalized", 2),
        ("fmi", 2),
        ("mfr", 2),
        ("waist_cm", 2),
        ("whtr", 3),
        ("bmr_kcal", 0),
        ("subcutaneous_fat_pct", 2),
    )
    res: Dict[str, Any] = {"days_between": days}
    for key, digits in fields:
        delta = _calc_delta_val(curr_m.get(key), prev_m.get(key), digits=digits)
        res[key] = int(delta) if digits == 0 and delta is not None else delta
    return res


def _build_pose_observation(
    angle: str, body_state: str, total_deltas: Dict[str, Any], latest_metrics: Dict[str, Any]
) -> str:
    waist_d = total_deltas.get("waist_cm")
    fm_d = total_deltas.get("fat_mass_kg")
    mm_d = total_deltas.get("muscle_mass_kg")
    smm_pct = latest_metrics.get("skeletal_muscle_pct")

    if angle == "front" and body_state == "relaxed":
        parts = ["Avalia contorno lateral da cintura, definição supra-umbilical e proporção tronco-quadríceps."]
        if waist_d is not None and waist_d < 0:
            parts.append(f"Redução registrada de {waist_d} cm na cintura.")
        if fm_d is not None and fm_d < 0:
            parts.append(f"Massa gorda variou {fm_d} kg no período.")
        return " ".join(parts)
    if angle == "front" and body_state == "flexed":
        parts = ["Observa largura dorsal (V-taper), separação deltopeitoral e simetria bilateral de bíceps."]
        if mm_d is not None and mm_d > 0:
            parts.append(f"Massa muscular total avançou +{mm_d} kg.")
        return " ".join(parts)
    if angle == "back" and body_state == "flexed":
        parts = ["Destaca densidade de trapézio médio/inferior, redondo maior e redução de dobra lombar posterior."]
        if smm_pct is not None:
            parts.append(f"Massa muscular esquelética atual em {smm_pct}%.")
        return " ".join(parts)
    if angle in ("left_side", "right_side"):
        parts = ["Compara projeção abdominal anterior frente à linha tangente peitoral e postura toracolombar."]
        if waist_d is not None and waist_d < 0:
            parts.append(f"Compatível com recuo de {abs(waist_d)} cm na circunferência da cintura.")
        return " ".join(parts)
    if angle == "back" and body_state == "relaxed":
        return "Permite acompanhar atenuação de flancos supra-ilíacos posteriores e alinhamento escapular em repouso."
    return "Registro completo dos indicadores da bioimpedância Fitdays e distribuição segmentar de massa muscular/gorda."


def _load_pil_font(filename: str, size: int):
    from PIL import ImageFont

    candidates = [
        Path(r"C:\Windows\Fonts") / filename,
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
    ]
    for cand in candidates:
        if cand.is_file():
            try:
                return ImageFont.truetype(str(cand), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _crop_and_fit_triptych_photo(img_path: Path, angle: str, body_state: str, col_w: int, photo_h: int):
    from PIL import Image, ImageOps

    card_bg = (17, 24, 39)
    with Image.open(img_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        w, h = im.size
        if body_state == "flexed":
            box = (int(w * 0.08), int(h * 0.02), int(w * 0.92), int(h * 0.97))
            cropped = im.crop(box)
            return ImageOps.pad(cropped, (col_w, photo_h), method=Image.Resampling.LANCZOS, color=card_bg)
        if angle == "other":
            return ImageOps.pad(im, (col_w, photo_h), method=Image.Resampling.LANCZOS, color=card_bg)
        y1, y2 = int(h * 0.03), int(h * 0.96)
        crop_h = max(1, y2 - y1)
        crop_w = min(w, int(crop_h * (col_w / photo_h)))
        cx = w // 2
        x1 = max(0, cx - crop_w // 2)
        x2 = min(w, x1 + crop_w)
        cropped = im.crop((x1, y1, x2, y2))
        return cropped.resize((col_w, photo_h), Image.Resampling.LANCZOS)


def _fetch_interval_activity(
    repo: LongevityRepository, start_date: str, end_date: str, inclusive_end: bool = False
) -> Dict[str, Any]:
    op = "<=" if inclusive_end else "<"
    out: Dict[str, Any] = {
        "start_date": start_date,
        "end_date": end_date,
        "avg_steps": None,
        "total_steps": None,
        "avg_sleep_minutes": None,
        "workouts_count": 0,
        "workout_duration_min": 0.0,
        "total_volume_kg": 0.0,
        "total_sets": 0,
        "total_reps": 0,
        "total_calories": 0,
    }
    try:
        with repo._get_connection() as conn:
            dm_row = conn.execute(
                f"""
                SELECT
                    AVG(steps) AS avg_steps,
                    SUM(steps) AS total_steps,
                    AVG(CASE WHEN sleep_minutes > 0 THEN sleep_minutes END) AS avg_sleep_minutes
                FROM daily_metrics
                WHERE date_ref >= ? AND date_ref {op} ?
                """,
                (start_date, end_date),
            ).fetchone()
            if dm_row:
                out["avg_steps"] = (
                    round(float(dm_row["avg_steps"])) if dm_row["avg_steps"] is not None else None
                )
                out["total_steps"] = (
                    int(dm_row["total_steps"]) if dm_row["total_steps"] is not None else None
                )
                out["avg_sleep_minutes"] = (
                    round(float(dm_row["avg_sleep_minutes"]), 1)
                    if dm_row["avg_sleep_minutes"] is not None
                    else None
                )

            wk_row = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS workouts_count,
                    COALESCE(SUM(duration_min), 0) AS workout_duration_min,
                    COALESCE(SUM(volume_kg), 0) AS total_volume_kg,
                    COALESCE(SUM(sets_count), 0) AS total_sets,
                    COALESCE(SUM(reps_count), 0) AS total_reps,
                    COALESCE(SUM(calories), 0) AS total_calories
                FROM workouts
                WHERE substr(workout_date, 1, 10) >= ? AND substr(workout_date, 1, 10) {op} ?
                  AND {WORKOUT_FILTER}
                """,
                (start_date, end_date),
            ).fetchone()
            if wk_row:
                out["workouts_count"] = int(wk_row["workouts_count"] or 0)
                out["workout_duration_min"] = round(float(wk_row["workout_duration_min"] or 0), 1)
                out["total_volume_kg"] = round(float(wk_row["total_volume_kg"] or 0), 1)
                out["total_sets"] = int(wk_row["total_sets"] or 0)
                out["total_reps"] = int(wk_row["total_reps"] or 0)
                out["total_calories"] = int(wk_row["total_calories"] or 0)
    except Exception:
        pass
    return out


