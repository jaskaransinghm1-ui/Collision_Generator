import bpy
import bmesh

from ..utils.naming import get_collision_name
from ..utils.geometry import (
    inflate_bmesh,
    local_offset_distance,
)


def generate_mesh_collision(
        obj,
        collision_type='MESH',
        quality='MEDIUM',
        offset=0.0,
        decimate_ratio=1.0,
        max_hulls=1):

    # Exact copy of the evaluated geometry (modifiers
    # applied), stripped of materials.
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)

    name = get_collision_name(obj, collision_type)

    mesh = bpy.data.meshes.new_from_object(
        eval_obj,
        depsgraph=depsgraph
    )

    mesh.name = name
    mesh.materials.clear()

    collision_obj = bpy.data.objects.new(name, mesh)

    collision_obj.matrix_world = obj.matrix_world.copy()

    if abs(offset) > 1e-9:

        bm = bmesh.new()
        bm.from_mesh(mesh)

        inflate_bmesh(
            bm,
            local_offset_distance(obj, offset)
        )

        bm.to_mesh(mesh)
        bm.free()

        mesh.update()

    # LIVE (un-applied) Decimate modifier, so the user can
    # keep tuning the ratio in the modifier stack without
    # regenerating. Regeneration recreates it at the
    # current slider value.
    if decimate_ratio < 1.0:

        modifier = collision_obj.modifiers.new(
            name="CGP_Decimate",
            type='DECIMATE'
        )

        modifier.decimate_type = 'COLLAPSE'
        modifier.ratio = decimate_ratio

    return collision_obj
