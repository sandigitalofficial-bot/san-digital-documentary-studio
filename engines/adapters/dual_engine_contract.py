"""
SAN Digital Cinematic Intelligence OS (V17.0)
Dual Cinematic Engine Contract (V16.0 Part 09–11, CONST-034)

Preserves Blender MCP / Python and Unreal Engine 5 MCP / Python as first-class
architectural targets while enforcing honest remote-resource admission:
- Blender headless CPU rendering is supported on authorized Linux remote workers.
- Unreal Engine 5 remains DISABLED until an authorized PKR 0 remote GPU worker is secured.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class EngineAdmissionStatus:
    engine: Literal["procedural_2d", "blender", "unreal_engine_5"]
    admitted: bool
    remote_gpu_required: bool
    mcp_supported: bool
    reason: str


ENGINE_REGISTRY: dict[str, EngineAdmissionStatus] = {
    "procedural_2d": EngineAdmissionStatus(
        engine="procedural_2d",
        admitted=True,
        remote_gpu_required=False,
        mcp_supported=False,
        reason="Admitted on GitHub Actions ubuntu-latest (PKR 0, PyCairo + OpenCV + FFmpeg).",
    ),
    "blender": EngineAdmissionStatus(
        engine="blender",
        admitted=True,
        remote_gpu_required=False,
        mcp_supported=True,
        reason="Supported for headless CPU/Grease Pencil scenes when scene requirements justify it.",
    ),
    "unreal_engine_5": EngineAdmissionStatus(
        engine="unreal_engine_5",
        admitted=False,
        remote_gpu_required=True,
        mcp_supported=True,
        reason="PAUSED (V16.0 Part 47): No authorized PKR 0 remote GPU worker secured yet.",
    ),
}
