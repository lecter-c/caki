"""3D Mesh converter using trimesh (OBJ, STL, GLB, GLTF, PLY, DAE, 3MF)."""

from __future__ import annotations

from pathlib import Path

import trimesh

from caki.converters.base import (
    ConversionAction,
    ConversionRequest,
    ConversionResult,
    Converter,
)
from caki.paths import unique_output_path

MESH_EXTS = {".obj", ".stl", ".glb", ".gltf", ".ply", ".dae", ".3mf"}

MESH_TARGETS: list[tuple[str, str, str, int]] = [
    ("to_obj", "OBJ", ".obj", 10),
    ("to_stl", "STL", ".stl", 15),
    ("to_glb", "GLB", ".glb", 20),
    ("to_gltf", "GLTF", ".gltf", 25),
    ("to_ply", "PLY", ".ply", 30),
    ("to_3mf", "3MF", ".3mf", 35),
    ("to_dae", "DAE", ".dae", 40),
]


class Mesh3DConverter(Converter):
    category = "mesh3d"
    supported_extensions = MESH_EXTS

    def actions_for(self, sources: list[Path]) -> list[ConversionAction]:
        exts = {s.suffix.lower() for s in sources}
        if not exts or not exts.issubset(self.supported_extensions):
            return []
        actions = [
            ConversionAction(aid, label, "mesh3d", ext, priority=prio)
            for aid, label, ext, prio in MESH_TARGETS
        ]
        if len(exts) == 1:
            only = next(iter(exts))
            actions = [a for a in actions if a.target_ext != only]
        return actions

    def convert(self, req: ConversionRequest) -> ConversionResult:
        ext_map = {aid: ext for aid, _, ext, _ in MESH_TARGETS}
        target_ext = ext_map.get(req.action_id)
        if not target_ext:
            return ConversionResult(False, [], f"Bilinmeyen 3D işlemi: {req.action_id}")

        outputs: list[Path] = []
        for src in req.sources:
            loaded = trimesh.load(str(src))
            dest = unique_output_path(src, target_ext)
            loaded.export(str(dest))
            outputs.append(dest)

        return ConversionResult(True, outputs, f"{len(outputs)} 3D model dönüştürüldü.")
