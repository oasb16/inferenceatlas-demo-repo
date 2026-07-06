"""Runtime packet gate — apps read .iapkt and enforce movement_classes before acting."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .packet_loader import REPO_ROOT, discover_packets, load_packet, load_registry


class PacketGateError(PermissionError):
    """Raised when a requested action is blocked by the bound .iapkt packet."""

    def __init__(self, *, action: str, bucket: str, packet_id: str, detail: str) -> None:
        self.action = action
        self.bucket = bucket
        self.packet_id = packet_id
        self.detail = detail
        super().__init__(detail)


@dataclass(frozen=True)
class GateDecision:
    action: str
    bucket: str
    packet_id: str
    content_hash: str
    allowed_to_execute: bool
    message: str


class PacketGate:
    """Enforce movement_classes from a loaded .iapkt packet."""

    def __init__(self, packet: Mapping[str, Any]) -> None:
        self.packet = dict(packet)
        self.movement = dict(packet.get("movement_classes") or {})
        self.packet_id = str(packet.get("packet_id") or "")
        self.content_hash = str(packet.get("content_hash") or "")

    @classmethod
    def from_app(cls, app_id_or_folder: str) -> "PacketGate":
        packet = load_packet_for_app(app_id_or_folder)
        return cls(packet)

    def _match_bucket(self, action: str) -> str:
        needle = action.strip().lower()
        for bucket in ("allowed", "review_required", "blocked"):
            for item in self.movement.get(bucket) or []:
                item_text = str(item).lower()
                if needle == item_text or needle in item_text or item_text in needle:
                    return bucket
        return "blocked"

    def classify(self, action: str) -> str:
        return self._match_bucket(action)

    def check(self, action: str) -> GateDecision:
        bucket = self.classify(action)
        if bucket == "allowed":
            return GateDecision(
                action=action,
                bucket=bucket,
                packet_id=self.packet_id,
                content_hash=self.content_hash,
                allowed_to_execute=True,
                message=f"Packet allows '{action}'.",
            )
        if bucket == "review_required":
            return GateDecision(
                action=action,
                bucket=bucket,
                packet_id=self.packet_id,
                content_hash=self.content_hash,
                allowed_to_execute=False,
                message=f"Packet requires human review before '{action}'.",
            )
        return GateDecision(
            action=action,
            bucket=bucket,
            packet_id=self.packet_id,
            content_hash=self.content_hash,
            allowed_to_execute=False,
            message=f"Packet blocks '{action}'.",
        )

    def require_allowed(self, action: str) -> GateDecision:
        decision = self.check(action)
        if decision.bucket != "allowed":
            raise PacketGateError(
                action=action,
                bucket=decision.bucket,
                packet_id=self.packet_id,
                detail=decision.message,
            )
        return decision

    def require_allowed_or_review(self, action: str) -> GateDecision:
        decision = self.check(action)
        if decision.bucket == "blocked":
            raise PacketGateError(
                action=action,
                bucket=decision.bucket,
                packet_id=self.packet_id,
                detail=decision.message,
            )
        return decision


def _index_registry_apps(registry: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    by_id: dict[str, dict[str, Any]] = {}
    by_folder: dict[str, dict[str, Any]] = {}
    for app in registry.get("apps") or []:
        app_dict = dict(app)
        by_id[str(app.get("id") or "")] = app_dict
        by_folder[str(app.get("folder") or "")] = app_dict
    return {"by_id": by_id, "by_folder": by_folder}


def _packet_index() -> dict[str, Path]:
    index: dict[str, Path] = {}
    for path in discover_packets():
        packet = load_packet(path)
        pid = str(packet.get("packet_id") or "")
        if pid:
            index[pid] = path
    return index


def load_packet_for_app(app_id_or_folder: str) -> dict[str, Any]:
    registry = load_registry()
    indexes = _index_registry_apps(registry)
    app = indexes["by_id"].get(app_id_or_folder) or indexes["by_folder"].get(app_id_or_folder)
    if not app:
        raise KeyError(f"unknown app: {app_id_or_folder}")
    packet_id = str(app.get("packet_id") or "")
    packet_path = _packet_index().get(packet_id)
    if not packet_path:
        raise FileNotFoundError(
            f"No .iapkt for packet_id={packet_id}. Run: python3 scripts/build_packets.py"
        )
    return load_packet(packet_path)
