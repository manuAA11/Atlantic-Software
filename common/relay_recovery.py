"""One OFF-only reconnection after a completed, failed relay pulse cleanup.

Keep the accepted driver and its ordering/watchdog rules in door_access intact.
This policy never retries ON, authorization or check-in. A transient failure
opening the port BEFORE any write can retry the native open once, within the
original authorization deadline. A recovered
write confirms transmission only; the LCUS-1 does not report contact position.
"""
from __future__ import annotations

from .door_access import DoorController, matches_port, open_relay, relay_failure


class _TrackedConnection:
    """A native close must actually return successfully before reopening."""

    def __init__(self, native):
        self.native = native
        self.close_succeeded = False

    def __getattr__(self, name):
        return getattr(self.native, name)

    def close(self):
        self.native.close()
        self.close_succeeded = True


class RecoveringDoorController(DoorController):
    """Recover terminal OFF failures and safe transient pre-open errors.

    Reopening after a pulse requires a successful native close. A proven
    failed CreateFile may retry once before any write, while the original
    access remains fresh; otherwise one idle OFF-only recovery can restore
    readiness without replaying an old access. ON failure, uncertain close,
    changed identity/configuration, and shutdown remain fail-closed.
    """

    def __init__(self, *args, transport=open_relay, **kwargs):
        self._native_transport = transport
        self._last_connection = None
        self._recovering_off = False
        self._opening_context = None
        self._startup_rest = True
        self._preopen_recovery = None
        super().__init__(*args, transport=self._open_tracked, **kwargs)

    def _open_tracked(self, config):
        if self._recovering_off:
            # Validate again immediately before opening, including transports
            # injected by callers. Never follow a changed COM to another USB.
            if not any(matches_port(config, item) for item in self.ports_provider()):
                raise OSError('La identidad USB seleccionada cambió.')
        try:
            native = self._native_transport(config)
        except Exception as error:
            # Startup never has an access to retry. A failed CreateFile on
            # the initial OFF may schedule only the existing one-shot idle OFF.
            if self._startup_rest and self._safe_preopen_error(error, config):
                self._preopen_recovery = (config, self._generation, self.clock() + 2)
                raise
            context = self._opening_context
            if self._recovering_off or not context or not self._safe_preopen_error(error, config):
                raise
            created, generation = context
            # This is the original access, under the original equipment lock,
            # BEFORE a session or any relay write exists. Never re-run the RPC.
            self._record('relay_preopen_retry_start', port=config.port,
                         reason='serial_open', **relay_failure(error, config.port))
            self._preopen_recovery = (config, generation, self.clock() + 2)
            if (self._stop.wait(0.2) or self._cancel.is_set() or
                    self.clock() - created > 2 or
                    not self._current_recovery_config(config, generation) or
                    not any(matches_port(config, item) for item in self.ports_provider())):
                raise
            try:
                native = self._native_transport(config)
            except Exception as retry_error:
                if not self._safe_preopen_error(retry_error, config):
                    self._preopen_recovery = None
                raise
            self._preopen_recovery = None
            self._record('relay_preopen_retry_succeeded', port=config.port, reason='serial_open')
        if (self._recovering_off and self._last_connection is not None and
                native is self._last_connection.native):
            # A custom factory could have reopened the same Python object.
            # Dispose that handle as well; do not leave an untracked port open.
            native.close()
            raise OSError('La recuperación requiere un puerto nuevo.')
        tracked = _TrackedConnection(native)
        self._last_connection = tracked
        return tracked

    def _safe_preopen_error(self, error, config):
        details = relay_failure(error, config.port)
        previous = self._last_connection
        # An eligible WinError 31 is raised by the factory before a
        # connection was returned; no ON was attempted. pySerial 3.5 uses this
        # exact prefix only on a failed CreateFile, before it owns a handle;
        # a configuration error can have ambiguous native close. Do not retry
        # that case, an ON/close error, an unverified stage or another COM.
        return (getattr(error, '_door_stage', '') == 'serial_open' and
                details['winerror'] == 31 and
                details['error_type'] == 'SerialException' and
                str(error).startswith(f'could not open port {config.port!r}: ') and
                self._session is None and (previous is None or previous.close_succeeded))

    def _check_connection(self):
        super()._check_connection()
        recovery = self._preopen_recovery
        if not recovery:
            return
        config, generation, retry_at = recovery
        if not self._fault or not self._current_recovery_config(config, generation):
            self._preopen_recovery = None
            return
        if self.clock() < retry_at:
            return
        if not any(matches_port(config, item) for item in self.ports_provider()):
            # Missing identity does not authorize another device, or any replay.
            return
        with self._guard:
            if self._pending or self._stop.is_set():
                return
            self._pending = True
        self._preopen_recovery = None  # at most one idle OFF recovery per fault
        previous = self._last_connection
        try:
            if not self._current_recovery_config(config, generation):
                return
            self._recovering_off = True
            self._record('relay_preopen_recovery_start', port=config.port, reason='off_only')
            super()._execute('secure', config, None, self.clock(), generation)
            current = self._last_connection
            if (current is None or current is previous or not current.close_succeeded or self._fault or
                    not self._current_recovery_config(config, generation)):
                self._fault = True
                self._record('relay_preopen_recovery_failed', port=config.port, reason='secure_cycle_incomplete')
                return
            self._record('relay_preopen_recovery_succeeded', port=config.port, reason='off_only')
            self._status('Comunicación recuperada. OFF enviado. Comprueba la puerta y revisa la asistencia antes de otra lectura.')
        except Exception as error:
            self._fault = True
            self._record('relay_preopen_recovery_failed', port=config.port, **relay_failure(error, config.port))
        finally:
            self._recovering_off = False
            with self._guard:
                self._pending = False

    def _current_recovery_config(self, config, generation):
        return (not self.offline and not self._stop.is_set() and config.enabled and
                generation == self._generation and self.store.load() == config)

    def _recover_terminal_off(self, error, config, generation):
        previous = self._last_connection
        details = relay_failure(error, config.port)
        if (previous is None or not previous.close_succeeded or self._session is not None or
                details['stage'] not in ('final_rest_write', 'final_rest_drain') or
                details['error_type'] not in ('SerialException', 'SerialTimeoutException',
                                             'OSError', 'PermissionError', 'TimeoutError')):
            return False
        try:
            if not self._current_recovery_config(config, generation):
                return False
            self._record('relay_off_recovery_start', port=config.port,
                         reason='one_fresh_handle', **details)
            self._status('Restableciendo la comunicación del relé; la apertura no se repite.', 'warning')
            # Interruptible settling time, once per failed pulse, off the UI.
            if self._stop.wait(0.2) or not self._current_recovery_config(config, generation):
                self._record('relay_off_recovery_skipped', port=config.port, reason='configuration_or_shutdown')
                return False
            self._recovering_off = True
            try:
                # Direct call to the unchanged secure path: OFF only, no
                # database write/claim, no pulse timer, no recursive policy.
                # Its nonblocking equipment lock also covers Admin/Reception.
                super()._execute('secure', config, None, self.clock(), generation)
            finally:
                self._recovering_off = False
            current = self._last_connection
            if (current is previous or not current.close_succeeded or self._fault or
                    not self._current_recovery_config(config, generation)):
                self._fault = True
                self._record('relay_off_recovery_skipped', port=config.port, reason='secure_cycle_incomplete')
                return False
            self._record('relay_off_recovery_succeeded', port=config.port,
                         reason='off_only', state='Reposo (OFF enviado)')
            self._status('Comunicación del relé recuperada: OFF enviado. Comprueba la puerta; la apertura no se repitió.')
            return True
        except Exception as recovery_error:
            self._fault = True
            self._record('relay_off_recovery_failed', port=config.port,
                         **relay_failure(recovery_error, config.port), state='Desconocido')
            return False

    def _execute(self, kind, config, payload, created, generation):
        # The first command at startup is the controller's configured OFF.
        # Explicit resets and recovery failures must not schedule another reset.
        self._startup_rest = self._startup_rest and kind == 'secure' and generation == 0
        # Only a fresh, authorized automatic access may retry a pre-ON open.
        self._opening_context = (created, generation) if kind == 'access' else None
        if kind == 'secure':
            # An explicit reset supersedes an older pending idle reset.
            self._preopen_recovery = None
        try:
            return super()._execute(kind, config, payload, created, generation)
        except Exception as error:
            if kind in ('access', 'manual', 'test') and self._recover_terminal_off(error, config, generation):
                return None
            raise
        finally:
            self._startup_rest = False
            self._opening_context = None
