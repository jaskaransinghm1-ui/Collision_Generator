import bpy


def get_collision_collection(source_obj):

    if not source_obj.users_collection:
        return None

    parent_collection = source_obj.users_collection[0]

    if parent_collection.name.endswith("_Collisions"):
        return parent_collection

    collision_collection_name = (
        f"{parent_collection.name}_Collisions"
    )

    collision_collection = bpy.data.collections.get(
        collision_collection_name
    )

    if collision_collection is None:

        collision_collection = bpy.data.collections.new(
            collision_collection_name
        )

        parent_collection.children.link(
            collision_collection
        )

    return collision_collection

