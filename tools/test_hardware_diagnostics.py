from contextlib import closing
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from common.hardware_diagnostics import DiagnosticQueue, safe_fields

class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.q = DiagnosticQueue(self.temp.name, 'source|gym|device')

    def test_only_technical_fields_survive(self):
        error = OSError('secret token name photograph 0x05BA0014')
        self.q.add('FINGERPRINT', 'reader_open', error, port='COM5', template='FMR-secret',
                   member_id=34, token='secret', message='private', stage='serial_open')
        row = self.q.batch()[0]
        self.assertEqual(row['fields'], {'port':'COM5','stage':'serial_open','error_type':'OSError','code':'0x05BA0014'})
        self.assertNotIn('secret', json.dumps(row))
        self.assertEqual(safe_fields(port='COM5 /token', errno=-1, command='arbitrary'), {})

    def test_restart_preserves_queue_and_other_gym_is_separate(self):
        self.q.add('RELAY','relay_error', port='COM5')
        self.assertEqual(len(DiagnosticQueue(self.temp.name,'source|gym|device').batch()),1)
        self.assertEqual(DiagnosticQueue(self.temp.name,'source|other|device').batch(),[])

    def test_offline_backoff_retains_exact_ids_and_recovers(self):
        self.q.add('RELAY','relay_error')
        rows=self.q.batch()
        def offline(_): raise ConnectionError('offline')
        self.q.flush(offline)
        self.assertEqual(self.q.batch(),rows)
        self.assertGreater(self.q.retry_at,0)
        self.q.retry_at=0
        self.q.flush(lambda batch: {'accepted':[r['id'] for r in batch]})
        self.assertEqual(self.q.batch(),[])

    def test_incomplete_ack_does_not_delete_events(self):
        self.q.add('RELAY','relay_error')
        self.q.flush(lambda _: {'accepted':[]})
        self.assertEqual(len(self.q.batch()),1)

    def test_concurrent_new_event_is_not_deleted_by_ack(self):
        self.q.add('RELAY','relay_error')
        def send(batch):
            self.q.add('FINGERPRINT','reader_ready')
            return {'accepted':[row['id'] for row in batch]}
        self.q.flush(send)
        self.assertEqual([row['event'] for row in self.q.batch()],['reader_ready'])

    def test_flood_is_bounded_and_coalesces_identical_errors(self):
        self.q.MAX_EVENTS=15
        for n in range(30): self.q.add('RELAY','relay_error', errno=n)
        self.q.add('RELAY','relay_error', errno=29)
        with closing(self.q.connect()) as db:
            self.assertEqual(db.execute('select count(*) from events').fetchone()[0],15)
        self.assertEqual(len(self.q.batch()),self.q.BATCH)

    def test_core_diagnostic_transport_does_not_send_heartbeat_or_secrets(self):
        import httpx
        from tools.test_core_client import CoreClients
        fixture=CoreClients(); seen=[]
        def handler(req):
            seen.append(json.loads(req.content))
            return httpx.Response(200,json={'accepted':[row['id'] for row in seen[-1]['events']]})
        client=fixture.client(handler)
        try:
            self.q.add('FINGERPRINT','capture_quality')
            self.q.flush(client.send_diagnostics)
            self.assertEqual(self.q.batch(),[])
            self.assertEqual(seen[0]['operation'],'diagnostics')
            self.assertNotIn('gym_id',seen[0]); self.assertNotIn('metadata',seen[0])
        finally: fixture.doCleanups()

if __name__=='__main__': unittest.main()
