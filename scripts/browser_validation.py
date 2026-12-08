"""Real-browser race and conflict tests against the local validation instance."""
import os
import sys
import uuid
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if not os.environ.get('RS_DATABASE', '').startswith('SistemaRS_Validation_'):
    raise SystemExit('Validation database required.')
import eventlet
eventlet.monkey_patch()
import importlib
module = importlib.import_module(os.environ.get('RS_APP_MODULE', 'app'))
from playwright.sync_api import sync_playwright

db = module._rs_service.connect()
try:
    admin = db.execute('SELECT TOP 1 id FROM users WHERE is_admin=1 ORDER BY id').fetchone()[0]
finally:
    db.close()
cpf = '994' + str(uuid.uuid4().int % 100000000).zfill(8)
created = module._rs_service.save(cpf, {'nome_completo': 'VALIDAÇÃO NAVEGADOR', 'data_nasc': '2000-02-29', 'observacoes': 'Original'},
                                  actor='rs_validation', admin=True, request_id=str(uuid.uuid4()))
cookie = module.app.session_interface.get_signing_serializer(module.app).dumps({'_user_id': str(admin), '_fresh': True})
base = os.environ.get('RS_TEST_URL', 'http://127.0.0.1:5051')
for attempt in range(60):
    try:
        with urllib.request.urlopen(base + '/health/ready', timeout=2) as ready:
            if ready.status == 200:
                break
    except OSError:
        pass
    time.sleep(1)
else:
    raise AssertionError('Validation server did not become ready.')
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel='msedge', headless=True)
    context = browser.new_context(timezone_id='America/Bahia')
    context.add_cookies([{'name': 'session', 'value': cookie, 'url': base}])
    page, other = context.new_page(), context.new_page()
    errors = []
    network = []
    for index, tab in enumerate((page, other), 1):
        if os.environ.get('RS_TEST_NO_CACHE') == '1':
            cdp = context.new_cdp_session(tab)
            cdp.send('Network.enable')
            cdp.send('Network.setCacheDisabled', {'cacheDisabled': True})
        tab.on('pageerror', lambda error: errors.append(error.stack))
        tab.on('console', lambda message: network.append(message.text) if message.type == 'error' else None)
        tab.on('requestfailed', lambda request: network.append(request.url + ': ' + str(request.failure)))
        response = tab.goto(base + '/view_form/' + cpf, wait_until='domcontentloaded', timeout=60000)
        try:
            tab.wait_for_function('window.formManager && window.formManager.ack', timeout=10000)
        except Exception:
            print('BROWSER_INIT', index, response.status, tab.url, errors, network, tab.evaluate("({form:!!document.getElementById('registrationForm'),scripts:[...document.scripts].map(x=>x.src).filter(Boolean),manager:typeof window.FormManager})"), flush=True)
            raise
    assert page.locator('#data_nasc').input_value() == '29/02/2000'
    page.wait_for_function("typeof socket !== 'undefined' && socket.connected", timeout=15000)
    first = [True]
    def delayed_ack(route):
        if first[0]:
            first[0] = False
            response = route.fetch()
            page.locator('[name="observacoes"]').fill('Texto digitado durante o salvamento')
            route.fulfill(response=response)
        else:
            route.continue_()
    page.route('**/auto_save_form/**', delayed_ack)
    page.locator('[name="observacoes"]').fill('Primeiro texto')
    page.wait_for_function("window.formManager.ack.observacoes === 'Texto digitado durante o salvamento' && !window.formManager.inFlight", timeout=45000)
    assert module._rs_service.get(cpf)['observacoes'] == 'Texto digitado durante o salvamento'
    other.locator('[name="observacoes"]').fill('Versão da segunda aba')
    other.locator('#rs-conflict-dialog').wait_for(state='visible', timeout=15000)
    assert other.locator('[name="observacoes"]').input_value() == 'Versão da segunda aba'
    assert module._rs_service.get(cpf)['observacoes'] == 'Texto digitado durante o salvamento'
    row = other.locator('#rs-conflict-dialog tr').filter(has_text='observacoes')
    row.locator('input[type="checkbox"]').check()
    other.get_by_role('button', name='Aplicar campos selecionados').click()
    other.wait_for_function("window.formManager.ack.observacoes === 'Versão da segunda aba' && !window.formManager.inFlight", timeout=30000)
    assert module._rs_service.get(cpf)['observacoes'] == 'Versão da segunda aba'
    lost_operations = []
    def lose_committed_response(route):
        if not lost_operations:
            committed = route.fetch()
            assert committed.status == 200
            lost_operations.append(committed.json()['request_id'])
            route.abort('connectionreset')
        else:
            route.continue_()
    other.route('**/auto_save_form/**', lose_committed_response)
    other.locator('[name="observacoes"]').fill('Resposta perdida após commit')
    other.wait_for_function("window.formManager.ack.observacoes === 'Resposta perdida após commit' && !window.formManager.inFlight", timeout=30000)
    db = module._rs_service.connect()
    try:
        assert db.execute('SELECT COUNT(*) FROM rs_form_operations WHERE request_id=?', lost_operations[0]).fetchone()[0] == 1
    finally:
        db.close()
    if errors:
        print('BROWSER_PAGE_ERRORS', errors)
        raise AssertionError('Browser script errors detected.')
    response = context.request.get(base + '/export_pdf/' + cpf, timeout=60000)
    assert response.status == 200 and response.body().startswith(b'%PDF'), 'PDF export did not return a PDF.'
    for timezone in ('UTC', 'Pacific/Auckland', 'America/Los_Angeles'):
        zone = browser.new_context(timezone_id=timezone)
        zone.add_cookies([{'name': 'session', 'value': cookie, 'url': base}])
        tab = zone.new_page()
        tab.goto(base + '/view_form/' + cpf, wait_until='domcontentloaded')
        assert tab.locator('#data_nasc').input_value() == '29/02/2000', timezone
        zone.close()
    browser.close()
    print('BROWSER_OK: real DOM, birth date in four timezones, editing during save, two-tab conflict, explicit recovery, lost commit response without duplication, Socket.IO, PDF.')
