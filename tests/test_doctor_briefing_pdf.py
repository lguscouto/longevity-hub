from fastapi.testclient import TestClient

from longevidade.db.schema import initialize_db
from longevidade.db.repository import LongevityRepository
from longevidade.reports.doctor_briefing_pdf import generate_doctor_briefing_pdf


def test_generate_doctor_briefing_pdf(tmp_path):
    db_file = tmp_path / "test_pdf.sqlite3"
    initialize_db(db_file)
    repo = LongevityRepository(db_file)

    pdf_bytes = generate_doctor_briefing_pdf(repo, patient_name="Teste PDF", patient_age=35.0)

    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 500
    assert pdf_bytes.startswith(b"%PDF")


def test_report_routes_use_profile_and_omit_invented_goals(client: TestClient):
    from backend.app.config import get_db_path

    repo = LongevityRepository(get_db_path())
    for response in (
        client.get("/api/reports/doctor-briefing"),
        client.post("/api/reports/doctor-briefing", json={}),
    ):
        markdown = response.json()["markdown"]
        assert "Idade não informada" in markdown
        assert "Objetivos registrados" not in markdown

    repo.upsert_user_profile({
        "name": "Perfil sintético",
        "chronological_age": 57,
        "longevity_goals": ["Revisar meu histórico de sono"],
    })
    for response in (
        client.get("/api/reports/doctor-briefing"),
        client.post("/api/reports/doctor-briefing", json={}),
    ):
        markdown = response.json()["markdown"]
        assert "Perfil sintético (57 anos)" in markdown
        assert "Revisar meu histórico de sono" in markdown

    response = client.get("/api/reports/doctor-briefing/pdf")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.content.startswith(b"%PDF")


def test_report_context_and_questions_match_pdf_without_writing(client: TestClient, monkeypatch):
    from datetime import datetime, time, timedelta, timezone
    from zoneinfo import ZoneInfo

    from reportlab import rl_config
    from backend.app.config import get_db_path
    from longevidade.reports.briefing_context import profile_local_today

    monkeypatch.setattr(rl_config, "pageCompression", 0)
    repo = LongevityRepository(get_db_path())
    repo.upsert_user_profile({"timezone": "America/Sao_Paulo"})
    today = profile_local_today(repo.get_user_profile())

    def day(offset):
        return (today + timedelta(days=offset)).isoformat()

    for offset, steps in ((-90, 99000), (-89, 1000), (-29, 2000), (-6, 4000), (0, 6000), (1, 99999)):
        repo.upsert_daily_metric({"date_ref": day(offset), "steps": steps, "source": "Zepp"})
    repo.upsert_daily_checkin({"date_ref": day(-1), "symptom_severity": 2, "tags": ["Sintoma sintético"]})
    repo.add_intervention({"name": "Intervenção sintética", "category": "Rotina", "start_date": day(-3)})
    repo.add_supplement({"name": "Composto sintético", "dosage": "Dose sintética", "category": "Hormônio"})
    timezone_name = (repo.get_user_profile() or {}).get("timezone") or "America/Sao_Paulo"
    local_late_evening = datetime.combine(today, time(23, 30), tzinfo=ZoneInfo(timezone_name))
    created_at_utc = local_late_evening.astimezone(timezone.utc).replace(tzinfo=None).isoformat(sep=" ")
    with repo._get_connection() as conn:
        conn.execute(
            "UPDATE supplement_audit_logs SET created_at = ? WHERE compound_name = ?",
            (created_at_utc, "Composto sintético"),
        )
        conn.commit()
    assert created_at_utc[:10] == day(1)
    repo.add_n_of_1_experiment({
        "title": "Experimento sintético", "metric_key": "steps", "control_start": day(-89),
        "control_end": day(-29), "treatment_start": day(-6), "treatment_end": day(0),
        "control_mean": 999, "treatment_mean": 999, "cohens_d": 10, "p_value": 0,
        "notes": 'n_of_1_details_v1:{"simultaneous_changes": "Mudança de rotina sintética"}',
    })
    repo.save_kdm_record({"calculated_at": day(-1), "chronological_age": 40, "kdm_age": 39,
                         "kdm_delta": -1, "biomarkers_used": ["Peso"]})
    repo.add_phenoage_record({"calculated_at": day(-2), "chronological_age": 40, "pheno_age": 38,
                             "age_delta": -2, "glucose_mgdl": 90, "record_origin": "patient_lab"})

    with repo._get_connection() as conn:
        before = list(conn.iterdump())

    body = {"questions": ["Como revisar meu sono?", " "]}
    result = client.post("/api/reports/doctor-briefing", json=body)
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    markdown = result.json()["markdown"]
    for snippet in (
        "4/90 dias", "Zepp", "7 dias: média 5000.0 passos (2/7 dias)",
        "30 dias: média 4000.0 passos (3/30 dias)", "90 dias: média 3250.0 passos (4/90 dias)",
        "Sintoma sintético", "Intervenção sintética", "Composto sintético",
        "Experimento sintético", "Estimativa indisponível", "2/61 dias com observação",
        "2/7 dias com observação", "+3500 passos", "Mudança de rotina sintética", "KDM de", "Peso",
        "PhenoAge de", "Glicose: 90 mg/dL", "Como revisar meu sono?",
    ):
        assert snippet in markdown
    assert "999 passos" not in markdown
    assert "Estimativa exploratória" not in markdown

    pdf = client.post("/api/reports/doctor-briefing/pdf", json=body)
    assert pdf.status_code == 200
    assert pdf.headers["cache-control"] == "no-store"
    assert b"Como revisar meu sono?" in pdf.content
    assert b"4/90 dias" in pdf.content
    assert b"Estimativa indispon" in pdf.content
    assert b"+3500 passos" in pdf.content
    assert client.post("/api/reports/doctor-briefing/pdf", json={"questions": ["x" * 301]}).status_code == 422
    with repo._get_connection() as conn:
        assert list(conn.iterdump()) == before


