import bpy

from mathutils import Matrix

from ..utils.cleanup import delete_objects
from ..utils.naming import get_collision_prefix
from ..utils.scoping import (
    scoped_collisions,
    scoped_sources,
)
from ..validators.duplicate_validator import (
    find_existing_collisions
)


class CGP_OT_select_collisions(bpy.types.Operator):
    bl_idname = "cgp.select_collisions"
    bl_label = "Select Collisions"
    bl_description = (
        "Select the collisions in the target scope"
    )
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):

        collisions = scoped_collisions(
            context,
            context.scene.cgp.manage_target
        )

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

        collisions = scoped_collisions(
            context,
            context.scene.cgp.manage_target
        )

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

        collisions = scoped_collisions(
            context,
            context.scene.cgp.manage_target
        )

        if not collisions:
            self.report({'INFO'}, "No collisions found")
            return {'CANCELLED'}

        count = len(collisions)

        delete_objects(collisions)

        self.report({'INFO'}, f"Deleted {count} collisions")

        return {'FINISHED'}


class CGP_OT_apply_scale(bpy.types.Operator):
    bl_idname = "cgp.apply_scale"
    bl_label = "Apply Scale"
    bl_description = (
        "Bake object scale into the mesh data of the "
        "target sources, so collision fits and offsets "
        "are exact. Skips multi-user meshes and objects "
        "with children"
    )
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):

        sources, _unresolved = scoped_sources(
            context,
            context.scene.cgp.manage_target
        )

        applied = 0
        skipped = 0

        for obj in sources:

            scale = obj.scale

            if all(
                abs(component - 1.0) <= 1e-6
                for component in scale
            ):
                continue

            # Shared mesh data would double-apply; baked
            # parents would shift their children.
            if obj.data.users > 1 or obj.children:
                skipped += 1
                continue

            obj.data.transform(
                Matrix.Diagonal((*scale, 1.0))
            )

            if scale.x * scale.y * scale.z < 0:
                obj.data.flip_normals()

            obj.scale = (1.0, 1.0, 1.0)
            obj.data.update()

            applied += 1

        if applied == 0 and skipped == 0:
            self.report(
                {'INFO'},
                "All target sources already have applied scale"
            )
            return {'CANCELLED'}

        message = f"Applied scale on {applied} objects"

        if skipped:
            message += (
                f" ({skipped} skipped: shared mesh data "
                f"or children)"
            )

        self.report(
            {'WARNING' if skipped else 'INFO'},
            message
        )

        return {'FINISHED'}


def build_collision_report(sources):
    """
    Per-source checks: missing collisions, un-applied
    scale, naming drift, face budget. Returns (summary,
    [(line, icon), ...]).
    """

    issues = []
    good = 0
    warned = 0
    missing = 0

    for obj in sorted(sources, key=lambda o: o.name):

        collisions = find_existing_collisions(obj)

        if not collisions:
            missing += 1
            issues.append((f"{obj.name}: no collision", 'ERROR'))
            continue

        problems = []

        if any(
            abs(component - 1.0) > 1e-4
            for component in obj.scale
        ):
            problems.append("un-applied scale")

        for collision in collisions:

            prefix = get_collision_prefix(
                collision.get("CGP_TYPE", 'CONVEX')
            )

            if not collision.name.startswith(f"{prefix}_"):
                problems.append("naming drift")
                break

        faces = 0

        for collision in collisions:

            count = len(collision.data.polygons)

            for modifier in collision.modifiers:
                if modifier.type == 'DECIMATE':
                    count = int(count * modifier.ratio)

            faces += count

        if faces > CGP_OT_collision_report.FACE_BUDGET:
            problems.append(f"heavy ({faces} faces)")

        if problems:
            warned += 1
            issues.append(
                (f"{obj.name}: {', '.join(problems)}", 'INFO')
            )
        else:
            good += 1

    summary = (
        f"{len(sources)} assets · {good} good · "
        f"{warned} warnings · {missing} missing"
    )

    return summary, issues


class CGP_OT_collision_report(bpy.types.Operator):
    bl_idname = "cgp.collision_report"
    bl_label = "Collision Report"
    bl_description = (
        "Scan the target scope for missing, misnamed, "
        "heavy and unscaled collisions"
    )
    bl_options = {'REGISTER'}

    FACE_BUDGET = 256
    MAX_DIALOG_LINES = 14

    def invoke(self, context, event):

        sources, _unresolved = scoped_sources(
            context,
            context.scene.cgp.manage_target
        )

        if not sources:
            self.report(
                {'WARNING'},
                "No mesh objects in the target scope"
            )
            return {'CANCELLED'}

        self._summary, self._issues = build_collision_report(
            sources
        )

        # Full report to the console; the dialog truncates.
        print(f"\nCGP Collision Report — {self._summary}")
        for line, _icon in self._issues:
            print(f"  {line}")

        return context.window_manager.invoke_props_dialog(
            self,
            width=420
        )

    def draw(self, context):

        layout = self.layout

        layout.label(text=self._summary, icon='INFO')

        if not self._issues:
            layout.label(
                text="All assets have valid collisions",
                icon='CHECKMARK'
            )
            return

        for line, icon in self._issues[:self.MAX_DIALOG_LINES]:
            layout.label(text=line, icon=icon)

        overflow = len(self._issues) - self.MAX_DIALOG_LINES

        if overflow > 0:
            layout.label(
                text=f"… and {overflow} more (see console)"
            )

    def execute(self, context):
        return {'FINISHED'}


classes = (
    CGP_OT_select_collisions,
    CGP_OT_toggle_collisions,
    CGP_OT_delete_collisions,
    CGP_OT_apply_scale,
    CGP_OT_collision_report,
)


def register():

    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
