import bmesh

from math import radians
from mathutils import Matrix, Quaternion

from ..utils.naming import get_collision_name
from ..utils.geometry import (
    collision_object_from_bmesh,
    local_bbox_center,
    reduce_to_hull,
)


U_SEGMENTS = 16
V_SEGMENTS = 8

# The capsule is built along Z; this swings it onto the
# chosen local axis (capsules are end-symmetric, so the
# sign of the mapping doesn't matter).
AXIS_SWING = {
    0: Quaternion((0.0, 1.0, 0.0), radians(90.0)),
    1: Quaternion((1.0, 0.0, 0.0), radians(-90.0)),
    2: Quaternion(),
}


def generate_capsule_collision(
        obj,
        collision_type='CAPSULE',
        quality='MEDIUM',
        offset=0.0,
        decimate_ratio=1.0,
        max_hulls=1):

    dimensions = obj.dimensions

    # The capsule runs along the source's LONGEST extent
    # (a lying log gets an X-axis capsule); ties prefer Z
    # — same key as the suggestion in utils/analysis.py.
    sizes = tuple(dimensions)
    axis = max(range(3), key=lambda i: (sizes[i], i))

    footprint = [sizes[i] for i in range(3) if i != axis]

    base_radius = min(footprint) / 2

    # Distance from capsule center to each hemisphere
    # center, from the UNPADDED radius: inflating a
    # capsule by `offset` grows the radius but keeps the
    # cylinder length, so total height grows by 2*offset.
    half_cylinder = max(sizes[axis] / 2 - base_radius, 0.0)

    radius = max(base_radius + offset, 1e-5)

    bm = bmesh.new()

    if half_cylinder > 0:

        # Convex hull of two offset spheres = a true
        # capsule: the hull bridges the equators into
        # the cylinder wall, the facing hemispheres
        # land inside and get deleted.
        for sign in (1.0, -1.0):
            bmesh.ops.create_uvsphere(
                bm,
                u_segments=U_SEGMENTS,
                v_segments=V_SEGMENTS,
                radius=radius,
                matrix=Matrix.Translation(
                    (0.0, 0.0, sign * half_cylinder)
                )
            )

        hull = bmesh.ops.convex_hull(
            bm,
            input=list(bm.verts),
            use_existing_faces=True
        )

        reduce_to_hull(bm, hull)

    else:
        bmesh.ops.create_uvsphere(
            bm,
            u_segments=U_SEGMENTS,
            v_segments=V_SEGMENTS,
            radius=radius
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    collision_obj = collision_object_from_bmesh(
        get_collision_name(obj, collision_type),
        bm
    )

    # Capsule axis follows the source's longest local
    # extent (the swing maps built-Z onto it); scale stays
    # uniform (baked into radius/height).
    collision_obj.matrix_world = Matrix.LocRotScale(
        obj.matrix_world @ local_bbox_center(obj),
        obj.matrix_world.to_quaternion() @ AXIS_SWING[axis],
        None
    )

    return collision_obj
