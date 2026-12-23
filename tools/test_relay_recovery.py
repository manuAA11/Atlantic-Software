"""Transient/persistent Windows-like USB faults; no native USB or database."""
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from common.door_access import (BIOMETRIC_METHOD, ConfigStore, DoorConfig, DoorDatabase,
                                DoorController, RELAY_OFF, RELAY_ON, RelayBusy)
from common.relay_recovery import RecoveringDoorController


class SerialException(OSError):
    pass


class SerialTimeoutException(OSError):
    pass


def wait_for(predicate):
    deadline = time.monotonic() + 5
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError('Worker did not complete')
        time.sleep(.005)


class NativeUSB:
    def __init__(self, factory, index):
        self.factory, self.index = factory, index
        self.frames = []
        self.opened = True
        self.saw_on = False
        self.factory.write_threads.append([])

    @property
    def out_waiting(self):
        if (self.factory.mode == 'drain_failure' and self.index == 1 and self.saw_on and
                self.frames[-1] == RELAY_OFF):
            error = SerialException(13, 'synthetic final drain failure')
            error.winerror = 5
            raise error
        return 0

    def write(self, data):
        if not self.opened:
            raise OSError('Closed fake USB')
        self.frames.append(data)
        self.factory.write_threads[self.index].append(threading.get_ident())
        self.factory.events.append(('write', self.index, data))
        if data == RELAY_ON:
            self.saw_on = True
            # Controlled pulse completion, no physical timer or contacts.
            if self.factory.mode != 'watchdog':
                self.factory.controller._cancel.set()
            if self.factory.mode == 'on_failure':
                raise SerialException(13, 'synthetic ON failure')
        if data == RELAY_OFF and self.index == 1 and self.saw_on and self.factory.mode not in ('healthy', 'drain_failure'):
            if self.factory.mode == 'timeout':
                raise SerialTimeoutException('synthetic terminal write timeout')
            if self.factory.mode == 'embedded_winerror':
                raise SerialException("WriteFile failed (PermissionError(13, 'synthetic', None, 5))")
            error = SerialException(13, 'synthetic terminal failure')
            error.winerror = 5
            raise error
        if data == RELAY_OFF and self.index >= 2 and self.factory.mode == 'persistent':
            error = SerialException(13, 'synthetic persistent failure')
            error.winerror = 5
            raise error
        return len(data)

    def cancel_write(self):
        self.factory.events.append(('cancel', self.index))

    def close(self):
        self.factory.events.append(('close_enter', self.index))
        if self.index == 1:
            self.factory.close_entered.set()
            if self.factory.mode == 'blocked_close':
                self.factory.close_release.wait(5)
            if self.factory.mode == 'close_failure':
                raise OSError('synthetic failed native close')
        self.opened = False
        self.factory.events.append(('close_done', self.index))
        if self.index == 1 and self.factory.after_close:
            self.factory.after_close()


class Factory:
    def __init__(self, mode='transient'):
        self.mode = mode
        self.connections = []
        self.events = []
        self.write_threads = []
        self.controller = None
        self.after_close = None
        self.close_entered = threading.Event()
        self.close_release = threading.Event()
        self.present = True

    def __call__(self, config):
        index = len(self.connections)
        self.events.append(('open', index))
        if index >= 2 and self.mode == 'open_failure':
            error = SerialException(13, 'synthetic failed reopen')
            error.winerror = 5
            raise error
        if any(item.opened for item in self.connections):
            raise AssertionError('A new handle opened before the previous native close finished')
        connection = NativeUSB(self, index)
        self.connections.append(connection)
        return connection


class RelayRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.store = ConfigStore(self.folder.name, 'synthetic-gym')
        self.config = DoorConfig(True, 'COM4', 3, 0x1A86, 0x7523, 'synthetic', 'usb-test')
        self.store.save(self.config)
        self.controllers = []
        self.factories = []

    def tearDown(self):
        for factory in self.factories:
            factory.close_release.set()
        for controller in self.controllers:
            controller.close()
        self.folder.cleanup()

    def make(self, mode='transient', cls=RecoveringDoorController, **kwargs):
        factory = Factory(mode)
        self.factories.append(factory)
        def ports():
            return ([dict(port=self.config.port, vid=self.config.vid, pid=self.config.pid,
                          serial_number=self.config.serial_number, location=self.config.location)]
                    if factory.present else [])
        controller = cls(self.store, transport=factory, ports_provider=ports,
                         clock=lambda: 10., admin_authorized=True, **kwargs)
        self.controllers.append(controller)
        factory.controller = controller
        wait_for(lambda: not controller.is_busy)
        return controller, factory

    def pulse(self, controller, member=1):
        response = dict(id=member, result='PERMITIDA', checkin_at=datetime.now(timezone.utc).isoformat())
        self.assertTrue(controller.submit(response, member, BIOMETRIC_METHOD))
        wait_for(lambda: not controller.is_busy)

    def records(self):
        import json
        log = Path(self.folder.name) / 'puerta.log'
        return [json.loads(line) for line in log.read_text().splitlines() if line.startswith('{')]

    def test_released_baseline_latches_the_supplied_failure_pattern(self):
        controller, factory = self.make(cls=DoorController)
        self.pulse(controller)
        self.assertTrue(controller._fault)
        self.assertEqual(len(factory.connections), 2)
        self.assertEqual(factory.connections[1].frames, [RELAY_OFF, RELAY_ON, RELAY_OFF])

    def test_one_fresh_handle_recovers_only_off_and_next_authorized_person_can_use_it(self):
        controller, factory = self.make()
        self.pulse(controller)
        self.assertFalse(controller._fault)
        self.assertEqual(len(factory.connections), 3)
        self.assertEqual(factory.connections[1].frames, [RELAY_OFF, RELAY_ON, RELAY_OFF])
        self.assertEqual(factory.connections[2].frames, [RELAY_OFF, RELAY_OFF])
        self.assertLess(factory.events.index(('close_done', 1)), factory.events.index(('open', 2)))
        self.assertIn('relay_off_recovery_succeeded', [row['event'] for row in self.records()])
        self.pulse(controller, member=2)
        self.assertEqual(sum(c.frames.count(RELAY_ON) for c in factory.connections), 2)

    def test_real_watchdog_finisher_can_recover_on_the_worker_after_close(self):
        self.config = replace(self.config, seconds=1)
        self.store.save(self.config)
        controller, factory = self.make('watchdog')
        worker_wait = controller._cancel.wait
        # Let the independent, real one-second watchdog finish before the
        # worker's synthetic pulse deadline. Equal deadlines race on Windows
        # and can legitimately let the worker finish first instead.
        controller._cancel.wait = lambda timeout=None: worker_wait(
            3 if threading.current_thread() is controller._thread and timeout == 1 else timeout)
        self.pulse(controller)
        self.assertFalse(controller._fault)
        self.assertEqual(len(factory.connections), 3)
        self.assertNotEqual(factory.write_threads[1][1], factory.write_threads[1][2])
        self.assertEqual(factory.connections[2].frames, [RELAY_OFF, RELAY_OFF])

    def test_serial_write_timeout_and_embedded_windows_code_are_recoverable(self):
        for mode in ('timeout', 'embedded_winerror', 'drain_failure'):
            with self.subTest(mode=mode):
                # Each controller uses a distinct member so the shared ledger
                # cannot suppress the fault injection as a duplicate access.
                controller, factory = self.make(mode)
                self.pulse(controller, member=100 + len(self.controllers))
                self.assertFalse(controller._fault)
                self.assertEqual(len(factory.connections), 3)
                self.assertEqual(factory.connections[2].frames, [RELAY_OFF, RELAY_OFF])
                controller.close()

    def test_recovery_cannot_repeat_the_server_write_or_consume_another_entry(self):
        controller, factory = self.make()
        response = dict(id=1, result='PERMITIDA', checkin_at=datetime.now(timezone.utc).isoformat())
        database = Mock()
        database.register_checkin.return_value = response
        wrapped = DoorDatabase(database, controller)
        self.assertEqual(wrapped.register_checkin(1, BIOMETRIC_METHOD), response)
        wait_for(lambda: not controller.is_busy)
        database.register_checkin.assert_called_once_with(1, BIOMETRIC_METHOD)
        self.assertFalse(controller._fault)
        self.assertEqual(sum(c.frames.count(RELAY_ON) for c in factory.connections), 1)

    def test_denied_or_frozen_result_after_recovery_never_opens(self):
        controller, factory = self.make()
        self.pulse(controller)
        count = len(factory.connections)
        for changes in ({'result': 'DENEGADA'}, {'frozen': True}, {'duplicate_read': True}, {'override': True}):
            result = dict(id=2, result='PERMITIDA', checkin_at=datetime.now(timezone.utc).isoformat())
            result.update(changes)
            self.assertFalse(controller.submit(result, 2, BIOMETRIC_METHOD))
        self.assertEqual(len(factory.connections), count)

    def test_persistent_fault_has_one_reconnection_and_no_late_opening(self):
        controller, factory = self.make('persistent')
        self.pulse(controller)
        self.assertTrue(controller._fault)
        self.assertEqual(len(factory.connections), 3)
        self.assertTrue(all(frame == RELAY_OFF for frame in factory.connections[2].frames))
        result = dict(id=2, result='PERMITIDA', checkin_at=datetime.now(timezone.utc).isoformat())
        self.assertFalse(controller.submit(result, 2, BIOMETRIC_METHOD))
        self.assertEqual(sum(c.frames.count(RELAY_ON) for c in factory.connections), 1)
        self.assertEqual(sum(event[0] == 'open' for event in factory.events), 3)

    def test_missing_identity_does_not_reopen(self):
        controller, factory = self.make()
        factory.after_close = lambda: setattr(factory, 'present', False)
        self.pulse(controller)
        self.assertTrue(controller._fault)
        self.assertEqual(len(factory.connections), 2)

    def test_changed_configuration_does_not_reopen(self):
        controller, factory = self.make()
        factory.after_close = lambda: self.store.save(replace(self.config, port='COM9'))
        self.pulse(controller)
        self.assertTrue(controller._fault)
        self.assertEqual(len(factory.connections), 2)

    def test_failed_close_does_not_reopen(self):
        controller, factory = self.make('close_failure')
        self.pulse(controller)
        self.assertTrue(controller._fault)
        self.assertEqual(len(factory.connections), 2)

    def test_pending_native_close_cannot_release_equipment_lock_or_reopen(self):
        from common.door_access import equipment_lock
        controller, factory = self.make('blocked_close')
        self.assertTrue(controller.test_pulse())
        self.assertTrue(factory.close_entered.wait(2))
        self.assertTrue(controller.is_busy)
        self.assertEqual(len(factory.connections), 2)
        with self.assertRaises(RelayBusy):
            with equipment_lock(self.folder.name, 'COM4'):
                self.fail('A pending close released the equipment lock')
        controller._stop.set()
        factory.close_release.set()
        wait_for(lambda: not controller.is_busy)
        self.assertEqual(len(factory.connections), 2)

    def test_on_failure_never_retries_a_cycle(self):
        controller, factory = self.make('on_failure')
        self.pulse(controller)
        self.assertTrue(controller._fault)
        self.assertEqual(len(factory.connections), 2)

    def test_reopen_failure_stays_latched_without_loop(self):
        controller, factory = self.make('open_failure')
        self.pulse(controller)
        self.assertTrue(controller._fault)
        self.assertEqual(sum(event[0] == 'open' for event in factory.events), 3)

    def test_shutdown_cancels_the_single_recovery_before_open(self):
        controller, factory = self.make()
        factory.after_close = controller._stop.set
        self.pulse(controller)
        self.assertTrue(controller._fault)
        self.assertEqual(len(factory.connections), 2)

    def test_healthy_pulse_keeps_existing_three_frames(self):
        controller, factory = self.make('healthy')
        self.pulse(controller)
        self.assertFalse(controller._fault)
        self.assertEqual(len(factory.connections), 2)
        self.assertEqual(factory.connections[1].frames, [RELAY_OFF, RELAY_ON, RELAY_OFF])
        self.assertNotIn('relay_off_recovery_start', [row['event'] for row in self.records()])

    def test_manual_rest_failure_cannot_start_recursive_recovery(self):
        controller, factory = self.make('persistent')
        self.pulse(controller)
        initial = len(factory.connections)
        self.assertTrue(controller.secure())
        wait_for(lambda: not controller.is_busy)
        self.assertTrue(controller._fault)
        self.assertEqual(len(factory.connections), initial + 1)

    def test_offline_does_not_open_or_enumerate_usb(self):
        controller, factory = self.make(offline=True)
        self.assertEqual(factory.connections, [])
        self.assertFalse(controller.test_pulse())
        with patch.object(controller, 'ports_provider', side_effect=AssertionError('USB scan')):
            controller._check_connection()

    def test_disabled_control_never_scans_or_opens_usb(self):
        self.store.save(replace(self.config, enabled=False))
        controller, factory = self.make()
        with patch.object(controller, 'ports_provider', side_effect=AssertionError('USB scan')):
            controller._check_connection()
            self.assertFalse(controller.test_pulse())
        self.assertEqual(factory.connections, [])

    def test_another_window_owning_the_relay_prevents_reconnection(self):
        from common import door_access
        controller, factory = self.make()
        original = door_access.equipment_lock
        calls = []
        def lock(folder, port):
            calls.append(port)
            if len(calls) == 2:
                raise RelayBusy()
            return original(folder, port)
        with patch.object(door_access, 'equipment_lock', side_effect=lock):
            self.pulse(controller)
        self.assertTrue(controller._fault)
        self.assertEqual(len(factory.connections), 2)



