from rs_recovery import RecoveryStore, unwrap_legacy


def test_duplicate_errors_keep_one_payload_and_count(tmp_path):
    store = RecoveryStore(tmp_path)
    first = store.save('04993108613', 'tester', {'observacoes': 'Texto\nAcentuado'}, 'database_error')
    again = store.save('04993108613', 'tester', {'observacoes': 'Texto\nAcentuado'}, 'database_error')
    assert first == again and store.get(first)['occurrences'] == 2
    different = store.save('04993108613', 'tester', {'observacoes': 'Nova versão'}, 'database_error')
    assert first != different and store.list('04993108613')['total'] == 2


def test_nested_legacy_formats_preserve_values():
    assert unwrap_legacy({'dados_formulario': {'observacoes': ['Texto']}})['observacoes'] == 'Texto'
    assert unwrap_legacy({'data': {'data': {'observacoes': 'Texto'}}})['observacoes'] == 'Texto'


def test_repeated_payload_preserves_operation_identifiers(tmp_path):
    store = RecoveryStore(tmp_path)
    one = store.save('99100000000', 'tester', {'observacoes': 'Texto', 'request_id': ['operation-1']})
    two = store.save('99100000000', 'tester', {'observacoes': 'Texto', 'request_id': ['operation-2']})
    assert one == two
    with store.db() as db:
        assert db.execute('SELECT COUNT(*) FROM draft_operations WHERE draft_id=?', (one,)).fetchone()[0] == 2
