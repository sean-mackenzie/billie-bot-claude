"""Common device behaviour: simulation time, boot and reset, connection lifecycle, line pacing.

What a PTY cannot reproduce and is therefore modelled here explicitly (SW §12.2, HF-06):

  * Reset on port open. Opening a CH340 Nano port asserts DTR and resets the microcontroller.
    `reset_on_open`: `always` (default; the SW §12.3 contract "every open resets it"), `never`, or
    `hupcl` (reset on the first open and on an open after a close with HUPCL set - the [PRO; UNV]
    behaviour SW §12.2 proposes to rely on; the CH340 driver behaviour is not established).
  * Silent boot. After a reset the bootloader runs for `boot_silent_ms` (SYNTHETIC default 1000 ms;
    the installed Nano's value is SC-02, issue #45, not measured): received bytes are discarded and
    nothing is sent.
  * Line rate. Bytes leave the device no faster than baud / 10 bytes per second of simulation time,
    so a reader sees partial lines as it would on the wire. This is pacing, not UART timing.
  * Baud mismatch. A client whose configured baud rate differs from the device's (read from the PTY
    termios in E2) receives deterministic noise instead of the bytes and its writes are discarded.
    This stands for a baud mismatch; it is not a model of UART framing errors.

While no client is connected (E2: the PTY is closed) the device keeps running and its output is
discarded, as a host-side port that is not open would drop it.
"""

from __future__ import annotations

import hashlib
from collections import deque
from typing import Any

from .clock import SimClock
from .events import EventLog
from .faults import FaultSchedule

RESET_ON_OPEN = ("always", "never", "hupcl")
BOOT, RUNNING = "BOOT", "RUNNING"
SYNTHETIC_BOOT_SILENT_MS = 1000


