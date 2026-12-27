# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Baoz

"""Geometry Nodes graph builder for the SolidifyB modifier."""

from __future__ import annotations

import bpy

NODE_GROUP_PREFIX = "SolidifyB_Profile"
MODIFIER_PREFIX = "SolidifyB"
CURVE_NODE_NAME = "SolidifyB_ProfileCurve"
PROP_TAG = "solidifyb_node_group"
PROP_VERSION = "solidifyb_version"
CURRENT_VERSION = 1

# Socket names exposed on the Geometry Nodes modifier interface.
SOCK_GEOMETRY = "Geometry"
SOCK_THICKNESS = "Thickness"
SOCK_OFFSET = "Offset"
SOCK_EVEN_THICKNESS = "Even Thickness"
SOCK_RIM_SEGMENTS = "Rim Segments"
SOCK_CURVE_STRENGTH = "Curve Strength"
SOCK_PROPORTIONAL = "Proportional to Thickness"
SOCK_FILL_CAPS = "Fill Caps"
SOCK_PANEL_SPLIT = "Panel Split Sharp"
SOCK_SHADE_SMOOTH_RIM = "Shade Smooth Rim"
SOCK_RIM_MAT_OFFSET = "Rim Material Offset"
SOCK_CAP_MAT_OFFSET = "Cap Material Offset"


def is_solidifyb_modifier(mod: bpy.types.Modifier | None) -> bool:
    """Return True if *mod* is a Geometry Nodes modifier created by SolidifyB."""
    if mod is None or mod.type != "NODES":
        return False
    ng = getattr(mod, "node_group", None)
    if ng is None:
        return False
    return bool(ng.get(PROP_TAG, False))


def get_curve_node(mod: bpy.types.Modifier | None) -> bpy.types.Node | None:
    """Return the ShaderNodeFloatCurve node inside a SolidifyB modifier, if any."""
    if not is_solidifyb_modifier(mod):
        return None
    ng = mod.node_group
    node = ng.nodes.get(CURVE_NODE_NAME)
    if node is not None and node.bl_idname == "ShaderNodeFloatCurve":
        return node
    for n in ng.nodes:
        if n.bl_idname == "ShaderNodeFloatCurve":
            return n
    return None


def get_socket_identifier(ng: bpy.types.NodeTree, socket_name: str) -> str | None:
    """Return the modifier input identifier for an interface socket name."""
    for item in ng.interface.items_tree:
        if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name == socket_name:
            return item.identifier
    return None


def get_modifier_input_prop(mod: bpy.types.Modifier, ident: str) -> tuple[object, str] | None:
    """Return (owner, prop_name) for layout.prop() across Blender 5.0–5.2+."""
    props = getattr(mod, "properties", None)
    if props is not None and hasattr(props, "inputs"):
        sub = getattr(props.inputs, ident, None)
        if sub is not None and hasattr(sub, "value"):
            return sub, "value"
    if ident in mod:
        return mod, f'["{ident}"]'
    return None


def iter_solidifyb_modifiers(obj: bpy.types.Object | None) -> list[bpy.types.Modifier]:
    """Return all SolidifyB modifiers on *obj* in stack order."""
    if obj is None:
        return []
    return [m for m in obj.modifiers if is_solidifyb_modifier(m)]


def get_active_solidifyb_modifier(obj: bpy.types.Object | None) -> bpy.types.Modifier | None:
    """Return the active SolidifyB modifier on *obj*, or the first one if another modifier is active."""
    if obj is None:
        return None
    active = obj.modifiers.active
    if is_solidifyb_modifier(active):
        return active
    mods = iter_solidifyb_modifiers(obj)
    return mods[0] if mods else None


def _add_socket(
    ng: bpy.types.NodeTree,
    name: str,
    in_out: str,
    socket_type: str,
    default=None,
    min_value=None,
    max_value=None,
    subtype: str | None = None,
    description: str = "",
):
    sock = ng.interface.new_socket(name=name, in_out=in_out, socket_type=socket_type)
    if description:
        sock.description = description
    if default is not None and hasattr(sock, "default_value"):
        sock.default_value = default
    if min_value is not None and hasattr(sock, "min_value"):
        sock.min_value = min_value
    if max_value is not None and hasattr(sock, "max_value"):
        sock.max_value = max_value
    if subtype is not None and hasattr(sock, "subtype"):
        sock.subtype = subtype
    return sock


def _new_math(nodes, operation: str, loc=(0, 0), use_clamp: bool = False):
    n = nodes.new("ShaderNodeMath")
    n.operation = operation
    n.use_clamp = use_clamp
    n.location = loc
    return n


def _new_vmath(nodes, operation: str, loc=(0, 0)):
    n = nodes.new("ShaderNodeVectorMath")
    n.operation = operation
    n.location = loc
    return n


def _new_compare(nodes, data_type: str, operation: str, loc=(0, 0)):
    n = nodes.new("FunctionNodeCompare")
    n.data_type = data_type
    n.operation = operation
    n.location = loc
    return n


def _compare_ab(node):
    """Return active (A, B) input sockets for FunctionNodeCompare across Blender 5.0–5.2+."""
    enabled = [s for s in node.inputs if s.enabled]
    return enabled[0], enabled[1]


def _new_bool_math(nodes, operation: str, loc=(0, 0)):
    n = nodes.new("FunctionNodeBooleanMath")
    n.operation = operation
    n.location = loc
    return n


