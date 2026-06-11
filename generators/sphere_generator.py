import bmesh

from mathutils import Vector

from ..utils.naming import get_collision_name
from ..utils.geometry import (
    collision_object_from_bmesh,
    world_bbox_corners,
)


U_SEGMENTS = 16
V_SEGMENTS = 8


def generate_sphere_collision(
        obj,
        collision_type='SPHERE',
        quality='MEDIUM',
        offset=0.0,
        decimate_ratio=1.0,
        max_hulls=1):

    # The sphere must fully enclose the object:
    # radius = farthest world-space bbox corner from
    # the bbox center (not max(dimensions) / 2, which
    # leaves corners poking out).
    corners = world_bbox_corners(obj)

    center = sum(corners, Vector()) / 8

    radius = max(
        (corner - center).length for corner in corners
    )

    radius = max(radius + offset, 1e-5)

    bm = bmesh.new()

    bmesh.ops.create_uvsphere(
        bm,
        u_segments=U_SEGMENTS,
        v_segments=V_SEGMENTS,
        radius=radius
    )

    collision_obj = collision_object_from_bmesh(
        get_collision_name(obj, collision_type),
        bm
    )

    # No rotation/scale: USP must stay a true sphere.
    collision_obj.location = center

    return collision_obj
