"""Apply the authorized one-record admission correction with an auditable snapshot."""
import argparse
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_config import PRIVATE_DIR, connection
from rs_forms import FormService, dumps, public_record

parser = argparse.ArgumentParser()
parser.add_argument('--database', required=True)
options = parser.parse_args()
if options.database != 'SistemaRS' and not options.database.startswith('SistemaRS_Validation_'):
    raise SystemExit('Unexpected database.')
service = FormService(lambda: connection(options.database))
before = service.get('02401052658', 19865)
assert before and before['id'] == 19865
folder = PRIVATE_DIR / 'deployments'
snapshot = folder / ('admission_19865_before_' + options.database + '.json')
if not snapshot.exists():
    snapshot.write_text(dumps(before), encoding='utf-8')
if before['admitido'] != 'Sim':
    assert before['admitido'] == 'Não'
    print('Admission already corrected; current record preserved.')
    raise SystemExit(0)
result = service.save('02401052658', {'admitido': 'Não'}, actor='maintenance_authorized',
                      admin=True, record_id=19865, version=public_record(before)['version'],
                      request_id=str(uuid.uuid4()), action='CORRECAO_ADMISSAO', allow_create=False)
after = service.get('02401052658', 19865)
changed = [key for key in before if before[key] != after[key]]
assert set(changed) <= {'admitido', 'situacao', 'last_updated', 'rs_version'}, changed
assert after['admitido'] == 'Não' and after['situacao'] == 'Em Verificação'
(folder / ('admission_19865_result_' + options.database + '.json')).write_text(
    json.dumps({'id': 19865, 'operation': result['request_id'], 'changed_fields': changed,
                'notes_and_evaluations_preserved': True, 'situation': after['situacao']}, ensure_ascii=False, indent=2), encoding='utf-8')
print('Admission corrected: record 19865; notes/evaluations preserved; situation Em Verificacao.')
