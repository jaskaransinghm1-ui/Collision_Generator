import bpy
import bmesh

from mathutils import Vector


def local_bbox_center(obj):
    """
    Center of the object's local bounding box.
    The origin may sit anywhere; collisions must not
    assume origin == center.
    """

    corners = [Vector(corner) for corner in obj.bound_box]

    return sum(corners, Vector()) / 8


def world_bbox_corners(obj):
    """
    The 8 bound_box corners in world space.
    """

    return [
        obj.matrix_world @ Vector(corner)
        for corner in obj.bound_box
    ]


def local_offset_distance(obj, distance):
    """
    Convert a world-space offset distance into the
    object's local space using the average |scale|
    component. Exact only for uniform scale; close
    enough for collision padding otherwise.
    """

    scale = obj.matrix_world.to_scale()

    average = (
        abs(scale.x) + abs(scale.y) + abs(scale.z)
    ) / 3

    return distance / max(average, 1e-9)


def inflate_bmesh(bm, distance):
    """
    Push every vert outward along its normal.
    Used for the user-facing collision offset.
    """

    if abs(distance) < 1e-9:
        return

    bm.normal_update()

    for vert in bm.verts:
        vert.co += vert.normal * distance


def reduce_to_hull(bm, hull):
    """
    Keep only the verts the hull op reports as hull
    geometry, delete everything else. Deliberately the
    INVERSE of deleting geom_interior/geom_unused: those
    output lists overlap on Blender 5.x (crashed delete in
    v0.2.0) and their semantics have shifted between
    versions -- trusting them also deleted hull verts and
    tore faces out of the hull (the broken convex shapes).
    "Keep what's in hull['geom']" is version-proof.
    """

    hull_verts = {
        ele for ele in hull['geom']
        if isinstance(ele, bmesh.types.BMVert)
    }

    doomed = [
        vert for vert in bm.verts
        if vert not in hull_verts
    ]

    if doomed:
        bmesh.ops.delete(
            bm,
            geom=doomed,
            context='VERTS'
        )


def collision_object_from_bmesh(name, bm, matrix_world=None):
    """
    Bake a bmesh into a new UNLINKED object.
    The caller (the operator) is responsible for
    linking it into a collection.
    """

    mesh = bpy.data.meshes.new(name)

    bm.to_mesh(mesh)
    bm.free()

    collision_obj = bpy.data.objects.new(name, mesh)

    if matrix_world is not None:
        collision_obj.matrix_world = matrix_world.copy()

    return collision_obj
