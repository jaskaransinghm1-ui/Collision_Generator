import bpy

from ..validators.duplicate_validator import (
    find_existing_collisions
)


class CGP_PT_main_panel(bpy.types.Panel):
    bl_label = "Collision Generator Pro"
    bl_idname = "CGP_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Collision"

    def draw(self, context):

        layout = self.layout
        props = context.scene.cgp

        # Target governs EVERYTHING below: generate,
        # regenerate, and the manage actions.
        target_col = layout.column(align=True)
        target_col.label(text="Target")
        target_col.prop(props, "manage_target", expand=True)

        layout.separator()

        col = layout.column()

        row = col.row(align=True)
        row.prop(props, "collision_type", text="")
        row.operator(
            "cgp.suggest_type",
            text="",
            icon='SHADERFX'
        )

        col.prop(props, "offset")

        if props.collision_type == 'CONVEX':
            col.prop(props, "quality")
            col.prop(props, "max_hulls")

        if props.collision_type == 'MESH':
            col.prop(props, "mesh_decimate_ratio")

        col.separator()

        col.operator(
            "cgp.generate_collision",
            icon='MESH_CUBE'
        )

        col.operator(
            "cgp.regenerate_collision",
            icon='FILE_REFRESH'
        )

        # Stats for the active source object. Decimate
        # modifiers are approximated by their ratio.
        active = context.active_object

        if (
            active is not None
            and active.type == 'MESH'
            and not active.get("CGP_COLLISION", False)
        ):

            collisions = find_existing_collisions(active)

            if collisions:

                faces = 0
                approximate = False

                for obj in collisions:

                    count = len(obj.data.polygons)

                    for modifier in obj.modifiers:
                        if modifier.type == 'DECIMATE':
                            count = int(
                                count * modifier.ratio
                            )
                            approximate = True

                    faces += count

                prefix = "~" if approximate else ""

                col.label(
                    text=(
                        f"{len(collisions)} hulls · "
                        f"{prefix}{faces} faces"
                    ),
                    icon='INFO'
                )

        layout.separator()

        manage = layout.column(align=True)

        row = manage.row(align=True)

        row.operator(
            "cgp.select_collisions",
            text="Select Collisions",
            icon='RESTRICT_SELECT_OFF'
        )

        row.operator(
            "cgp.toggle_collisions",
            text="Show/Hide Collisions",
            icon='HIDE_OFF'
        )

        manage.operator(
            "cgp.delete_collisions",
            text="Delete Collisions",
            icon='TRASH'
        )

        row = manage.row(align=True)

        row.operator(
            "cgp.apply_scale",
            text="Apply Scale",
            icon='OBJECT_ORIGIN'
        )

        row.operator(
            "cgp.collision_report",
            text="Report",
            icon='INFO'
        )


classes = (
    CGP_PT_main_panel,
)


def register():

    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
