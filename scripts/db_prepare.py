"""Create a COPY_ONLY rollback backup and an isolated validation database."""
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_config import PRIVATE_DIR, connection


def run():
    folder = PRIVATE_DIR / 'deployments'
    folder.mkdir(parents=True, exist_ok=True)
    state = folder / 'database_validation.json'
    if state.exists():
        print(state.read_text(encoding='utf-8'))
        return
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    db = connection(autocommit=True, admin=True)
    db.timeout = 1200
    try:
        cur = db.cursor()
        source = cur.execute('SELECT DB_NAME()').fetchone()[0]
        files = cur.execute('SELECT name, physical_name, type FROM sys.database_files').fetchall()
        backup = 'D:\\BKP_SQL\\SistemaRS_pre_stability_' + stamp + '.bak'
        cur.execute("BACKUP DATABASE [" + source + "] TO DISK=? WITH COPY_ONLY, CHECKSUM, INIT", backup)
        while cur.nextset():
            pass
        target = 'SistemaRS_Validation_' + stamp
        moves = []
        for index, row in enumerate(files):
            original = row[1]
            # Large legacy logs must not consume free space on the system disk.
            directory = 'D:\\BKP_SQL\\'
            destination = directory + target + '_' + str(index) + ('.ldf' if row[2] == 1 else '.mdf')
            moves.append("MOVE N'" + row[0].replace("'", "''") + "' TO N'" + destination.replace("'", "''") + "'")
        cur.execute('RESTORE VERIFYONLY FROM DISK=? WITH CHECKSUM', backup)
        while cur.nextset():
            pass
        cur.execute('RESTORE DATABASE [' + target + '] FROM DISK=? WITH ' + ','.join(moves) + ', RECOVERY', backup)
        while cur.nextset():
            pass
        result = {'production_database': source, 'validation_database': target,
                  'rollback_backup': backup, 'created_at': stamp}
        state.write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(result))
    finally:
        db.close()


if __name__ == '__main__':
    run()
