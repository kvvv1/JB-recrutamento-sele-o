"""Transactional registration persistence, compatible with SQL Server 2008."""
import hashlib
import json
import re
import threading
import uuid
from datetime import date, datetime


EDITABLE = set('nome_completo estado_civil cargo_pretendido cep endereco numero complemento bairro cidade telefone telefone_recado estado_nasc cidade_nasc data_nasc idade numero_filhos fumante bebida alergia medicamento_uso_constante qual_medicamento medicamento_constante medicamento_constante genero peso cor_pele tatuagem perfil cargo_indicado identidade cursos_realizados regioes_preferencia disponibilidade_horario empregos_informais nome_entrevistador avaliacao_rh assinatura_rh avaliacao_gerencia assinatura_gerencia rota_trabalho filhos medicamento cursos curriculo formulario_pessoas_inspiram observacoes conhecimento_digitacao recrutador pcd motivo_reprovacao_rh motivo_reprovacao_gerente vacina certificado escolaridade idades_filhos admitido sindicancia'.split())
for _i in range(1, 4):
    EDITABLE.update(f'{prefix}{_i}' for prefix in ('empresa', 'cidade', 'estado', 'funcao', 'data_admissao', 'data_saida', 'motivo_saida', 'salario', 'tempo_permanencia', 'atividades_empresa'))
    EDITABLE.update(f'tempo_permanencia{_i}_{unit}' for unit in ('anos', 'meses', 'dias'))
EDITABLE.update(f'idade_filho_{i}' for i in range(1, 11))
LIST_FIELDS = set('cargo_indicado cargo_pretendido regioes_preferencia disponibilidade_horario rota_trabalho'.split())
EVALUATIONS = {'admitido', 'avaliacao_rh', 'sindicancia', 'avaliacao_gerencia'}


class FormError(Exception):
    def __init__(self, code, message, status=400, fields=None, current=None):
        super().__init__(message)
        self.code, self.status, self.fields, self.current = code, status, fields or {}, current

    def response(self):
        result = {'success': False, 'code': self.code, 'message': str(self), 'errors': self.fields}
        if self.current is not None:
            result['current'] = public_record(self.current)
        return result


def cpf_normalized(value):
    result = re.sub(r'\D', '', str(value or ''))
    if len(result) != 11:
        raise FormError('validation', 'Informe um CPF com 11 dígitos.', fields={'cpf': 'CPF inválido.'})
    return result


def date_only(value):
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    value = str(value).strip()
    for fmt in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    raise ValueError('Use DD/MM/AAAA ou AAAA-MM-DD e uma data existente.')


def situation(data):
    admission, rh, investigation, management = ((data.get(k) or '').strip().lower() for k in
                                              ('admitido', 'avaliacao_rh', 'sindicancia', 'avaliacao_gerencia'))
    if admission == 'sim':
        return 'Admitido'
    if admission == 'em processo de admissão':
        return 'Em processo de admissão'
    if rh == 'reprovado':
        return 'Reprovado RH'
    if rh == 'aprovado':
        if investigation == 'reprovado':
            return 'Reprovado Sindicância'
        if investigation == 'em verificação':
            return 'Em Verificação'
        if investigation == 'aprovado':
            return {'reprovado': 'Reprovado Gerência', 'em conversa': 'Em Conversa',
                    'aprovado': 'Aprovado Gerência'}.get(management, 'Aprovado Sindicância')
        return 'Aprovado RH'
    return 'Não Avaliado'


def json_value(value):
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=json_value, separators=(',', ':'))


def public_record(record):
    result = json.loads(dumps(record))
    result['version'] = result.pop('rs_version', None)
    result.pop('cpf_normalizado', None)
    return result


def read_row(cursor):
    row = cursor.fetchone()
    return dict(zip((c[0] for c in cursor.description), row)) if row else None