class StartupRestTests(unittest.TestCase):
    setUp = RelayRecoveryTests.setUp
    tearDown = RelayRecoveryTests.tearDown

    def boot(self, *, failures=1, code=31, reported='COM5'):
        self.config = replace(self.config, port='COM5')
        self.store.save(self.config)
        self.now = 100.
        self.calls = 0
        self.usb = Factory('healthy')
        self.factories.append(self.usb)
        self.identity = dict(port='COM5', vid=self.config.vid, pid=self.config.pid,
                             serial_number=self.config.serial_number, location=self.config.location)
        def transport(config):
            self.calls += 1
            if self.calls <= failures:
                error = SerialException(f"could not open port {reported!r}: OSError(22, 'synthetic', None, {code})")
                error._door_stage = 'serial_open'
                raise error
            return self.usb(config)
        door = RecoveringDoorController(self.store, transport=transport,
            ports_provider=lambda: [self.identity], clock=lambda: self.now)
        self.controllers.append(door)
        self.usb.controller = door
        wait_for(lambda: not door.is_busy)
        self.assertTrue(door._fault)
        self.assertEqual(self.calls, 1)
        return door

    def test_startup_31_recovers_only_off_then_requires_new_authorization(self):
        door = self.boot()
        db = Mock()
        def rpc(member, method):
            return dict(id=member, result='PERMITIDA', checkin_at=datetime.now(timezone.utc).isoformat())
        db.register_checkin.side_effect = rpc
        proxy = DoorDatabase(db, door)
        self.assertEqual(proxy.register_fingerprint_checkin(1, BIOMETRIC_METHOD)['result'], 'PERMITIDA')
        self.assertEqual(self.calls, 1)
        self.assertIsNotNone(door._preopen_recovery)
        self.now += 3
        wait_for(lambda: not door._fault and not door.is_busy)
        db.register_checkin.assert_called_once_with(1, BIOMETRIC_METHOD)
        self.assertEqual(self.calls, 2)
        self.assertEqual(self.usb.connections[0].frames, [RELAY_OFF, RELAY_OFF])
        self.assertFalse(self.usb.connections[0].opened)
        proxy.register_fingerprint_checkin(2, BIOMETRIC_METHOD)
        wait_for(lambda: not door.is_busy)
        self.assertEqual(db.register_checkin.call_count, 2)
        self.assertEqual(self.usb.connections[1].frames, [RELAY_OFF, RELAY_ON, RELAY_OFF])

    def test_startup_31_persistent_stays_latched_after_one_reset(self):
        door = self.boot(failures=99)
        self.assertIsNotNone(door._preopen_recovery)
        self.now += 3
        wait_for(lambda: self.calls == 2 and not door.is_busy)
        self.assertIsNone(door._preopen_recovery)
        self.assertTrue(door._fault)
        self.assertEqual(self.usb.connections, [])

    def test_startup_31_changed_usb_never_opens_another_device(self):
        door = self.boot()
        self.identity['serial_number'] = 'different'
        checked = threading.Event()
        door.ports_provider = lambda: (checked.set(), [self.identity])[1]
        self.now += 3
        self.assertTrue(checked.wait(3))
        door.close()
        self.assertEqual(self.calls, 1)
        self.assertEqual(self.usb.connections, [])
        self.assertTrue(door._fault)

    def test_startup_5_does_not_schedule_reset(self):
        self.assertIsNone(self.boot(code=5)._preopen_recovery)

    def test_startup_error_for_other_com_does_not_schedule_reset(self):
        self.assertIsNone(self.boot(reported='COM6')._preopen_recovery)

    def test_shutdown_aborts_pending_startup_reset(self):
        door = self.boot()
        door.close()
        self.now += 3
        door._check_connection()
        self.assertEqual(self.calls, 1)
        self.assertEqual(self.usb.connections, [])


