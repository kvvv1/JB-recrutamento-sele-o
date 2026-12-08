"""Exercise the real staged Flask routes against the isolated validation DB."""
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if not os.environ.get('RS_DATABASE', '').startswith('SistemaRS_Validation_'):
    raise SystemExit('Validation database required.')
os.environ.setdefault('RS_TEMPLATE_DIR', str(Path(__file__).resolve().parents[1] / 'templates'))
import eventlet
eventlet.monkey_patch()
import importlib
module = importlib.import_module(os.environ.get('RS_APP_MODULE', 'app'))

module.app.config.update(TESTING=True)
db = module._rs_service.connect()
try:
    admin = db.execute('SELECT TOP 1 id FROM users WHERE is_admin=1 ORDER BY id').fetchone()[0]
    ticket = db.execute('SELECT TOP 1 id FROM tickets WHERE data_nasc IS NOT NULL ORDER BY id DESC').fetchone()[0]
finally:
    db.close()
cpf = '993' + str(uuid.uuid4().int % 100000000).zfill(8)
created = module._rs_service.save(cpf, {'nome_completo': 'VALIDAÇÃO WEB', 'data_nasc': '2000-02-29'},
                                  actor='rs_validation', admin=True, request_id=str(uuid.uuid4()))
with module.app.test_client() as client:
    assert client.get('/health/ready').status_code == 200
    assert client.post('/auto_save_form/' + cpf, data={'observacoes': 'Sem sessão'}).status_code == 401
    with client.session_transaction() as session:
        session['_user_id'] = str(admin)
        session['_fresh'] = True
    response = client.get('/view_form/' + cpf)
    assert response.status_code == 200, response.status_code
    assert b'data-version="' + created['version'].encode() + b'"' in response.data
    assert b'rs_form_manager.js' in response.data and b'js/auto_sav.js' not in response.data
    data = {'observacoes': 'Teste web\nTexto preservado', 'record_id': created['id'],
            'version': created['version'], 'request_id': str(uuid.uuid4())}
    saved = client.post('/auto_save_form/' + cpf, data=data)
    assert saved.status_code == 200, saved.json
    conflict = client.post('/auto_save_form/' + cpf, data={**data, 'request_id': str(uuid.uuid4()), 'observacoes': 'Antigo'})
    assert conflict.status_code == 409 and conflict.json['code'] == 'conflict', conflict.json
    assert conflict.json['recovery_saved']
    assert client.get('/admin/backups?cpf=' + cpf).status_code == 200
    assert client.get('/admin/recovery/' + conflict.json['recovery_id']).status_code == 200
    assert client.get('/get_ticket/' + str(ticket)).json['data_nasc'][4] == '-'
    for route in ['/painel', '/banco_rs']:
        response = client.get(route)
        assert response.status_code == 200, (route, response.status_code)
    stale = client.post('/update_form/' + cpf, data={'observacoes': 'Cliente antigo'})
    assert stale.status_code == 409 and stale.json['code'] == 'reload_required'
    assert client.get('/static/backups/any.json').status_code == 404
    asset = client.get('/static/js/rs_form_manager.js')
    refreshed = client.get('/static/js/rs_form_manager.js', headers={'If-None-Match': asset.headers['ETag']})
    assert refreshed.status_code == 200 and refreshed.data == asset.data
    print('WEB_SMOKE_OK: authentication, view, save, conflict, recovery, dates, dashboard, search, legacy client.')
