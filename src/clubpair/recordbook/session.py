from contextlib import contextmanager
from pathlib import Path
from sqlite3 import Row, connect

from .schema import SCHEMA, VERSION


class Recordbook:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            installed = db.execute('PRAGMA user_version').fetchone()[0]
            if installed not in (0, VERSION):
                raise ValueError('recordbook schema is newer than this program')
            if installed == 0:
                db.execute('PRAGMA journal_mode=WAL')
                db.executescript(f'BEGIN IMMEDIATE;{SCHEMA}PRAGMA user_version={VERSION};COMMIT;')

    @contextmanager
    def connection(self):
        db = connect(self.path, isolation_level=None, timeout=5)
        db.row_factory = Row
        try:
            db.execute('PRAGMA foreign_keys=ON')
            yield db
        finally:
            db.close()

    @contextmanager
    def transaction(self, writes=False):
        with self.connection() as db:
            if not writes:
                db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN IMMEDIATE' if writes else 'BEGIN')
            try:
                yield db
            except BaseException:
                db.rollback()
                raise
            else:
                db.commit()
