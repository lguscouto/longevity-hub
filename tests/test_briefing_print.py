"""Provas sintéticas de impressão do resumo para consulta."""

from datetime import timedelta
from unittest.mock import Mock

import pypdfium2 as pdfium
from reportlab.lib.pagesizes import A4, letter

from longevidade.reports.briefing_context import profile_local_today
from longevidade.reports.doctor_briefing import briefing_lab_row, generate_doctor_briefing
from longevidade.reports.doctor_briefing_pdf import generate_doctor_briefing_pdf


def sample_repo():
    repo = Mock()
    repo.get_user_profile.return_value = {"name": "Amostra sintética"}
    today = profile_local_today({})
    repo.get_daily_metrics_between.return_value = [
        {"date_ref": (today - timedelta(days=i)).isoformat(), "vo2_max": 30 + i, "steps": 1000 + i}
        for i in range(11)
    ]
    repo.get_latest_labs_by_key.return_value = {
        str(i): {
            "metric_key": "glucose", "metric_name": f"Exame {i:02} · análise & verificação",
            "record_origin": "patient_lab", "collected_at": today.isoformat(),
            "value": i, "unit": "mg/dL", "ref_min": None, "ref_max": 40,
        } for i in range(18)
    }
    repo.get_phenoage_history.return_value = []
    repo.get_latest_kdm_record.return_value = None
    repo.count_lab_results_excluded_from_clinical_use.return_value = 0
    repo.count_phenoage_records_excluded_from_clinical_use.return_value = 0
    repo.list_daily_checkins.return_value = []
    repo.get_n_of_1_experiments.return_value = []
    return repo


def test_optional_fields():
    assert briefing_lab_row({"unit": "mg/dL", "ref_min": 0})[1:3] == ("—", "Mínimo: 0")
    assert briefing_lab_row({"unit": None, "value": 0})[1:3] == ("0", "Não informada")
    assert briefing_lab_row({"ref_min": 0, "ref_max": 40})[2] == "0 a 40"


def test_print_parity():
    repo = sample_repo()
    options = dict(selected_event_ids=[], questions=["Revisar evolução? " + "x" * 250])
    markdown = generate_doctor_briefing(repo, **options)
    for size in (letter, A4):
        with pdfium.PdfDocument(generate_doctor_briefing_pdf(repo, page_size=size, **options)) as pdf:
            pages = [page.get_textpage().get_text_bounded() for page in pdf]
            assert len(pages) >= 2
            for number, page in enumerate(pages, 1):
                assert f"Página {number}" in page and "Resumo para consulta" in page
                assert "Não substitui avaliação clínica" in page
                if "Exame " in page:
                    assert "Marcador" in page and "Resultado" in page and "Status" in page
            text = " ".join(" ".join(pages).split())
            for content in (text, markdown):
                assert "None" not in content and "—-" not in content and "■" not in content
                assert "11/90 dias" in content and "40.0 mL/kg/min" in content
                assert "35.0 mL/kg/min" in content and "1005.0 passos" in content
                assert content.count("Máximo: 40") == 18
                for i in range(18):
                    assert content.count(f"Exame {i:02}") == 1
