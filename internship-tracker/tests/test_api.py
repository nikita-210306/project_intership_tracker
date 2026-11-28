import hashlib
import hmac
import json
import time
from urllib.parse import urlencode
import pytest
from fastapi.testclient import TestClient
from app.main import app

TOKEN='123456:test-token'

def signed(user=42, age=0):
    fields={'auth_date':str(int(time.time())-age),'user':json.dumps({'id':user})}
    secret=hmac.new(b'WebAppData',TOKEN.encode(),hashlib.sha256).digest()
    payload='\n'.join(f'{k}={v}' for k,v in sorted(fields.items()))
    fields['hash']=hmac.new(secret,payload.encode(),hashlib.sha256).hexdigest()
    return urlencode(fields)

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('DB_PATH',str(tmp_path/'test.db'))
    monkeypatch.setenv('APP_MODE','telegram')
    monkeypatch.setenv('BOT_TOKEN',TOKEN)
    with TestClient(app) as c:
        c.headers['X-Telegram-Init-Data']=signed()
        yield c

def data(**overrides):
    return {'company':'Компания','position':'Стажёр PM','applied_on':'2026-11-04',**overrides}

def test_crud_and_history(client):
    r=client.post('/api/applications',json=data());assert r.status_code==201
    key=r.json()['id']
    assert len(client.get('/api/applications').json())==1
    assert client.put(f'/api/applications/{key}',json=data(status='interview')).status_code==200
    assert [x['status'] for x in client.get(f'/api/applications/{key}/history').json()]==['applied','interview']
    assert client.delete(f'/api/applications/{key}').status_code==204
    assert client.get('/api/applications').json()==[]

def test_other_user_cannot_access(client):
    key=client.post('/api/applications',json=data()).json()['id']
    client.headers['X-Telegram-Init-Data']=signed(99)
    assert client.get('/api/applications').json()==[]
    assert client.put(f'/api/applications/{key}',json=data()).status_code==404
    assert client.delete(f'/api/applications/{key}').status_code==404
    assert client.get(f'/api/applications/{key}/history').status_code==404
    assert 'Компания' not in client.get('/api/export').text

@pytest.mark.parametrize('raw',['', 'hash=wrong&auth_date=1', signed(age=90000), signed(age=-120), signed()+'&hash=duplicate'])
def test_invalid_auth(client,raw):
    client.headers['X-Telegram-Init-Data']=raw
    assert client.get('/api/applications').status_code==401

@pytest.mark.parametrize('change',[{'company':'  '},{'status':'unknown'},{'url':'javascript:alert(1)'},{'applied_on':'tomorrow'},{'notes':'a'*5001}])
def test_validation(client,change):
    assert client.post('/api/applications',json=data(**change)).status_code==422

def test_export_and_erase(client):
    client.post('/api/applications',json=data(company='=HYPERLINK("x")'))
    r=client.get('/api/export')
    assert r.status_code==200 and "'=HYPERLINK" in r.text
    assert client.delete('/api/account').status_code==204
    assert client.get('/api/applications').json()==[]

def test_static_and_health(client):
    assert client.get('/').status_code==200
    assert client.get('/static/app.js').status_code==200
    assert client.get('/health').json()=={'status':'ok'}

def test_demo_loopback_only(client,monkeypatch):
    monkeypatch.setenv('APP_MODE','demo')
    with TestClient(app,client=('198.51.100.1',12345)) as remote:
        assert remote.get('/api/me').status_code==403
