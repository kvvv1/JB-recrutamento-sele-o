"""Index legacy drafts, then optionally move and verify the complete directories."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_config import ROOT, PRIVATE_DIR
from rs_forms import dumps
from rs_recovery import RecoveryStore, unwrap_legacy


def import_files(store, known_sizes=False):
    total, changed, invalid = 0, 0, 0
    cutoff = (datetime.now() - timedelta(days=30)).date().isoformat()
    with store.db() as db:
        # Bulk import is resumable from immutable originals. Keep index pages in
        # RAM instead of doing random reads for every one of the 220k files.
        db.execute('PRAGMA cache_size=-262144')
        db.execute('PRAGMA temp_store=MEMORY')
        db.execute('PRAGMA synchronous=NORMAL')
        manifest = {r['path']: r['size'] for r in db.execute('SELECT path,size FROM legacy_files')} if known_sizes else {}
        for folder in ('backups', 'errors'):
            source = ROOT / 'static' / folder
            if not source.exists():
                source = store.root / 'legacy' / folder
            if not source.exists():
                continue
            with os.scandir(source) as entries:
                for entry in entries:
                    if not entry.is_file():
                        continue
                    total += 1
                    path = folder + '/' + entry.name
                    # The final parallel SHA-256 verification checks every byte.
                    # Do not read all unchanged originals twice during a move.
                    if known_sizes and path in manifest and manifest[path] == entry.stat().st_size:
                        continue
                    raw = Path(entry.path).read_bytes()
                    digest = hashlib.sha256(raw).hexdigest()
                    existing = db.execute('SELECT sha256 FROM legacy_files WHERE path=?', (path,)).fetchone()
                    if existing and existing['sha256'] == digest:
                        continue
                    key = None
                    stamp = datetime.fromtimestamp(entry.stat().st_mtime).isoformat(timespec='seconds')
                    try:
                        original = json.loads(raw.decode('utf-8-sig'))
                        data = unwrap_legacy(original)
                        match = re.search(r'(?<!\d)(\d{11})(?!\d)', entry.name)
                        cpf = re.sub(r'\D', '', str(data.get('cpf') or original.get('cpf') or (match[1] if match else '')))
                        actor = str(original.get('username') or 'legacy')
                        code = 'legacy_error' if folder == 'errors' else 'legacy_backup'
                        payload = dumps(data)
                        payload_hash = hashlib.sha256(dumps([cpf, actor, code, data]).encode('utf-8')).hexdigest()
                        found = db.execute('SELECT id FROM drafts WHERE digest=?', (payload_hash,)).fetchone()
                        if found:
                            key = found['id']
                            db.execute('UPDATE drafts SET occurrences=occurrences+1,first_seen=MIN(first_seen,?),last_seen=MAX(last_seen,?) WHERE id=?', (stamp, stamp, key))
                        else:
                            key = str(uuid.uuid4())
                            db.execute('INSERT INTO drafts(id,digest,cpf,actor,code,first_seen,last_seen,payload,source,archived) VALUES(?,?,?,?,?,?,?,?,?,?)',
                                       (key, payload_hash, cpf, actor, code, stamp, stamp, payload, path, int(stamp[:10] < cutoff)))
                    except (ValueError, TypeError, AttributeError, UnicodeError):
                        invalid += 1
                    db.execute('INSERT OR REPLACE INTO legacy_files(path,sha256,size,draft_id,imported_at) VALUES(?,?,?,?,?)', (path, digest, len(raw), key, datetime.now().isoformat()))
                    changed += 1
                    if changed % 1000 == 0:
                        db.commit()
                        print('Indexed files:', total, 'new/changed:', changed, flush=True)
        db.commit()
    print('Index complete:', total, 'files;', changed, 'new/changed;', invalid, 'unparsed originals retained.', flush=True)


def move_and_verify(store):
    workspace = ROOT.resolve()
    private = (store.root / 'legacy').resolve()
    if not private.is_relative_to(workspace):
        raise RuntimeError('Migration destination must be inside the workspace.')
    private.mkdir(parents=True, exist_ok=True)
    for folder in ('backups', 'errors'):
        source = (ROOT / 'static' / folder).resolve()
        destination = (private / folder).resolve()
        if source.parent != ROOT / 'static' or destination.parent != private:
            raise RuntimeError('Unexpected migration paths.')
        if source.exists():
            if destination.exists():
                raise RuntimeError('Destination already exists; reconcile instead of overwriting.')
            os.replace(source, destination)  # Same-volume directory rename, no content deletion.
        with store.db() as db:
            rows = db.execute('SELECT path,sha256,size FROM legacy_files WHERE path LIKE ?', (folder + '/%',)).fetchall()
        def verify(row):
            target = private / row['path']
            raw = target.read_bytes()
            if len(raw) != row['size'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
                raise RuntimeError('Integrity mismatch: ' + row['path'])
        with ThreadPoolExecutor(max_workers=8) as pool:
            for start in range(0, len(rows), 5000):
                list(pool.map(verify, rows[start:start + 5000]))
                print('Verified', folder, min(start + 5000, len(rows)), flush=True)
        print('Private migration verified:', folder, len(rows), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--move', action='store_true')
    parser.add_argument('--fast-move', action='store_true', help='Use indexed sizes before the complete parallel SHA-256 verification.')
    options = parser.parse_args()
    store = RecoveryStore(PRIVATE_DIR / 'recovery')
    if options.fast_move and not options.move:
        parser.error('--fast-move requires --move and its complete integrity verification')
    import_files(store, known_sizes=options.fast_move)
    if options.move:
        move_and_verify(store)
