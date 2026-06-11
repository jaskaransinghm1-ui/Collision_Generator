import bpy

from ..utils.cleanup import delete_objects
from ..validators.duplicate_validator import (
    find_existing_collisions
)


def scoped_collisions(context):
    """
    The Target enum drives what's in scope:
      SCENE      -> every collision in the scene
      COLLECTION -> collisions under the active collection
                    (and its children)
      SELECTED   -> collisions of the currently selected
                    source objects
    """

    target = context.scene.cgp.manage_target

    if target == 'SELECTED':

        sources = [
            obj for obj in context.selected_objects
            if obj.type == 'MESH'
            and not obj.get("CGP_COLLISION", False)
        ]

        collisions = []

        for source in sources:
            collisions.extend(find_existing_collisions(source))

        return collisions

    if target == 'COLLECTION':

        active_collection = (
            context.collection or context.scene.collection
        )

        return [
            obj for obj in active_collection.all_objects
            if obj.get("CGP_COLLISION", False)
        ]

    return [
        obj for obj in context.scene.objects
        if obj.get("CGP_COLLISION", False)
    ]


class CGP_OT_select_collisions(bpy.types.Operator):
    bl_idname = "cgp.select_collisions"
    bl_label = "Select Collisions"
    bl_description = (
        "Select the collisions in the target scope"
    )
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):

        collisions = scoped_collisions(context)

        if not collisions:
            self.report({'INFO'}, "No collisions found")
            return {'CANCELLED'}

        for obj in list(context.selected_objects):
            obj.select_set(False)

        for obj in collisions:
            obj.select_set(True)

        context.view_layer.objects.active = collisions[0]

        self.report(
            {'INFO'},
            f"Selected {len(collisions)} collisions"
        )

        return {'FINISHED'}


class CGP_OT_toggle_collisions(bpy.types.Operator):
    bl_idname = "cgp.toggle_collisions"
    bl_label = "Show/Hide Collisions"
    bl_description = (
        "Toggle viewport visibility of the collisions in "
        "the target scope"
    )
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):

        collisions = scoped_collisions(context)

        if not collisions:
            self.report({'INFO'}, "No collisions found")
            return {'CANCELLED'}

        any_visible = any(
            not obj.hide_get() for obj in collisions
        )

        for obj in collisions:
            obj.hide_set(any_visible)

        verb = "Hid" if any_visible else "Showed"

        self.report(
            {'INFO'},
            f"{verb} {len(collisions)} collisions"
        )

        return {'FINISHED'}


class CGP_OT_delete_collisions(bpy.types.Operator):
    bl_idname = "cgp.delete_collisions"
    bl_label = "Delete Collisions"
    bl_description = (
        "Delete the collisions in the target scope"
    )
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):

        collisions = scoped_collisions(context)

        if not collisions:
            self.report({'INFO'}, "No collisions found")
            return {'CANCELLED'}

        count = len(collisions)

        delete_objects(collisions)

        self.report({'INFO'}, f"Deleted {count} collisions")

        return {'FINISHED'}


classes = (
    CGP_OT_select_collisions,
    CGP_OT_toggle_collisions,
    CGP_OT_delete_collisions,
)


def register():

    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
