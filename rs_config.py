"""Runtime configuration shared by the web app and maintenance commands."""
import os
from pathlib import Path

import pyodbc
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env', override=False)
PRIVATE_DIR = Path(os.environ.get('RS_PRIVATE_DIR', ROOT / 'private_runtime')).resolve()


def connection(database=None, secondary=False, autocommit=False, admin=False):
    database = database or (os.environ.get('RS_DATABASE') if not secondary else None)
    name = 'JBC_SQL_SERVER_CONNECTION_STRING' if secondary else 'SQL_SERVER_CONNECTION_STRING'
    value = os.environ.get(name)
    if admin:
        import json
        config = PRIVATE_DIR / 'deployments' / 'admin_connections.json'
        if config.exists():
            value = json.loads(config.read_text(encoding='utf-8'))[name]
    if not value:
        raise RuntimeError('Configuração de conexão ausente: ' + name)
    # A final DATABASE attribute is used by ODBC to select the validation DB.
    if database:
        import re
        if not re.fullmatch(r'[A-Za-z0-9_]+', database):
            raise ValueError('Nome de banco inválido')
        value = re.sub(r'(?i)(?:^|;)\s*(?:database|initial catalog)\s*=[^;]*', '', value)
        value = value.strip(';') + ';DATABASE=' + database
    db = pyodbc.connect(value, timeout=int(os.environ.get('RS_CONNECT_TIMEOUT', '8')),
                        autocommit=autocommit)
    db.timeout = int(os.environ.get('RS_QUERY_TIMEOUT', '20'))
    db.execute('SET ANSI_NULLS ON; SET ANSI_PADDING ON; SET ANSI_WARNINGS ON; '
               'SET ARITHABORT ON; SET CONCAT_NULL_YIELDS_NULL ON; '
               'SET QUOTED_IDENTIFIER ON; SET NUMERIC_ROUNDABORT OFF; SET LOCK_TIMEOUT 5000')
    return db
