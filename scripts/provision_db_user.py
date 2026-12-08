"""Preserve maintenance credentials privately and give the app data-only access."""
import json
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_config import ROOT, PRIVATE_DIR, connection


def provision():
    config_file = PRIVATE_DIR / 'deployments' / 'admin_connections.json'
    state_file = PRIVATE_DIR / 'deployments' / 'database_user.json'
    if state_file.exists():
        print('Application database account already provisioned.')
        return
    settings = {name: os.environ[name] for name in ('SQL_SERVER_CONNECTION_STRING', 'JBC_SQL_SERVER_CONNECTION_STRING')}
    if not config_file.exists():
        config_file.write_text(json.dumps(settings, ensure_ascii=False), encoding='utf-8')
    sid = re.search(r'S-1-5-[\d-]+', subprocess.check_output(['whoami', '/user', '/fo', 'csv', '/nh'], text=True)).group()
    subprocess.run(['icacls', str(config_file), '/inheritance:r', '/grant:r',
                    '*S-1-5-18:(F)', '*S-1-5-32-544:(F)', '*' + sid + ':(F)'], check=True, capture_output=True)
    login, password = 'SistemaRS_App_20261116', 'Rs!' + secrets.token_urlsafe(30)
    validation = json.loads((PRIVATE_DIR / 'deployments/database_validation.json').read_text(encoding='utf-8'))['validation_database']
    for secondary in (False, True):
        db = connection(secondary=secondary, admin=True, autocommit=True)
        try:
            cursor = db.cursor()
            existing = cursor.execute('SELECT name FROM sys.server_principals WHERE name=?', login).fetchone()
            if not existing:
                cursor.execute("DECLARE @sql nvarchar(max); SET @sql=N'CREATE LOGIN [SistemaRS_App_20261116] WITH PASSWORD='+QUOTENAME(?,CHAR(39))+N',CHECK_POLICY=ON'; EXEC(@sql)", password)
            databases = [cursor.execute('SELECT DB_NAME()').fetchone()[0]]
            if not secondary:
                databases.append(validation)
            for database in databases:
                if not re.fullmatch(r'[A-Za-z0-9_]+', database):
                    raise ValueError('Unexpected database name.')
                cursor.execute('USE [' + database + ']')
                cursor.execute("IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name=?) CREATE USER [SistemaRS_App_20261116] FOR LOGIN [SistemaRS_App_20261116]", login)
                cursor.execute("EXEC sp_addrolemember 'db_datareader','SistemaRS_App_20261116'")
                if not secondary:
                    cursor.execute("EXEC sp_addrolemember 'db_datawriter','SistemaRS_App_20261116'")
        finally:
            db.close()
    # Both databases are on the same SQL instance; the one login/password is used.
    new_settings = {}
    for name, value in settings.items():
        value = re.sub(r'(?i)(UID|USER ID)=[^;]*', 'UID=' + login, value)
        value = re.sub(r'(?i)(PWD|PASSWORD)=[^;]*', 'PWD=' + password, value)
        new_settings[name] = value
    lines = (ROOT / '.env').read_text(encoding='utf-8').splitlines()
    for index, line in enumerate(lines):
        key = line.split('=', 1)[0]
        if key in new_settings:
            lines[index] = key + '=' + json.dumps(new_settings[key], ensure_ascii=False)
    (ROOT / '.env').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    state_file.write_text(json.dumps({'login': login, 'primary_roles': ['db_datareader','db_datawriter'],
                                    'secondary_roles': ['db_datareader'], 'server_roles': []}, indent=2), encoding='utf-8')
    print('Application SQL account provisioned; maintenance credentials retained in a restricted file. No credentials printed.')


if __name__ == '__main__':
    provision()
