import bpy

from ..utils.analysis import suggest_collision_settings


class CGP_OT_suggest_type(bpy.types.Operator):
    bl_idname = "cgp.suggest_type"
    bl_label = "Suggest Collision Type"
    bl_description = (
        "Analyze the active object's shape and set the "
        "best-fitting collision type (and hull count) in "
        "the panel"
    )
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):

        obj = context.active_object

        if not (
            obj is not None
            and obj.type == 'MESH'
            and not obj.get("CGP_COLLISION", False)
        ):

            candidates = [
                o for o in context.selected_objects
                if o.type == 'MESH'
                and not o.get("CGP_COLLISION", False)
            ]

            obj = candidates[0] if candidates else None

        if obj is None:
            self.report(
                {'WARNING'},
                "Select a mesh object to analyze"
            )
            return {'CANCELLED'}

        try:
            result = suggest_collision_settings(obj)
        except (RuntimeError, ValueError) as error:
            self.report(
                {'WARNING'},
                f"Couldn't analyze {obj.name}: {error}"
            )
            return {'CANCELLED'}

        if result is None:
            self.report(
                {'WARNING'},
                f"Couldn't analyze {obj.name} "
                f"(too little geometry)"
            )
            return {'CANCELLED'}

        collision_type, max_hulls, reason = result

        props = context.scene.cgp

        props.collision_type = collision_type

        if max_hulls is not None:
            props.max_hulls = max_hulls

        self.report({'INFO'}, f"{obj.name}: {reason}")

        return {'FINISHED'}


classes = (
    CGP_OT_suggest_type,
)


def register():

    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
