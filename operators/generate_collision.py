import bpy

from bpy.props import FloatProperty

from ..generators.dispatcher import generate_collision
from ..utils.collections import get_collision_collection
from ..utils.display import (
    apply_wire_tint_shading,
    style_collision_object,
)
from ..utils.metadata import tag_collision
from ..utils.selection import preserved_selection
from ..validators.duplicate_validator import (
    find_existing_collisions,
    find_source_object,
)

from ..utils.cleanup import (
    delete_objects
)


class CGP_OT_generate_collision(bpy.types.Operator):
    bl_idname = "cgp.generate_collision"
    bl_label = "Generate Collision"
    bl_options = {'REGISTER', 'UNDO'}

    # Operator-level copies of the tweakables: with
    # REGISTER + UNDO these render as live sliders in
    # the redo (F9) panel, and dragging them re-runs
    # the whole batch -- regeneration is safe because
    # existing collisions are deleted first.
    offset: FloatProperty(
        name="Offset",
        description="Grow the collision outward by this distance",
        default=0.0,
        soft_min=-0.5,
        soft_max=1.0,
        subtype='DISTANCE'
    )

    decimate_ratio: FloatProperty(
        name="Decimate Ratio",
        description=(
            "Fraction of triangles kept by the mesh "
            "collision (1.0 = no decimation)"
        ),
        default=1.0,
        min=0.01,
        max=1.0,
        subtype='FACTOR'
    )

    def invoke(self, context, event):

        # Seed the redo-panel sliders from the sidebar
        # panel values on a fresh button press.
        props = context.scene.cgp

        self.offset = props.offset
        self.decimate_ratio = props.mesh_decimate_ratio

        return self.execute(context)

    def execute(self, context):

        props = context.scene.cgp

        # Write back so the sidebar panel tracks the
        # last-used redo-panel values.
        props.offset = self.offset
        props.mesh_decimate_ratio = self.decimate_ratio

        # A selected COLLISION resolves to its source and
        # regenerates it; a selected mesh is the source
        # itself. Dedupe (source + its collision selected
        # together must not generate twice).
        source_objects = []
        seen_names = set()
        unresolved = 0

        for obj in context.selected_objects:

            if obj.get("CGP_COLLISION", False):

                source = find_source_object(obj, context.scene)

                if source is None:
                    unresolved += 1
                    continue

            elif obj.type == 'MESH':
                source = obj

            else:
                continue

            if source.name not in seen_names:
                seen_names.add(source.name)
                source_objects.append(source)

        if not source_objects:
            self.report(
                {'WARNING'},
                "No mesh objects selected"
            )
            return {'CANCELLED'}

        total_collisions = 0

        with preserved_selection(context):

            for obj in source_objects:

                existing = find_existing_collisions(obj)

                if existing:
                    delete_objects(existing)

                collision_objects = generate_collision(
                    obj,
                    props.collision_type,
                    quality=props.quality,
                    offset=self.offset,
                    decimate_ratio=self.decimate_ratio,
                    max_hulls=props.max_hulls
                )

                collision_collection = (
                    get_collision_collection(obj)
                    or context.scene.collection
                )

                for collision_obj in collision_objects:

                    tag_collision(
                        collision_obj,
                        obj,
                        props.collision_type
                    )

                    for col in collision_obj.users_collection:
                        col.objects.unlink(collision_obj)

                    collision_collection.objects.link(
                        collision_obj
                    )

                    style_collision_object(collision_obj, (0.13, 0.95, 0.45, 1.0))


                total_collisions += len(collision_objects)

        apply_wire_tint_shading(context)

        # Seed of the roadmap's scale validator: un-applied
        # scale skews offsets and primitive fits.
        scaled_sources = [
            obj for obj in source_objects
            if any(
                abs(component - 1.0) > 1e-4
                for component in obj.scale
            )
        ]

        message = (
            f"Generated {total_collisions} collisions "
            f"for {len(source_objects)} objects"
        )

        if unresolved:
            message += (
                f" ({unresolved} selected collisions "
                f"had no source)"
            )

        if scaled_sources:
            message += (
                f" — {len(scaled_sources)} sources have "
                f"un-applied scale"
            )

        severity = (
            'WARNING' if (unresolved or scaled_sources)
            else 'INFO'
        )

        self.report({severity}, message)

        return {'FINISHED'}


classes = (
    CGP_OT_generate_collision,
)


def register():

    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