def _new_switch(nodes, input_type: str, loc=(0, 0)):
    n = nodes.new("GeometryNodeSwitch")
    n.input_type = input_type
    n.location = loc
    return n


def _new_field_on_domain(nodes, data_type: str, domain: str, loc=(0, 0)):
    n = nodes.new("GeometryNodeFieldOnDomain")
    n.data_type = data_type
    n.domain = domain
    n.location = loc
    return n


def _configure_default_curve(curve_node: bpy.types.Node) -> None:
    """Initialize FloatCurve mapping with Y in [-1, 1] and a smooth convex arch profile."""
    mapping = curve_node.mapping
    mapping.use_clip = True
    mapping.clip_min_x = 0.0
    mapping.clip_max_x = 1.0
    mapping.clip_min_y = -1.0
    mapping.clip_max_y = 1.0

    curve = mapping.curves[0]
    while len(curve.points) > 2:
        curve.points.remove(curve.points[-1])

    curve.points[0].location = (0.0, 0.0)
    curve.points[0].handle_type = "AUTO"
    curve.points[1].location = (1.0, 0.0)
    curve.points[1].handle_type = "AUTO"

    mid = curve.points.new(0.5, 0.5)
    mid.handle_type = "AUTO"

    mapping.update()
    curve_node.inputs["Factor"].default_value = 1.0


