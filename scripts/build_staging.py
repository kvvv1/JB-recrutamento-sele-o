"""Build a reviewable candidate without making the running debug server reload."""
import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_config import ROOT, PRIVATE_DIR


def build():
    source = (ROOT / 'app.py').read_text(encoding='utf-8')
    if '_rs_handlers = _RSHandlers' in source:
        raise SystemExit('Transition already published. Edit app.py directly; do not regenerate from migrated code.')
    lines = source.splitlines(keepends=True)
    tree = ast.parse(source)
    replacements = {
        'get_sql_server_connection': 'return _rs_tracked_connection(_rs_connection)',
        'get_jbc_connection': 'return _rs_tracked_connection(_rs_connection, secondary=True)',
        'determinar_situacao': 'return _rs_situation(form_data)',
        'salvar_ficha_log': "logger.info('registration_saved fields=%s', len(dados))",
        'format_date': "return _rs_date_only(date_value).strftime('%d/%m/%Y') if date_value else 'Data não disponível'",
        'auto_save_form': "return _rs_handlers.save(cpf, 'AUTO-SAVE')",
        'submit_form': "return _rs_handlers.save(action='SUBMIT')",
        'view_form': 'return _rs_handlers.view(cpf)',
        'view_registration': 'return _rs_handlers.view(cpf)',
        'update_form': "return _rs_handlers.save(cpf, 'MANUAL') if request.method == 'POST' else _rs_handlers.view(cpf)",
        'update_registration': "return _rs_handlers.save(action='EDIT')",
        'get_registration': 'return _rs_handlers.get(cpf)',
        'get_ticket': 'return _rs_handlers.ticket_get(ticket_id)',
        'update_ticket': 'return _rs_handlers.ticket_update()',
        'get_candidate_by_cpf': 'return _rs_service.get(cpf, request.args.get("record_id"))',
        'set_recruiter': "return _rs_handlers.save(action='RECRUITER')",
        'create_ficha_manual': 'return _rs_handlers.create()',
        'create_final_manual': 'return _rs_handlers.create()',
        'upload_curriculo': "return _rs_handlers.save(action='UPLOAD')",
        'upload_formulario_pessoas_inspiram': "return _rs_handlers.save(action='UPLOAD')",
        'sync_local_backup': 'return _rs_handlers.sync()',
        'admin_backups': 'return _rs_handlers.recovery_page()',
        'admin_recovery': 'return _rs_handlers.recovery_page()',
        '_processar_arquivo_erro': "return {'success': False, 'message': 'Use a comparação no catálogo de recuperação.'}",
        '_processar_arquivo_backup': "return {'success': False, 'message': 'Use a comparação no catálogo de recuperação.'}",
        'ensure_registration_form_for_ticket': 'return _rs_handlers.ensure_ticket(ticket_info)',
        'save_registration_form_from_ticket': 'return _rs_handlers.ensure_ticket(ticket)',
        'save_registration_form': 'return _rs_handlers.ensure_ticket(ticket_data)',
        'manage_candidates': "return redirect(url_for('banco_rs')) if request.method == 'GET' else _rs_handlers.error(__import__('rs_forms').FormError('reload_required', 'Abra a ficha completa para editar com controle de versão.', 409))",
        'view_or_fill_inscription': '''db = get_sql_server_connection()
try:
    ticket = db.cursor().execute('SELECT cpf FROM tickets WHERE id=?', (id,)).fetchone()
    if not ticket:
        abort(404)
    return _rs_handlers.view(ticket[0])
finally:
    db.close()''',
        'load_user': '''db = get_sql_server_connection()
try:
    user_row = db.cursor().execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone()
    return User(user_row[0],user_row[1],user_row[2],user_row[3],user_row[4],user_row[5]) if user_row else None
finally:
    db.close()''',
    }
    edits, replaced = [], []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in replacements:
            start = node.body[0].lineno - 1
            edits.append((start, node.end_lineno, ''.join('    ' + line + '\n' for line in replacements[node.name].splitlines())))
            replaced.append((start, node.end_lineno))
            if node.name in {'get_registration', 'update_registration', 'get_ticket', 'update_ticket'} and not any(ast.unparse(d) == 'login_required' for d in node.decorator_list):
                edits.append((node.lineno - 1, node.lineno - 1, '@login_required\n'))
        if isinstance(node, ast.FunctionDef) and node.name == 'conclude_ticket':
            for inner in ast.walk(node):
                if isinstance(inner, ast.If) and ast.unparse(inner.test) == "category == 'Admissão' and cpf":
                    edits.append((inner.lineno - 1, inner.end_lineno, "        if category == 'Admissão' and cpf:\n            _rs_handlers.admit_ticket(cpf, name, db)\n"))
                    replaced.append((inner.lineno - 1, inner.end_lineno))
    # Avoid legacy logs containing entire forms, credentials, or SQL parameter values.
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == 'print':
            index = node.lineno - 1
            if not any(a <= index < b for a, b in replaced):
                indent = re.match(r'\s*', lines[index]).group()
                edits.append((index, node.end_lineno, indent + "logger.debug('legacy_event line=%s', " + str(node.lineno) + ")\n"))
    for start, end, value in sorted(edits, key=lambda item: (item[0], item[1]), reverse=True):
        lines[start:end] = [value]
    source = ''.join(lines)
    # Route all remaining ODBC connections through the configured timeouts and
    # validation database override, removing legacy embedded credentials.
    current_tree = ast.parse(source)
    current_lines = source.splitlines(keepends=True)
    connection_edits = []
    for function in [n for n in current_tree.body if isinstance(n, ast.FunctionDef)]:
        assignments = {n.targets[0].id: n for n in ast.walk(function)
                       if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
        for node in ast.walk(function):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == 'pyodbc' and node.func.attr == 'connect':
                assignment = assignments.get(node.args[0].id) if node.args and isinstance(node.args[0], ast.Name) else None
                if not assignment or not isinstance(assignment.value, ast.Constant):
                    raise RuntimeError('Unresolved ODBC connection in ' + function.name)
                config = assignment.value.value
                database = re.search(r'(?i)DATABASE=([^;]+)', config)
                if not database:
                    raise RuntimeError('Unresolved database in ' + function.name)
                secondary = database[1].lower() != 'sistemars'
                if node.lineno != node.end_lineno:
                    raise RuntimeError('Unexpected multi-line ODBC call')
                line = current_lines[node.lineno - 1]
                current_lines[node.lineno - 1] = line[:node.col_offset] + f'_rs_connection(secondary={secondary})' + line[node.end_col_offset:]
                indent = re.match(r'\s*', current_lines[assignment.lineno - 1]).group()
                connection_edits.append((assignment.lineno - 1, assignment.end_lineno, indent + '# Connection settings are loaded from the protected runtime configuration.\n'))
    for a, b, value in sorted(set(connection_edits), reverse=True):
        current_lines[a:b] = [value]
    source = ''.join(current_lines)
    source = source.replace('    sincronizar_banco(cursor, db)', '    # Situations are persisted on actual edits, never by opening a list.')
    source = source.replace('    atualizar_situacao_em_massa(cursor, db)', '    # No full-table UPDATE on a GET request.')
    source = source.replace("order_by_clause = 'ORDER BY created_at ASC'", "order_by_clause = 'ORDER BY created_at ASC, id ASC'")
    source = source.replace("order_by_clause = 'ORDER BY created_at DESC'", "order_by_clause = 'ORDER BY created_at DESC, id DESC'")
    imports = '''import logging
logger = logging.getLogger(__name__)
from rs_config import ROOT as _RS_ROOT, PRIVATE_DIR as _RS_PRIVATE, connection as _rs_connection
from rs_forms import FormService as _RSFormService, situation as _rs_situation, date_only as _rs_date_only
from rs_recovery import RecoveryStore as _RSRecoveryStore
from rs_web import RegistrationHandlers as _RSHandlers, install as _rs_install
from rs_observability import configure as _rs_observe, tracked_connection as _rs_tracked_connection
'''
    source = imports + source
    source = source.replace("app = Flask(__name__, static_folder='static')", "app = Flask(__name__, root_path=str(_RS_ROOT), static_folder=str(_RS_ROOT / 'static'), template_folder=os.environ.get('RS_TEMPLATE_DIR', str(_RS_ROOT / 'templates')))")
    source = source.replace("app.config['SECRET_KEY'] = 'secret!'", "app.config['SECRET_KEY'] = os.environ['SECRET_KEY']")
    source = source.replace("logo_url = 'https://jbconservadora.com.br/wp-content/uploads/2020/09/logo-final-jb.png'", "logo_url = (_RS_ROOT / 'static' / 'images' / 'logo.png').as_uri()")
    source = source.replace("os.environ.get('FLASK_DEBUG', '1')", "os.environ.get('FLASK_DEBUG', '0')")
    source = source.replace('socketio.run(app, host=bind_host, port=port, debug=debug)', 'socketio.run(app, host=bind_host, port=port, debug=False, use_reloader=False, log_output=False)')
    # Schema additions are append-only; existing ticket tuple positions are preserved.
    parsed = ast.parse(source)
    painel = next(n for n in parsed.body if isinstance(n, ast.FunctionDef) and n.name == 'painel')
    old_painel = ast.get_source_segment(source, painel)
    new_painel = old_painel
    for legacy, typed in [('created_at', 'created_at_dt'), ('called_at', 'called_at_dt'), ('concluded_at', 'concluded_at_dt')]:
        new_painel = new_painel.replace(f'CONVERT(DATE, {legacy}) = ?', f'{typed} >= ? AND {typed} < DATEADD(day,1,?)')
    # Repeated day parameters in the affected painel queries are expanded below.
    new_painel = new_painel.replace("('ESPERA', today)", "('ESPERA', today, today)").replace("('CHAMADO', today)", "('CHAMADO', today, today)").replace("('CONCLUIDO', today)", "('CONCLUIDO', today, today)")
    new_painel = new_painel.replace('(category, \'ESPERA\', today)', '(category, \'ESPERA\', today, today)')
    # Specific count query; do not change parameters in unrelated routes.
    new_painel = new_painel.replace("'SELECT COUNT(*) FROM dbo.tickets WHERE created_at_dt >= ? AND created_at_dt < DATEADD(day,1,?)',\n\n        (today,)", "'SELECT COUNT(*) FROM dbo.tickets WHERE created_at_dt >= ? AND created_at_dt < DATEADD(day,1,?)',\n\n        (today, today)")
    panel_lines = new_painel.splitlines(keepends=True)
    panel_edits = []
    for node in ast.walk(ast.parse(new_painel)):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id == 'counts':
                panel_edits.append((node.lineno - 1, node.end_lineno, "    counts = {category: sum(1 for ticket in waiting_tickets if ticket.category == category) for category in categories}\n"))
            elif node.targets[0].id == 'total_concluido':
                panel_edits.append((node.lineno - 1, node.end_lineno, "    total_concluido = len(concluded_tickets)\n"))
    for a, b, value in sorted(panel_edits, reverse=True):
        panel_lines[a:b] = [value]
    new_painel = ''.join(panel_lines)
    source = source.replace(old_painel, new_painel)
    extension = '''
_rs_service = _RSFormService(_rs_connection)
_rs_recovery_path = os.environ.get('RS_RECOVERY_DIR') or (_RS_PRIVATE / ('validation_recovery' if os.environ.get('RS_DATABASE', '').startswith('SistemaRS_Validation_') else 'recovery'))
_rs_recovery = _RSRecoveryStore(_rs_recovery_path)
_rs_handlers = _RSHandlers(_rs_service, _rs_recovery, globals())
_rs_observe(app, _RS_PRIVATE / 'logs')
_rs_install(app, _rs_handlers, login_required)
_rs_json_default = app.json.default
def _rs_json_value(value):
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    return _rs_json_default(value)
app.json.default = _rs_json_value
@login_manager.unauthorized_handler
def _rs_login_expired():
    if request.method == 'POST' or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify(success=False, code='session_expired', message='Sessão expirada. Entre novamente e compare o rascunho antes de salvar.'), 401
    return redirect(url_for('login', next=request.url))
'''
    source = source.replace('if __name__ == "__main__":', extension + '\nif __name__ == "__main__":')
    ast.parse(source)
    target = PRIVATE_DIR / 'staging_app.py'
    target.write_text(source, encoding='utf-8')
    print('Staging application built; original app.py unchanged.')


if __name__ == '__main__':
    build()
