"""
Testes determinísticos para o Módulo de Avaliações Físicas e Fotografias Corporais.
"""

from __future__ import annotations

import io
import shutil
import tempfile
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.app.config import get_db_path
from longevidade.assessments.service import PhysicalAssessmentService
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db


@pytest.fixture
def temp_env(tmp_path: Path):
    db_path = tmp_path / "test_assessments.sqlite3"
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    service = PhysicalAssessmentService(repo, data_dir)
    return repo, service, data_dir


def _make_dummy_image(format_name="JPEG", width=100, height=100) -> bytes:
    img = Image.new("RGB", (width, height), color="blue")
    buf = io.BytesIO()
    img.save(buf, format=format_name)
    return buf.getvalue()


class TestPhysicalAssessmentRepository:
    def test_crud_assessment(self, temp_env):
        repo, _, _ = temp_env

        # 1. Create
        created = repo.create_physical_assessment({
            "assessment_date": "2026-07-28",
            "title": "Avaliação Inicial",
            "weight_kg": 78.5,
            "body_fat_percentage": 16.5,
            "waist_cm": 82.0,
            "abdomen_cm": 84.0,
            "hip_cm": 95.0,
            "notes": "Início do protocolo",
        })
        assert created["id"] is not None
        assert created["assessment_date"] == "2026-07-28"
        assert created["weight_kg"] == 78.5

        # 2. Get
        fetched = repo.get_physical_assessment(created["id"])
        assert fetched is not None
        assert fetched["title"] == "Avaliação Inicial"

        # 3. List
        listed = repo.list_physical_assessments(limit=10)
        assert len(listed) == 1

        # 4. Update
        updated = repo.update_physical_assessment(created["id"], {"weight_kg": 77.0})
        assert updated["weight_kg"] == 77.0

        # 5. Delete
        deleted = repo.delete_physical_assessment(created["id"])
        assert deleted is True
        assert repo.get_physical_assessment(created["id"]) is None


class TestPhysicalAssessmentService:
    def test_save_and_delete_photo(self, temp_env):
        repo, service, data_dir = temp_env

        assessment = service.create_assessment({"assessment_date": "2026-07-29", "title": "Teste"})

        img_bytes = _make_dummy_image("JPEG", width=200, height=150)
        photo = service.save_photo(
            assessment_id=assessment["id"],
            file_bytes=img_bytes,
            original_filename="frente.jpg",
            angle="front",
            body_state="relaxed",
            description="Foto de frente",
        )

        assert photo["id"] is not None
        assert photo["angle"] == "front"
        assert photo["width"] == 200
        assert photo["height"] == 150
        assert photo["sha256"] is not None

        file_path = service.get_photo_file_path(assessment["id"], photo["id"])
        assert file_path.is_file()

        # Delete photo
        deleted_photo = service.delete_photo(assessment["id"], photo["id"])
        assert deleted_photo is True
        assert not file_path.exists()

    def test_invalid_image_rejection(self, temp_env):
        repo, service, _ = temp_env
        assessment = service.create_assessment({"assessment_date": "2026-07-29"})

        # Empty file
        with pytest.raises(ValueError, match="vazio"):
            service.save_photo(assessment["id"], b"", "empty.jpg")

        # Corrupted file
        with pytest.raises(ValueError, match="inválido"):
            service.save_photo(assessment["id"], b"not an image file data", "fake.jpg")

    def test_oversized_image_rejection(self, temp_env):
        repo, service, _ = temp_env
        assessment = service.create_assessment({"assessment_date": "2026-07-29"})

        huge_bytes = b"0" * (16 * 1024 * 1024)
        with pytest.raises(ValueError, match="limite máximo"):
            service.save_photo(assessment["id"], huge_bytes, "huge.jpg")

    def test_path_traversal_protection(self, temp_env):
        repo, service, _ = temp_env
        assessment = service.create_assessment({"assessment_date": "2026-07-29"})

        with pytest.raises(ValueError):
            service._assessment_dir("../../../etc")

    def test_compare_assessments_manifest(self, temp_env):
        repo, service, _ = temp_env

        prev = service.create_assessment({
            "assessment_date": "2026-06-01",
            "weight_kg": 80.0,
            "body_fat_percentage": 18.0,
        })
        curr = service.create_assessment({
            "assessment_date": "2026-07-01",
            "weight_kg": 77.5,
            "body_fat_percentage": 16.0,
        })

        img_prev = _make_dummy_image("JPEG")
        img_curr = _make_dummy_image("JPEG")

        service.save_photo(prev["id"], img_prev, "prev_front.jpg", angle="front", body_state="relaxed")
        service.save_photo(curr["id"], img_curr, "curr_front_flexed.jpg", angle="front", body_state="flexed")
        service.save_photo(curr["id"], img_curr, "curr_front_relaxed.jpg", angle="front", body_state="relaxed")

        manifest = service.compare_assessments(prev["id"], curr["id"])

        assert manifest["days_between"] == 30
        assert manifest["deltas"]["weight_kg"] == -2.5
        assert manifest["deltas"]["body_fat_percentage"] == -2.0
        assert len(manifest["matched_photos"]) >= 2

        front_relaxed = next(
            m for m in manifest["matched_photos"]
            if m["angle"] == "front" and m["body_state"] == "relaxed"
        )
        assert front_relaxed["previous_photo"] is not None
        assert front_relaxed["current_photo"] is not None

        front_flexed = next(
            m for m in manifest["matched_photos"]
            if m["angle"] == "front" and m["body_state"] == "flexed"
        )
        assert front_flexed["previous_photo"] is None
        assert front_flexed["current_photo"] is not None

    def test_export_photos_zip(self, temp_env):
        repo, service, _ = temp_env
        assessment = service.create_assessment({"assessment_date": "2026-08-30", "title": "Agosto"})

        # Tentar baixar sem fotos deve levantar erro
        with pytest.raises(ValueError, match="não possui fotos"):
            service.export_photos_zip(assessment["id"])

        # Salvar duas fotos
        img1 = _make_dummy_image("JPEG")
        img2 = _make_dummy_image("PNG")
        service.save_photo(assessment["id"], img1, "frente.jpg", angle="front", body_state="relaxed")
        service.save_photo(assessment["id"], img2, "costas.png", angle="back", body_state="flexed")

        zip_buf, filename = service.export_photos_zip(assessment["id"])
        assert filename == "fotos_avaliacao_2026-08-30.zip"
        assert zip_buf.getbuffer().nbytes > 0

        # Valida que o zip é legível e contém os 2 arquivos
        with zipfile.ZipFile(zip_buf, "r") as zf:
            namelist = zf.namelist()
            assert len(namelist) == 2
            assert any("front" in name for name in namelist)
            assert any("back" in name for name in namelist)


