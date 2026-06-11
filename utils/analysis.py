import bpy
import bmesh

from mathutils import Vector


# Geometric reference points for the fill ratio
# (hull volume / bbox volume):
#   box      = 1.0
#   cylinder = pi/4  ~ 0.785
#   capsule  ~ 0.7
#   sphere   = pi/6  ~ 0.524


def suggest_collision_settings(obj):
    """
    Pick the best-fitting collision type from shape
    analysis (pure geometry, no AI): bbox extents, hull
    volume, mesh volume. Returns (collision_type,
    max_hulls_or_None, reason) or None when the object
    can't be analyzed.
    """

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    eval_mesh = eval_obj.to_mesh()

    try:

        if (
            len(eval_mesh.vertices) < 4
            or len(eval_mesh.polygons) == 0
        ):
            return None

        coords = [vertex.co.copy() for vertex in eval_mesh.vertices]

        # Mesh volume is only meaningful on closed meshes.
        bm = bmesh.new()
        bm.from_mesh(eval_mesh)

        is_open = any(
            len(edge.link_faces) != 2 for edge in bm.edges
        )

        mesh_volume = (
            abs(bm.calc_volume(signed=True))
            if not is_open else None
        )

        bm.free()

    finally:
        eval_obj.to_mesh_clear()

    mins = Vector(tuple(
        min(co[i] for co in coords) for i in range(3)
    ))
    maxs = Vector(tuple(
        max(co[i] for co in coords) for i in range(3)
    ))

    dims = maxs - mins
    bbox_volume = dims.x * dims.y * dims.z

    if bbox_volume <= 1e-12:
        return ('BOX', None, "nearly flat — box fits best")

    # Hull volume: calc_volume only sums over faces, so
    # leftover input verts don't disturb it.
    bm = bmesh.new()

    for co in coords:
        bm.verts.new(co)

    bmesh.ops.convex_hull(bm, input=list(bm.verts))

    hull_volume = abs(bm.calc_volume(signed=True))

    bm.free()

    fill = hull_volume / bbox_volume

    extents = sorted((dims.x, dims.y, dims.z))

    if fill >= 0.90:
        return (
            'BOX', None,
            f"fills {fill:.0%} of its bounds — box"
        )

    if (
        extents[2] / max(extents[0], 1e-9) < 1.35
        and 0.40 <= fill <= 0.62
    ):
        return ('SPHERE', None, "round and compact — sphere")

    footprint = sorted((dims.x, dims.y))

    if (
        footprint[1] / max(footprint[0], 1e-9) < 1.4
        and dims.z > 1.5 * footprint[1]
        and 0.55 <= fill <= 0.95
    ):
        return (
            'CAPSULE', None,
            "tall with a round footprint — capsule"
        )

    if mesh_volume and mesh_volume > 1e-12:

        concavity = hull_volume / mesh_volume

        if concavity < 1.18:
            return (
                'CONVEX', 1,
                "already nearly convex — single hull"
            )

        hulls = int(min(16, max(
            2, round((concavity - 1.0) * 2) + 2
        )))

        return (
            'CONVEX', hulls,
            f"concave (hull/mesh volume {concavity:.1f}x) "
            f"— {hulls} hulls"
        )

    return (
        'CONVEX', 8,
        "open mesh — convex decomposition (8 hulls)"
    )
