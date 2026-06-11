import bmesh

from ..utils.naming import get_collision_name
from ..utils.geometry import collision_object_from_bmesh


# Quad faces over the 8 bound_box-ordered corners.
# Winding is fixed by recalc_face_normals below.
BOX_FACES = (
    (0, 1, 2, 3),
    (4, 7, 6, 5),
    (0, 4, 5, 1),
    (1, 5, 6, 2),
    (2, 6, 7, 3),
    (0, 3, 7, 4),
)


def generate_box_collision(obj,
                           collision_type='BOX',
                           quality='MEDIUM',
                           offset=0.0,
                           decimate_ratio=1.0,
                           max_hulls=1):

    # Build the box from the exact local bound_box and
    # copy the full matrix: handles offset origins,
    # rotation and scale by construction.
    bounds_min = [min(c[i] for c in obj.bound_box) for i in range(3)]
    bounds_max = [max(c[i] for c in obj.bound_box) for i in range(3)]

    # The offset is a world-space distance; the box is
    # built in local space, so compensate per axis.
    scale = obj.matrix_world.to_scale()

    for i in range(3):

        local_offset = offset / max(abs(scale[i]), 1e-9)

        bounds_min[i] -= local_offset
        bounds_max[i] += local_offset

        # A large negative offset must not invert the box.
        if bounds_min[i] > bounds_max[i]:
            mid = (bounds_min[i] + bounds_max[i]) / 2
            bounds_min[i] = bounds_max[i] = mid

    min_x, min_y, min_z = bounds_min
    max_x, max_y, max_z = bounds_max

    # Same corner order as Blender's bound_box.
    corners = (
        (min_x, min_y, min_z),
        (min_x, min_y, max_z),
        (min_x, max_y, max_z),
        (min_x, max_y, min_z),
        (max_x, min_y, min_z),
        (max_x, min_y, max_z),
        (max_x, max_y, max_z),
        (max_x, max_y, min_z),
    )

    bm = bmesh.new()

    verts = [bm.verts.new(corner) for corner in corners]

    for indices in BOX_FACES:
        bm.faces.new([verts[i] for i in indices])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    return collision_object_from_bmesh(
        get_collision_name(obj, collision_type),
        bm,
        obj.matrix_world
    )