class TestPhysicalAssessmentEndpoints:
    def test_api_assessment_flow(self, client: TestClient):
        # 1. Create Assessment
        res = client.post("/api/physical-assessments", json={
            "assessment_date": "2026-07-29",
            "title": "Avaliação Mensal",
            "weight_kg": 76.2,
        })
        assert res.status_code == 201
        created = res.json()
        assessment_id = created["id"]

        # 2. Upload Photo
        img_bytes = _make_dummy_image("JPEG")
        upload_res = client.post(
            f"/api/physical-assessments/{assessment_id}/photos",
            files={"files": ("frente.jpg", img_bytes, "image/jpeg")},
            data={"angle": "front", "body_state": "relaxed"},
        )
        assert upload_res.status_code == 201
        photos = upload_res.json()
        assert len(photos) == 1
        photo_id = photos[0]["id"]
        assert photos[0]["content_url"] == f"/api/physical-assessments/{assessment_id}/photos/{photo_id}/content"

        # 3. Stream Content
        content_res = client.get(photos[0]["content_url"])
        assert content_res.status_code == 200
        assert content_res.headers["content-type"] == "image/jpeg"

        # 3b. Download Photos ZIP
        download_res = client.get(f"/api/physical-assessments/{assessment_id}/photos/download")
        assert download_res.status_code == 200
        assert download_res.headers["content-type"] == "application/zip"
        assert "fotos_avaliacao_2026-07-29.zip" in download_res.headers["content-disposition"]
        with zipfile.ZipFile(io.BytesIO(download_res.content), "r") as zf:
            assert len(zf.namelist()) == 1

        # 4. List Assessments
        list_res = client.get("/api/physical-assessments")
        assert list_res.status_code == 200
        assert len(list_res.json()) >= 1

        # 4b. Update Assessment via PATCH & PUT
        patch_res = client.patch(
            f"/api/physical-assessments/{assessment_id}",
            json={"weight_kg": 77.0, "body_fat_percentage": 15.5, "waist_cm": 81.0},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["weight_kg"] == 77.0
        assert patch_res.json()["body_fat_percentage"] == 15.5
        assert patch_res.json()["waist_cm"] == 81.0

        put_res = client.put(
            f"/api/physical-assessments/{assessment_id}",
            json={"weight_kg": 77.5},
        )
        assert put_res.status_code == 200
        assert put_res.json()["weight_kg"] == 77.5

        # 5. Delete Assessment (Cascade)
        del_res = client.delete(f"/api/physical-assessments/{assessment_id}")
        assert del_res.status_code == 204

    def test_composition_timeline_endpoint(self, client: TestClient):
        # 1. Timeline inicialmente vazia
        empty_res = client.get("/api/physical-assessments/timeline")
        assert empty_res.status_code == 200
        empty_data = empty_res.json()
        assert empty_data["points"] == []
        assert empty_data["summary"]["latest_weight_kg"] is None

        # 2. Insere métrica diária de wearable (Zepp / Google Health)
        metric_res = client.post("/api/metrics", json={
            "date_ref": "2026-07-01",
            "weight_kg": 80.0,
            "body_fat_pct": 20.0,
            "source": "Zepp",
        })
        assert metric_res.status_code == 200

        # 3. Insere uma Avaliação Física oficial em outra data
        ass1_res = client.post("/api/physical-assessments", json={
            "assessment_date": "2026-07-15",
            "title": "Avaliação Inicial",
            "weight_kg": 79.0,
            "body_fat_percentage": 18.0,
            "waist_cm": 82.0,
        })
        assert ass1_res.status_code == 201
        ass1_id = ass1_res.json()["id"]

        # 4. Insere uma Avaliação Física na mesma data de um wearable para testar precedência
        client.post("/api/metrics", json={
            "date_ref": "2026-07-30",
            "weight_kg": 78.5,
            "body_fat_pct": 17.5,
            "source": "GoogleHealth",
        })
        ass2_res = client.post("/api/physical-assessments", json={
            "assessment_date": "2026-07-30",
            "title": "Avaliação de Controle",
            "weight_kg": 78.0,  # Valor padrão-ouro da avaliação deve prevalecer sobre 78.5
            "body_fat_percentage": 17.0,
            "waist_cm": 80.5,
        })
        assert ass2_res.status_code == 201

        # 5. Consulta timeline consolidada
        tl_res = client.get("/api/physical-assessments/timeline")
        assert tl_res.status_code == 200
        tl_data = tl_res.json()

        points = tl_data["points"]
        assert len(points) == 3

        # Ponto 1: 2026-07-01 (Wearable)
        assert points[0]["date"] == "2026-07-01"
        assert points[0]["weight_kg"] == 80.0
        assert points[0]["body_fat_pct"] == 20.0
        assert points[0]["fat_mass_kg"] == 16.0  # 80 * 0.20
        assert points[0]["lean_mass_kg"] == 64.0  # 80 - 16
        assert points[0]["is_physical_assessment"] is False
        assert points[0]["assessment_id"] is None

        # Ponto 2: 2026-07-15 (Avaliação Física)
        assert points[1]["date"] == "2026-07-15"
        assert points[1]["weight_kg"] == 79.0
        assert points[1]["body_fat_pct"] == 18.0
        assert points[1]["fat_mass_kg"] == 14.22  # 79 * 0.18
        assert points[1]["lean_mass_kg"] == 64.78  # 79 - 14.22
        assert points[1]["is_physical_assessment"] is True
        assert points[1]["assessment_id"] == ass1_id

        # Ponto 3: 2026-07-30 (Avaliação Física sobrepõe wearable na mesma data)
        assert points[2]["date"] == "2026-07-30"
        assert points[2]["weight_kg"] == 78.0
        assert points[2]["body_fat_pct"] == 17.0
        assert points[2]["is_physical_assessment"] is True

        # Sumário
        summary = tl_data["summary"]
        assert summary["latest_weight_kg"] == 78.0
        assert summary["weight_delta"] == -2.0  # 78.0 - 80.0
        assert summary["latest_body_fat_pct"] == 17.0
        assert summary["body_fat_delta"] == -3.0  # 17.0 - 20.0
        assert summary["latest_lean_mass_kg"] == 64.74  # 78 - (78 * 0.17 = 13.26)
        assert summary["assessment_count"] == 2

    def test_athlete_profile_endpoint_isolated(self, client: TestClient):
        # Configura perfil com dados médicos e antropométricos
        update_res = client.post("/api/profile", json={
            "name": "Carlos Atleta",
            "birthdate": "1990-05-15",
            "biological_sex": "male",
            "height_cm": 180.0,
            "current_weight_kg": 82.5,
            "target_weight_kg": 80.0,
            "target_body_fat_pct": 14.0,
        })
        assert update_res.status_code == 200

        res = client.get("/api/physical-assessments/athlete-profile")
        assert res.status_code == 200
        data = res.json()

        assert data["name"] == "Carlos Atleta"
        assert data["height_cm"] == 180.0
        assert data["current_weight_kg"] == 82.5
        assert data["target_weight_kg"] == 80.0
        assert data["target_body_fat_pct"] == 14.0
        assert data["bmi"] == round(82.5 / (1.8 * 1.8), 1)
        assert data["chronological_age"] is not None

        # Garante isolamento: nenhum dado clínico de exames, bio_snapshot ou suplementos exposto
        assert "bio_snapshot" not in data
        assert "golden" not in data
        assert "active_supplements" not in data
        assert "lab_records" not in data

    def test_scientific_report_and_triptych_endpoints(self, client: TestClient):
        client.post("/api/profile", json={
            "name": "Atleta Teste",
            "birthdate": "1992-01-10",
            "height_cm": 175.0,
            "target_weight_kg": 76.0,
            "target_body_fat_pct": 14.0,
        })

        notes_1 = (
            "Bioimpedância Fitdays (01/10/2026 09:00):\n"
            "- Peso: 80.0 kg (Alto)\n"
            "- Gordura Corporal: 22.0% (Sobrepeso)\n"
            "- IMC: 26.1 (Médio)\n"
            "- Taxa Muscular: 73.0% (Médio)\n"
            "- Massa Livre de Gordura: 62.4 kg\n"
            "- Gordura Subcutânea: 16.0% (Sobrepeso)\n"
            "- Gordura Visceral: 9.0 (Médio risco)\n"
            "- Água Corporal: 53.5% (Desidratado)\n"
            "- Massa Musc. Esquelética: 41.0% (Baixo)\n"
            "- Massa Muscular: 58.4 kg (Médio)\n"
            "- Massa Óssea: 3.1 kg (Baixo)\n"
            "- Proteína: 19.5% (Excelente)\n"
            "- TMB: 1680 kcal (Baixo)\n"
            "- Idade Metabólica: 30 (Excelente)\n"
            "Segmentar:\n"
            "- Braço E: Gordura 5.5% | M. Muscular 1.1 kg\n"
            "- Braço D: Gordura 5.5% | M. Muscular 1.1 kg\n"
            "- Tronco: Gordura 45.0% | M. Muscular 8.5 kg\n"
            "- Perna E: Gordura 16.5% | M. Muscular 3.2 kg\n"
            "- Perna D: Gordura 16.5% | M. Muscular 3.2 kg"
        )
        notes_2 = (
            "Bioimpedância Fitdays (08/10/2026 09:00):\n"
            "- Peso: 79.4 kg (Alto)\n"
            "- Gordura Corporal: 22.4% (Sobrepeso)\n"
            "- IMC: 25.9 (Médio)\n"
            "- Taxa Muscular: 72.6% (Médio)\n"
            "- Massa Livre de Gordura: 61.6 kg\n"
            "- Gordura Subcutânea: 16.2% (Sobrepeso)\n"
            "- Gordura Visceral: 9.0 (Médio risco)\n"
            "- Água Corporal: 52.8% (Desidratado)\n"
            "- Massa Musc. Esquelética: 40.5% (Baixo)\n"
            "- Massa Muscular: 57.6 kg (Médio)\n"
            "- Massa Óssea: 3.1 kg (Baixo)\n"
            "- Proteína: 19.7% (Excelente)\n"
            "- TMB: 1665 kcal (Baixo)\n"
            "- Idade Metabólica: 30 (Excelente)"
        )
        notes_3 = (
            "Bioimpedância Fitdays (15/10/2026 09:00):\n"
            "- Peso: 80.2 kg (Alto)\n"
            "- Gordura Corporal: 21.0% (Sobrepeso)\n"
            "- IMC: 26.2 (Médio)\n"
            "- Taxa Muscular: 74.2% (Médio)\n"
            "- Massa Livre de Gordura: 63.4 kg\n"
            "- Gordura Subcutânea: 15.1% (Sobrepeso)\n"
            "- Gordura Visceral: 8.5 (Médio risco)\n"
            "- Água Corporal: 54.4% (Normal)\n"
            "- Massa Musc. Esquelética: 42.0% (Médio)\n"
            "- Massa Muscular: 59.5 kg (Médio)\n"
            "- Massa Óssea: 3.1 kg (Excelente)\n"
            "- Proteína: 19.5% (Excelente)\n"
            "- TMB: 1705 kcal (Baixo)\n"
            "- Idade Metabólica: 29 (Excelente)\n"
            "Segmentar:\n"
            "- Braço E: Gordura 5.3% | M. Muscular 1.1 kg\n"
            "- Braço D: Gordura 5.3% | M. Muscular 1.1 kg\n"
            "- Tronco: Gordura 44.2% | M. Muscular 8.7 kg\n"
            "- Perna E: Gordura 16.0% | M. Muscular 3.3 kg\n"
            "- Perna D: Gordura 16.0% | M. Muscular 3.3 kg"
        )

        a1 = client.post("/api/physical-assessments", json={
            "assessment_date": "2026-10-01",
            "title": "01.10.2026",
            "weight_kg": 80.0,
            "body_fat_percentage": 22.0,
            "waist_cm": 85.0,
            "notes": notes_1,
        }).json()
        a2 = client.post("/api/physical-assessments", json={
            "assessment_date": "2026-10-08",
            "title": "08.10.2026",
            "weight_kg": 79.4,
            "body_fat_percentage": 22.4,
            "waist_cm": 83.5,
            "notes": notes_2,
        }).json()
        a3 = client.post("/api/physical-assessments", json={
            "assessment_date": "2026-10-15",
            "title": "15.10.2026",
            "weight_kg": 80.2,
            "body_fat_percentage": 21.0,
            "notes": notes_3,
        }).json()

        img_bytes = _make_dummy_image("JPEG", width=600, height=800)
        for aid in (a1["id"], a2["id"], a3["id"]):
            up = client.post(
                f"/api/physical-assessments/{aid}/photos",
                files={"files": ("front.jpg", img_bytes, "image/jpeg")},
                data={"angle": "front", "body_state": "relaxed"},
            )
            assert up.status_code == 201

        # Apenas a1 e a2 possuem back/relaxed para testar slot ausente em a3
        for aid in (a1["id"], a2["id"]):
            up_back = client.post(
                f"/api/physical-assessments/{aid}/photos",
                files={"files": ("back.jpg", img_bytes, "image/jpeg")},
                data={"angle": "back", "body_state": "relaxed"},
            )
            assert up_back.status_code == 201

        rep_res = client.get("/api/physical-assessments/scientific-report?count=3")
        assert rep_res.status_code == 200
        rep = rep_res.json()

        assert len(rep["assessments"]) == 3
        assert rep["assessments"][0]["assessment_date"] == "2026-10-01"
        assert rep["assessments"][2]["assessment_date"] == "2026-10-15"
        assert rep["verdict"]["status"] == "recomposition"
        assert rep["verdict"]["hydration_artifact_detected"] is True
        assert rep["total_deltas"]["fat_mass_kg"] == round(80.2 * 0.21 - 80.0 * 0.22, 2)
        assert rep["total_deltas"]["ffm_calc_kg"] > 0
        assert rep["thermodynamics"]["days"] == 14
        assert rep["thermodynamics"]["net_energy_kcal"] < 0
        assert rep["goal_projection"]["weight_at_target_bf_keeping_ffm"] is not None

        front_pose = next(p for p in rep["pose_triptychs"] if p["angle"] == "front" and p["body_state"] == "relaxed")
        assert all(slot["photo"] is not None for slot in front_pose["slots"])
        assert front_pose["slots"][0]["photo"]["content_url"].endswith("/content")

        back_pose = next(p for p in rep["pose_triptychs"] if p["angle"] == "back" and p["body_state"] == "relaxed")
        assert back_pose["slots"][0]["photo"] is not None
        assert back_pose["slots"][2]["photo"] is None

        # Download de tríptico JPEG
        trip_res = client.get(
            f"/api/physical-assessments/triptych?ids={a1['id']},{a2['id']},{a3['id']}&angle=back&body_state=relaxed"
        )
        assert trip_res.status_code == 200
        assert trip_res.headers["content-type"] == "image/jpeg"
        rendered = Image.open(io.BytesIO(trip_res.content))
        assert rendered.format == "JPEG"
        assert rendered.width > 1000
        assert rendered.height > 900



