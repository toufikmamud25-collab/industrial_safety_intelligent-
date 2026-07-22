from fastapi.testclient import TestClient
from app.main import app


def token(client, username='safety', password='safety123'):
    r=client.post('/api/auth/login',json={'username':username,'password':password})
    assert r.status_code==200
    return r.json()['data']['access_token']


def test_phase6_operational_centres():
    with TestClient(app) as client:
        h={'Authorization':f'Bearer {token(client)}'}
        incidents=client.get('/api/incidents',headers=h)
        assert incidents.status_code==200 and len(incidents.json()['data'])>=5
        iid=incidents.json()['data'][0]['id']
        detail=client.get(f'/api/incidents/{iid}',headers=h)
        assert detail.status_code==200 and len(detail.json()['data']['timeline'])>=4
        assert client.post(f'/api/incidents/{iid}/acknowledge',headers=h).status_code==200
        assert client.get(f'/api/reports/incident/{iid}?format=json',headers=h).status_code==200
        assert client.get(f'/api/reports/incident/{iid}?format=csv',headers=h).headers['content-type'].startswith('text/csv')
        assert len(client.get('/api/permits',headers=h).json()['data'])>=10
        assert len(client.get('/api/maintenance',headers=h).json()['data'])>=20
        assert len(client.get('/api/workers/exposure',headers=h).json()['data'])>=30
        assert len(client.get('/api/vision/detections',headers=h).json()['data'])>=18
        assert len(client.get('/api/compliance/findings',headers=h).json()['data'])>=10
        assert client.get('/api/reports/daily-risk',headers=h).status_code==200


def test_phase6_role_protection():
    with TestClient(app) as client:
        viewer={'Authorization':f'Bearer {token(client,"viewer","viewer123") }'}
        safety={'Authorization':f'Bearer {token(client)}'}
        permits=client.get('/api/permits',headers=safety).json()['data']
        assert client.post(f"/api/permits/{permits[0]['id']}/suspend",headers=viewer).status_code==403
        assert client.post(f"/api/permits/{permits[0]['id']}/validate",headers=viewer).status_code==200
