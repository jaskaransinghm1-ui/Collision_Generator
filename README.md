# Collision Generator Pro

A Blender addon for production game-collision workflows — generate Unreal-convention collision meshes from selected objects with one click. Box, sphere, capsule, convex hull (with multi-hull decomposition), and decimated mesh collisions, all named and organized the way game engines expect.

> Built and tested on **Blender 5.1** (minimum supported: 4.2).

## Features

- **Five collision types** — Box, Sphere, Capsule, Convex Hull, Mesh.
- **Unreal naming** — `UBX_`/`USP_`/`UCP_`/`UCX_` prefixes, automatic `_LOD0…3` stripping (`ST_Crate_LOD0` → `UBX_ST_Crate_01`).
- **Multi-hull convex decomposition** — set *Max Hulls* above 1 and concave shapes are decomposed into near-convex parts using bundled [V-HACD](https://github.com/kmammou/v-hacd). A chair becomes separate hulls for legs, seat and back instead of one useless "tent".
- **Quality presets** — Low/Medium/High/Extreme map to voxel resolution, volume-error threshold and split-plane search.
- **Universal offset** — grow (or shrink) any collision by a distance. Adjustable live in the redo (F9) panel after generating.
- **Mesh decimation** — mesh collisions carry a live Decimate modifier you can keep tuning without regenerating.
- **Correct fitting** — handles offset origins, rotation and non-uniform scale. Spheres fully enclose the object; capsules are true capsules (hemisphere caps).
- **Collision collections** — collisions are auto-placed in a sibling `<Collection>_Collisions` collection.
- **Regeneration** — switching types or re-running never accumulates duplicates. Select a source *or* its collision and regenerate from either.
- **Display** — collisions render as colored wireframes (works best with Viewport Shading → Color = Object).
- **Target scope** — every action (generate, regenerate, manage) runs on Selected Objects, the Active Collection, or the Entire Scene. Batch a whole asset pack in one click.
- **Settings memory + Regenerate** — every collision remembers the settings that made it. Regenerate re-fits each object with its *own* type (convex stays convex, box stays box) while you tweak the offset live.
- **Smart suggestion** — the wand button analyzes the active object's shape (fill ratio, proportions, concavity) and picks the best-fitting type and hull count.
- **Collision Report** — scan the scope for missing collisions, naming drift, un-applied scale and heavy collision budgets; one-click Apply Scale fixer.
- **Oriented box fit** — boxes use a PCA-oriented fit when it's tighter than the axis-aligned one (rotated geometry gets a snug box, not a bloated one).
- **Management** — Select / Show-Hide / Delete collisions, honoring the target scope.

## Installation

1. Download this repository as a ZIP (or clone it).
2. In Blender: **Edit → Preferences → Add-ons → Install…**, pick the ZIP (or the folder's `__init__.py`).
3. Enable **Collision Generator Pro**.
4. Open the **Collision** tab in the 3D Viewport sidebar (press `N`).

## Usage

1. Select one or more mesh objects.
2. Choose a collision type (and Quality / Max Hulls for Convex, or Decimate Ratio for Mesh).
3. Click **Generate Collision**.
4. Tune **Offset** live in the redo panel (bottom-left, or `F9`).

## Architecture

The addon is modular — generators are pure `bmesh`/data-API builders that return unlinked objects; the operator orchestrates placement, naming, metadata tagging and selection preservation. Collision objects are tagged with `CGP_COLLISION` / `CGP_SOURCE` / `CGP_TYPE` custom properties, which drive duplicate detection and regeneration.

## Credits & license

Convex decomposition is powered by **V-HACD** by Khaled Mamou (`bin/TestVHACD.exe`), redistributed under its BSD-3-Clause license (see `bin/VHACD-LICENSE.txt`). The decomposition approach is described in Mamou & Ghorbel, *"A simple and efficient approach for 3D mesh approximate convex decomposition"* (ICIP 2009).
