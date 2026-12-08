"""Integration tests run ONLY against an explicitly selected validation database."""
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest

from rs_config import connection
from rs_forms import FormError, FormService, cpf_normalized, date_only, public_record


@pytest.fixture(scope='module')
def service():
    database = os.environ.get('RS_DATABASE', '')
    if not database.startswith('SistemaRS_Validation_'):
        pytest.skip('Set RS_DATABASE to an isolated validation database.')
    db = connection()
    try:
        assert db.execute('SELECT DB_NAME()').fetchone()[0] == database
    finally:
        db.close()
    return FormService(connection)


def create(service, **patch):
    cpf = '991' + str(uuid.uuid4().int % 100000000).zfill(8)
    result = service.save(cpf, {'nome_completo': 'VALIDAÇÃO AUTOMATIZADA', **patch},
                          actor='rs_validation', admin=True, request_id=str(uuid.uuid4()))
    return cpf, result


def save(service, cpf, result, patch, **options):
    return service.save(cpf, patch, actor='rs_validation', record_id=result['id'],
                        version=result['version'], request_id=str(uuid.uuid4()), **options)


def test_masked_cpf_resolves_existing(service):
    row = service.get('06201107673')
    assert row and cpf_normalized(row['cpf']) == '06201107673'
    assert row['cpf'] == '062.011.076-73'


def test_preserve_absent_and_explicit_clear(service):
    cpf, result = create(service, observacoes='Acentos e quebras\n' + 'ç' * 9000, avaliacao_rh='Aprovado')
    result = save(service, cpf, result, {'telefone': '31999999999'})
    assert service.get(cpf)['observacoes'].endswith('ç' * 9000)
    assert service.get(cpf)['avaliacao_rh'] == 'Aprovado'
    result = save(service, cpf, result, {'observacoes': ''})
    assert service.get(cpf)['observacoes'] == ''
    assert result['situacao'] == 'Aprovado RH'


def test_concurrent_edits_conflict(service):
    cpf, result = create(service, observacoes='original')
    barrier = threading.Barrier(2)
    def edit(text):
        barrier.wait()
        try:
            return save(service, cpf, result, {'observacoes': text})['success']
        except FormError as error:
            return error.code
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(edit, ['primeira', 'segunda']))
    assert outcomes.count(True) == 1 and outcomes.count('conflict') == 1


def test_retry_after_commit_is_idempotent(service):
    cpf, initial = create(service)
    request_id = str(uuid.uuid4())
    args = dict(actor='rs_validation', record_id=initial['id'], version=initial['version'], request_id=request_id)
    first = service.save(cpf, {'observacoes': 'Resposta perdida'}, **args)
    assert service.save(cpf, {'observacoes': 'Resposta perdida'}, **args) == first
    with pytest.raises(FormError, match='Identificador'):
        service.save(cpf, {'observacoes': 'Pedido diferente'}, **args)
    db = connection()
    try:
        assert db.execute('SELECT COUNT(*) FROM rs_form_operations WHERE request_id=?', request_id).fetchone()[0] == 1
    finally:
        db.close()


def test_no_change_keeps_rowversion(service):
    cpf, initial = create(service, observacoes='Texto')
    result = save(service, cpf, initial, {'observacoes': 'Texto'})
    assert result['code'] == 'unchanged' and result['version'] == initial['version']


def test_admission_reversal_requires_admin(service):
    cpf, result = create(service, admitido='Sim', avaliacao_rh='Aprovado', sindicancia='Em Verificação', observacoes='Preservar')
    with pytest.raises(FormError) as error:
        save(service, cpf, result, {'admitido': 'Não'})
    assert error.value.status == 403
    result = save(service, cpf, result, {'admitido': 'Não'}, admin=True)
    assert result['situacao'] == 'Em Verificação'
    assert service.get(cpf)['observacoes'] == 'Preservar'


@pytest.mark.parametrize('patch', [{'data_nasc': '31/02/2000'}, {'numero_filhos': '-1'}, {'idade': 'abc'}, {'data_nasc': '2999-01-01'}])
def test_invalid_values_do_not_change_record(service, patch):
    cpf, result = create(service, observacoes='Intacto')
    with pytest.raises(FormError) as error:
        save(service, cpf, result, patch)
    assert error.value.status == 400 and error.value.fields
    assert public_record(service.get(cpf))['version'] == result['version']


def test_date_is_calendar_day(service):
    cpf, result = create(service, data_nasc='29/02/2000')
    row = service.get(cpf)
    assert row['data_nasc'] == date(2000, 2, 29)
    assert public_record(row)['data_nasc'] == '2000-02-29'


def test_ambiguous_cpf_requires_id(service):
    db = connection()
    try:
        row = db.execute('SELECT TOP 1 cpf_normalizado FROM registration_form GROUP BY cpf_normalizado HAVING COUNT(*)>1').fetchone()
    finally:
        db.close()
    assert row
    with pytest.raises(FormError) as error:
        service.get(row[0])
    assert error.value.code == 'ambiguous_cpf'
    assert service.get(row[0], error.value.candidates[0]['id'])


def test_parent_transaction_controls_commit(service):
    cpf, result = create(service, observacoes='Antes')
    db = connection()
    operation = str(uuid.uuid4())
    try:
        service.save(cpf, {'observacoes': 'Deve voltar'}, actor='rs_validation', admin=True,
                     internal=True, record_id=result['id'], request_id=operation, transaction=db)
        db.rollback()
    finally:
        db.close()
    assert service.get(cpf)['observacoes'] == 'Antes'


def test_two_creations_do_not_duplicate_cpf(service):
    cpf = '992' + str(uuid.uuid4().int % 100000000).zfill(8)
    barrier = threading.Barrier(2)
    def insert(_):
        barrier.wait()
        try:
            return service.save(cpf, {'nome_completo': 'Criação concorrente'}, actor='rs_validation', request_id=str(uuid.uuid4()))
        except FormError as error:
            return error
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(insert, range(2)))
    assert sum(isinstance(r, dict) and r['success'] for r in results) == 1
    assert any(isinstance(r, FormError) and r.code == 'conflict' for r in results)
