# Collision Generator Pro

Blender addon (min 4.2, **Jaskaran runs Blender 5.1** — that's the real compatibility target) for production game-collision workflows: generate Unreal-convention collision meshes from selected objects. Long-term vision: the HardOps equivalent for collision workflows. Target users: environment/prop/technical artists, marketplace creators, studios. Primary focus: speed, automation, production readiness.

## Install / verify

- Addon root: `K:\blender\Custom_Addons\Collision_Generator` — **this is the source of truth**, but Blender runs an INSTALLED COPY at `C:\Users\Jaskaran Singh\AppData\Roaming\Blender Foundation\Blender\5.1\scripts\addons\Collision_Generator`. After editing source, redeploy (copy the tree over the installed copy) and reload the addon in Blender, or the changes silently don't apply.
- **No automated tests.** Verification = reload the addon in Blender and generate against real objects: offset origins, rotated, scaled, multi-select, repeat-generate (regeneration), Ctrl+Z.
- UI: View3D → Sidebar (N) → **Collision** tab → Collision Generator Pro panel.
- Quick syntax gate without Blender: `python -m py_compile` over changed files (bpy/bmesh imports aren't executed by py_compile).

## Architecture

- **Flow:** `cgp.generate_collision` operator → `generators/dispatcher.py` (dict dispatch via `GENERATORS`) → generator → `tag_collision` metadata → collection placement. The operator orchestrates; generators only build.
- **Generators are ops-free.** They build meshes with `bmesh` / direct data API and return an **UNLINKED** object; the operator links it. They never touch selection, active object, or mode. Keep it that way — it's what makes batch generation and selection preservation safe. New generators must follow this contract.
- **Uniform generator signature:** `(obj, collision_type, quality, offset, decimate_ratio, max_hulls)`. `quality` → convex only (V-HACD params + single-hull weld distance); `offset` → all generators (world-space outward padding); `decimate_ratio` → mesh only; `max_hulls` → convex only. **The dispatcher always returns a LIST** of collision objects (convex decomposition yields several; everything else one) — the operator loops it.
- **V-HACD integration (convex, max_hulls > 1):** the official V-HACD v4 CLI is bundled at `bin/TestVHACD.exe` (BSD-3, license alongside; repo: kmammou/v-hacd, the volumetric successor of Mamou's HACD paper). Flow: write evaluated mesh as local-space OBJ to a temp dir → run exe (`-h max_hulls -r resolution -e volumeError% -v maxHullVerts -p findBestPlane -a false -g false`) → parse `decomp.obj` (one `o` group per hull, global 1-based indices) → one `UCX_Name_NN` object per hull. Quality → params table `VHACD_QUALITY_PARAMS`. Any failure (exe missing, non-zero exit, timeout) falls back to the single-hull path with a console print.
- **Offset (collision padding):** scene prop `cgp.offset` (sidebar) seeds matching FloatProperties on the operator via `invoke()`; because the operator is REGISTER+UNDO those render as **live sliders in the redo (F9) panel** — dragging re-runs the batch (safe: regeneration deletes first). `execute()` writes the values back to the scene props so the sidebar tracks last-used. Per-type semantics: box pads per-axis with per-axis scale compensation; sphere/capsule grow the radius; convex/mesh displace verts along normals with average-scale compensation (`local_offset_distance`).
- **Blender 5.x gotcha:** `bmesh.ops.convex_hull`'s `geom_interior`/`geom_unused` output lists overlap AND misreport on 5.x (deleting them crashed in v0.2.0 and tore faces out of hulls in v0.2.x). NEVER consume those lists — use `utils/geometry.py::reduce_to_hull`, which keeps only verts present in `hull['geom']` (inverse selection, version-proof). Related: never simplify a hull by dissolving/decimating it AFTER hulling (deforms it below the surface — the "barely covers the object" bug); simplify by welding INPUT verts before hulling (`QUALITY_WELD_FRACTIONS` × bbox diagonal).
- **Collision display** (`utils/display.py`): collisions are styled wireframe (`display_type='WIRE'`) + a hardcoded green `obj.color` + shared `CGP_Collision` material. Wire tint only renders when Viewport Shading > Color = 'Object' — `apply_wire_tint_shading` flips open viewports from the default 'Material' to 'Object' on every generate. It ONLY overrides 'Material': a deliberate 'Random' (distinct color per hull) or 'Object' choice is preserved (v0.4.2 fix — forcing 'Object' clobbered the user's 'Random'). Side effect: solid objects are also colored by obj.color (default white). The `collision_color` picker + `tint_wires` toggle existed in v0.3–v0.4.0 but were removed as clutter; color is now the fixed green tuple in `generate_collision.py`.
- **Target scoping** (`utils/scoping.py`): the `cgp.manage_target` enum (default `SELECTED`) governs ALL actions — generate, regenerate, and the manage/validate operators. `scoped_sources` returns source meshes (SELECTED resolves selected collisions back to their source, dedupes), `scoped_collisions` the collision side. `SCENE` = whole scene, `COLLECTION` = `context.collection.all_objects` (recursive).
- **Settings memory + Regenerate:** `tag_collision` stamps the full generation settings (`CGP_QUALITY/MAX_HULLS/OFFSET/DECIMATE_RATIO` alongside `CGP_TYPE`) on every collision; `read_collision_settings` reads them back. The **Regenerate** operator (`cgp.regenerate_collision`) regenerates each scoped object's collisions with its OWN stored type/quality/hulls/decimation — convex stays convex, box stays box. **Offset is the exception: it always comes from the panel** (seeded into the redo slider, written back after). v5.0 seeded it from the stored `CGP_OFFSET`, which silently discarded a freshly-changed panel offset — "change offset + Regenerate did nothing" (fixed v0.5.1). `CGP_OFFSET` is still stamped, but nothing reads it for regeneration. Panel-fallback for any missing/invalid stored value (pre-v0.5.0 collisions). Generate = explicit panel settings; that's how a type is *changed*.
- **Management operators** (`operators/manage_collisions.py`): Select / Show-Hide / Delete collisions, plus **Apply Scale** (bakes `obj.scale` into mesh data via `Matrix.Diagonal`; skips multi-user meshes and objects with children; flips normals on negative-determinant scale) and the **Collision Report** (`invoke_props_dialog` popup + full console dump: missing / un-applied scale / naming drift / heavy > 256 faces, summary `N assets · good · warnings · missing`). Panel shows a `N hulls · M faces` stats line for the active source (decimate modifiers approximated by ratio, `~` prefix).
- **Smart type suggestion** (`operators/suggest_type.py` + `utils/analysis.py`): pure-geometry heuristics on the evaluated mesh — fill ratio (hull vol / bbox vol: box 1.0, cylinder ~0.785, sphere ~0.524), extent ratios, and mesh-vs-hull volume concavity (closed meshes only; open meshes default to 8-hull convex). Sets `collision_type` (+ `max_hulls` for convex) and reports the reasoning. Wand button (`SHADERFX` icon) next to the type dropdown, acts on the active object.
- **OBB box fit** (`generators/box_generator.py`): box generation computes both the local AABB and a PCA-oriented box over the evaluated verts (numpy `eigh` on the covariance; right-handed basis) and keeps the smaller volume (0.5% hysteresis favors AABB, so axis-aligned assets never regress). OBB path uses average-scale offset compensation; AABB keeps per-axis.
- **Regenerate from either side:** selecting a COLLISION object and clicking Generate resolves it back to its source via `find_source_object` (CGP_SOURCE ↔ LOD-stripped name) and regenerates; source + its collision selected together dedupe to one generation.
- **Mesh decimation is a LIVE modifier** (`CGP_Decimate`, collapse) left on the mesh collision — user-tunable without regenerating; regeneration recreates it at the slider value. `delete_objects` also removes orphaned mesh datablocks (multi-hull regen would pile them up).
- **Naming** (`utils/naming.py`): `UBX_` box, `USP_` sphere, `UCP_` capsule, `UCX_` convex AND mesh. `_LOD\d+` suffix stripped from the source name; `_01` index suffix (multi-hull will use it later).
- **Metadata** (`utils/metadata.py`): custom props `CGP_COLLISION` (bool), `CGP_SOURCE` (LOD-stripped source name), `CGP_TYPE`. Drives duplicate detection, regeneration, and future validators/reports.
- **Collections** (`utils/collections.py`): collisions live in a sibling `<ParentCollection>_Collisions` collection, auto-created on demand. No parenting (`utils/parenting.py` exists but is unused by the main flow).
- **Regeneration:** existing collisions for a source (matched by `CGP_SOURCE` inside the `_Collisions` collection) are deleted before generating. Switching types never accumulates duplicates.
- **Selection preservation** (`utils/selection.py`): `preserved_selection(context)` context manager wraps the operator loop; the user's selection + active object survive generation, with dead-reference guards for deleted collisions.
- **Placement rules:**
  - Box: built from the exact local `bound_box` corners (offset-expanded, clamped against inversion), full `matrix_world` copy — correct for offset origins, rotation, non-uniform scale by construction.
  - Sphere: **fully encloses the object** — radius = farthest world-space bbox corner from the bbox center (NOT `max(dimensions)/2`, which left corners poking out). Identity rotation/scale (a `USP_` must remain a true sphere).
  - Capsule: convex hull of two offset uv-spheres (a true capsule); axis = source local Z; degenerates to a sphere when height < 2×radius. Rotation copied, scale baked into radius/height. `half_cylinder` derives from the UNPADDED radius so offset grows radius + total height without stretching the cylinder.
  - Convex/Mesh: built from the **evaluated** (modifier-applied) geometry in local space, `matrix_world` copy. Mesh copy strips materials; with `decimate_ratio < 1` it bakes Blender's Decimate (COLLAPSE) modifier — the object is temporarily linked to the scene collection for depsgraph evaluation, then unlinked again (the unlinked-return contract holds).

## Conventions

- Blender 4.2 API; `bl_options = {'REGISTER', 'UNDO'}` on operators (Ctrl+Z safety).
- `CGP_` prefix for classes (`CGP_OT_*`, `CGP_PT_*`, `CGP_Properties`) and metadata keys.
- Scene-level settings on `context.scene.cgp` (see `properties.py`).
- Every package directory carries an explicit `__init__.py` (Blender's addon reloader is unkind to namespace packages).
- The operator filters sources to `obj.type == 'MESH'` and skips anything tagged `CGP_COLLISION`.

## Status (2026-06-12, v0.3.0)

Completed: modular architecture, sidebar panel, naming system, collision collections, metadata, duplicate prevention/regeneration, undo support, dict dispatcher, ops-free box/sphere/capsule(true) generators, selection preservation.

v0.2.0 (first dogfood round, on Blender 5.1): universal offset with redo-panel live sliders, fully-enclosing sphere fit, mesh-collision decimation, convex-hull leftover dedupe fix.

v0.3.0 (second dogfood round): **multi-hull convex decomposition via bundled V-HACD** (`max_hulls` is live), single-hull correctness fix (`reduce_to_hull` + weld-before-hull replacing dissolve-after), wireframe + color display styling, mesh decimate as a live modifier, regenerate-from-selected-collision, orphan mesh cleanup.

v0.4.0 (third dogfood round): wire tinting via auto viewport shading flip, V-HACD precision bump (2× resolution per tier, find-best-plane from MEDIUM up, min voxel edge 1 at HIGH/EXTREME — fixes the slight hull/shape mismatch), Select/Show-Hide/Delete management operators, hulls+faces stats line, un-applied-scale warning in the generate report.

v0.4.1: removed the `tint_wires` toggle; `manage_target` enum (Entire Scene / Active Collection / Selected Objects) drives the management ops; manage buttons relabelled to full "… Collisions".

v0.4.2: removed the `collision_color` picker (color now a fixed green tuple); `apply_wire_tint_shading` no longer clobbers a deliberate 'Random'/'Object' viewport color mode (only overrides the default 'Material'). First public git repo cut at this version.

v0.5.0 (batch & fidelity): Target scope drives generate/regenerate too (**default flipped SCENE → SELECTED** for safety); settings stamped per collision + settings-aware **Regenerate**; **Apply Scale** + **Collision Report** operators; **Suggest** (geometry-heuristic type picker); **PCA OBB box fit** (verified standalone: 1.03 vs 4.55 AABB volume on a 30°-rotated box); stats line decimate-aware; progress cursor on batch generation.

v0.5.1: Regenerate offset now always comes from the panel (the stored-offset seeding made "change offset + Regenerate" a silent no-op).

Doc folder structure mentions `preferences.py`, `profiles/`, `icons/` — **not created yet**, planned.

## Roadmap (from the product doc)

- **Major features:** ~~multi-hull convex decomposition~~ (DONE v0.3.0 via V-HACD), quality presets wired wider, collision profiles (Rock/Tree/Furniture/Vehicle/Architecture/Prop), batch validator (scene scan), naming/scale/normal/convex/hull-count validators, per-asset collision report + performance score, complexity heatmap, marketplace pack scanner.
- **Specialized generators:** building (floors/walls/ceilings, door/window openings), stairs (ramp vs step modes), vehicle (body/wheels/glass groups).
- **AI features (later):** smart type recommendations, preference learning, predicted hull count/simplification/accuracy.
