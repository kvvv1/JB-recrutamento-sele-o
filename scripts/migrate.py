import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_config import ROOT, connection


def migrate(database=None):
    db = connection(database, admin=True)
    db.timeout = 120
    try:
        cur = db.cursor()
        # Separate batches allow references to columns added in preceding batches.
        sql = (ROOT / 'migrations/001_stability.sql').read_text(encoding='utf-8')
        for statement in sql.split('\nGO\n'):
            if statement.strip():
                cur.execute(statement)
                while cur.nextset():
                    pass
        for name in ('created_at', 'called_at', 'concluded_at'):
            cur.execute(f"UPDATE dbo.tickets SET {name}_dt=CASE WHEN ISDATE(CONVERT(varchar(100),{name}))=1 THEN CONVERT(datetime,CONVERT(varchar(100),{name}),120) ELSE NULL END")
            cur.execute(f"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID('dbo.tickets') AND name='IX_tickets_{name}_dt') CREATE INDEX IX_tickets_{name}_dt ON dbo.tickets({name}_dt)")
        # A trigger keeps auxiliary dates consistent for every legacy writer.
        cur.execute("IF OBJECT_ID('dbo.rs_ticket_dates','TR') IS NOT NULL DROP TRIGGER dbo.rs_ticket_dates")
        cur.execute('''CREATE TRIGGER dbo.rs_ticket_dates ON dbo.tickets AFTER INSERT,UPDATE AS
BEGIN
 SET NOCOUNT ON;
 IF TRIGGER_NESTLEVEL()>1 RETURN;
 UPDATE t SET created_at_dt=CASE WHEN ISDATE(CONVERT(varchar(100),i.created_at))=1 THEN CONVERT(datetime,CONVERT(varchar(100),i.created_at),120) ELSE NULL END,
 called_at_dt=CASE WHEN ISDATE(CONVERT(varchar(100),i.called_at))=1 THEN CONVERT(datetime,CONVERT(varchar(100),i.called_at),120) ELSE NULL END,
 concluded_at_dt=CASE WHEN ISDATE(CONVERT(varchar(100),i.concluded_at))=1 THEN CONVERT(datetime,CONVERT(varchar(100),i.concluded_at),120) ELSE NULL END
 FROM dbo.tickets t JOIN inserted i ON i.id=t.id;
END''')
        db.commit()
        print('Migration complete:', database or 'configured database')
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--database', required=True)
    migrate(p.parse_args().database)
