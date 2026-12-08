"""Twenty authenticated sessions, real HTTP/SQL; only an isolated DB is writable."""
import json
import os
import statistics
import sys
import time
import uuid
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import psutil
from flask import Flask
from rs_config import PRIVATE_DIR, connection
from rs_forms import FormService

if not os.environ.get('RS_DATABASE', '').startswith('SistemaRS_Validation_'):
    raise SystemExit('Validation database required.')
base = os.environ.get('RS_TEST_URL', 'http://127.0.0.1:5051')
port = int(base.rsplit(':', 1)[1])
pid = next(c.pid for c in psutil.net_connections('tcp') if c.status == 'LISTEN' and c.laddr.port == port)
process = psutil.Process(pid)
service = FormService(connection)
db = connection()
try:
    admin = db.execute('SELECT TOP 1 id FROM users WHERE is_admin=1 ORDER BY id').fetchone()[0]
finally:
    db.close()
signer_app = Flask(__name__)
signer_app.secret_key = os.environ['SECRET_KEY']
cookie = signer_app.session_interface.get_signing_serializer(signer_app).dumps({'_user_id': str(admin), '_fresh': True})

def snapshot():
    return {'cpu_one_core_percent': process.cpu_percent(interval=2),
            'rss_mb': round(process.memory_info().rss / 1024**2, 2),
            'threads': process.num_threads(), 'handles': process.num_handles(),
            'tcp_connections': len(process.net_connections('tcp'))}

def sql_sessions():
    db = connection(admin=True)
    try:
        return db.execute("SELECT COUNT(*) FROM sys.dm_exec_sessions WHERE login_name='SistemaRS_App_20261116'").fetchone()[0]
    finally:
        db.close()

before = snapshot()
before['sql_app_sessions'] = sql_sessions()
prepared = []
for index in range(20):
    cpf = '992' + str(uuid.uuid4().int % 100000000).zfill(8)
    prepared.append((cpf, service.save(cpf, {'nome_completo': 'VALIDACAO CARGA'}, actor='rs_validation', admin=True, request_id=str(uuid.uuid4()))))
barrier = Barrier(20)

def session_work(item):
    cpf, state = item
    timings = []
    class Session:
        def send(self, route, data=None):
            request = urllib.request.Request(base + route, data=json.dumps(data).encode() if data else None,
                                             headers={'Cookie': 'session=' + cookie, 'Content-Type': 'application/json'})
            with urllib.request.urlopen(request, timeout=40) as response:
                return response.status, response.read()
    session = Session()
    if session:
        barrier.wait(timeout=30)
        for iteration in range(3):
            for route in ('/view_form/' + cpf, '/painel'):
                start = time.perf_counter()
                status, body = session.send(route)
                assert status == 200, (route.split('/')[1], status)
                timings.append((time.perf_counter() - start) * 1000)
            start = time.perf_counter()
            status, body = session.send('/auto_save_form/' + cpf,
                                    {'record_id': state['id'], 'version': state['version'],
                                          'request_id': str(uuid.uuid4()), 'changes': {'observacoes': 'Carga ' + str(iteration)}})
            assert status == 200, status
            state = json.loads(body)
            assert state['success']
            timings.append((time.perf_counter() - start) * 1000)
    return timings

cpu_start = process.cpu_times()
start = time.perf_counter()
with ThreadPoolExecutor(max_workers=20) as pool:
    timings = [value for batch in pool.map(session_work, prepared) for value in batch]
elapsed = time.perf_counter() - start
cpu_end = process.cpu_times()
after = snapshot()
time.sleep(10)
idle = snapshot()
idle['sql_app_sessions'] = sql_sessions()
result = {'sessions': 20, 'requests': len(timings), 'errors': 0, 'elapsed_seconds': round(elapsed, 2),
          'latency_p50_ms': round(statistics.median(timings), 2),
          'latency_p95_ms': round(sorted(timings)[int(len(timings) * .95) - 1], 2),
          'cpu_load_one_core_percent': round(100 * (cpu_end.user + cpu_end.system - cpu_start.user - cpu_start.system) / elapsed, 2),
          'before': before, 'after': after, 'idle_10s': idle}
folder = PRIVATE_DIR / 'reports'
folder.mkdir(exist_ok=True)
(folder / 'load_validation.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result))
