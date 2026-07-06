"""Load inferenceatlas-agent-demo modules without clashing with this repo's agent package."""

from __future__ import annotations

import importlib.util
import os
import sys
import types
from pathlib import Path
from typing import Any

_BRIDGE_CACHE: dict[str, Any] | None = None
_PKG = "ia_demo_agent"


def _agent_demo_root() -> Path:
    env = os.environ.get("INFERENCEATLAS_AGENT_DEMO")
    if env:
        return Path(env)
    here = Path(__file__).resolve().parents[1]
    sibling = here.parent / "inferenceatlas-agent-demo"
    if sibling.exists():
        return sibling
    raise FileNotFoundError(
        "Set INFERENCEATLAS_AGENT_DEMO to inferenceatlas-agent-demo checkout"
    )


def _ensure_package(package_root: Path) -> None:
    if _PKG in sys.modules:
        return
    pkg = types.ModuleType(_PKG)
    pkg.__path__ = [str(package_root)]  # type: ignore[attr-defined]
    pkg.__package__ = _PKG
    sys.modules[_PKG] = pkg


def _stub_scenarios(demo_root: Path) -> None:
    full_name = f"{_PKG}.scenarios"
    if full_name in sys.modules:
        return
    mod = types.ModuleType(full_name)
    mod.ROOT_DIR = demo_root
    mod.__package__ = _PKG
    sys.modules[full_name] = mod


def _load_module(name: str, *, package_root: Path) -> Any:
    full_name = f"{_PKG}.{name}"
    if full_name in sys.modules:
        return sys.modules[full_name]
    path = package_root / f"{name}.py"
    spec = importlib.util.spec_from_file_location(full_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    module.__package__ = _PKG
    sys.modules[full_name] = module
    spec.loader.exec_module(module)
    return module


def import_agent_demo() -> dict[str, Any]:
    global _BRIDGE_CACHE
    if _BRIDGE_CACHE is not None:
        return _BRIDGE_CACHE

    demo_root = _agent_demo_root()
    package_root = demo_root / "agent"
    _ensure_package(package_root)
    _stub_scenarios(demo_root)

    for name in ("access_request", "rules", "packet", "iapkt_obligations", "review_run", "iapkt_packet"):
        _load_module(name, package_root=package_root)

    review_run = sys.modules[f"{_PKG}.review_run"]
    iapkt_packet = sys.modules[f"{_PKG}.iapkt_packet"]
    packet = sys.modules[f"{_PKG}.packet"]
    access_request = sys.modules[f"{_PKG}.access_request"]

    _BRIDGE_CACHE = {
        "AccessRequest": access_request.AccessRequest,
        "ToolRequest": access_request.ToolRequest,
        "ReviewRun": review_run.ReviewRun,
        "build_decision_packet": packet.build_decision_packet,
        "build_iapkt_from_review_run": iapkt_packet.build_iapkt_from_review_run,
        "classify_review_run_access_request": review_run.classify_review_run_access_request,
        "create_review_run": review_run.create_review_run,
        "iapkt_content_hash": iapkt_packet.iapkt_content_hash,
        "iapkt_packet_path": iapkt_packet.iapkt_packet_path,
        "normalize_movement_classes": review_run.normalize_movement_classes,
        "record_review_run_packet": review_run.record_review_run_packet,
        "serialize_iapkt": iapkt_packet.serialize_iapkt,
    }
    return _BRIDGE_CACHE
