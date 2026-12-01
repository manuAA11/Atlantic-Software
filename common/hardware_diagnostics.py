"""Bounded, durable technical events. Never stores identities, images or tokens."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import re
import sqlite3
import threading
import time
from pathlib import Path
from uuid import uuid4

_sink = None
_context = threading.local()


def attempt(value=None):
    _context.attempt = value or str(uuid4())
    return _context.attempt


def attempt_id():
    return getattr(_context, 'attempt', None)


def record(category, event, error=None, **fields):
    # Diagnostics must never break capture, authorization or the relay watchdog.
    try:
        if _sink is not None:
            _sink.add(category, event, error, attempt_id=getattr(_context, 'attempt', None), **fields)
    except Exception:
        pass


def configure(sink):
    global _sink
    _sink = sink


def safe_fields(error=None, **values):
    result = {}
    patterns = {'port': r'COM[1-9][0-9]{0,3}', 'stage': r'[a-z_]{1,40}',
                'error_type': r'[A-Za-z]{1,40}', 'code': r'(?:0x[0-9A-Fa-f]{4,8}|[A-Z0-9]{4,12})',
                'decision': r'PERMITIDA|DENEGADA', 'reason': r'[a-z_]{1,40}',
                'command': r'a00101a2|a00100a1', 'attempt_id': r'[a-f0-9-]{36}'}
    if isinstance(error, BaseException):
        values['error_type'] = type(error).__name__
        code = str(getattr(error, 'code', ''))
        if not code:
            codes = re.findall(r'0x[0-9A-Fa-f]{4,8}', str(error))
            code = codes[0] if codes else ''
        values['code'] = code
    for key, pattern in patterns.items():
        value = values.get(key)
        if isinstance(value, str) and re.fullmatch(pattern, value): result[key] = value
    for key in ('errno', 'winerror'):
        value = values.get(key)
        if type(value) is int and 0 <= value <= 65535: result[key] = value
    return result


class DiagnosticQueue:
    MAX_EVENTS = 1000
    BATCH = 12  # Fits Core's existing 8 KiB authenticated request limit.

    def __init__(self, folder, scope):
        self.path = Path(folder) / (hashlib.sha256(scope.encode()).hexdigest() + '.db')
        self.lock = threading.Lock()
        self.recent = {}
        self.retry_at = 0
        self.failures = 0
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')

    def connect(self):
        return sqlite3.connect(self.path, timeout=.05)

    def add(self, category, event, error=None, **fields):
        if category not in ('FINGERPRINT', 'RELAY', 'ACCESS'): return
        if not isinstance(event, str) or not re.fullmatch(r'[a-z_]{1,64}', event): return
        data = safe_fields(error, **fields)
        key = (category, event, json.dumps({k:v for k,v in data.items() if k != 'attempt_id'}, sort_keys=True))
        with self.lock:
            now = time.monotonic()
            if now - self.recent.get(key, -100) < 5: return
            self.recent = {k:v for k,v in self.recent.items() if now-v < 5}
            self.recent[key] = now
            value = dict(id=str(uuid4()), at=datetime.now(timezone.utc).isoformat(),
                         category=category, event=event, fields=data)
            with closing(self.connect()) as db, db:
                db.execute('INSERT INTO events VALUES (?,?)', (value['id'], json.dumps(value)))
                db.execute('DELETE FROM events WHERE rowid IN (SELECT rowid FROM events ORDER BY rowid DESC LIMIT -1 OFFSET ?)', (self.MAX_EVENTS,))

    def batch(self):
        with closing(self.connect()) as db:
            return [json.loads(row[0]) for row in db.execute('SELECT payload FROM events ORDER BY rowid LIMIT ?', (self.BATCH,))]

    def flush(self, send):
        if time.monotonic() < self.retry_at: return
        try:
            batch = self.batch()
            if not batch: return
            ack = send(batch)
            expected = {row['id'] for row in batch}
            if not isinstance(ack, dict) or set(ack.get('accepted', [])) != expected:
                raise ValueError('Unconfirmed diagnostic batch')
            # Only remove exact acknowledged IDs; concurrently queued events stay.
            with closing(self.connect()) as db, db:
                db.executemany('DELETE FROM events WHERE id=?', [(key,) for key in expected])
            self.failures = 0
            self.retry_at = 0
        except Exception:
            self.failures = min(self.failures+1, 6)
            self.retry_at = time.monotonic() + min(300, 5 * 2**self.failures)
