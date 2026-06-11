import bpy


def delete_objects(objects):

    for obj in objects:

        mesh_data = obj.data if obj.type == 'MESH' else None

        # unlink from all collections
        for collection in obj.users_collection:
            collection.objects.unlink(obj)

        bpy.data.objects.remove(obj)

        # Don't leave orphaned mesh datablocks behind --
        # multi-hull regeneration would pile them up fast.
        if mesh_data is not None and mesh_data.users == 0:
            bpy.data.meshes.remove(mesh_data)
