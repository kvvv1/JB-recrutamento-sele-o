"""Create and verify a fresh rollback backup without changing recovery chains."""
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_config import PRIVATE_DIR, connection

stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
backup = 'D:\\BKP_SQL\\SistemaRS_pre_publish_' + stamp + '.bak'
db = connection('SistemaRS', autocommit=True, admin=True)
db.timeout = 300
try:
    cursor = db.cursor()
    cursor.execute('BACKUP DATABASE [SistemaRS] TO DISK=? WITH COPY_ONLY,CHECKSUM,INIT', backup)
    while cursor.nextset():
        pass
    cursor.execute('RESTORE VERIFYONLY FROM DISK=? WITH CHECKSUM', backup)
    while cursor.nextset():
        pass
finally:
    db.close()
result = {'database': 'SistemaRS', 'rollback_backup': backup, 'checksum_verified': True, 'created_at': stamp}
(PRIVATE_DIR / 'deployments' / 'production_backup.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print('Fresh COPY_ONLY production backup verified with checksum.')