class FormService:
    def __init__(self, connect):
        self.connect = connect
        self._schema = None
        self._schema_lock = threading.Lock()

    def schema(self):
        if self._schema is None:
            with self._schema_lock:
                if self._schema is None:
                    db = self.connect()
                    try:
                        rows = db.cursor().execute("SELECT COLUMN_NAME,DATA_TYPE,CHARACTER_MAXIMUM_LENGTH FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='dbo' AND TABLE_NAME='registration_form'").fetchall()
                        self._schema = {r[0]: (r[1], r[2]) for r in rows}
                    finally:
                        db.close()
        return self._schema

    def normalize_patch(self, data, files_allowed=False):
        schema, patch, errors = self.schema(), {}, {}
        for field, value in data.items():
            if field not in EDITABLE:
                continue
            if field not in schema:
                if value not in ('', None, [], ['']):
                    errors[field] = 'Campo ainda não disponível no banco. Recarregue a tela.'
                continue
            if field in {'curriculo', 'formulario_pessoas_inspiram'} and not files_allowed:
                continue  # Only a validated upload may change file references.
            kind, limit = schema[field]
            try:
                if isinstance(value, (list, tuple)):
                    value = ','.join(str(v).strip() for v in value) if field in LIST_FIELDS else (value[0] if len(value) == 1 else None)
                    if value is None:
                        raise ValueError('Campo informado mais de uma vez.')
                if kind == 'date':
                    value = date_only(value)
                    if field == 'data_nasc' and value and value > date.today():
                        raise ValueError('Nascimento não pode ser uma data futura.')
                elif kind in ('int', 'smallint', 'tinyint'):
                    value = None if value is None or str(value).strip() == '' else int(value)
                    if value is not None and not 0 <= value <= 2147483647:
                        raise ValueError('Informe um número inteiro não negativo.')
                    if field == 'numero_filhos' and value is not None and value > 10:
                        raise ValueError('Informe até 10 filhos.')
                else:
                    value = '' if value is None else str(value)
                    if field == 'filhos':
                        value = {'sim': 'S', 'não': 'N', 'nao': 'N'}.get(value.lower(), value)
                    if limit and limit > 0 and len(value) > limit:
                        raise ValueError(f'Use no máximo {limit} caracteres.')
                patch[field] = value
            except (TypeError, ValueError) as exc:
                errors[field] = str(exc)
        enums = {'admitido': {'', 'Sim', 'Não', 'Em processo de admissão'},
                 'avaliacao_rh': {'', 'Aprovado', 'Reprovado'},
                 'avaliacao_gerencia': {'', 'Aprovado', 'Reprovado', 'Em Conversa'},
                 'sindicancia': {'', 'Aprovado', 'Reprovado', 'Em Verificação'}}
        for key, choices in enums.items():
            if key in patch and patch[key] not in choices:
                errors[key] = 'Selecione uma opção válida.'
        if errors:
            raise FormError('validation', 'Revise os campos indicados.', fields=errors)
        return patch

    @staticmethod
    def _find(cursor, cpf, record_id=None, lock=False):
        hint = ' WITH (UPDLOCK,HOLDLOCK)' if lock else ''
        sql = 'SELECT * FROM dbo.registration_form' + hint + ' WHERE cpf_normalizado=?'
        args = [cpf]
        if record_id:
            sql += ' AND id=?'
            args.append(int(record_id))
        cursor.execute(sql + ' ORDER BY id', args)
        columns = [c[0] for c in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        if len(rows) > 1:
            error = FormError('ambiguous_cpf', 'Há mais de uma ficha para este CPF. Selecione a ficha pelo ID.', 409)
            error.candidates = [{'id': r['id'], 'nome_completo': r.get('nome_completo'), 'last_updated': json_value(r.get('last_updated'))} for r in rows]
            raise error
        return rows[0] if rows else None

    def get(self, cpf, record_id=None):
        db = self.connect()
        try:
            return self._find(db.cursor(), cpf_normalized(cpf), record_id)
        finally:
            db.close()

    def save(self, cpf, data, *, actor, admin=False, record_id=None, version=None,
             request_id=None, action='SAVE', allow_create=True, internal=False, files_allowed=False,
             transaction=None):
        cpf = cpf_normalized(cpf)
        try:
            request_id = str(uuid.UUID(str(request_id)))
        except (TypeError, ValueError, AttributeError):
            raise FormError('reload_required', 'Recarregue a ficha antes de salvar.', 409)
        patch = self.normalize_patch(data, files_allowed)
        if not patch:
            raise FormError('validation', 'Nenhum campo editável foi informado.')
        fingerprint = hashlib.sha256(dumps([cpf, record_id, version, patch, actor, action]).encode('utf-8')).hexdigest()
        owns_connection = transaction is None
        db = transaction or self.connect()
        try:
            cur = db.cursor()
            cur.execute('SET XACT_ABORT ON; SET LOCK_TIMEOUT 5000')
            # Serializes retries even for a newly created record.
            cur.execute("DECLARE @r int; EXEC @r=sp_getapplock @Resource=?,@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=5000; SELECT @r", 'rsform:' + cpf)
            if cur.fetchone()[0] < 0:
                raise FormError('busy', 'Ficha ocupada. Tente novamente em alguns segundos.', 503)
            cur.execute('SELECT actor,payload_hash,response_json FROM dbo.rs_form_operations WHERE request_id=?', request_id)
            previous = cur.fetchone()
            if previous:
                if previous[0] != actor or previous[1] != fingerprint:
                    raise FormError('request_reused', 'Identificador da operação já utilizado.', 409)
                return json.loads(previous[2])
            current = self._find(cur, cpf, record_id, lock=True)
            if current:
                actual = bytes(current['rs_version']).hex()
                if not internal and (not version or str(version).lower() != actual):
                    raise FormError('conflict', 'A ficha foi alterada em outra sessão. Compare as versões antes de salvar.', 409, current=current)
                if not admin and not internal:
                    if (current.get('situacao') == 'Em Conversa' and actor.lower() != (current.get('recrutador') or '').lower()):
                        raise FormError('forbidden', 'Somente o recrutador responsável ou administrador pode alterar esta ficha em conversa.', 403)
                    if current.get('admitido') == 'Sim' and patch.get('admitido', 'Sim') != 'Sim':
                        raise FormError('forbidden', 'Somente administrador pode reverter uma admissão.', 403, fields={'admitido': 'Solicite a correção ao administrador.'})
                merged = {**current, **patch}
                patch['situacao'] = situation(merged)
                changes = {k: v for k, v in patch.items() if v != current.get(k) and not (v == '' and current.get(k) is None)}
                if changes:
                    columns = list(changes)
                    cur.execute('UPDATE dbo.registration_form SET ' + ','.join('[' + k + ']=?' for k in columns) + ',last_updated=GETDATE() WHERE id=? AND rs_version=?',
                                [changes[k] for k in columns] + [current['id'], current['rs_version']])
                    if cur.rowcount != 1:
                        raise FormError('conflict', 'Outra alteração foi recebida. Recarregue a ficha.', 409)
                record_id = current['id']
            else:
                if record_id or not allow_create:
                    raise FormError('not_found', 'Ficha não encontrada.', 404)
                if not internal and actor.lower() in {'ana.lourenco', 'grasielle.mapa'}:
                    raise FormError('forbidden', 'Este recrutador não está habilitado para criar fichas.', 403)
                patch['situacao'] = situation(patch)
                columns = list(patch)
                cur.execute('INSERT INTO dbo.registration_form (cpf,' + ','.join('[' + k + ']' for k in columns) + ',created_at,last_updated) OUTPUT inserted.id VALUES (?,' + ','.join('?' for _ in columns) + ',GETDATE(),GETDATE())',
                            [cpf] + [patch[k] for k in columns])
                record_id = cur.fetchone()[0]
                changes = patch
            cur.execute('SELECT * FROM dbo.registration_form WHERE id=?', record_id)
            saved = read_row(cur)
            response = {'success': True, 'code': 'saved' if changes else 'unchanged',
                        'message': 'Salvo no banco.' if changes else 'Sem alterações pendentes.',
                        'id': record_id, 'cpf': saved['cpf'], 'version': bytes(saved['rs_version']).hex(),
                        'request_id': request_id, 'situacao': saved['situacao'], 'changed_fields': list(changes),
                        'values': {k: public_record(saved).get(k) for k in changes}}
            cur.execute('INSERT INTO dbo.rs_form_operations (request_id,registration_id,cpf,actor,action,payload_hash,before_json,after_json,response_json,created_at) VALUES (?,?,?,?,?,?,?,?,?,GETDATE())',
                        request_id, record_id, cpf, actor[:128], action[:50], fingerprint,
                        dumps(current) if changes else None, dumps(saved) if changes else None, dumps(response))
            if changes:
                cur.execute('INSERT INTO dbo.log_salvamentos (cpf,acao,mensagem,data_hora) VALUES (?,?,?,GETDATE())',
                            cpf, action[:50], 'Operação ' + request_id + '; campos: ' + ','.join(changes))
            if owns_connection:
                db.commit()
            return response
        except Exception:
            db.rollback()
            raise
        finally:
            if owns_connection:
                db.close()
