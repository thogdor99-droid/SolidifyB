# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Baoz

"""Add-on preferences, sidebar visibility/category sync, and native uninstall."""

from __future__ import annotations

import bpy
from bpy.props import BoolProperty, StringProperty

from . import ui

ADDON_DISPLAY_NAME = "SolidifyB"
DEFAULT_CATEGORY = "SolidifyB"


def _root_package() -> str:
    return __package__ or "solidify_b"


def _resolve_extension_target(context: bpy.types.Context) -> tuple[int, str] | None:
    """Resolve (repo_index, pkg_id) if running as a Blender 4.2+/5.x extension."""
    pkg = _root_package()
    parts = pkg.split(".")
    if len(parts) >= 3 and parts[0] == "bl_ext":
        repo_module = parts[1]
        pkg_id = parts[2]
        repos = context.preferences.extensions.repos
        for idx, repo in enumerate(repos):
            if repo.module == repo_module:
                return idx, pkg_id
    return None


def _on_sidebar_pref_update(self, context: bpy.types.Context) -> None:
    ui.apply_sidebar_preferences(self.show_sidebar_panel, self.sidebar_category)
    if context and context.window_manager:
        for win in context.window_manager.windows:
            for area in win.screen.areas:
                if area.type == "VIEW_3D":
                    area.tag_redraw()


class SOLIDIFYB_OT_uninstall(bpy.types.Operator):
    """Uninstall SolidifyB using Blender's native package manager"""

    bl_idname = "preferences.solidifyb_uninstall"
    bl_label = "Uninstall"
    bl_options = {"INTERNAL"}

    def invoke(self, context: bpy.types.Context, event: bpy.types.Event):
        return context.window_manager.invoke_confirm(
            self,
            event,
            title=f"Uninstall {ADDON_DISPLAY_NAME}",
            message=f"Remove {ADDON_DISPLAY_NAME} from Blender? Your project files will be preserved.",
            confirm_text="Uninstall",
        )

    def execute(self, context: bpy.types.Context):
        ext_target = _resolve_extension_target(context)
        if ext_target is not None:
            repo_index, pkg_id = ext_target
            try:
                result = bpy.ops.extensions.package_uninstall(
                    repo_index=repo_index,
                    pkg_id=pkg_id,
                )
                return result
            except Exception as exc:
                self.report({"ERROR"}, f"Failed to uninstall {ADDON_DISPLAY_NAME}: {exc}")
                return {"CANCELLED"}

        # Fallback for legacy add-on installation
        try:
            return bpy.ops.preferences.addon_remove(module=_root_package())
        except Exception as exc:
            self.report({"ERROR"}, f"Failed to uninstall {ADDON_DISPLAY_NAME}: {exc}")
            return {"CANCELLED"}


class SOLIDIFYB_Preferences(bpy.types.AddonPreferences):
    bl_idname = _root_package()

    show_sidebar_panel: BoolProperty(
        name="Show sidebar Panel",
        description="Show or hide SolidifyB panels in the 3D Viewport sidebar",
        default=True,
        update=_on_sidebar_pref_update,
    )

    sidebar_category: StringProperty(
        name="Category",
        description="3D Viewport sidebar tab name for SolidifyB panels",
        default=DEFAULT_CATEGORY,
        update=_on_sidebar_pref_update,
    )

    def draw(self, context: bpy.types.Context) -> None:
        layout = self.layout

        box = layout.box()
        box.label(text="UI", icon="PREFERENCES")
        box.prop(self, "show_sidebar_panel")
        col = box.column()
        col.enabled = self.show_sidebar_panel
        col.prop(self, "sidebar_category")

        layout.separator()
        row = layout.row()
        row.operator("preferences.solidifyb_uninstall", text="Uninstall", icon="TRASH")


def apply_saved_preferences() -> None:
    """Restore saved sidebar visibility and category when the add-on is enabled."""
    show_panel = True
    category = DEFAULT_CATEGORY

    prefs_addon = bpy.context.preferences.addons.get(_root_package())
    if prefs_addon is not None and prefs_addon.preferences is not None:
        prefs = prefs_addon.preferences
        show_panel = bool(getattr(prefs, "show_sidebar_panel", True))
        category = str(getattr(prefs, "sidebar_category", DEFAULT_CATEGORY))

    ui.apply_sidebar_preferences(show_panel, category)


CLASSES = (
    SOLIDIFYB_OT_uninstall,
    SOLIDIFYB_Preferences,
)


def register() -> None:
    SOLIDIFYB_Preferences.bl_idname = _root_package()
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    apply_saved_preferences()


def unregister() -> None:
    for cls in reversed(CLASSES):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
