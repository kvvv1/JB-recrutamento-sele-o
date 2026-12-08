"""Document evidence for record 27127 without inventing missing content."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_config import PRIVATE_DIR, connection
from rs_forms import FormService
from rs_recovery import RecoveryStore

cpf = '04993108613'
service = FormService(lambda: connection('SistemaRS'))
record = service.get(cpf, 27127)
store = RecoveryStore(PRIVATE_DIR / 'recovery')
with store.db() as db:
    count = db.execute('SELECT COUNT(*) FROM legacy_files').fetchone()[0]
    rows = db.execute('SELECT id,cpf,payload FROM drafts WHERE cpf=? OR payload LIKE ? OR payload LIKE ? OR payload LIKE ?',
                      (cpf, '%' + cpf + '%', '%049.931.086-13%', '%ADIVANIO%')).fetchall()
    candidates = [{'draft_id': row['id'], 'cpf_match': row['cpf'] == cpf,
                   'has_observations': bool(json.loads(row['payload']).get('observacoes'))} for row in rows]
db = connection('SistemaRS')
try:
    history = db.execute("SELECT COUNT(*) FROM registration_form_history WHERE REPLACE(REPLACE(cpf,'.',''),'-','')=?", cpf).fetchone()[0]
    logs = db.execute("SELECT COUNT(*) FROM log_salvamentos WHERE REPLACE(REPLACE(cpf,'.',''),'-','')=?", cpf).fetchone()[0]
finally:
    db.close()
folder = PRIVATE_DIR / 'reports'
inventory = json.loads((folder / 'adivanio_backup_inventory.json').read_text(encoding='utf-8'))
result = {'record_id': 27127, 'indexed_original_files': count, 'draft_candidates': candidates,
          'current_has_observations': bool(record.get('observacoes')), 'history_rows': history, 'save_log_rows': logs,
          'sql_backup_records_in_period': len(inventory), 'available_backup_files_in_period': sum(item['exists'] for item in inventory),
          'older_sibling_workspaces_checked': 6,
          'original_browser_storage_available': False,
          'result': 'No notes recovered from available sources.' if not candidates else 'Review candidate drafts before applying any field.'}
(folder / 'recovery_27127_result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result))
