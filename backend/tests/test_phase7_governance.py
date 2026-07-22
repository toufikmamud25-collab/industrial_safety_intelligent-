from fastapi.testclient import TestClient
from app.main import app


def auth(client, username='admin', password='admin123'):
    result = client.post('/api/auth/login', json={'username': username, 'password': password})
    assert result.status_code == 200
    return {'Authorization': f"Bearer {result.json()['data']['access_token']}"}


def test_phase7_governance_observability_and_pdf():
    with TestClient(app) as client:
        headers = auth(client)
        analytics = client.get('/api/analytics/overview', headers=headers)
        assert analytics.status_code == 200
        assert 'kpis' in analytics.json()['data']
        metrics = client.get('/api/observability/metrics', headers=headers)
        assert metrics.status_code == 200 and 'p95_latency_ms' in metrics.json()['data']
        health = client.get('/api/observability/health/dependencies', headers=headers)
        assert health.status_code == 200 and health.json()['data']['database'] == 'healthy'
        notice = client.post('/api/notifications/test', headers=headers)
        assert notice.status_code == 200
        assert len(client.get('/api/notifications', headers=headers).json()['data']) >= 1
        audits = client.get('/api/audit-logs', headers=headers)
        assert audits.status_code == 200
        incidents = client.get('/api/incidents', headers=headers).json()['data']
        pdf = client.get(f"/api/reports/incident/{incidents[0]['id']}/pdf", headers=headers)
        assert pdf.status_code == 200 and pdf.headers['content-type'] == 'application/pdf'
        assert pdf.content.startswith(b'%PDF')


def test_phase7_audit_role_protection():
    with TestClient(app) as client:
        viewer = auth(client, 'viewer', 'viewer123')
        assert client.get('/api/analytics/overview', headers=viewer).status_code == 200
        assert client.get('/api/audit-logs', headers=viewer).status_code == 403
