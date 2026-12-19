"""Application-local records in the existing SQLite database."""
import json
from . import emergency as db

def put(kind,key,value):
    with db.transaction() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS atlas(kind TEXT, id TEXT, payload TEXT, PRIMARY KEY(kind,id))")
        conn.execute("INSERT OR REPLACE INTO atlas VALUES(?,?,?)",(kind,key,json.dumps(value,allow_nan=False)))
    return value

def records(kind,key=None):
    with db.transaction() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS atlas(kind TEXT, id TEXT, payload TEXT, PRIMARY KEY(kind,id))")
        if key is not None:
            row=conn.execute("SELECT payload FROM atlas WHERE kind=? AND id=?",(kind,key)).fetchone()
            return json.loads(row[0]) if row else None
        return [json.loads(r[0]) for r in conn.execute("SELECT payload FROM atlas WHERE kind=? ORDER BY rowid DESC",(kind,))]