class SimDevice:
    role = "device"
    baud = 0
    fault_params: dict[str, set[str]] = {}
    one_shot: frozenset[str] = frozenset()
    fault_triggers: tuple[str, ...] = ("at_us", "at_signal")        # triggers this device counts (faults.TRIGGERS)
    fault_clears: dict[str, tuple[str, ...]] = {}      # per fault, when not both of faults.CLEARS

    def __init__(self, config: dict[str, Any] | None = None, faults: list[dict[str, Any]] | None = None,
                 seed: int = 0, start_us: int = 0):
        cfg = dict(config or {})
        self.clock = SimClock(start_us)
        self.log = EventLog(self.role, self.clock.now_us)
        self.seed = seed
        self.reset_on_open = cfg.pop("reset_on_open", "always")
        if self.reset_on_open not in RESET_ON_OPEN:
            raise ValueError(f"reset_on_open must be one of {RESET_ON_OPEN}")
        self.boot_silent_us = int(cfg.pop("boot_silent_ms", SYNTHETIC_BOOT_SILENT_MS)) * 1000
        self.pace = bool(cfg.pop("pace_output", True))
        self.config = cfg
        self.faults = FaultSchedule(faults or [], self.fault_params, self.log, self.one_shot,
                                    self.fault_triggers, self.fault_clears)
        self.connected = True
        self.client_baud: int | None = None
        self._dtr_dropped = True
        self._tx: deque[tuple[float, int]] = deque()
        self._tx_free_at = 0.0
        self.discarded_rx = 0
        self.discarded_tx = 0
        self.state = BOOT
        self.boot_ends_us = 0
        self.app_start_us = 0
        self.resets = 0
        self.signals = 0                                   # SIGUSR1 received by the process (serve.py)

    # ------------------------------------------------------------------- subclass interface
    def _on_app_start(self) -> None:  # firmware power-on and setup()
        raise NotImplementedError

    def _run_ms(self, t_us: int) -> None:  # one millisecond of firmware time ending at t_us
        raise NotImplementedError

    def _on_rx(self, data: bytes) -> None:
        raise NotImplementedError

    def _counters(self) -> dict[str, int]:
        return {}

    def _boot_ms(self, t_us: int) -> None:  # one millisecond inside the bootloader (firmware not running)
        pass

    # --------------------------------------------------------------------------- lifecycle
    def power_on(self) -> None:
        self.reset("power_on")

    def reset(self, reason: str) -> None:
        """Microcontroller reset: bootloader silence, then the application starts from its reset state."""
        self.resets += 1
        self.state = BOOT
        self.boot_ends_us = self.clock.now_us() + self.boot_silent_us
        now = self.clock.now_us()
        sent = deque(e for e in self._tx if e[0] <= now)  # already on the wire: the host still receives it
        dropped = len(self._tx) - len(sent)              # still in the UART when the reset hit: lost
        self._tx = sent
        self._tx_free_at = float(now)
        self.log.add("RESET", reason=reason, boot_silent_us=self.boot_silent_us, pending_tx_discarded=dropped)

    def connect(self, client_baud: int | None = None, hupcl: bool | None = None) -> None:
        """A host opens the port (E2: the PTY slave was opened)."""
        if self.connected:
            return
        self.connected = True
        self.client_baud = client_baud
        self.log.add("CONNECT", client_baud=client_baud, reset_on_open=self.reset_on_open)
        if self.reset_on_open == "always" or (self.reset_on_open == "hupcl" and self._dtr_dropped):
            self.reset("port_open_dtr")
        self._check_baud()

    def disconnect(self, hupcl: bool | None = None) -> None:
        if not self.connected:
            return
        self.connected = False
        self._dtr_dropped = True if hupcl is None else bool(hupcl)
        self.log.add("DISCONNECT", hupcl=hupcl)

    def set_client_baud(self, baud: int | None) -> None:
        if baud != self.client_baud:
            self.client_baud = baud
            self._check_baud()

    def _check_baud(self) -> None:
        if self.baud_mismatch:
            self.log.add("BAUD_MISMATCH", client_baud=self.client_baud, device_baud=self.effective_baud)

    @property
    def effective_baud(self) -> int:
        return self.baud

    @property
    def baud_mismatch(self) -> bool:
        return self.client_baud is not None and self.client_baud != self.effective_baud

    # ----------------------------------------------------------------------------- host I/O
    def write(self, data: bytes) -> None:
        """Bytes from the host, arriving at the current simulation time."""
        if not data:
            return
        if not self.connected or self.state == BOOT or self.baud_mismatch:
            self.discarded_rx += len(data)
            self.log.add("RX_DISCARDED", bytes=len(data),
                         reason="boot" if self.state == BOOT else "baud mismatch" if self.baud_mismatch else "closed")
            return
        self._on_rx(data)

    def _send(self, data: bytes, at_us: float) -> None:
        """Queue device output produced at simulation time at_us."""
        if not self.connected:
            self.discarded_tx += len(data)
            return
        if self.baud_mismatch:
            data = self._noise(data)
        byte_us = 1e7 / self.effective_baud if self.pace else 0.0
        t = max(float(at_us), self._tx_free_at)
        for b in data:
            self._tx.append((t, b))
            t += byte_us
        self._tx_free_at = t

    def _noise(self, data: bytes) -> bytes:
        h = hashlib.sha256(bytes([self.seed & 0xFF]) + data).digest()
        return bytes(h[i % len(h)] ^ data[i] for i in range(0, len(data), 2))

    def read(self) -> bytes:
        """Bytes on the wire by the current simulation time."""
        now = self.clock.now_us()
        out = bytearray()
        while self._tx and self._tx[0][0] <= now:
            out.append(self._tx.popleft()[1])
        return bytes(out)

    # ---------------------------------------------------------------------------------- time
    def advance_to(self, t_us: int) -> None:
        """Run the device, millisecond by millisecond, up to simulation time t_us."""
        while True:
            now = self.clock.now_us()
            nxt = (now // 1000 + 1) * 1000
            if nxt > t_us:
                self.clock.advance_to(max(now, t_us))
                return
            self.clock.advance_to(nxt)
            self.faults.update(nxt, signals=self.signals, **self._counters())
            self._fault_hooks()
            if self.state == BOOT:
                self._boot_ms(nxt)
                if nxt >= self.boot_ends_us:
                    self.state = RUNNING
                    self.app_start_us = nxt
                    self.log.add("APPLICATION_START")
                    self._on_app_start()
                continue
            self._run_ms(nxt)

    def advance(self, dt_us: int) -> None:
        self.advance_to(self.clock.now_us() + dt_us)

    def _fault_hooks(self) -> None:
        """Faults that act on the device as a whole (reset) are applied here by subclasses."""

    def summary(self) -> dict[str, Any]:
        return {"role": self.role, "state": self.state, "resets": self.resets, "t_us": self.clock.now_us(),
                "discarded_rx_bytes": self.discarded_rx, "discarded_tx_bytes": self.discarded_tx,
                "faults": self.faults.summary()}
