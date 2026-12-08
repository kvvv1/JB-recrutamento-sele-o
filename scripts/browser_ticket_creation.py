"""Click Verify CPF and Get Ticket against the isolated SQL copy, never production."""
import json
import os
import sys
import time
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from flask import Flask
from playwright.sync_api import sync_playwright
from rs_config import connection

if not os.environ.get('RS_DATABASE', '').startswith('SistemaRS_Validation_'):
    raise SystemExit('An isolated validation database is required.')
base = 'http://127.0.0.1:5052'
for attempt in range(60):
    try:
        urllib.request.urlopen(base + '/health/ready', timeout=2).close()
        break
    except OSError:
        time.sleep(1)
else:
    raise AssertionError('Validation server not ready.')

db = connection()
try:
    admin = db.execute('SELECT TOP 1 id FROM users WHERE is_admin=1 ORDER BY id').fetchone()[0]
finally:
    db.close()
app = Flask(__name__)
app.secret_key = os.environ['SECRET_KEY']
cookie = app.session_interface.get_signing_serializer(app).dumps({'_user_id': str(admin), '_fresh': True})
cpf = '990' + str(uuid.uuid4().int % 1000000).zfill(6)
for count in (9, 10):
    digit = (sum(int(cpf[index]) * (count + 1 - index) for index in range(count)) * 10) % 11
    cpf += str(0 if digit == 10 else digit)
name = 'VALIDACAO BOTAO ' + uuid.uuid4().hex[:8].upper()
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel='msedge', headless=True)
    context = browser.new_context(timezone_id='America/Bahia')
    context.add_cookies([{'name': 'session', 'value': cookie, 'url': base}])
    page = context.new_page()
    errors, dialogs, posts = [], [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('dialog', lambda dialog: (dialogs.append(dialog.message), dialog.dismiss()))
    page.on('request', lambda request: posts.append(request.url) if request.method == 'POST' and request.url.endswith('/create_ticket') else None)
    page.goto(base + '/painel', wait_until='networkidle', timeout=60000)
    page.locator('#category').select_option('Entrevista')
    page.locator('#cpf').fill(cpf)
    page.get_by_role('button', name='Verificar CPF', exact=True).click()
    page.locator('#ticket-form').wait_for(state='visible')
    for field, value in {'name': name, 'data_nasc': '27/12/2004', 'cep': '31030360', 'rua': 'RUA TESTE',
                         'numero': '1', 'complemento': 'TESTE', 'bairro': 'TESTE', 'cidade': 'TESTE',
                         'telefones': '31999999999'}.items():
        page.locator('#ticket-form #' + field).fill(value)
    with page.expect_response(lambda response: response.url.endswith('/create_ticket') and response.request.method == 'POST') as returned:
        page.get_by_role('button', name='Pegar Senha', exact=True).click()
    response = returned.value
    assert response.status == 200 and response.json()['success'], (response.status, response.text())
    ticket = response.json()['ticket']
    page.wait_for_function('document.getElementById("ticket-form").style.display === "none"')
    page.wait_for_timeout(750)
    assert page.locator(f'#ticket-list-waiting tr[data-id="{ticket["id"]}"]').count() == 1
    assert len(posts) == 1 and not errors and not dialogs, (len(posts), errors, dialogs)
    browser.close()
db = connection()
try:
    row = db.execute('SELECT data_nasc,created_at_dt FROM tickets WHERE id=?', ticket['id']).fetchone()
    assert row[0].isoformat() == '2004-12-27' and row[1] is not None
    assert db.execute('SELECT COUNT(*) FROM tickets WHERE cpf=? AND name=?', cpf, name).fetchone()[0] == 1
    form = db.execute('SELECT data_nasc FROM registration_form WHERE cpf_normalizado=?', cpf).fetchone()
    assert form and form[0].isoformat() == '2004-12-27'
finally:
    db.close()
print('TICKET_BROWSER_OK: verify CPF, click Get Ticket, one database ticket, one visible row, linked registration, exact birth date, no JS errors.')