def build_solidifyb_node_group(name: str | None = None) -> bpy.types.NodeTree:
    """Create a self-contained SolidifyB GeometryNodeTree with an independent FloatCurve."""
    ng = bpy.data.node_groups.new(name or NODE_GROUP_PREFIX, "GeometryNodeTree")
    ng[PROP_TAG] = True
    ng[PROP_VERSION] = CURRENT_VERSION

    # ------------------------------------------------------------------
    # 1. Interface Sockets
    # ------------------------------------------------------------------
    _add_socket(ng, SOCK_GEOMETRY, "INPUT", "NodeSocketGeometry")
    _add_socket(ng, SOCK_GEOMETRY, "OUTPUT", "NodeSocketGeometry")

    _add_socket(
        ng,
        SOCK_THICKNESS,
        "INPUT",
        "NodeSocketFloat",
        default=0.1,
        subtype="DISTANCE",
        description="Total solidify thickness (supports positive and negative values)",
    )
    _add_socket(
        ng,
        SOCK_OFFSET,
        "INPUT",
        "NodeSocketFloat",
        default=1.0,
        min_value=-1.0,
        max_value=1.0,
        subtype="FACTOR",
        description="Offset of thickness relative to the original surface (-1 to 1)",
    )
    _add_socket(
        ng,
        SOCK_EVEN_THICKNESS,
        "INPUT",
        "NodeSocketBool",
        default=True,
        description="Compensate corner normals to preserve uniform thickness",
    )
    _add_socket(
        ng,
        SOCK_RIM_SEGMENTS,
        "INPUT",
        "NodeSocketInt",
        default=8,
        min_value=1,
        max_value=64,
        description="Number of subdivisions along the rim thickness wall",
    )
    _add_socket(
        ng,
        SOCK_CURVE_STRENGTH,
        "INPUT",
        "NodeSocketFloat",
        default=0.5,
        subtype="DISTANCE",
        description="Amplitude of the rim profile curve displacement",
    )
    _add_socket(
        ng,
        SOCK_PROPORTIONAL,
        "INPUT",
        "NodeSocketBool",
        default=True,
        description="Scale curve displacement proportionally to thickness",
    )
    _add_socket(
        ng,
        SOCK_FILL_CAPS,
        "INPUT",
        "NodeSocketBool",
        default=True,
        description="Keep bottom and top caps (disable for Only Rim mode)",
    )
    _add_socket(
        ng,
        SOCK_PANEL_SPLIT,
        "INPUT",
        "NodeSocketBool",
        default=False,
        description="Split sharp edges into separate panels so closed meshes also get curved rims",
    )
    _add_socket(
        ng,
        SOCK_SHADE_SMOOTH_RIM,
        "INPUT",
        "NodeSocketBool",
        default=True,
        description="Smooth shade the curved rim geometry",
    )
    _add_socket(
        ng,
        SOCK_RIM_MAT_OFFSET,
        "INPUT",
        "NodeSocketInt",
        default=0,
        min_value=0,
        max_value=32,
        description="Material index offset applied to rim faces",
    )
    _add_socket(
        ng,
        SOCK_CAP_MAT_OFFSET,
        "INPUT",
        "NodeSocketInt",
        default=0,
        min_value=0,
        max_value=32,
        description="Material index offset applied to cap faces",
    )

    nodes = ng.nodes
    links = ng.links

    g_in = nodes.new("NodeGroupInput")
    g_in.location = (-1600, 0)
    g_out = nodes.new("NodeGroupOutput")
    g_out.location = (1800, 0)

    # ------------------------------------------------------------------
    # 2. Optional Panel Split (Sharp Edges or Crease Angle > 30 deg)
    # ------------------------------------------------------------------
    edge_smooth = nodes.new("GeometryNodeInputEdgeSmooth")
    edge_smooth.location = (-1400, 320)

    is_marked_sharp = _new_bool_math(nodes, "NOT", (-1220, 320))
    links.new(edge_smooth.outputs["Smooth"], is_marked_sharp.inputs[0])

    edge_angle = nodes.new("GeometryNodeInputMeshEdgeAngle")
    edge_angle.location = (-1400, 180)

    is_hard_angle = _new_compare(nodes, "FLOAT", "GREATER_THAN", (-1220, 180))
    ha_a, ha_b = _compare_ab(is_hard_angle)
    ha_b.default_value = 0.5235988  # 30 degrees in radians
    links.new(edge_angle.outputs["Unsigned Angle"], ha_a)

    is_sharp = _new_bool_math(nodes, "OR", (-1060, 260))
    links.new(is_marked_sharp.outputs["Boolean"], is_sharp.inputs[0])
    links.new(is_hard_angle.outputs["Result"], is_sharp.inputs[1])

    split_edges = nodes.new("GeometryNodeSplitEdges")
    split_edges.location = (-900, 220)
    links.new(g_in.outputs[SOCK_GEOMETRY], split_edges.inputs["Mesh"])
    links.new(is_sharp.outputs["Boolean"], split_edges.inputs["Selection"])

    panel_switch = _new_switch(nodes, "GEOMETRY", (-740, 120))
    links.new(g_in.outputs[SOCK_PANEL_SPLIT], panel_switch.inputs["Switch"])
    links.new(g_in.outputs[SOCK_GEOMETRY], panel_switch.inputs["False"])
    links.new(split_edges.outputs["Mesh"], panel_switch.inputs["True"])

    base_geom = panel_switch.outputs["Output"]

    # ------------------------------------------------------------------
    # 3. Compute Even Thickness Normal (Point domain)
    # ------------------------------------------------------------------
    in_normal = nodes.new("GeometryNodeInputNormal")
    in_normal.location = (-1400, -140)

    v_norm_on_point = _new_field_on_domain(nodes, "FLOAT_VECTOR", "POINT", (-1200, -140))
    links.new(in_normal.outputs["Normal"], v_norm_on_point.inputs["Value"])

    f_norm_on_face = _new_field_on_domain(nodes, "FLOAT_VECTOR", "FACE", (-1200, -280))
    links.new(in_normal.outputs["Normal"], f_norm_on_face.inputs["Value"])

    dot_nf = _new_vmath(nodes, "DOT_PRODUCT", (-1000, -220))
    links.new(f_norm_on_face.outputs["Value"], dot_nf.inputs[0])
    links.new(v_norm_on_point.outputs["Value"], dot_nf.inputs[1])

    dot_on_point = _new_field_on_domain(nodes, "FLOAT", "POINT", (-820, -220))
    links.new(dot_nf.outputs["Value"], dot_on_point.inputs["Value"])

    abs_dot = _new_math(nodes, "ABSOLUTE", (-660, -220))
    links.new(dot_on_point.outputs["Value"], abs_dot.inputs[0])

    clamp_dot = _new_math(nodes, "MAXIMUM", (-500, -220))
    clamp_dot.inputs[1].default_value = 0.25
    links.new(abs_dot.outputs["Value"], clamp_dot.inputs[0])

    inv_dot = _new_math(nodes, "DIVIDE", (-340, -220))
    inv_dot.inputs[0].default_value = 1.0
    links.new(clamp_dot.outputs["Value"], inv_dot.inputs[1])

    even_norm = _new_vmath(nodes, "SCALE", (-180, -180))
    links.new(v_norm_on_point.outputs["Value"], even_norm.inputs[0])
    links.new(inv_dot.outputs["Value"], even_norm.inputs["Scale"])

    thick_norm_switch = _new_switch(nodes, "VECTOR", (-20, -120))
    links.new(g_in.outputs[SOCK_EVEN_THICKNESS], thick_norm_switch.inputs["Switch"])
    links.new(v_norm_on_point.outputs["Value"], thick_norm_switch.inputs["False"])
    links.new(even_norm.outputs["Vector"], thick_norm_switch.inputs["True"])

    # ------------------------------------------------------------------
    # 4. Compute Outward Rim Direction (Edge -> Point domain)
    # ------------------------------------------------------------------
    edge_neighbors = nodes.new("GeometryNodeInputMeshEdgeNeighbors")
    edge_neighbors.location = (-1400, -520)

    is_boundary_edge = _new_compare(nodes, "INT", "EQUAL", (-1200, -520))
    be_a, be_b = _compare_ab(is_boundary_edge)
    be_b.default_value = 1
    links.new(edge_neighbors.outputs["Face Count"], be_a)

    edge_verts = nodes.new("GeometryNodeInputMeshEdgeVertices")
    edge_verts.location = (-1400, -720)

    edge_tangent = _new_vmath(nodes, "SUBTRACT", (-1180, -680))
    links.new(edge_verts.outputs["Position 2"], edge_tangent.inputs[0])
    links.new(edge_verts.outputs["Position 1"], edge_tangent.inputs[1])

    edge_mid_add = _new_vmath(nodes, "ADD", (-1180, -820))
    links.new(edge_verts.outputs["Position 1"], edge_mid_add.inputs[0])
    links.new(edge_verts.outputs["Position 2"], edge_mid_add.inputs[1])

    edge_mid = _new_vmath(nodes, "SCALE", (-1000, -820))
    edge_mid.inputs["Scale"].default_value = 0.5
    links.new(edge_mid_add.outputs["Vector"], edge_mid.inputs[0])

    in_pos = nodes.new("GeometryNodeInputPosition")
    in_pos.location = (-1400, -960)

    face_center = _new_field_on_domain(nodes, "FLOAT_VECTOR", "FACE", (-1180, -960))
    links.new(in_pos.outputs["Position"], face_center.inputs["Value"])

    center_to_edge = _new_vmath(nodes, "SUBTRACT", (-820, -880))
    links.new(edge_mid.outputs["Vector"], center_to_edge.inputs[0])
    links.new(face_center.outputs["Value"], center_to_edge.inputs[1])

    raw_perp = _new_vmath(nodes, "CROSS_PRODUCT", (-980, -640))
    links.new(edge_tangent.outputs["Vector"], raw_perp.inputs[0])
    links.new(f_norm_on_face.outputs["Value"], raw_perp.inputs[1])

    norm_perp = _new_vmath(nodes, "NORMALIZE", (-800, -640))
    links.new(raw_perp.outputs["Vector"], norm_perp.inputs[0])

    perp_dot = _new_vmath(nodes, "DOT_PRODUCT", (-620, -720))
    links.new(norm_perp.outputs["Vector"], perp_dot.inputs[0])
    links.new(center_to_edge.outputs["Vector"], perp_dot.inputs[1])

    perp_is_neg = _new_compare(nodes, "FLOAT", "LESS_THAN", (-440, -720))
    pn_a, pn_b = _compare_ab(perp_is_neg)
    pn_b.default_value = 0.0
    links.new(perp_dot.outputs["Value"], pn_a)

    neg_perp = _new_vmath(nodes, "SCALE", (-440, -580))
    neg_perp.inputs["Scale"].default_value = -1.0
    links.new(norm_perp.outputs["Vector"], neg_perp.inputs[0])

    oriented_edge_out = _new_switch(nodes, "VECTOR", (-260, -640))
    links.new(perp_is_neg.outputs["Result"], oriented_edge_out.inputs["Switch"])
    links.new(norm_perp.outputs["Vector"], oriented_edge_out.inputs["False"])
    links.new(neg_perp.outputs["Vector"], oriented_edge_out.inputs["True"])

    # Mask to boundary edges only so interior edges contribute (0,0,0) when averaged to points.
    masked_edge_out = _new_switch(nodes, "VECTOR", (-80, -640))
    masked_edge_out.inputs["False"].default_value = (0.0, 0.0, 0.0)
    links.new(is_boundary_edge.outputs["Result"], masked_edge_out.inputs["Switch"])
    links.new(oriented_edge_out.outputs["Output"], masked_edge_out.inputs["True"])

    edge_out_on_edge = _new_field_on_domain(nodes, "FLOAT_VECTOR", "EDGE", (100, -640))
    links.new(masked_edge_out.outputs["Output"], edge_out_on_edge.inputs["Value"])

    point_out_raw = _new_field_on_domain(nodes, "FLOAT_VECTOR", "POINT", (280, -640))
    links.new(edge_out_on_edge.outputs["Value"], point_out_raw.inputs["Value"])

    point_out_unit_raw = _new_vmath(nodes, "NORMALIZE", (460, -640))
    links.new(point_out_raw.outputs["Value"], point_out_unit_raw.inputs[0])

    # Lock normalized vertex direction onto POINT domain before dotting on EDGE domain.
    point_out_unit = _new_field_on_domain(nodes, "FLOAT_VECTOR", "POINT", (620, -640))
    links.new(point_out_unit_raw.outputs["Vector"], point_out_unit.inputs["Value"])

    # Miter compensation at boundary corners so bulge depth stays uniform around 90° corners.
    miter_dot_edge = _new_vmath(nodes, "DOT_PRODUCT", (620, -820))
    links.new(edge_out_on_edge.outputs["Value"], miter_dot_edge.inputs[0])
    links.new(point_out_unit.outputs["Value"], miter_dot_edge.inputs[1])

    miter_dot_valid = _new_switch(nodes, "FLOAT", (620, -820))
    miter_dot_valid.inputs["False"].default_value = 1.0
    links.new(is_boundary_edge.outputs["Result"], miter_dot_valid.inputs["Switch"])
    links.new(miter_dot_edge.outputs["Value"], miter_dot_valid.inputs["True"])

    miter_on_edge = _new_field_on_domain(nodes, "FLOAT", "EDGE", (780, -820))
    links.new(miter_dot_valid.outputs["Output"], miter_on_edge.inputs["Value"])

    miter_on_point = _new_field_on_domain(nodes, "FLOAT", "POINT", (940, -820))
    links.new(miter_on_edge.outputs["Value"], miter_on_point.inputs["Value"])

    miter_clamp = _new_math(nodes, "MAXIMUM", (1100, -820))
    miter_clamp.inputs[1].default_value = 0.35
    links.new(miter_on_point.outputs["Value"], miter_clamp.inputs[0])

    miter_inv = _new_math(nodes, "DIVIDE", (1260, -820))
    miter_inv.inputs[0].default_value = 1.0
    links.new(miter_clamp.outputs["Value"], miter_inv.inputs[1])

    rim_out_dir = _new_vmath(nodes, "SCALE", (1420, -680))
    links.new(point_out_unit.outputs["Value"], rim_out_dir.inputs[0])
    links.new(miter_inv.outputs["Value"], rim_out_dir.inputs["Scale"])

    # Boundary point flag (for selective seam welding)
    boundary_edge_on_edge = _new_field_on_domain(nodes, "BOOLEAN", "EDGE", (-80, -480))
    links.new(is_boundary_edge.outputs["Result"], boundary_edge_on_edge.inputs["Value"])
    is_boundary_point = _new_field_on_domain(nodes, "BOOLEAN", "POINT", (100, -480))
    links.new(boundary_edge_on_edge.outputs["Value"], is_boundary_point.inputs["Value"])

    # ------------------------------------------------------------------
    # 5. Capture Frame Attributes on Base Mesh (POINT domain)
    # ------------------------------------------------------------------
    capture = nodes.new("GeometryNodeCaptureAttribute")
    capture.domain = "POINT"
    capture.location = (220, 120)
    capture.capture_items.new("VECTOR", "BasePos")
    capture.capture_items.new("VECTOR", "ThickNormal")
    capture.capture_items.new("VECTOR", "RimOutDir")
    capture.capture_items.new("BOOLEAN", "IsBoundary")

    links.new(base_geom, capture.inputs["Geometry"])
    links.new(in_pos.outputs["Position"], capture.inputs["BasePos"])
    links.new(thick_norm_switch.outputs["Output"], capture.inputs["ThickNormal"])
    links.new(rim_out_dir.outputs["Vector"], capture.inputs["RimOutDir"])
    links.new(is_boundary_point.outputs["Value"], capture.inputs["IsBoundary"])

    cap_geom = capture.outputs["Geometry"]
    cap_base_pos = capture.outputs["BasePos"]
    cap_thick_norm = capture.outputs["ThickNormal"]
    cap_rim_out = capture.outputs["RimOutDir"]
    cap_is_boundary = capture.outputs["IsBoundary"]

    # ------------------------------------------------------------------
    # 6. Thickness Heights (h_start, h_end) & Curve Amplitude
    # ------------------------------------------------------------------
    # h_start = Thickness * (Offset - 1) * 0.5
    # h_end   = Thickness * (Offset + 1) * 0.5
    off_minus = _new_math(nodes, "SUBTRACT", (-400, 480))
    off_minus.inputs[1].default_value = 1.0
    links.new(g_in.outputs[SOCK_OFFSET], off_minus.inputs[0])

    off_minus_half = _new_math(nodes, "MULTIPLY", (-240, 480))
    off_minus_half.inputs[1].default_value = 0.5
    links.new(off_minus.outputs["Value"], off_minus_half.inputs[0])

    h_start = _new_math(nodes, "MULTIPLY", (-80, 480))
    links.new(g_in.outputs[SOCK_THICKNESS], h_start.inputs[0])
    links.new(off_minus_half.outputs["Value"], h_start.inputs[1])

    off_plus = _new_math(nodes, "ADD", (-400, 340))
    off_plus.inputs[1].default_value = 1.0
    links.new(g_in.outputs[SOCK_OFFSET], off_plus.inputs[0])

    off_plus_half = _new_math(nodes, "MULTIPLY", (-240, 340))
    off_plus_half.inputs[1].default_value = 0.5
    links.new(off_plus.outputs["Value"], off_plus_half.inputs[0])

    h_end = _new_math(nodes, "MULTIPLY", (-80, 340))
    links.new(g_in.outputs[SOCK_THICKNESS], h_end.inputs[0])
    links.new(off_plus_half.outputs["Value"], h_end.inputs[1])

    # Amplitude = Curve Strength * (abs(Thickness) if Proportional else 1.0)
    abs_thick = _new_math(nodes, "ABSOLUTE", (-400, 620))
    links.new(g_in.outputs[SOCK_THICKNESS], abs_thick.inputs[0])

    amp_scale = _new_switch(nodes, "FLOAT", (-240, 620))
    amp_scale.inputs["False"].default_value = 1.0
    links.new(g_in.outputs[SOCK_PROPORTIONAL], amp_scale.inputs["Switch"])
    links.new(abs_thick.outputs["Value"], amp_scale.inputs["True"])

    amplitude = _new_math(nodes, "MULTIPLY", (-80, 620))
    links.new(g_in.outputs[SOCK_CURVE_STRENGTH], amplitude.inputs[0])
    links.new(amp_scale.outputs["Output"], amplitude.inputs[1])

    # ------------------------------------------------------------------
    # 7. Primary Profile Float Curve Node (evaluated via helper)
    # ------------------------------------------------------------------
    # We keep ONE master ShaderNodeFloatCurve node (named CURVE_NODE_NAME)
    # and evaluate it at t=0, t=1, and inside the Repeat Zone.
    # Because a single FloatCurve node can only take one input value at a time,
    # we evaluate t=0 and t=1 by reading the SAME curve via a single unified
    # displacement field evaluated AFTER joining or by using a tiny helper!
    #
    # WAIT — Look how clean this is:
    # We evaluate P(t) = BasePos + ThickNormal * lerp(h_start, h_end, t)
    #                    + RimOutDir * Amplitude * FloatCurve(t)
    # using a SINGLE ShaderNodeFloatCurve node by storing the scalar parameter `t`
    # on every vertex (Bottom Cap: t = 0.0, Top Cap: t = 1.0, Rim ring i: t = i/S),
    # joining them, and calling ONE Set Position with ONE FloatCurve(t)!!
    #
    # Wait: verify that!
    # 1. Bottom Cap vertices store `t = 0.0` (Point domain).
    # 2. Top Cap vertices store `t = 1.0` (Point domain).
    # 3. Rim starts at `t = 0.0`; each Repeat iteration extrudes edges and stores
    #    `t = (i + 1) / S` on the extruded `Top` vertices!
    # 4. Then ONE Set Position node evaluates the SINGLE `SolidifyB_ProfileCurve`
    #    FloatCurve on `t` for ALL vertices (Bottom Cap, Rim, Top Cap) simultaneously!
    # 5. That guarantees 100% identical curve evaluation for Caps and Rim, ZERO
    #    duplicated FloatCurve nodes, and ZERO curve sync bugs!

    # Clamp Rim Segments >= 1
    seg_clamp = _new_math(nodes, "MAXIMUM", (220, 420))
    seg_clamp.inputs[1].default_value = 1.0
    links.new(g_in.outputs[SOCK_RIM_SEGMENTS], seg_clamp.inputs[0])

    # ------------------------------------------------------------------
    # 8. Build Rim Mesh (Separate Boundary Edges -> Repeat Zone Extrude)
    # ------------------------------------------------------------------
    sep_boundary = nodes.new("GeometryNodeSeparateGeometry")
    sep_boundary.domain = "EDGE"
    sep_boundary.location = (440, 260)
    links.new(cap_geom, sep_boundary.inputs["Geometry"])
    links.new(is_boundary_edge.outputs["Result"], sep_boundary.inputs["Selection"])

    # Store t = 0.0 on the starting boundary edge ring
    store_t_rim0 = nodes.new("GeometryNodeStoreNamedAttribute")
    store_t_rim0.data_type = "FLOAT"
    store_t_rim0.domain = "POINT"
    store_t_rim0.location = (620, 260)
    store_t_rim0.inputs["Name"].default_value = "_solidifyb_t"
    store_t_rim0.inputs["Value"].default_value = 0.0
    links.new(sep_boundary.outputs["Selection"], store_t_rim0.inputs["Geometry"])

    # Repeat Zone: extrude boundary edges S times, tagging each ring with t = (i+1)/S
    rep_in = nodes.new("GeometryNodeRepeatInput")
    rep_in.location = (800, 260)
    rep_out = nodes.new("GeometryNodeRepeatOutput")
    rep_out.location = (1380, 260)
    rep_in.pair_with_output(rep_out)

    rep_out.repeat_items.new("BOOLEAN", "ActiveEdge")
    rep_in.inputs["ActiveEdge"].default_value = True

    links.new(seg_clamp.outputs["Value"], rep_in.inputs["Iterations"])
    links.new(store_t_rim0.outputs["Geometry"], rep_in.inputs["Geometry"])

    extrude_rim = nodes.new("GeometryNodeExtrudeMesh")
    extrude_rim.mode = "EDGES"
    extrude_rim.location = (980, 260)
    extrude_rim.inputs["Offset"].default_value = (0.0, 0.0, 0.0)
    extrude_rim.inputs["Offset Scale"].default_value = 0.0
    links.new(rep_in.outputs["Geometry"], extrude_rim.inputs["Mesh"])
    links.new(rep_in.outputs["ActiveEdge"], extrude_rim.inputs["Selection"])

    # t_next = (Iteration + 1) / Segments
    iter_plus1 = _new_math(nodes, "ADD", (980, 440))
    iter_plus1.inputs[1].default_value = 1.0
    links.new(rep_in.outputs["Iteration"], iter_plus1.inputs[0])

    t_next = _new_math(nodes, "DIVIDE", (1140, 440))
    links.new(iter_plus1.outputs["Value"], t_next.inputs[0])
    links.new(seg_clamp.outputs["Value"], t_next.inputs[1])

    store_t_ring = nodes.new("GeometryNodeStoreNamedAttribute")
    store_t_ring.data_type = "FLOAT"
    store_t_ring.domain = "POINT"
    store_t_ring.location = (1180, 260)
    store_t_ring.inputs["Name"].default_value = "_solidifyb_t"
    links.new(extrude_rim.outputs["Mesh"], store_t_ring.inputs["Geometry"])
    links.new(extrude_rim.outputs["Top"], store_t_ring.inputs["Selection"])
    links.new(t_next.outputs["Value"], store_t_ring.inputs["Value"])

    links.new(store_t_ring.outputs["Geometry"], rep_out.inputs["Geometry"])
    links.new(extrude_rim.outputs["Top"], rep_out.inputs["ActiveEdge"])

    # Position Rim on the straight wall first so every rim face normal is strictly
    # aligned with +/-RimOutDir (immune to horizontal steps or steep overhangs).
    read_t_rim = nodes.new("GeometryNodeInputNamedAttribute")
    read_t_rim.data_type = "FLOAT"
    read_t_rim.location = (1380, 40)
    read_t_rim.inputs["Name"].default_value = "_solidifyb_t"

    h_span = _new_math(nodes, "SUBTRACT", (1380, -100))
    links.new(h_end.outputs["Value"], h_span.inputs[0])
    links.new(h_start.outputs["Value"], h_span.inputs[1])

    rim_h_delta = _new_math(nodes, "MULTIPLY", (1540, -100))
    links.new(h_span.outputs["Value"], rim_h_delta.inputs[0])
    links.new(read_t_rim.outputs["Attribute"], rim_h_delta.inputs[1])

    rim_h_at_t = _new_math(nodes, "ADD", (1700, -100))
    links.new(h_start.outputs["Value"], rim_h_at_t.inputs[0])
    links.new(rim_h_delta.outputs["Value"], rim_h_at_t.inputs[1])

    rim_thick_vec = _new_vmath(nodes, "SCALE", (1860, -100))
    links.new(cap_thick_norm, rim_thick_vec.inputs[0])
    links.new(rim_h_at_t.outputs["Value"], rim_thick_vec.inputs["Scale"])

    rim_straight_pos = _new_vmath(nodes, "ADD", (2020, -100))
    links.new(cap_base_pos, rim_straight_pos.inputs[0])
    links.new(rim_thick_vec.outputs["Vector"], rim_straight_pos.inputs[1])

    set_rim_straight = nodes.new("GeometryNodeSetPosition")
    set_rim_straight.location = (1560, 260)
    links.new(rep_out.outputs["Geometry"], set_rim_straight.inputs["Geometry"])
    links.new(rim_straight_pos.outputs["Vector"], set_rim_straight.inputs["Position"])

    # Orient every rim face outward while wall is straight (|dot(N, RimOutDir)| == 1).
    rim_face_normal = nodes.new("GeometryNodeInputNormal")
    rim_face_normal.location = (1560, 480)

    rim_out_on_face = _new_field_on_domain(nodes, "FLOAT_VECTOR", "FACE", (1560, 600))
    links.new(cap_rim_out, rim_out_on_face.inputs["Value"])

    rim_n_dot = _new_vmath(nodes, "DOT_PRODUCT", (1740, 520))
    links.new(rim_face_normal.outputs["Normal"], rim_n_dot.inputs[0])
    links.new(rim_out_on_face.outputs["Value"], rim_n_dot.inputs[1])

    rim_n_inward = _new_compare(nodes, "FLOAT", "LESS_THAN", (1900, 520))
    rni_a, rni_b = _compare_ab(rim_n_inward)
    rni_b.default_value = 0.0
    links.new(rim_n_dot.outputs["Value"], rni_a)

    flip_rim = nodes.new("GeometryNodeFlipFaces")
    flip_rim.location = (1760, 260)
    links.new(set_rim_straight.outputs["Geometry"], flip_rim.inputs["Mesh"])
    links.new(rim_n_inward.outputs["Result"], flip_rim.inputs["Selection"])

    shade_rim = nodes.new("GeometryNodeSetShadeSmooth")
    shade_rim.domain = "FACE"
    shade_rim.location = (1940, 260)
    links.new(flip_rim.outputs["Mesh"], shade_rim.inputs["Mesh"])
    links.new(g_in.outputs[SOCK_SHADE_SMOOTH_RIM], shade_rim.inputs["Shade Smooth"])

    mat_idx_in = nodes.new("GeometryNodeInputMaterialIndex")
    mat_idx_in.location = (1940, 440)

    rim_mat_add = _new_math(nodes, "ADD", (2100, 440))
    links.new(mat_idx_in.outputs["Material Index"], rim_mat_add.inputs[0])
    links.new(g_in.outputs[SOCK_RIM_MAT_OFFSET], rim_mat_add.inputs[1])

    set_rim_mat = nodes.new("GeometryNodeSetMaterialIndex")
    set_rim_mat.location = (2120, 260)
    links.new(shade_rim.outputs["Mesh"], set_rim_mat.inputs["Geometry"])
    links.new(rim_mat_add.outputs["Value"], set_rim_mat.inputs["Material Index"])

    rim_ready = set_rim_mat.outputs["Geometry"]

    # ------------------------------------------------------------------
    # 9. Build Bottom Cap (t = 0) and Top Cap (t = 1)
    # ------------------------------------------------------------------
    thick_is_neg = _new_compare(nodes, "FLOAT", "LESS_THAN", (440, -100))
    tn_a, tn_b = _compare_ab(thick_is_neg)
    tn_b.default_value = 0.0
    links.new(g_in.outputs[SOCK_THICKNESS], tn_a)

    thick_is_pos_or_zero = _new_bool_math(nodes, "NOT", (620, -100))
    links.new(thick_is_neg.outputs["Result"], thick_is_pos_or_zero.inputs[0])

    # Bottom cap: t = 0.0, flip when Thickness >= 0
    store_t_bot = nodes.new("GeometryNodeStoreNamedAttribute")
    store_t_bot.data_type = "FLOAT"
    store_t_bot.domain = "POINT"
    store_t_bot.location = (620, -240)
    store_t_bot.inputs["Name"].default_value = "_solidifyb_t"
    store_t_bot.inputs["Value"].default_value = 0.0
    links.new(cap_geom, store_t_bot.inputs["Geometry"])

    flip_bot = nodes.new("GeometryNodeFlipFaces")
    flip_bot.location = (800, -240)
    links.new(store_t_bot.outputs["Geometry"], flip_bot.inputs["Mesh"])
    links.new(thick_is_pos_or_zero.outputs["Boolean"], flip_bot.inputs["Selection"])

    # Top cap: t = 1.0, flip when Thickness < 0
    store_t_top = nodes.new("GeometryNodeStoreNamedAttribute")
    store_t_top.data_type = "FLOAT"
    store_t_top.domain = "POINT"
    store_t_top.location = (620, -400)
    store_t_top.inputs["Name"].default_value = "_solidifyb_t"
    store_t_top.inputs["Value"].default_value = 1.0
    links.new(cap_geom, store_t_top.inputs["Geometry"])

    flip_top = nodes.new("GeometryNodeFlipFaces")
    flip_top.location = (800, -400)
    links.new(store_t_top.outputs["Geometry"], flip_top.inputs["Mesh"])
    links.new(thick_is_neg.outputs["Result"], flip_top.inputs["Selection"])

    join_caps = nodes.new("GeometryNodeJoinGeometry")
    join_caps.location = (980, -320)
    links.new(flip_bot.outputs["Mesh"], join_caps.inputs["Geometry"])
    links.new(flip_top.outputs["Mesh"], join_caps.inputs["Geometry"])

    cap_mat_add = _new_math(nodes, "ADD", (980, -480))
    links.new(mat_idx_in.outputs["Material Index"], cap_mat_add.inputs[0])
    links.new(g_in.outputs[SOCK_CAP_MAT_OFFSET], cap_mat_add.inputs[1])

    set_cap_mat = nodes.new("GeometryNodeSetMaterialIndex")
    set_cap_mat.location = (1160, -320)
    links.new(join_caps.outputs["Geometry"], set_cap_mat.inputs["Geometry"])
    links.new(cap_mat_add.outputs["Value"], set_cap_mat.inputs["Material Index"])

    # Join Caps + Rim (or Rim only if Fill Caps is False)
    join_all = nodes.new("GeometryNodeJoinGeometry")
    join_all.location = (2120, 120)
    links.new(set_cap_mat.outputs["Geometry"], join_all.inputs["Geometry"])
    links.new(rim_ready, join_all.inputs["Geometry"])

    caps_switch = _new_switch(nodes, "GEOMETRY", (2300, 120))
    links.new(g_in.outputs[SOCK_FILL_CAPS], caps_switch.inputs["Switch"])
    links.new(rim_ready, caps_switch.inputs["False"])
    links.new(join_all.outputs["Geometry"], caps_switch.inputs["True"])

    # ------------------------------------------------------------------
    # 10. Unified Profile Curve Evaluation & Vertex Positioning
    # ------------------------------------------------------------------
    read_t = nodes.new("GeometryNodeInputNamedAttribute")
    read_t.data_type = "FLOAT"
    read_t.location = (2120, -160)
    read_t.inputs["Name"].default_value = "_solidifyb_t"

    # Height(t) = lerp(h_start, h_end, t) = h_start + (h_end - h_start) * t
    h_delta = _new_math(nodes, "MULTIPLY", (2280, -320))
    links.new(h_span.outputs["Value"], h_delta.inputs[0])
    links.new(read_t.outputs["Attribute"], h_delta.inputs[1])

    h_at_t = _new_math(nodes, "ADD", (2440, -320))
    links.new(h_start.outputs["Value"], h_at_t.inputs[0])
    links.new(h_delta.outputs["Value"], h_at_t.inputs[1])

    thick_vec = _new_vmath(nodes, "SCALE", (2600, -320))
    links.new(cap_thick_norm, thick_vec.inputs[0])
    links.new(h_at_t.outputs["Value"], thick_vec.inputs["Scale"])

    # Curve(t) via the single editable FloatCurve node
    curve_node = nodes.new("ShaderNodeFloatCurve")
    curve_node.name = CURVE_NODE_NAME
    curve_node.label = "Rim Profile Curve"
    curve_node.location = (2320, -540)
    _configure_default_curve(curve_node)
    links.new(read_t.outputs["Attribute"], curve_node.inputs["Value"])

    bulge_scalar = _new_math(nodes, "MULTIPLY", (2600, -540))
    links.new(curve_node.outputs["Value"], bulge_scalar.inputs[0])
    links.new(amplitude.outputs["Value"], bulge_scalar.inputs[1])

    # When Panel Split Sharp is enabled, apply a subtle inward seam clearance (-0.001)
    # so adjacent split panels do not weld into non-manifold edges at t=0.
    panel_gap_switch = _new_switch(nodes, "FLOAT", (2600, -680))
    panel_gap_switch.inputs["False"].default_value = 0.0
    panel_gap_switch.inputs["True"].default_value = -0.001
    links.new(g_in.outputs[SOCK_PANEL_SPLIT], panel_gap_switch.inputs["Switch"])

    bulge_with_gap = _new_math(nodes, "ADD", (2720, -540))
    links.new(bulge_scalar.outputs["Value"], bulge_with_gap.inputs[0])
    links.new(panel_gap_switch.outputs["Output"], bulge_with_gap.inputs[1])

    bulge_vec = _new_vmath(nodes, "SCALE", (2860, -540))
    links.new(cap_rim_out, bulge_vec.inputs[0])
    links.new(bulge_with_gap.outputs["Value"], bulge_vec.inputs["Scale"])

    # FinalPos = BasePos + ThickVec + BulgeVec
    pos_plus_thick = _new_vmath(nodes, "ADD", (2780, -260))
    links.new(cap_base_pos, pos_plus_thick.inputs[0])
    links.new(thick_vec.outputs["Vector"], pos_plus_thick.inputs[1])

    final_pos = _new_vmath(nodes, "ADD", (2940, -260))
    links.new(pos_plus_thick.outputs["Vector"], final_pos.inputs[0])
    links.new(bulge_vec.outputs["Vector"], final_pos.inputs[1])

    set_pos = nodes.new("GeometryNodeSetPosition")
    set_pos.location = (2960, 120)
    links.new(caps_switch.outputs["Output"], set_pos.inputs["Geometry"])
    links.new(final_pos.outputs["Vector"], set_pos.inputs["Position"])

    # ------------------------------------------------------------------
    # 11. Selective Seam Merge (Boundary vertices only)
    # ------------------------------------------------------------------
    merge = nodes.new("GeometryNodeMergeByDistance")
    merge.location = (3200, 120)
    merge.inputs["Distance"].default_value = 0.0001
    links.new(set_pos.outputs["Geometry"], merge.inputs["Geometry"])
    links.new(cap_is_boundary, merge.inputs["Selection"])

    g_out.location = (3420, 120)
    links.new(merge.outputs["Geometry"], g_out.inputs[SOCK_GEOMETRY])

    return ng
