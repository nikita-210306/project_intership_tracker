"""Run: py -m uvicorn app.main:app --host 127.0.0.1 --port 8000."""
import csv
import hashlib
import hmac
import io
import json
import os
import sqlite3
import time
from contextlib import contextmanager, asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qsl, urlsplit

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / '.env')
STATUSES = ('applied', 'test', 'interview', 'offer', 'rejected')

def mode():
    value = os.getenv('APP_MODE', 'demo')
    if value not in ('demo', 'telegram'):
        raise RuntimeError('APP_MODE must be demo or telegram')
    return value

@contextmanager
def db():
    path = Path(os.getenv('DB_PATH', 'data/tracker.db'))
    if not path.is_absolute():
        path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    try:
        with con:
            yield con
    finally:
        con.close()

@asynccontextmanager
async def lifespan(app):
    if mode() == 'telegram' and not os.getenv('BOT_TOKEN'):
        raise RuntimeError('BOT_TOKEN is required in telegram mode')
    with db() as con:
        con.executescript((ROOT / 'schema.sql').read_text(encoding='utf-8'))
    yield

app = FastAPI(title='Отклик — трекер стажировок', version='1.0.0', lifespan=lifespan)

@app.middleware('http')
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response

def validate_telegram(raw: str, token: str) -> int:
    try:
        pairs = parse_qsl(raw, keep_blank_values=True, strict_parsing=True)
        fields = dict(pairs)
        if len(pairs) != len(fields):
            raise ValueError('duplicate fields')
        given = fields.pop('hash')
        payload = '\n'.join(f'{k}={v}' for k, v in sorted(fields.items()))
        secret = hmac.new(b'WebAppData', token.encode(), hashlib.sha256).digest()
        expected = hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(given, expected):
            raise ValueError('signature')
        age = time.time() - int(fields['auth_date'])
        if age < -30 or age > int(os.getenv('INIT_DATA_MAX_AGE', '86400')):
            raise ValueError('expired')
        user_id = json.loads(fields['user'])['id']
        if type(user_id) is not int or user_id <= 0 or user_id > 2**63-1:
            raise ValueError('user')
        return user_id
    except (ValueError, KeyError, TypeError, OverflowError):
        raise HTTPException(401, 'Откройте трекер заново через Telegram-бота')

def current_user(request: Request, x_telegram_init_data: str = Header(default='')) -> int:
    if mode() == 'demo':
        # Demo access is deliberately limited to loopback; never publish this mode.
        if not request.client or request.client.host not in ('127.0.0.1', '::1', 'testclient'):
            raise HTTPException(403, 'Демо доступно только локально')
        user_id = 1
    else:
        if len(x_telegram_init_data) > 16384:
            raise HTTPException(401, 'Некорректные данные Telegram')
        user_id = validate_telegram(x_telegram_init_data, os.getenv('BOT_TOKEN', ''))
    with db() as con:
        con.execute('INSERT OR IGNORE INTO users(id) VALUES (?)', (user_id,))
    return user_id

class ApplicationInput(BaseModel):
    model_config = {'extra': 'forbid', 'str_strip_whitespace': True}
    company: str = Field(min_length=1, max_length=120)
    position: str = Field(min_length=1, max_length=160)
    url: str = Field(default='', max_length=2048)
    status: Literal['applied','test','interview','offer','rejected'] = 'applied'
    applied_on: date
    deadline: date | None = None
    next_action: str = Field(default='', max_length=300)
    notes: str = Field(default='', max_length=5000)

    @field_validator('url')
    @classmethod
    def safe_url(cls, value):
        if value:
            parsed = urlsplit(value)
            if parsed.scheme not in ('https', 'http') or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError('Нужна ссылка http:// или https:// без логина и пароля')
        return value

def event(con, user, name):
    con.execute('INSERT INTO events(user_id,name) VALUES (?,?)', (user, name))

def owned(con, app_id, user):
    row = con.execute('SELECT * FROM applications WHERE id=? AND user_id=?', (app_id, user)).fetchone()
    if row is None:
        raise HTTPException(404, 'Отклик не найден')
    return dict(row)

@app.get('/api/me')
def me(user: int = Depends(current_user)):
    with db() as con:
        event(con, user, 'tracker_opened')
    return {'id': user, 'mode': mode()}

@app.get('/api/applications')
def listing(user: int = Depends(current_user)):
    with db() as con:
        return [dict(r) for r in con.execute('SELECT * FROM applications WHERE user_id=? ORDER BY applied_on DESC,id DESC', (user,))]

@app.post('/api/applications', status_code=201)
def create(data: ApplicationInput, user: int = Depends(current_user)):
    values = data.model_dump(mode='json')
    with db() as con:
        columns = ','.join(values)
        cursor = con.execute(f'INSERT INTO applications(user_id,{columns}) VALUES ({",".join("?" for _ in range(len(values)+1))})', (user, *values.values()))
        app_id = cursor.lastrowid
        con.execute('INSERT INTO status_history(application_id,status) VALUES (?,?)', (app_id, data.status))
        event(con, user, 'application_created')
        return owned(con, app_id, user)

@app.put('/api/applications/{app_id}')
def update(app_id: int, data: ApplicationInput, user: int = Depends(current_user)):
    values = data.model_dump(mode='json')
    with db() as con:
        previous = owned(con, app_id, user)
        assignments = ','.join(f'{key}=?' for key in values)
        con.execute(f"UPDATE applications SET {assignments},updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND user_id=?", (*values.values(), app_id, user))
        if previous['status'] != data.status:
            con.execute('INSERT INTO status_history(application_id,status) VALUES (?,?)', (app_id, data.status))
            event(con, user, 'status_changed')
        return owned(con, app_id, user)

@app.delete('/api/applications/{app_id}', status_code=204)
def delete(app_id: int, user: int = Depends(current_user)):
    with db() as con:
        owned(con, app_id, user)
        con.execute('DELETE FROM applications WHERE id=? AND user_id=?', (app_id, user))
        event(con, user, 'application_deleted')

@app.get('/api/applications/{app_id}/history')
def history(app_id: int, user: int = Depends(current_user)):
    with db() as con:
        owned(con, app_id, user)
        return [dict(r) for r in con.execute('SELECT status,created_at FROM status_history WHERE application_id=? ORDER BY id', (app_id,))]

@app.get('/api/export')
def export(user: int = Depends(current_user)):
    rows = listing(user)
    keys = ['company','position','status','applied_on','deadline','next_action','url','notes']
    out = io.StringIO(newline='')
    writer = csv.writer(out, delimiter=';')
    writer.writerow(keys)
    for row in rows:
        # Prevent spreadsheet formula injection when opening the export in Excel.
        writer.writerow("'" + str(row[k]) if str(row[k] or '').lstrip().startswith(('=','+','-','@')) else (row[k] or '') for k in keys)
    return Response('\ufeff' + out.getvalue(), media_type='text/csv; charset=utf-8', headers={'Content-Disposition':'attachment; filename="applications.csv"'})

@app.delete('/api/account', status_code=204)
def erase(user: int = Depends(current_user)):
    with db() as con:
        con.execute('DELETE FROM users WHERE id=?', (user,))

@app.get('/health')
def health():
    with db() as con:
        con.execute('SELECT 1')
    return {'status':'ok'}

@app.get('/')
def home():
    return FileResponse(ROOT / 'static/index.html')

app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')
