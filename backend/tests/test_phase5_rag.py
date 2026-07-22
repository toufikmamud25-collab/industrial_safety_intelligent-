import os
os.environ['DATABASE_URL']='sqlite+aiosqlite:///./test_industrial_safety.db'
os.environ['OPENAI_API_KEY']=''
from fastapi.testclient import TestClient
from app.main import app

def token(client,user,password):
    r=client.post('/api/auth/login',json={'username':user,'password':password});assert r.status_code==200;return r.json()['data']['access_token']

def test_rag_upload_index_query_and_citations(tmp_path):
    procedure='''Demo Plant Hot-Work Procedure\nSection 4 Gas Control\nHot work must be suspended when combustible gas is increasing near the worksite. Confirm ventilation, stop ignition sources, account for workers, and preserve sensor evidence.\nSection 5 Emergency Response\nWhen smoke confirms an escalating gas condition, evacuate the affected zone and notify the control room and fire response team.'''
    with TestClient(app) as client:
        safety=token(client,'safety','safety123');h={'Authorization':f'Bearer {safety}'}
        up=client.post('/api/rag/documents/upload',headers=h,files={'file':('hot-work.txt',procedure,'text/plain')},data={'source':'phase5-test','verified_regulatory':'false'})
        assert up.status_code==200,up.text;doc=up.json()['data'];assert doc['metadata']['indexed'] is False
        idx=client.post('/api/rag/index',headers=h,json={'document_id':doc['id']});assert idx.status_code==200,idx.text;assert idx.json()['data']['chunks_indexed']>=1
        ask=client.post('/api/rag/query',headers=h,json={'query':'What should we do when methane rises during hot work?','include_live_state':True})
        assert ask.status_code==200,ask.text;data=ask.json()['data'];assert data['sources'];assert data['sources'][0]['document_name']=='hot-work.txt';assert data['immediate_actions'];assert data['evidence_limitations']
        listed=client.get('/api/rag/documents',headers=h);assert any(x['id']==doc['id'] for x in listed.json()['data'])
        deleted=client.delete(f"/api/rag/documents/{doc['id']}",headers=h);assert deleted.status_code==200

def test_rag_document_management_is_role_restricted():
    with TestClient(app) as client:
        operator=token(client,'operator','operator123');h={'Authorization':f'Bearer {operator}'}
        r=client.post('/api/rag/documents/upload',headers=h,files={'file':('x.txt','safe procedure','text/plain')},data={'verified_regulatory':'false'})
        assert r.status_code==403
