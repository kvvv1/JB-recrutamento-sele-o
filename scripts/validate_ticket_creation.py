"""Regression test for the complete ticket route with its real SQL date trigger."""
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if not os.environ.get('RS_DATABASE', '').startswith('SistemaRS_Validation_'):
    raise SystemExit('An isolated validation database is required.')
import eventlet
eventlet.monkey_patch()
import app as module
from rs_config import connection

module.app.config['TESTING'] = True
db = connection()
try:
    admin = db.execute('SELECT TOP 1 id FROM users WHERE is_admin=1 ORDER BY id').fetchone()[0]
    assert db.execute("SELECT COUNT(*) FROM sys.triggers WHERE parent_id=OBJECT_ID('dbo.tickets') AND is_disabled=0").fetchone()[0] > 0
finally:
    db.close()

payload = {'category': 'Outros', 'name': 'VALIDACAO EMISSAO ' + uuid.uuid4().hex[:8],
           'cpf': '', 'data_nasc': '2004-12-27', 'priority': '0', 'cep': '', 'rua': '',
           'numero': '', 'complemento': '', 'bairro': '', 'cidade': '', 'telefones': '',
           'especificacao': 'VALIDACAO'}
with module.app.test_client() as client:
    assert client.post('/create_ticket', data=payload).status_code == 401
    with client.session_transaction() as session:
        session['_user_id'] = str(admin)
        session['_fresh'] = True
    invalid = client.post('/create_ticket', data={**payload, 'data_nasc': '2004-02-30'})
    assert invalid.status_code == 400 and invalid.json['code'] == 'validation'
    invalid = client.post('/create_ticket', data={**payload, 'priority': 'invalid'})
    assert invalid.status_code == 400 and invalid.json['code'] == 'validation'
    sockets = module.socketio.test_client(module.app, flask_test_client=client)
    response = client.post('/create_ticket', data=payload)
    assert response.status_code == 200 and response.json['success'], (response.status_code, response.get_json())
    ticket = response.json['ticket']
    assert ticket['data_nasc'] == '2004-12-27'
    assert any(event['name'] == 'new_ticket' and event['args'][0]['id'] == ticket['id'] for event in sockets.get_received())
    sockets.disconnect()

db = connection()
try:
    row = db.execute('SELECT data_nasc,created_at,created_at_dt,status FROM tickets WHERE id=?', ticket['id']).fetchone()
    assert row[0].isoformat() == '2004-12-27' and row[2] is not None and row[3] == 'ESPERA'
    assert str(row[2]) == row[1]
    assert db.execute('SELECT COUNT(*) FROM tickets WHERE name=?', payload['name']).fetchone()[0] == 1
finally:
    db.close()
print('TICKET_CREATE_OK: enabled SQL trigger, committed ticket, exact birth date, typed date, JSON errors, expired session, realtime event.')
