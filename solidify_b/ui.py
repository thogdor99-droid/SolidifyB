# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Baoz

"""UI integration for Add Modifier menu, Modifier Properties, and 3D View Sidebar."""

from __future__ import annotations

import bpy

from . import node_builder as nb
from . import presets


def _draw_modifier_add_menu(self, context: bpy.types.Context) -> None:
    """Append SolidifyB to Blender's Add Modifier > Generate menu."""
    obj = context.object
    if obj is None or obj.type != "MESH":
        return
    self.layout.separator()
    self.layout.operator("object.solidifyb_add_modifier", text="SolidifyB", icon="MOD_SOLIDIFY")


def _draw_modifier_selector(layout: bpy.types.UILayout, obj: bpy.types.Object, active_mod: bpy.types.Modifier) -> None:
    """If the object has multiple SolidifyB modifiers, show quick switcher pills."""
    mods = nb.iter_solidifyb_modifiers(obj)
    if len(mods) <= 1:
        return
    row = layout.row(align=True)
    for mod in mods:
        op = row.operator(
            "object.solidifyb_select_modifier",
            text=mod.name,
            depress=(mod == active_mod),
        )
        op.modifier_name = mod.name


def _draw_curve_controls(layout: bpy.types.UILayout, mod: bpy.types.Modifier) -> None:
    """Draw the interactive 2D Curve widget, quick presets, and flip/invert buttons."""
    curve_node = nb.get_curve_node(mod)
    if curve_node is None:
        layout.label(text="Curve node not found in modifier.", icon="ERROR")
        return

    # Preset grid
    box = layout.box()
    box.label(text="Profile Presets", icon="FCURVE")
    grid = box.grid_flow(row_major=True, columns=3, even_columns=True, align=True)
    for pid, label, _desc, _pts in presets.CURVE_PRESETS:
        op = grid.operator("object.solidifyb_apply_preset", text=label)
        op.preset_id = pid
        op.modifier_name = mod.name

    # Curve mapping widget
    layout.template_curve_mapping(curve_node, "mapping", type="NONE")

    # Quick transform actions
    row = layout.row(align=True)
    op_inv = row.operator("object.solidifyb_invert_curve", text="Invert", icon="ARROW_LEFTRIGHT")
    op_inv.modifier_name = mod.name
    op_flip = row.operator("object.solidifyb_flip_curve", text="Flip", icon="UV_SYNC_SELECT")
    op_flip.modifier_name = mod.name
    op_rst = row.operator("object.solidifyb_apply_preset", text="Reset", icon="LOOP_BACK")
    op_rst.preset_id = "FLAT"
    op_rst.modifier_name = mod.name


def _draw_modifier_sockets(layout: bpy.types.UILayout, mod: bpy.types.Modifier) -> None:
    """Draw the key SolidifyB modifier inputs in the 3D Viewport N-Panel."""
    ng = mod.node_group
    if ng is None:
        return

    def draw_prop(col: bpy.types.UILayout, sock_name: str, text: str | None = None) -> None:
        ident = nb.get_socket_identifier(ng, sock_name)
        if ident is None:
            return
        target = nb.get_modifier_input_prop(mod, ident)
        if target is not None:
            owner, prop_name = target
            col.prop(owner, prop_name, text=text or sock_name)

    col = layout.column(align=True)
    draw_prop(col, nb.SOCK_THICKNESS)
    draw_prop(col, nb.SOCK_OFFSET)
    draw_prop(col, nb.SOCK_EVEN_THICKNESS)

    col = layout.column(align=True)
    draw_prop(col, nb.SOCK_RIM_SEGMENTS)
    draw_prop(col, nb.SOCK_CURVE_STRENGTH)
    draw_prop(col, nb.SOCK_PROPORTIONAL)

    col = layout.column(align=True)
    draw_prop(col, nb.SOCK_FILL_CAPS)
    draw_prop(col, nb.SOCK_PANEL_SPLIT)
    draw_prop(col, nb.SOCK_SHADE_SMOOTH_RIM)

    row = layout.row(align=True)
    draw_prop(row, nb.SOCK_RIM_MAT_OFFSET, text="Rim Mat")
    draw_prop(row, nb.SOCK_CAP_MAT_OFFSET, text="Cap Mat")


