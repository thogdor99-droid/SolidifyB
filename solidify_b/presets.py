# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Baoz

"""Built-in 2D rim profile curve presets and curve manipulation helpers."""

from __future__ import annotations

import bpy

# Each preset is a tuple of (id, label, description, points)
# where each point is (x, y, handle_type).
CURVE_PRESETS: tuple[tuple[str, str, str, list[tuple[float, float, str]]], ...] = (
    (
        "ROUND",
        "Round",
        "Smooth convex bullnose arch",
        [
            (0.0, 0.0, "AUTO"),
            (0.5, 0.5, "AUTO"),
            (1.0, 0.0, "AUTO"),
        ],
    ),
    (
        "CONCAVE",
        "Concave",
        "Smooth inward curved groove",
        [
            (0.0, 0.0, "AUTO"),
            (0.5, -0.5, "AUTO"),
            (1.0, 0.0, "AUTO"),
        ],
    ),
    (
        "S_CURVE",
        "S-Curve",
        "Classic ogee S-wave molding profile",
        [
            (0.0, 0.0, "AUTO"),
            (0.28, 0.45, "AUTO"),
            (0.72, -0.45, "AUTO"),
            (1.0, 0.0, "AUTO"),
        ],
    ),
    (
        "CHAMFER",
        "Chamfer",
        "Flat outer edge with angled top and bottom bevels",
        [
            (0.0, -0.35, "VECTOR"),
            (0.2, 0.2, "VECTOR"),
            (0.8, 0.2, "VECTOR"),
            (1.0, -0.35, "VECTOR"),
        ],
    ),
    (
        "TAPER",
        "Taper",
        "Slanted wall tapering smoothly from base to top",
        [
            (0.0, 0.35, "VECTOR"),
            (1.0, -0.35, "VECTOR"),
        ],
    ),
    (
        "STEP",
        "Step",
        "Two-tier architectural step profile",
        [
            (0.0, 0.35, "VECTOR"),
            (0.45, 0.35, "VECTOR"),
            (0.55, -0.15, "VECTOR"),
            (1.0, -0.15, "VECTOR"),
        ],
    ),
    (
        "FLAT",
        "Flat",
        "Straight neutral wall (zero curve offset)",
        [
            (0.0, 0.0, "VECTOR"),
            (1.0, 0.0, "VECTOR"),
        ],
    ),
)

PRESET_BY_ID = {item[0]: item for item in CURVE_PRESETS}


def apply_preset_to_curve(curve_node: bpy.types.Node, preset_id: str) -> bool:
    """Apply a named preset to *curve_node*'s CurveMapping."""
    preset = PRESET_BY_ID.get(preset_id)
    if preset is None or curve_node is None:
        return False

    _, _, _, points = preset
    mapping = curve_node.mapping
    mapping.use_clip = True
    mapping.clip_min_x = 0.0
    mapping.clip_max_x = 1.0
    mapping.clip_min_y = -1.0
    mapping.clip_max_y = 1.0

    curve = mapping.curves[0]
    while len(curve.points) > 2:
        curve.points.remove(curve.points[-1])

    # Set first and last points first, then insert intermediates
    first_x, first_y, first_h = points[0]
    last_x, last_y, last_h = points[-1]
    curve.points[0].location = (first_x, first_y)
    curve.points[0].handle_type = first_h
    curve.points[1].location = (last_x, last_y)
    curve.points[1].handle_type = last_h

    for px, py, ph in points[1:-1]:
        pt = curve.points.new(px, py)
        pt.handle_type = ph

    mapping.update()
    return True


def invert_curve_y(curve_node: bpy.types.Node) -> None:
    """Invert all point Y coordinates (convex <-> concave)."""
    mapping = curve_node.mapping
    curve = mapping.curves[0]
    for pt in curve.points:
        pt.location = (pt.location.x, max(-1.0, min(1.0, -pt.location.y)))
    mapping.update()


def flip_curve_x(curve_node: bpy.types.Node) -> None:
    """Mirror all point X coordinates (bottom <-> top)."""
    mapping = curve_node.mapping
    curve = mapping.curves[0]
    coords = [(1.0 - pt.location.x, pt.location.y, pt.handle_type) for pt in curve.points]
    coords.sort(key=lambda item: item[0])

    while len(curve.points) > 2:
        curve.points.remove(curve.points[-1])

    curve.points[0].location = (coords[0][0], coords[0][1])
    curve.points[0].handle_type = coords[0][2]
    curve.points[1].location = (coords[-1][0], coords[-1][1])
    curve.points[1].handle_type = coords[-1][2]

    for px, py, ph in coords[1:-1]:
        pt = curve.points.new(px, py)
        pt.handle_type = ph

    mapping.update()
