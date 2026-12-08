"""Private, indexed recovery drafts. No automatic replay into the SQL database."""
import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from rs_forms import dumps


class RecoveryStore:
    def __init__(self, directory):
        self.root = Path(directory).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.database = self.root / 'catalog.sqlite3'
        with self.db() as db:
            db.executescript('''
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS drafts (
                    id TEXT PRIMARY KEY, digest TEXT UNIQUE NOT NULL, cpf TEXT NOT NULL,
                    actor TEXT NOT NULL, code TEXT NOT NULL, first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL, occurrences INTEGER NOT NULL DEFAULT 1,
                    payload TEXT NOT NULL, source TEXT, archived INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS ix_drafts_cpf_date ON drafts(cpf,last_seen DESC);
                CREATE INDEX IF NOT EXISTS ix_drafts_date ON drafts(last_seen DESC);
                CREATE INDEX IF NOT EXISTS ix_drafts_archive_date ON drafts(archived,last_seen);
                CREATE TABLE IF NOT EXISTS draft_operations (
                    draft_id TEXT NOT NULL, operation_id TEXT NOT NULL,
                    first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
                    occurrences INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY(draft_id,operation_id)
                );
                CREATE TABLE IF NOT EXISTS legacy_files (
                    path TEXT PRIMARY KEY, sha256 TEXT NOT NULL, size INTEGER NOT NULL,
                    draft_id TEXT, imported_at TEXT NOT NULL
                );
            ''')
        self._archived_day = None

    @contextmanager
    def db(self):
        db = sqlite3.connect(str(self.database), timeout=15)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def save(self, cpf, actor, data, code='draft', source=None, timestamp=None):
        stamp = timestamp or datetime.now().isoformat(timespec='seconds')
        filtered = {k: v for k, v in data.items() if k not in {'request_id', 'csrf_token'}}
        payload = dumps(filtered)
        digest = hashlib.sha256(dumps([cpf, actor, code, filtered]).encode('utf-8')).hexdigest()
        operation = data.get('request_id')
        if isinstance(operation, list):
            operation = operation[0] if operation else None
        with self.db() as db:
            row = db.execute('SELECT id FROM drafts WHERE digest=?', (digest,)).fetchone()
            if row:
                db.execute('UPDATE drafts SET occurrences=occurrences+1,last_seen=MAX(last_seen,?),archived=CASE WHEN ? >= ? THEN 0 ELSE archived END WHERE id=?',
                           (stamp, stamp[:10], (datetime.now() - timedelta(days=30)).date().isoformat(), row['id']))
                key = row['id']
            else:
                key = str(uuid.uuid4())
                archived = int(stamp[:10] < (datetime.now() - timedelta(days=30)).date().isoformat())
                db.execute('INSERT INTO drafts(id,digest,cpf,actor,code,first_seen,last_seen,payload,source,archived) VALUES(?,?,?,?,?,?,?,?,?,?)',
                           (key, digest, cpf, actor, code, stamp, stamp, payload, source, archived))
            if operation:
                db.execute('INSERT OR IGNORE INTO draft_operations(draft_id,operation_id,first_seen,last_seen,occurrences) VALUES(?,?,?,?,0)',
                           (key, str(operation)[:100], stamp, stamp))
                db.execute('UPDATE draft_operations SET last_seen=?,occurrences=occurrences+1 WHERE draft_id=? AND operation_id=?',
                           (stamp, key, str(operation)[:100]))
            return key

    def list(self, cpf='', page=1):
        if self._archived_day != datetime.now().date():
            self.archive()
            self._archived_day = datetime.now().date()
        with self.db() as db:
            where, args = ('WHERE cpf=?', [cpf]) if cpf else ('', [])
            total = db.execute('SELECT COUNT(*) FROM drafts ' + where, args).fetchone()[0]
            rows = db.execute('SELECT id,cpf,actor,code,first_seen,last_seen,occurrences,source,archived FROM drafts ' + where + ' ORDER BY last_seen DESC,id LIMIT 50 OFFSET ?', args + [(page - 1) * 50]).fetchall()
            return {'total': total, 'page': page, 'items': [dict(row) for row in rows]}

    def get(self, key):
        with self.db() as db:
            row = db.execute('SELECT * FROM drafts WHERE id=?', (key,)).fetchone()
            if not row:
                return None
            result = dict(row)
            result['data'] = json.loads(result.pop('payload'))
            return result

    def archive(self):
        with self.db() as db:
            db.execute('UPDATE drafts SET archived=1 WHERE archived=0 AND last_seen<?', ((datetime.now() - timedelta(days=30)).isoformat(),))


def unwrap_legacy(value):
    data = value.get('dados_formulario', value.get('backup_data', value.get('data', value)))
    if isinstance(data, dict) and isinstance(data.get('data'), dict):
        data = data['data']
    if not isinstance(data, dict):
        return {}
    return {k: (v[0] if isinstance(v, list) and len(v) == 1 else v) for k, v in data.items()}
