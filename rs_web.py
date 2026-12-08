"""Flask adapters for the shared registration service and private recovery."""
import logging
import re
import uuid
from datetime import date, datetime
from pathlib import Path

import pyodbc
from flask import abort, current_app, flash, g, jsonify, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user
from werkzeug.utils import secure_filename

from rs_forms import FormError, cpf_normalized, public_record, read_row

log = logging.getLogger(__name__)


class RegistrationHandlers:
    def __init__(self, service, recovery, bindings):
        self.service, self.recovery, self.bindings = service, recovery, bindings

    def _id(self):
        value = request.args.get('record_id') or request.form.get('record_id')
        if request.is_json:
            value = (request.get_json(silent=True) or {}).get('record_id', value)
        if value:
            try:
                return int(value)
            except (ValueError, TypeError):
                raise FormError('validation', 'ID da ficha inválido.')
        return None

    def error(self, exc):
        if isinstance(exc, FormError):
            data, status = exc.response(), exc.status
            if hasattr(exc, 'candidates'):
                data['candidates'] = exc.candidates
        elif isinstance(exc, pyodbc.Error):
            detail = str(exc)
            transient = any(code in detail for code in ('1205', '1222', 'HYT00', 'HYT01', '08S01', '08001'))
            data = {'success': False, 'code': 'temporarily_unavailable' if transient else 'database_error',
                    'message': 'Banco temporariamente indisponível.' if transient else 'Não foi possível salvar no banco. O suporte pode localizar a operação pelo identificador.'}
            status = 503 if transient else 500
        else:
            data, status = {'success': False, 'code': 'internal_error', 'message': 'Não foi possível concluir a operação.'}, 500
        data['operation_id'] = getattr(g, 'rs_request_id', str(uuid.uuid4()))
        # Exception types and SQLSTATE are sufficient for operational logs, no payloads.
        sqlstate = str(exc.args[0]) if isinstance(exc, pyodbc.Error) and exc.args else '-'
        sqlcodes = re.findall(r'\((\d{3,5})\)(?=\s*(?:\([A-Za-z]|;|$))', str(exc)) if isinstance(exc, pyodbc.Error) else []
        log.warning('save_failure category=%s type=%s sqlstate=%s sqlcodes=%s operation=%s',
                    data['code'], type(exc).__name__, sqlstate, ','.join(sqlcodes), data['operation_id'])
        if request.method == 'POST':
            try:
                raw = request.get_json(silent=True) if request.is_json else request.form.to_dict(flat=False)
                raw = raw or {}
                cpf_value = raw.get('cpf') or (request.view_args or {}).get('cpf', '')
                if isinstance(cpf_value, list):
                    cpf_value = cpf_value[0] if cpf_value else ''
                cpf = re.sub(r'\D', '', str(cpf_value))
                key = self.recovery.save(cpf, getattr(current_user, 'username', 'unknown'), raw, data['code'])
                data.update(recovery_saved=True, recovery_id=key,
                            recovery_message='Rascunho preservado para comparação e recuperação.')
            except Exception:
                data.update(recovery_saved=False, recovery_message='Não foi possível preservar o rascunho no servidor. Mantenha esta tela aberta.')
                log.error('recovery_write_failed operation=%s', data['operation_id'])
        return jsonify(data), status

    def get(self, cpf):
        try:
            found = self.service.get(cpf, self._id())
            if not found:
                raise FormError('not_found', 'Ficha não encontrada.', 404)
            return jsonify(public_record(found))
        except Exception as exc:
            return self.error(exc)

    def view(self, cpf):
        if request.method == 'POST':
            return self.save(cpf, 'MANUAL')
        try:
            found = self.service.get(cpf, self._id())
            if found:
                data = public_record(found)
            else:
                data = {'cpf': cpf_normalized(cpf), 'created_at': datetime.now().isoformat(' ', 'seconds'),
                        'situacao': 'Não Avaliado', 'recrutador': ''}
                db = self.service.connect()
                try:
                    cur = db.cursor()
                    cur.execute("SELECT TOP 1 * FROM dbo.tickets WHERE CONVERT(varchar(20),REPLACE(REPLACE(cpf,'.',''),'-',''))=? ORDER BY id DESC", data['cpf'])
                    ticket = read_row(cur)
                    if ticket:
                        for source, target in [('name', 'nome_completo'), ('cep', 'cep'), ('rua', 'endereco'), ('numero', 'numero'), ('complemento', 'complemento'), ('bairro', 'bairro'), ('cidade', 'cidade'), ('telefones', 'telefone'), ('data_nasc', 'data_nasc')]:
                            value = ticket.get(source)
                            data[target] = value.isoformat() if isinstance(value, date) else value
                finally:
                    db.close()
            if data.get('data_nasc'):
                from rs_forms import date_only
                data['data_nasc'] = date_only(data['data_nasc']).strftime('%d/%m/%Y')
            for field in ('cargo_pretendido', 'cargo_indicado', 'regioes_preferencia'):
                data[field] = (data.get(field) or '').split(',')
            return render_template('view_registration.html', form_data=data, form=data,
                                   situacao=data.get('situacao'), current_date=datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        except FormError as exc:
            if exc.code == 'ambiguous_cpf':
                return render_template('select_registration.html', cpf=cpf, candidates=exc.candidates), 409
            return self.error(exc)

    def _uploads(self):
        changes, saved_files = {}, []
        for field in ('curriculo', 'formulario_pessoas_inspiram'):
            upload = request.files.get(field) or (request.files.get('file') if field == 'curriculo' else request.files.get('formulario_file'))
            if not upload or not upload.filename:
                continue
            allowed = {'pdf', 'jpg', 'jpeg', 'png', 'webp'}
            if field == 'curriculo':
                allowed |= {'doc', 'docx', 'txt'}
            filename = secure_filename(upload.filename)
            if not filename or filename.rsplit('.', 1)[-1].lower() not in allowed:
                raise FormError('validation', 'Tipo de documento não permitido.', fields={field: 'Arquivo inválido.'})
            upload.stream.seek(0, 2)
            size = upload.stream.tell()
            upload.stream.seek(0)
            if not 0 < size <= 10 * 1024 * 1024:
                raise FormError('validation', 'Envie um arquivo de até 10 MB.', fields={field: 'Tamanho inválido.'})
            # A retry retains the same immutable target; no duplicate copies.
            try:
                operation = str(uuid.UUID(request.form.get('request_id', '')))
            except ValueError:
                raise FormError('reload_required', 'Recarregue a ficha antes de enviar documentos.', 409)
            name = operation + '_' + filename
            destination = Path(current_app.static_folder) / 'uploads' / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not destination.exists():
                temporary = destination.with_suffix(destination.suffix + '.part')
                upload.save(str(temporary))
                temporary.replace(destination)
            changes[field] = name
            saved_files.append(field)
        return changes, saved_files

    def save(self, cpf=None, action='SAVE'):
        try:
            raw = (request.get_json(silent=True) or {}) if request.is_json else request.form.to_dict(flat=False)
            controls = (request.get_json(silent=True) or {}) if request.is_json else request.form
            cpf = cpf or controls.get('cpf')
            patch = raw.get('changes', raw) if request.is_json else raw
            files, _ = self._uploads()
            patch = {**patch, **files}
            result = self.service.save(cpf, patch, actor=current_user.username,
                                       admin=current_user.is_admin, record_id=self._id(),
                                       version=controls.get('version'), request_id=controls.get('request_id'),
                                       action=action, files_allowed=bool(files))
            for field, filename in files.items():
                result.update(filename=filename, url=url_for('static', filename='uploads/' + filename))
            if 'recrutador' in result.get('changed_fields', []):
                socketio = self.bindings.get('socketio')
                if socketio:
                    socketio.emit('recruiter_updated', {'cpf': result['cpf'], 'recrutador': result['values']['recrutador']})
            return jsonify(result)
        except Exception as exc:
            return self.error(exc)

    def create(self):
        try:
            data = (request.get_json(silent=True) or {}) if request.is_json else request.form.to_dict()
            if not str(data.get('nome_completo') or '').strip():
                raise FormError('validation', 'Informe o nome completo.', fields={'nome_completo': 'Nome obrigatório.'})
            cpf = cpf_normalized(data.get('cpf'))
            found = self.service.get(cpf)
            if found:
                raise FormError('already_exists', 'Já existe uma ficha para este CPF.', 409)
            result = self.service.save(cpf, {k: data[k] for k in ('nome_completo', 'data_nasc') if k in data},
                                       actor=current_user.username, admin=current_user.is_admin,
                                       request_id=data.get('request_id') or str(uuid.uuid4()), action='CREATE')
            if request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify(result)
            return redirect(url_for('view_form', cpf=cpf, record_id=result['id']))
        except Exception as exc:
            return self.error(exc)

    def sync(self):
        try:
            raw = request.get_json(silent=True) or {}
            cpf = cpf_normalized(raw.get('cpf'))
            key = self.recovery.save(cpf, current_user.username, raw.get('backup_data', raw), 'client_draft')
            return jsonify(success=True, recovery_id=key, message='Rascunho preservado. Nenhuma ficha foi sobrescrita.')
        except Exception as exc:
            return self.error(exc)

    def ensure_ticket(self, ticket):
        cpf = ticket.get('cpf')
        if not cpf:
            return None
        actor = getattr(current_user, 'username', 'Sistema')
        current = self.service.get(cpf)
        mapping = {'name': 'nome_completo', 'cep': 'cep', 'rua': 'endereco', 'numero': 'numero',
                   'complemento': 'complemento', 'bairro': 'bairro', 'cidade': 'cidade',
                   'telefones': 'telefone', 'recruiter': 'recrutador', 'data_nasc': 'data_nasc'}
        changes = {target: ticket[source] for source, target in mapping.items()
                   if ticket.get(source) and (not current or not current.get(target))}
        if not changes:
            return current
        return self.service.save(cpf, changes, actor=actor, admin=bool(getattr(current_user, 'is_admin', False)),
                                 internal=True, record_id=current['id'] if current else None,
                                 request_id=str(uuid.uuid4()), action='TICKET_LINK')

    def admit_ticket(self, cpf, name, db):
        cpf = cpf_normalized(cpf)
        current = self.service._find(db.cursor(), cpf, lock=True)
        changes = {'admitido': 'Sim'}
        if not current:
            changes['nome_completo'] = name or ''
        return self.service.save(cpf, changes, actor=getattr(current_user, 'username', 'Sistema'),
                                 admin=True, internal=True, record_id=current['id'] if current else None,
                                 request_id=str(uuid.uuid4()), action='TICKET_ADMISSION', transaction=db)

    def ticket_get(self, ticket_id):
        db = self.service.connect()
        try:
            cursor = db.cursor()
            cursor.execute('SELECT * FROM dbo.tickets WHERE id=?', ticket_id)
            ticket = read_row(cursor)
            if not ticket:
                raise FormError('not_found', 'Ticket não encontrado.', 404)
            return jsonify(ticket)
        except Exception as exc:
            return self.error(exc)
        finally:
            db.close()

    def ticket_update(self):
        from rs_forms import date_only
        db = self.service.connect()
        try:
            try:
                ticket_id = int(request.form.get('ticket_id', ''))
            except ValueError:
                raise FormError('validation', 'ID do ticket inválido.')
            cursor = db.cursor()
            cursor.execute('SELECT * FROM dbo.tickets WITH (UPDLOCK,HOLDLOCK) WHERE id=?', ticket_id)
            current = read_row(cursor)
            if not current:
                raise FormError('not_found', 'Ticket não encontrado.', 404)
            allowed = {'name', 'category', 'priority', 'cpf', 'cep', 'rua', 'numero', 'complemento', 'bairro', 'cidade', 'telefones', 'especificacao', 'data_nasc', 'recruiter'}
            patch = {key: value for key, value in request.form.items() if key in allowed}
            if 'data_nasc' in patch:
                try:
                    patch['data_nasc'] = date_only(patch['data_nasc'])
                except ValueError as exc:
                    raise FormError('validation', 'Data de nascimento inválida.', fields={'data_nasc': str(exc)})
            if 'cpf' in patch:
                patch['cpf'] = cpf_normalized(patch['cpf'])
            if 'priority' in patch:
                if patch['priority'] not in {'0', '1'}:
                    raise FormError('validation', 'Prioridade inválida.')
                patch['priority'] = int(patch['priority'])
            if patch.get('category', current['category']) != current['category']:
                patch['ticket_number'] = self.bindings['generate_ticket_number'](patch['category'])
            if patch:
                cursor.execute('UPDATE dbo.tickets SET ' + ','.join('[' + k + ']=?' for k in patch) + ' WHERE id=?', list(patch.values()) + [ticket_id])
            db.commit()
            flash('Ticket atualizado com sucesso.', 'success')
            return redirect(url_for('painel'))
        except Exception as exc:
            db.rollback()
            return self.error(exc)
        finally:
            db.close()

    def recovery_page(self):
        if not current_user.is_admin:
            abort(403)
        cpf = re.sub(r'\D', '', request.args.get('cpf', ''))
        try:
            page = max(1, int(request.args.get('page', 1)))
        except ValueError:
            page = 1
        return render_template('recovery_catalog.html', catalog=self.recovery.list(cpf, page), cpf=cpf)

    def recovery_detail(self, key):
        if not current_user.is_admin:
            abort(403)
        draft = self.recovery.get(key)
        if not draft:
            abort(404)
        data = draft['data']
        from rs_recovery import unwrap_legacy
        patch = data.get('changes') or unwrap_legacy(data)
        cpf = draft['cpf']
        try:
            record_id = request.args.get('record_id') or request.form.get('record_id')
            current = self.service.get(cpf, record_id)
            if request.method == 'POST':
                selected = request.form.getlist('fields')
                allowed = {k: patch[k] for k in selected if k in patch and k in self.service.schema() and k not in {'curriculo', 'formulario_pessoas_inspiram'}}
                if not allowed:
                    raise FormError('validation', 'Selecione os campos que deseja recuperar.')
                self.service.save(cpf, allowed, actor=current_user.username, admin=True,
                                  record_id=current['id'] if current else None,
                                  version=request.form.get('version'), request_id=request.form.get('request_id'),
                                  action='RECOVERY:' + key[:12])
                flash('Campos selecionados recuperados com histórico.', 'success')
                return redirect(url_for('rs_recovery_detail', key=key, record_id=current['id'] if current else None))
            choices = {k: {'draft': v, 'current': public_record(current).get(k) if current else None}
                       for k, v in patch.items() if k in self.service.schema() and k in __import__('rs_forms').EDITABLE}
            return render_template('recovery_compare.html', draft=draft, choices=choices,
                                   record=public_record(current) if current else {}, request_id=str(uuid.uuid4()))
        except Exception as exc:
            return self.error(exc)


def install(app, handlers, login_required):
    # Avoid conditional file wrappers on Eventlet/Windows. Versioned local assets
    # can be cached by browsers; an explicit refresh receives a complete file.
    def static_asset(filename):
        return send_from_directory(app.static_folder, filename, conditional=False, max_age=3600)
    app.view_functions['static'] = static_asset
    @app.before_request
    def private_legacy_paths():
        if request.path.startswith(('/static/backups/', '/static/errors/')):
            abort(404)

    @app.route('/health/live')
    def rs_live():
        return jsonify(status='ok')

    @app.route('/health/ready')
    def rs_ready():
        db = None
        try:
            db = handlers.service.connect()
            db.cursor().execute('SELECT TOP 1 rs_version FROM dbo.registration_form').fetchone()
            return jsonify(status='ok', database='available')
        except Exception:
            return jsonify(status='unavailable'), 503
        finally:
            if db:
                db.close()

    app.add_url_rule('/admin/recovery/<key>', 'rs_recovery_detail', login_required(handlers.recovery_detail), methods=['GET', 'POST'])
    @app.context_processor
    def rs_client_context():
        return {'rs_actor': getattr(current_user, 'username', ''), 'rs_asset_version': '20261116.1'}

    @app.after_request
    def security_headers(response):
        if request.path.startswith(('/admin/recovery', '/admin/backups', '/get_registration', '/view_')):
            response.headers['Cache-Control'] = 'no-store'
        return response
