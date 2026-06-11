import bpy
import bmesh
import numpy as np

from ..utils.naming import get_collision_name
from ..utils.geometry import (
    collision_object_from_bmesh,
    local_offset_distance,
)


# Quad faces over 8 corners in bound_box order
# (min/max nesting below). Winding is fixed by
# recalc_face_normals.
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

    # Two candidate fits, keep the smaller volume:
    #   AABB -- the local bound_box (exact for axis-
    #           aligned geometry, never a regression)
    #   OBB  -- PCA-oriented box (wins when the geometry
    #           is rotated within its local space)
    aabb_corners, aabb_volume = _aabb_corners(obj, offset)

    obb = _obb_corners(obj, offset)

    if obb is not None and obb[1] < aabb_volume * 0.995:
        corners = obb[0]
    else:
        corners = aabb_corners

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


def _box_corners(mins, maxs):
    """
    8 corners in the bound_box nesting BOX_FACES expects.
    """

    min_x, min_y, min_z = mins
    max_x, max_y, max_z = maxs

    return (
        (min_x, min_y, min_z),
        (min_x, min_y, max_z),
        (min_x, max_y, max_z),
        (min_x, max_y, min_z),
        (max_x, min_y, min_z),
        (max_x, min_y, max_z),
        (max_x, max_y, max_z),
        (max_x, max_y, min_z),
    )


def _aabb_corners(obj, offset):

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

    volume = 1.0
    for i in range(3):
        volume *= max(bounds_max[i] - bounds_min[i], 0.0)

    return _box_corners(bounds_min, bounds_max), volume


def _obb_corners(obj, offset):
    """
    PCA-oriented bounding box of the evaluated verts.
    Returns (corners, volume) in local space, or None
    when the object can't be analyzed.
    """

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    eval_mesh = eval_obj.to_mesh()

    count = len(eval_mesh.vertices)

    if count < 3:
        eval_obj.to_mesh_clear()
        return None

    buffer = np.empty(count * 3, dtype=np.float64)
    eval_mesh.vertices.foreach_get('co', buffer)
    points = buffer.reshape(count, 3)

    eval_obj.to_mesh_clear()

    centroid = points.mean(axis=0)
    centered = points - centroid

    covariance = np.cov(centered.T)

    try:
        _eigenvalues, basis = np.linalg.eigh(covariance)
    except np.linalg.LinAlgError:
        return None

    # Keep the basis right-handed.
    if np.linalg.det(basis) < 0:
        basis[:, 0] = -basis[:, 0]

    projected = centered @ basis

    mins = projected.min(axis=0)
    maxs = projected.max(axis=0)

    # Average-scale offset compensation: the PCA axes
    # don't align with the object axes, so per-axis
    # compensation doesn't apply here.
    pad = local_offset_distance(obj, offset)

    mins = mins - pad
    maxs = maxs + pad

    for i in range(3):
        if mins[i] > maxs[i]:
            mid = (mins[i] + maxs[i]) / 2
            mins[i] = maxs[i] = mid

    volume = float(np.prod(np.maximum(maxs - mins, 0.0)))

    corners = [
        tuple(centroid + basis @ np.array(corner))
        for corner in _box_corners(mins, maxs)
    ]

    return corners, volume
