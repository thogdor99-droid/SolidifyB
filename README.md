# SolidifyB

**Author:** Baoz  
**Compatibility:** Blender 5.0 – 5.2+

SolidifyB is a non-destructive Blender extension that adds a **Geometry Nodes-based Solidify modifier** with real-time **2D Curve rim profile shaping**. Shape the thickness wall (rim) of open meshes, shells, cloth, armor plates, or sharp-split panels using an interactive Curve widget and one-click profile presets.

## Features

- **Non-Destructive Geometry Nodes Modifier:** Adds `SolidifyB` directly from **Add Modifier > Generate > SolidifyB** or the 3D Viewport sidebar (`N-Panel`).
- **2D Rim Profile Curve:** Control the cross-section shape across thickness (`X: 0..1` from base to top, `Y: -1..1` from concave inward to convex outward) with adjustable `Rim Segments` (`1–64`).
- **Independent Curves per Modifier:** Each `SolidifyB` modifier stores its own `Float Curve`, so multiple objects or stacked modifiers never overwrite each other.
- **Built-In Curve Presets & Quick Tools:** One-click presets (`Round`, `Concave`, `S-Curve`, `Chamfer`, `Taper`, `Step`, `Flat`), plus `Invert`, `Flip`, and `Reset`.
- **Even Thickness & Mitered Corners:** Compensates corner normals and 90-degree boundary corners for consistent thickness and uniform profile depth.
- **Panel Split Sharp Mode:** Optional toggle that splits sharp edges / hard crease angles (> 30°) into separate panels so closed meshes (such as a Cube) can also receive curved rim thickness.
- **Material & Shading Controls:** Separate `Rim Material Offset`, `Cap Material Offset`, `Fill Caps` (disable for Only Rim), and `Shade Smooth Rim`.
- **Clean Preferences & Same-Session Uninstall:** Toggle sidebar visibility (`Show sidebar Panel`), customize the sidebar tab (`Category`), and uninstall cleanly via Blender's native package manager.

## Installation

1. Open **Blender 5.0** (or **5.2+**).
2. Go to **Edit > Preferences > Get Extensions** (or **Add-ons**).
3. Click the drop-down menu in the top-right corner and choose **Install from Disk...**.
4. Select `SolidifyB.zip` and enable **SolidifyB**.

## Usage

1. Select any **Mesh** object (for example, a Plane, Grid, curved shell, or a Cube with **Panel Split Sharp** enabled).
2. Add the modifier via **Modifier Properties > Add Modifier > Generate > SolidifyB**, or open the **SolidifyB** tab in the 3D Viewport sidebar (`N`) and click **Add SolidifyB**.
3. Adjust **Thickness**, **Offset**, **Rim Segments**, and **Curve Strength**.
4. Edit the **Rim Profile Curve** directly in **Properties > Modifiers > SolidifyB Rim Profile Curve** or in the **3D Viewport Sidebar > SolidifyB > Rim Profile Curve**, or click any preset button.

## Preferences

In **Edit > Preferences > Add-ons > SolidifyB**:

- **Show sidebar Panel:** Show or hide the SolidifyB panels in the 3D Viewport sidebar.
- **Category:** Rename the sidebar tab (defaults to `SolidifyB`).
- **Uninstall:** Remove SolidifyB through Blender's native extension/add-on uninstaller without affecting your `.blend` project files.