def test_briefing_selects_labs_events_and_questions(client: TestClient, monkeypatch):
    from reportlab import rl_config
    from backend.app.config import get_db_path

    monkeypatch.setattr(rl_config, 'pageCompression', 0)
    repo = LongevityRepository(get_db_path())
    selected = repo.add_lab_result({'collected_at': '2026-01-01', 'metric_key': 'apob', 'metric_name': 'ApoB escolhido',
                                    'value': 80, 'unit': 'mg/dL', 'record_origin': 'patient_lab'})
    repo.add_lab_result({'collected_at': '2026-01-02', 'metric_key': 'hba1c', 'metric_name': 'HbA1c omitido',
                         'value': 5, 'unit': '%', 'record_origin': 'patient_lab'})
    event = client.post('/api/timeline/events', json={'date_ref': '2026-01-03', 'event_type': 'symptom',
                        'category': 'symptom', 'title': 'Evento escolhido'}).json()
    options = client.get('/api/reports/doctor-briefing/options').json()
    assert any(lab['id'] == selected for lab in options['labs'])
    matches = client.get('/api/reports/doctor-briefing/options', params={
        'q': 'apob', 'collected_from': '2026-01-01', 'collected_until': '2026-01-01',
    })
    assert matches.headers['cache-control'] == 'no-store'
    assert [lab['id'] for lab in matches.json()['labs']] == [selected]
    assert client.get('/api/reports/doctor-briefing/options?collected_from=2026-02-01&collected_until=2026-01-01').status_code == 422
    payload = {'selected_lab_ids': [selected], 'selected_event_ids': [event['id']], 'questions': ['Pergunta sintética?']}
    markdown = client.post('/api/reports/doctor-briefing', json=payload).json()['markdown']
    assert 'ApoB escolhido' in markdown and 'HbA1c omitido' not in markdown
    assert '01/01/2026 · laudo do paciente' in markdown
    assert 'doctor-briefing@2' in markdown
    assert 'Evento escolhido' in markdown and 'Pergunta sintética?' in markdown
    pdf = client.post('/api/reports/doctor-briefing/pdf', json=payload)
    assert pdf.status_code == 200 and b'Evento escolhido' in pdf.content and b'ApoB escolhido' in pdf.content
    assert b'HbA1c omitido' not in pdf.content
    assert b'01/01/2026' in pdf.content and b'laudo do paciente' in pdf.content
    assert b'doctor-briefing@2' in pdf.content
