"""Load and validate .iapkt portable packets."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping


IAPKT_SCHEMA_VERSION = "iapkt.v1"
REPO_ROOT = Path(__file__).resolve().parents[1]
PACKETS_DIR = REPO_ROOT / "ia" / "packets"


def _public_dict(value: Any) -> Any:
    if isinstance(value, tuple):
        return [_public_dict(item) for item in value]
    if isinstance(value, list):
        return [_public_dict(item) for item in value]
    if isinstance(value, dict):
        return {str(k): _public_dict(v) for k, v in value.items()}
    return value


def iapkt_content_hash(body: Mapping[str, Any]) -> str:
    canonical = {
        "schema_version": body.get("schema_version"),
        "packet_id": body.get("packet_id"),
        "revision_id": body.get("revision_id"),
        "revision_number": body.get("revision_number"),
        "movement_classes": body.get("movement_classes"),
        "obligation_graph": {
            "obligations": [
                {
                    "id": o.get("id"),
                    "status": o.get("status"),
                    "approved_at": o.get("approved_at"),
                }
                for o in (body.get("obligation_graph") or {}).get("obligations") or []
                if isinstance(o, dict)
            ],
            "edges": (body.get("obligation_graph") or {}).get("edges"),
        },
        "packet_body": body.get("packet_body"),
        "portkey_binding": {
            k: body.get("portkey_binding", {}).get(k)
            for k in ("guardrail_id", "config_id", "required_metadata_keys", "reconcile_status")
            if isinstance(body.get("portkey_binding"), dict)
        },
    }
    payload = json.dumps(_public_dict(canonical), sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def parse_iapkt(text: str) -> dict[str, Any]:
    data = json.loads(text)
    if data.get("schema_version") != IAPKT_SCHEMA_VERSION:
        raise ValueError(f"unsupported .iapkt schema: {data.get('schema_version')}")
    expected = iapkt_content_hash(data)
    if data.get("content_hash") != expected:
        raise ValueError("content_hash mismatch — packet may be tampered or stale")
    return data


def discover_packets(packets_dir: Path = PACKETS_DIR) -> list[Path]:
    if not packets_dir.exists():
        return []
    return sorted(packets_dir.rglob("*.iapkt"))


def load_packet(path: Path) -> dict[str, Any]:
    return parse_iapkt(path.read_text(encoding="utf-8"))


def load_registry() -> dict[str, Any]:
    registry_path = REPO_ROOT / "apps" / "registry.yml"
    if not registry_path.exists():
        return {"apps": []}
    return _parse_simple_yaml(registry_path.read_text(encoding="utf-8"))


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """Minimal YAML parser for apps/registry.yml (no external deps)."""
    lines = text.splitlines()
    root: dict[str, Any] = {}
    apps: list[dict[str, Any]] = []
    current_app: dict[str, Any] | None = None
    current_key: str | None = None
    desc_lines: list[str] = []

    def flush_desc() -> None:
        nonlocal current_key, desc_lines
        if current_app is not None and current_key == "description" and desc_lines:
            current_app["description"] = " ".join(desc_lines).strip()
            desc_lines = []
            current_key = None

    for raw in lines:
        line = raw.rstrip()
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("apps:"):
            continue
        if stripped.startswith("- id:"):
            flush_desc()
            if current_app:
                apps.append(current_app)
            current_app = {"id": stripped.split(":", 1)[1].strip()}
            current_key = None
            continue
        if current_app is None and ":" in stripped:
            key, val = stripped.split(":", 1)
            root[key.strip()] = val.strip()
            continue
        if current_app is not None:
            if stripped.endswith(":") and not stripped.startswith("- "):
                flush_desc()
                current_key = stripped[:-1].strip()
                continue
            if stripped.startswith("description:") and stripped.endswith(">"):
                current_key = "description"
                desc_lines = []
                continue
            if current_key == "description":
                if stripped and not stripped[0].isalpha() or line.startswith("  "):
                    desc_lines.append(stripped)
                    continue
            if ":" in stripped:
                flush_desc()
                key, val = stripped.split(":", 1)
                current_app[key.strip()] = val.strip()
    flush_desc()
    if current_app:
        apps.append(current_app)
    root["apps"] = apps
    return root
