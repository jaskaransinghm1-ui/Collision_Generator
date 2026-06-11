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

        col = layout.column()

        col.prop(props, "collision_type")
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

        # Stats for the active source object.
        active = context.active_object

        if (
            active is not None
            and active.type == 'MESH'
            and not active.get("CGP_COLLISION", False)
        ):

            collisions = find_existing_collisions(active)

            if collisions:

                faces = sum(
                    len(obj.data.polygons)
                    for obj in collisions
                )

                col.label(
                    text=(
                        f"{len(collisions)} hulls · "
                        f"{faces} faces"
                    ),
                    icon='INFO'
                )

        layout.separator()

        # Target picker -- stacked vertical buttons so each
        # scope is one click without a dropdown.
        target_col = layout.column(align=True)
        target_col.label(text="Target")
        target_col.prop(props, "manage_target", expand=True)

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


classes = (
    CGP_PT_main_panel,
)


def register():

    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
