# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Baoz

"""Operators for adding, editing, and managing SolidifyB modifiers."""

from __future__ import annotations

import bpy
from bpy.props import EnumProperty, StringProperty

from . import node_builder as nb
from . import presets


def _resolve_target_modifier(
    context: bpy.types.Context,
    modifier_name: str = "",
) -> bpy.types.Modifier | None:
    obj = context.object
    if obj is None:
        return None
    if modifier_name:
        mod = obj.modifiers.get(modifier_name)
        if nb.is_solidifyb_modifier(mod):
            return mod
    return nb.get_active_solidifyb_modifier(obj)


def _tag_modifier_update(obj: bpy.types.Object | None, mod: bpy.types.Modifier | None) -> None:
    if mod is not None and getattr(mod, "node_group", None) is not None:
        mod.node_group.interface_update(bpy.context)
    if obj is not None:
        obj.update_tag()


class SOLIDIFYB_OT_add_modifier(bpy.types.Operator):
    """Add a non-destructive SolidifyB modifier with 2D Curve rim profile"""

    bl_idname = "object.solidifyb_add_modifier"
    bl_label = "SolidifyB"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        obj = context.object
        return obj is not None and obj.type == "MESH"

    def execute(self, context: bpy.types.Context):
        obj = context.object
        mod = obj.modifiers.new(name=nb.MODIFIER_PREFIX, type="NODES")
        ng = nb.build_solidifyb_node_group(name=f"{nb.NODE_GROUP_PREFIX}_{obj.name}")
        mod.node_group = ng
        obj.modifiers.active = mod

        # Force initial evaluation and UI refresh
        obj.update_tag()
        if context.area is not None:
            context.area.tag_redraw()

        self.report({"INFO"}, f"Added {mod.name} to {obj.name}")
        return {"FINISHED"}


class SOLIDIFYB_OT_select_modifier(bpy.types.Operator):
    """Set a SolidifyB modifier as active in the modifier stack"""

    bl_idname = "object.solidifyb_select_modifier"
    bl_label = "Select SolidifyB Modifier"
    bl_options = {"REGISTER", "UNDO"}

    modifier_name: StringProperty(name="Modifier Name", default="")

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        return context.object is not None

    def execute(self, context: bpy.types.Context):
        mod = _resolve_target_modifier(context, self.modifier_name)
        if mod is None:
            return {"CANCELLED"}
        context.object.modifiers.active = mod
        if context.area is not None:
            context.area.tag_redraw()
        return {"FINISHED"}


class SOLIDIFYB_OT_apply_preset(bpy.types.Operator):
    """Apply a built-in rim profile curve preset to the active SolidifyB modifier"""

    bl_idname = "object.solidifyb_apply_preset"
    bl_label = "Apply Curve Preset"
    bl_options = {"REGISTER", "UNDO"}

    preset_id: EnumProperty(
        name="Preset",
        items=[(pid, label, desc) for pid, label, desc, _ in presets.CURVE_PRESETS],
        default="ROUND",
    )
    modifier_name: StringProperty(name="Modifier Name", default="")

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        return nb.get_active_solidifyb_modifier(context.object) is not None

    def execute(self, context: bpy.types.Context):
        mod = _resolve_target_modifier(context, self.modifier_name)
        curve_node = nb.get_curve_node(mod)
        if curve_node is None:
            self.report({"WARNING"}, "No SolidifyB curve node found")
            return {"CANCELLED"}

        if not presets.apply_preset_to_curve(curve_node, self.preset_id):
            return {"CANCELLED"}

        _tag_modifier_update(context.object, mod)
        if context.area is not None:
            context.area.tag_redraw()
        return {"FINISHED"}


class SOLIDIFYB_OT_invert_curve(bpy.types.Operator):
    """Invert the rim profile curve vertically (convex <-> concave)"""

    bl_idname = "object.solidifyb_invert_curve"
    bl_label = "Invert"
    bl_options = {"REGISTER", "UNDO"}

    modifier_name: StringProperty(name="Modifier Name", default="")

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        return nb.get_active_solidifyb_modifier(context.object) is not None

    def execute(self, context: bpy.types.Context):
        mod = _resolve_target_modifier(context, self.modifier_name)
        curve_node = nb.get_curve_node(mod)
        if curve_node is None:
            return {"CANCELLED"}

        presets.invert_curve_y(curve_node)
        _tag_modifier_update(context.object, mod)
        if context.area is not None:
            context.area.tag_redraw()
        return {"FINISHED"}


class SOLIDIFYB_OT_flip_curve(bpy.types.Operator):
    """Mirror the rim profile curve horizontally (bottom <-> top)"""

    bl_idname = "object.solidifyb_flip_curve"
    bl_label = "Flip"
    bl_options = {"REGISTER", "UNDO"}

    modifier_name: StringProperty(name="Modifier Name", default="")

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        return nb.get_active_solidifyb_modifier(context.object) is not None

    def execute(self, context: bpy.types.Context):
        mod = _resolve_target_modifier(context, self.modifier_name)
        curve_node = nb.get_curve_node(mod)
        if curve_node is None:
            return {"CANCELLED"}

        presets.flip_curve_x(curve_node)
        _tag_modifier_update(context.object, mod)
        if context.area is not None:
            context.area.tag_redraw()
        return {"FINISHED"}


CLASSES = (
    SOLIDIFYB_OT_add_modifier,
    SOLIDIFYB_OT_select_modifier,
    SOLIDIFYB_OT_apply_preset,
    SOLIDIFYB_OT_invert_curve,
    SOLIDIFYB_OT_flip_curve,
)


def register() -> None:
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister() -> None:
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
