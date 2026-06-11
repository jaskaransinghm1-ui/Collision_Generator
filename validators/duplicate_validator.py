from ..utils.naming import strip_lod_suffix
import bpy


def find_source_object(collision_obj, scene):
    """
    Inverse lookup: the source object a collision was
    generated from, via its CGP_SOURCE tag (LOD-stripped
    name match). Lets Generate regenerate when the user
    has the COLLISION selected instead of the source.
    """

    source_name = collision_obj.get("CGP_SOURCE")

    if not source_name:
        return None

    for obj in scene.objects:

        if (
            obj.type == 'MESH'
            and not obj.get("CGP_COLLISION", False)
            and strip_lod_suffix(obj.name) == source_name
        ):
            return obj

    return None


def find_existing_collisions(source_obj):

    if not source_obj.users_collection:
        return []

    parent_collection = source_obj.users_collection[0]

    collision_collection_name = (
        f"{parent_collection.name}_Collisions"
    )

    collision_collection = bpy.data.collections.get(
        collision_collection_name
    )

    if collision_collection is None:
        return []

    source_name = strip_lod_suffix(source_obj.name)

    existing = []

    for obj in collision_collection.objects:

        if (
            obj.get("CGP_COLLISION", False)
            and obj.get("CGP_SOURCE") == source_name
        ):
            existing.append(obj)

    return existing
