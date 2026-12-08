"""Read-only production acceptance checks; never creates candidate records."""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import psutil
from flask import Flask
from rs_config import PRIVATE_DIR, connection

db = connection('SistemaRS')
try:
    admin = db.execute('SELECT TOP 1 id FROM users WHERE is_admin=1 ORDER BY id').fetchone()[0]
    privileges = db.execute("SELECT IS_SRVROLEMEMBER('sysadmin'),IS_MEMBER('db_datareader'),IS_MEMBER('db_datawriter')").fetchone()
finally:
    db.close()
app = Flask(__name__)
app.secret_key = os.environ['SECRET_KEY']
cookie = app.session_interface.get_signing_serializer(app).dumps({'_user_id': str(admin), '_fresh': True})
base = 'http://127.0.0.1:5050'

def get(route, authenticated=True):
    headers = {'Cookie': 'session=' + cookie} if authenticated else {}
    with urllib.request.urlopen(urllib.request.Request(base + route, headers=headers), timeout=30) as response:
        return response.read(), response.status

ready = json.loads(get('/health/ready', False)[0])
assert ready['status'] == 'ok'
maria = json.loads(get('/get_registration/02401052658?record_id=19865')[0])
assert maria['id'] == 19865 and maria['admitido'] == 'Não' and maria['situacao'] == 'Em Verificação'
assert maria['data_nasc'] is None or len(maria['data_nasc']) == 10
for route in ('/view_form/02401052658?record_id=19865', '/painel', '/banco_rs', '/admin/backups?cpf=02401052658'):
    assert get(route)[1] == 200
pdf, status = get('/export_pdf/02401052658')
assert status == 200 and pdf.startswith(b'%PDF')
try:
    get('/static/backups/any.json', False)
    raise AssertionError('Private backup path served.')
except urllib.error.HTTPError as error:
    assert error.code == 404
pid = next(c.pid for c in psutil.net_connections('tcp') if c.status == 'LISTEN' and c.laddr.port == 5050)
process = psutil.Process(pid)
result = {'checked_at': datetime.now().isoformat(), 'health': True, 'maria_admission_corrected': True,
          'authenticated_pages': True, 'pdf': True, 'private_paths_blocked': True,
          'sql_sysadmin': int(privileges[0]), 'sql_reader': int(privileges[1]), 'sql_writer': int(privileges[2]),
          'pid': pid, 'cpu_one_core_percent': process.cpu_percent(interval=3),
          'rss_mb': round(process.memory_info().rss / 1024**2, 2), 'threads': process.num_threads(),
          'handles': process.num_handles(), 'tcp_connections': len(process.net_connections('tcp'))}
(PRIVATE_DIR / 'reports' / 'production_acceptance.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result))
