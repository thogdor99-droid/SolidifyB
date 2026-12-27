# SPDX-License-Identifier: GPL-3.0-or-later
# Author: Baoz

"""SolidifyB — Non-destructive Solidify modifier with 2D Curve rim profile shaping."""

from __future__ import annotations

from . import operators, preferences, ui


def register() -> None:
    operators.register()
    ui.register()
    preferences.register()


def unregister() -> None:
    preferences.unregister()
    ui.unregister()
    operators.unregister()
