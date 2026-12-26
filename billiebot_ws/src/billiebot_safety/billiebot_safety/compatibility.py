"""Do the processes and hosts run the same thing? (C7; V2-CFG-004, V2-IF-005; IF-ROS-23, -26.) No ROS.

Every host's runtime identity and every node's status is kept separately, for the life of the supervisor. A statement
that contradicts this supervisor's own snapshot is a conflict; a required statement that is absent is missing. What
legitimately differs between hosts (their full configuration identity, which includes the host part) is compared with
the same host's identity only. Whether a host is still alive is another question (C14).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

ESTABLISHED = 1                                      # IdentityElement.ESTABLISHED
LOCAL_NODES = ("motor_nano_driver", "sensor_nano_driver", "motion_arbiter")
SOURCES = {0: "UNKNOWN", 1: "PHYSICAL", 2: "SIMULATED", 3: "MOCK", 4: "REPLAY"}


@dataclass(frozen=True)
class Identity:
    interface_version: str
    interface_digest: str
    shared: str                                      # '' when not established
    motion: str
    configuration: str
    data_source: str


@dataclass(frozen=True)
class NodeIdentity:
    loaded: bool
    configuration: str
    motion: str
    data_source: str


class Compatibility:
    def __init__(self, own: Identity, host: str, peer: str):
        """host: this supervisor's; peer: the other host of the system. Empty: not given."""
        self.own, self.host, self.peer = own, host, peer
        self.identities: dict[str, list[Identity]] = {}
        self.nodes: dict[tuple[str, str], NodeIdentity] = {}

    def on_identity(self, m: Any) -> None:
        def value(e) -> str:
            return e.value if e.status == ESTABLISHED else ""
        i = Identity(m.interface_version.version, m.interface_version.definitions_sha256, value(m.shared_configuration_identity),
                     value(m.motion_configuration_identity), value(m.configuration_identity), SOURCES.get(m.data_source.value, "UNKNOWN"))
        seen = self.identities.setdefault(m.host, [])
        if i not in seen and len(seen) < 8:
            seen.append(i)

    def on_node(self, m: Any) -> None:
        self.nodes[m.host, m.node_name] = NodeIdentity(m.configuration_loaded, m.configuration_identity,
                                                       m.motion_configuration_identity, SOURCES.get(m.data_source.value, "UNKNOWN"))

    def conflicts(self) -> list[str]:
        out, own = [], self.own
        for host, seen in sorted(self.identities.items()):
            if len(seen) > 1:
                out.append(f"host {host or '(none)'} has published {len(seen)} different identities")
            for i in seen:
                if (i.interface_version, i.interface_digest) != (own.interface_version, own.interface_digest):
                    out.append(f"host {host}: interface {i.interface_version} ({i.interface_digest[:12]}), here "
                               f"{own.interface_version} ({own.interface_digest[:12]})")
                pairs = [("shared configuration", i.shared, own.shared), ("motion-relevant configuration", i.motion, own.motion)]
                if host == self.host:
                    pairs.append(("configuration", i.configuration, own.configuration))
                out += [f"host {host}: {what} {a[:12]}, here {b[:12]}" for what, a, b in pairs if a and a != b]
                if i.data_source != own.data_source:
                    out.append(f"host {host}: data source {i.data_source}, here {own.data_source}")
        for (host, name), n in sorted(self.nodes.items()):
            if n.data_source != own.data_source:
                out.append(f"node {name} on {host or '(no host)'}: data source {n.data_source}, here {own.data_source}")
            if not n.loaded:
                continue
            expected = self._configuration(host)
            if expected and n.configuration != expected:
                out.append(f"node {name} on {host}: configuration {n.configuration[:12]}, its host has {expected[:12]}")
            if n.motion != own.motion:
                out.append(f"node {name} on {host or '(no host)'}: motion-relevant configuration {n.motion[:12]}, here {own.motion[:12]}")
        return out

    def missing(self, navigation: bool) -> list[str]:
        if not self.host:
            return ["this supervisor was given no host identifier"]
        out = self._missing_identity(self.host)
        for name in LOCAL_NODES:
            n = self.nodes.get((self.host, name))
            if n is None:
                out.append(f"no status of {name} on {self.host}")
            elif not n.loaded:
                out.append(f"{name} has loaded no configuration")
        if navigation:
            out += self._missing_identity(self.peer) if self.peer else ["no peer host identifier was given"]
        return out

    def _configuration(self, host: str) -> str:
        if host == self.host:
            return self.own.configuration
        seen = self.identities.get(host)
        return seen[-1].configuration if seen else ""

    def _missing_identity(self, host: str) -> list[str]:
        seen = self.identities.get(host)
        if not seen:
            return [f"no runtime identity of host {host}"]
        i = seen[-1]
        absent = [w for w, v in (("shared", i.shared), ("motion-relevant", i.motion), ("full", i.configuration)) if not v]
        return [f"host {host}: {', '.join(absent)} configuration identity not established"] if absent else []