class PROPERTIES_PT_solidifyb_curve(bpy.types.Panel):
    """Rim Profile Curve editor inside Properties > Modifiers."""

    bl_idname = "PROPERTIES_PT_solidifyb_curve"
    bl_label = "SolidifyB Rim Profile Curve"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "modifier"

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        obj = context.object
        return obj is not None and obj.type == "MESH" and nb.get_active_solidifyb_modifier(obj) is not None

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        obj = context.object
        mod = nb.get_active_solidifyb_modifier(obj)
        if mod is None:
            return

        _draw_modifier_selector(layout, obj, mod)
        _draw_curve_controls(layout, mod)


class VIEW3D_PT_solidifyb_main(bpy.types.Panel):
    """Main SolidifyB sidebar panel in the 3D Viewport."""

    bl_idname = "VIEW3D_PT_solidifyb_main"
    bl_label = "SolidifyB"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SolidifyB"

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        return context.object is not None and context.object.type == "MESH"

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout
        obj = context.object

        row = layout.row(align=True)
        row.scale_y = 1.25
        row.operator("object.solidifyb_add_modifier", text="Add SolidifyB", icon="MOD_SOLIDIFY")

        mod = nb.get_active_solidifyb_modifier(obj)
        if mod is None:
            layout.label(text="No SolidifyB modifier on active mesh.", icon="INFO")
            return

        _draw_modifier_selector(layout, obj, mod)
        _draw_modifier_sockets(layout, mod)


class VIEW3D_PT_solidifyb_curve(bpy.types.Panel):
    """Child sidebar panel for interactive 2D Rim Profile Curve editing."""

    bl_idname = "VIEW3D_PT_solidifyb_curve"
    bl_label = "Rim Profile Curve"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SolidifyB"
    bl_parent_id = "VIEW3D_PT_solidifyb_main"

    @classmethod
    def poll(cls, context: bpy.types.Context) -> bool:
        obj = context.object
        return obj is not None and obj.type == "MESH" and nb.get_active_solidifyb_modifier(obj) is not None

    def draw(self, context: bpy.types.Context) -> None:
        obj = context.object
        mod = nb.get_active_solidifyb_modifier(obj)
        if mod is None:
            return
        _draw_curve_controls(self.layout, mod)


SIDEBAR_PANELS = (
    VIEW3D_PT_solidifyb_main,
    VIEW3D_PT_solidifyb_curve,
)

STATIC_PANELS = (
    PROPERTIES_PT_solidifyb_curve,
)

_sidebar_registered = False
_menu_registered = False


def register_sidebar_panels(category: str) -> None:
    """Register (or re-register) all sidebar panels under *category*."""
    global _sidebar_registered
    unregister_sidebar_panels()

    clean_cat = (category or "SolidifyB").strip() or "SolidifyB"
    for panel_cls in SIDEBAR_PANELS:
        panel_cls.bl_category = clean_cat
        bpy.utils.register_class(panel_cls)
    _sidebar_registered = True


def unregister_sidebar_panels() -> None:
    """Unregister all sidebar panels if currently registered."""
    global _sidebar_registered
    for panel_cls in reversed(SIDEBAR_PANELS):
        if panel_cls.is_registered:
            bpy.utils.unregister_class(panel_cls)
    _sidebar_registered = False


def apply_sidebar_preferences(show_panel: bool, category: str) -> None:
    """Apply Preferences visibility and category to all sidebar panels."""
    if show_panel:
        register_sidebar_panels(category)
    else:
        unregister_sidebar_panels()


def register() -> None:
    global _menu_registered
    for cls in STATIC_PANELS:
        bpy.utils.register_class(cls)

    if not _menu_registered:
        bpy.types.OBJECT_MT_modifier_add_generate.append(_draw_modifier_add_menu)
        _menu_registered = True


def unregister() -> None:
    global _menu_registered
    if _menu_registered:
        try:
            bpy.types.OBJECT_MT_modifier_add_generate.remove(_draw_modifier_add_menu)
        except ValueError:
            pass
        _menu_registered = False

    unregister_sidebar_panels()

    for cls in reversed(STATIC_PANELS):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