class PreopenFactory(Factory):
    def __init__(self, number_failures, error_code=31, stage='serial_open'):
        super().__init__('healthy')
        self.number_failures = number_failures
        self.error_code = error_code
        self.stage = stage
        self.prefix = 'could not open port'
        self.open_attempts = 0
        self.on_fail = None
        self.on_successful_open = None

    def __call__(self, config):
        self.open_attempts += 1
        if self.open_attempts != 1 and self.number_failures:
            self.number_failures -= 1
            if self.on_fail:
                self.on_fail()
            e = SerialException(f"{self.prefix} 'COM4': OSError(13, 'synthetic', None, {self.error_code})")
            e.winerror = self.error_code
            e._door_stage = self.stage
            raise e
        native = super().__call__(config)
        if self.on_successful_open:
            self.on_successful_open()
        return native


class PreopenTests(unittest.TestCase):
    setUp = RelayRecoveryTests.setUp
    tearDown = RelayRecoveryTests.tearDown
    pulse = RelayRecoveryTests.pulse
    def preopen(self, fail=1, code=31, stage='serial_open'):
        from common.relay_recovery import RecoveringDoorController
        factory = PreopenFactory(fail, code, stage)
        self.factories.append(factory)
        self.now = 10.
        def ports():
            return ([dict(port=self.config.port, vid=self.config.vid, pid=self.config.pid,
                          serial_number=self.config.serial_number, location=self.config.location)]
                    if factory.present else [])
        controller = RecoveringDoorController(self.store, transport=factory, ports_provider=ports,
                               clock=lambda: self.now, admin_authorized=True)
        self.controllers.append(controller)
        factory.controller = controller
        wait_for(lambda: not controller.is_busy)
        return controller, factory

    def on_count(self, f):
        return sum(c.frames.count(RELAY_ON) for c in f.connections)

    def test_expiry_while_entering_serial_write_lock_suppresses_only_on(self):
        from common.door_access import PulseSession
        door, f = self.preopen(fail=0)
        original_arm = PulseSession.arm
        entered = threading.Event()

        def arm(session):
            lock = session.io_lock

            class DelayedLock:
                def __enter__(inner):
                    lock.acquire()
                    self.now += 2.1
                    entered.set()

                def __exit__(inner, *args):
                    lock.release()

                def __getattr__(inner, name):
                    return getattr(lock, name)

            session.io_lock = DelayedLock()
            original_arm(session)

        with patch.object(PulseSession, 'arm', arm):
            self.pulse(door)
        self.assertTrue(entered.is_set())
        self.assertEqual(f.connections[-1].frames, [RELAY_OFF, RELAY_OFF])
        self.assertFalse(f.connections[-1].opened)
        self.assertFalse(door._fault)

    def test_other_normal_decisions_do_not_cancel_or_extend_armed_access(self):
        from common.door_access import PulseSession
        door, f = self.preopen(fail=0)
        original_arm = PulseSession.arm
        armed, proceed = threading.Event(), threading.Event()
        def arm(session):
            armed.set()
            if not proceed.wait(5):
                raise TimeoutError('Test barrier')
            original_arm(session)
        def rpc(member, method):
            return dict(id=member, result='DENEGADA' if member == 2 else 'PERMITIDA',
                        checkin_at=datetime.now(timezone.utc).isoformat())
        db = Mock()
        db.register_checkin.side_effect = rpc
        proxy = DoorDatabase(db, door)
        with patch.object(PulseSession, 'arm', arm):
            try:
                proxy.register_fingerprint_checkin(1, BIOMETRIC_METHOD)
                self.assertTrue(armed.wait(3))
                for member in (2, 3):
                    proxy.register_fingerprint_checkin(member, BIOMETRIC_METHOD)
                    self.assertFalse(door._cancel.is_set())
                    self.assertTrue(door._commands.empty())
            finally:
                proceed.set()
            wait_for(lambda: not door.is_busy)
        self.assertEqual(db.register_checkin.call_count, 3)
        self.assertEqual(len(f.connections), 2)
        self.assertEqual(f.connections[-1].frames, [RELAY_OFF, RELAY_ON, RELAY_OFF])

    def test_wrong_reported_port_cannot_enable_preopen_retry(self):
        self.config = replace(self.config, port='COM5')
        self.store.save(self.config)
        door, f = self.preopen()  # Factory reports COM4.
        self.pulse(door)
        self.assertEqual(self.on_count(f), 0)
        self.assertEqual(f.open_attempts, 2)
        self.assertIsNone(door._preopen_recovery)
        self.assertTrue(door._fault)

    def test_slow_reopen_reports_expired_without_on(self):
        door, f = self.preopen()
        f.on_successful_open = lambda: setattr(self, 'now', self.now + 3)
        self.pulse(door)
        self.assertEqual(self.on_count(f), 0)
        self.assertTrue(any(kind == 'warning' and 'caducó' in text for kind, text in door.events.queue))

    def test_preopen_retry_same_authorization_only_one_rpc_and_one_on(self):
        door, f = self.preopen()
        db = Mock()
        response = dict(id=1, result='PERMITIDA', checkin_at=datetime.now(timezone.utc).isoformat())
        db.register_checkin.return_value = response
        self.assertEqual(DoorDatabase(db, door).register_checkin(1, BIOMETRIC_METHOD), response)
        wait_for(lambda: not door.is_busy)
        db.register_checkin.assert_called_once_with(1, BIOMETRIC_METHOD)
        self.assertEqual(f.open_attempts, 3)
        self.assertEqual(self.on_count(f), 1)
        self.assertEqual(f.connections[-1].frames, [RELAY_OFF, RELAY_ON, RELAY_OFF])
        self.assertFalse(door._fault)

    def test_rpc_and_preopen_retry_share_one_deadline(self):
        door, f = self.preopen()
        db = Mock()
        def rpc(*args):
            self.now += 1.85
            return dict(id=1, result='PERMITIDA', checkin_at=datetime.now(timezone.utc).isoformat())
        db.register_checkin.side_effect = rpc
        f.on_successful_open = lambda: setattr(self, 'now', self.now + .35)
        result = DoorDatabase(db, door).register_fingerprint_checkin(1, BIOMETRIC_METHOD)
        wait_for(lambda: not door.is_busy)
        db.register_checkin.assert_called_once_with(1, BIOMETRIC_METHOD)
        self.assertEqual(result['result'], 'PERMITIDA')
        self.assertEqual(f.open_attempts, 3)
        self.assertEqual(f.connections[-1].frames, [RELAY_OFF, RELAY_OFF])
        self.assertFalse(f.connections[-1].opened)

    def test_last_config_read_cannot_extend_authorization(self):
        door, f = self.preopen(fail=0)
        load = self.store.load
        def slow_final_read():
            if len(f.connections) == 2 and f.connections[-1].frames == [RELAY_OFF]:
                self.now += 2.1
            return load()
        with patch.object(self.store, 'load', side_effect=slow_final_read):
            self.pulse(door)
        self.assertEqual(f.connections[-1].frames, [RELAY_OFF, RELAY_OFF])
        self.assertFalse(f.connections[-1].opened)

    def test_preopen_persistent_latches_then_idle_off_only_and_fresh_access(self):
        door, f = self.preopen(fail=2)
        self.pulse(door)
        self.assertTrue(door._fault)
        self.assertEqual(self.on_count(f), 0)
        self.assertEqual(f.open_attempts, 3)
        self.now += 3
        wait_for(lambda: not door._fault and not door.is_busy)
        self.assertEqual(f.connections[-1].frames, [RELAY_OFF, RELAY_OFF])
        self.assertEqual(self.on_count(f), 0)
        self.pulse(door, member=2)
        self.assertEqual(self.on_count(f), 1)

    def test_expired_access_not_replayed(self):
        door, f = self.preopen()
        f.on_fail = lambda: setattr(self, 'now', self.now + 3)
        self.pulse(door)
        self.assertTrue(door._fault)
        self.assertEqual(self.on_count(f), 0)
        self.assertEqual(f.open_attempts, 2)
        self.now += 3
        wait_for(lambda: not door._fault and not door.is_busy)
        self.assertEqual(self.on_count(f), 0)

    def test_missing_port_does_not_send_on(self):
        door, f = self.preopen()
        f.on_fail = lambda: setattr(f, 'present', False)
        self.pulse(door)
        self.assertTrue(door._fault)
        self.assertEqual(f.open_attempts, 2)
        self.assertEqual(self.on_count(f), 0)
        self.now += 3
        time.sleep(.3)
        self.assertEqual(f.open_attempts, 2)

    def test_changed_config_does_not_send_on(self):
        door, f = self.preopen()
        f.on_fail = lambda: self.store.save(replace(self.config, port='COM9'))
        self.pulse(door)
        self.assertEqual(self.on_count(f), 0)
        self.assertEqual(f.open_attempts, 2)

    def test_unknown_error_does_not_retry(self):
        door, f = self.preopen(code=5)
        self.pulse(door)
        self.assertEqual(f.open_attempts, 2)
        self.assertIsNone(door._preopen_recovery)
        self.assertEqual(self.on_count(f), 0)

    def test_persistent_recovery_is_bounded(self):
        door, f = self.preopen(fail=99)
        self.pulse(door)
        self.now += 3
        wait_for(lambda: f.open_attempts == 4 and not door.is_busy)
        self.now += 20
        time.sleep(.4)
        self.assertEqual(f.open_attempts, 4)
        self.assertTrue(door._fault)
        self.assertEqual(self.on_count(f), 0)

    def test_denied_result_never_retries(self):
        door, f = self.preopen()
        response = dict(id=1, result='DENEGADA', checkin_at=datetime.now(timezone.utc).isoformat())
        self.assertFalse(door.submit(response, 1, BIOMETRIC_METHOD))
        self.assertEqual(f.open_attempts, 1)
        self.assertEqual(self.on_count(f), 0)

    def test_retry_returning_after_deadline_cannot_open(self):
        door, f = self.preopen()
        f.on_successful_open = lambda: setattr(self, 'now', self.now + 3)
        self.pulse(door)
        self.assertEqual(f.open_attempts, 3)
        self.assertEqual(self.on_count(f), 0)
        self.assertTrue(all(frame == RELAY_OFF for frame in f.connections[-1].frames))

    def test_shutdown_during_preopen_never_retries(self):
        door, f = self.preopen()
        f.on_fail = door._stop.set
        self.pulse(door)
        self.assertEqual(f.open_attempts, 2)
        self.assertEqual(self.on_count(f), 0)

    def test_configuration_error_does_not_retry(self):
        door, f = self.preopen()
        f.prefix = 'Cannot configure port'
        self.pulse(door)
        self.assertEqual(f.open_attempts, 2)
        self.assertIsNone(door._preopen_recovery)
        self.assertEqual(self.on_count(f), 0)


if __name__ == '__main__':
    unittest.main()
