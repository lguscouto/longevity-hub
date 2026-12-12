from fastapi.testclient import TestClient


def test_planned_experiment_counts_missing_and_preserves_legacy_contract(client: TestClient):
    from backend.app.config import get_db_path
    from longevidade.db.repository import LongevityRepository

    payload = {'title': 'Experimento sintético', 'hypothesis': 'Hipótese', 'metric_key': 'hrv_ms',
               'control_start': '2025-01-01', 'control_end': '2025-01-03',
               'treatment_start': '2025-01-04', 'treatment_end': '2025-01-06'}
    old_response = client.post('/api/n-of-1', json=payload).json()
    assert old_response['saved'] is False
    payload.update(save_incomplete=True, adherence='2 de 3 dias', simultaneous_changes='Rotina')
    response = client.post('/api/n-of-1', json=payload)
    assert response.status_code == 200 and response.json()['saved'] is True
    repo = LongevityRepository(get_db_path())
    repo.upsert_daily_metric({'date_ref': '2025-01-01', 'hrv_ms': 40})
    with repo._get_connection() as conn:
        before = list(conn.iterdump())
    response = client.get('/api/n-of-1')
    result = response.json()[0]
    assert result['adherence'] == '2 de 3 dias'
    assert result['simultaneous_changes'] == 'Rotina'
    assert (result['control_observations'], result['control_missing']) == (1, 2)
    assert result['treatment_missing'] == 3 and result['p_value'] is None
    assert result['control_mean'] == 40 and result['treatment_mean'] is None
    assert result['control_coverage_pct'] == 33.3
    assert result['control_series'] == [{'date_ref': '2025-01-01', 'value': 40, 'source': None, 'method': None}]
    assert result['inference']['reason'] == 'insufficient_observations'
    with repo._get_connection() as conn:
        assert list(conn.iterdump()) == before


def test_future_days_are_not_reported_as_missing(client: TestClient):
    from datetime import date, timedelta

    start = date.today() + timedelta(days=10)
    payload = {'title': 'Planejado', 'metric_key': 'hrv_ms', 'save_incomplete': True,
               'control_start': str(start), 'control_end': str(start + timedelta(days=2)),
               'treatment_start': str(start + timedelta(days=3)), 'treatment_end': str(start + timedelta(days=5))}
    created = client.post('/api/n-of-1', json=payload).json()
    assert created['saved'] is True
    result = client.get('/api/n-of-1').json()[0]
    assert result['control_missing'] == 0 and result['treatment_missing'] == 0
    assert result['control_elapsed_days'] == 0 and result['control_coverage_pct'] is None
    factors = client.get(f"/api/context/n-of-1/{created['id']}/confounders").json()
    assert factors['control_period']['days'] is None
    assert factors['covariates'] == []
    assert 'depois que os dois períodos começam' in factors['warning_summary']


def test_experiment_preserves_gaps_and_exposes_incompatible_provenance(client: TestClient):
    from backend.app.config import get_db_path
    from longevidade.db.repository import LongevityRepository

    payload = {'title': 'Teste sintético', 'metric_key': 'steps', 'control_start': '2025-01-01',
               'control_end': '2025-01-05', 'treatment_start': '2025-01-08', 'treatment_end': '2025-01-10'}
    repo = LongevityRepository(get_db_path())
    for day, value, source, method, device, quality in (
        ('01', 0, 'Zepp', 'direct', 'A', 'ok'),
        ('03', 200, 'Zepp', 'direct', 'A', 'ok'),
        ('04', 8000, 'Zepp', 'direct', 'A', 'invalid'),
        ('05', 100, 'Zepp', 'direct', 'A', 'ok'),
        ('08', 300, 'Zepp', 'direct', 'B', 'ok'),
        ('09', 500, 'Zepp', 'direct', 'B', 'ok'),
        ('10', 400, 'Zepp', 'direct', 'B', 'ok'),
    ):
        date_ref = f'2025-01-{day}'
        repo.upsert_daily_metric(
            {'date_ref': date_ref, 'steps': value},
            quality_items=[{'date_ref': date_ref, 'metric_key': 'steps', 'source': source,
                            'method': method, 'device_id': device, 'quality_status': quality}],
        )

    response = client.post('/api/n-of-1', json=payload)
    assert response.status_code == 200
    created = response.json()
    assert created['saved'] is True
    result = client.get('/api/n-of-1').json()[0]
    assert all(result[key] == value for key, value in created['stats'].items())
    assert result['inference']['reason'] == 'incompatible_observations'
    assert result['diff_mean'] == 300 and result['p_value'] is None
    assert result['control_elapsed_days'] == 5
    assert (result['control_missing'], result['control_excluded'], result['control_coverage_pct']) == (1, 1, 60)
    assert [point['date_ref'] for point in result['control_series']] == ['2025-01-01', '2025-01-03', '2025-01-05']
    assert [point['value'] for point in result['control_series']] == [0, 200, 100]
    assert all(point['method'] == 'direct' and 'device_id' not in point for point in result['treatment_series'])

    repo.save_daily_metric_quality([{
        'date_ref': '2025-01-04', 'metric_key': 'steps', 'source': 'Zepp',
        'method': 'direct', 'device_id': 'A', 'quality_status': 'ok',
    }])
    result = client.get('/api/n-of-1').json()[0]
    assert result['control_excluded'] == 0 and result['inference']['reason'] == 'incompatible_observations'
