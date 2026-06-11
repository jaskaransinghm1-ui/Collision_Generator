import bpy

from bpy.props import FloatProperty

from ..generators.dispatcher import (
    GENERATORS,
    generate_collision,
)
from ..utils.collections import get_collision_collection
from ..utils.display import (
    apply_wire_tint_shading,
    style_collision_object,
)
from ..utils.metadata import (
    read_collision_settings,
    tag_collision,
)
from ..utils.scoping import scoped_sources
from ..utils.selection import preserved_selection
from ..validators.duplicate_validator import (
    find_existing_collisions,
)

from ..utils.cleanup import (
    delete_objects
)


COLLISION_COLOR = (0.13, 0.95, 0.45, 1.0)


def _place_collisions(context, obj, collision_objects,
                      collision_type, settings):
    """
    Shared post-generation step: tag, link into the
    collision collection, style.
    """

    collision_collection = (
        get_collision_collection(obj)
        or context.scene.collection
    )

    for collision_obj in collision_objects:

        tag_collision(
            collision_obj,
            obj,
            collision_type,
            settings
        )

        for col in collision_obj.users_collection:
            col.objects.unlink(collision_obj)

        collision_collection.objects.link(collision_obj)

        style_collision_object(collision_obj, COLLISION_COLOR)


def _scale_warning(source_objects):

    scaled = [
        obj for obj in source_objects
        if any(
            abs(component - 1.0) > 1e-4
            for component in obj.scale
        )
    ]

    if scaled:
        return (
            f" — {len(scaled)} sources have "
            f"un-applied scale"
        )

    return ""


class CGP_OT_generate_collision(bpy.types.Operator):
    bl_idname = "cgp.generate_collision"
    bl_label = "Generate Collision"
    bl_description = (
        "Generate collisions for the target scope using "
        "the panel settings"
    )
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

        source_objects, unresolved = scoped_sources(
            context,
            props.manage_target
        )

        if not source_objects:
            self.report(
                {'WARNING'},
                "No mesh objects in the target scope"
            )
            return {'CANCELLED'}

        settings = {
            'quality': props.quality,
            'max_hulls': props.max_hulls,
            'offset': self.offset,
            'decimate_ratio': self.decimate_ratio,
        }

        total_collisions = 0

        wm = context.window_manager
        wm.progress_begin(0, len(source_objects))

        try:

            with preserved_selection(context):

                for index, obj in enumerate(source_objects):

                    wm.progress_update(index)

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

                    _place_collisions(
                        context,
                        obj,
                        collision_objects,
                        props.collision_type,
                        settings
                    )

                    total_collisions += len(collision_objects)

        finally:
            wm.progress_end()

        apply_wire_tint_shading(context)

        message = (
            f"Generated {total_collisions} collisions "
            f"for {len(source_objects)} objects"
        )

        if unresolved:
            message += (
                f" ({unresolved} selected collisions "
                f"had no source)"
            )

        scale_note = _scale_warning(source_objects)
        message += scale_note

        severity = (
            'WARNING' if (unresolved or scale_note)
            else 'INFO'
        )

        self.report({severity}, message)

        return {'FINISHED'}


class CGP_OT_regenerate_collision(bpy.types.Operator):
    bl_idname = "cgp.regenerate_collision"
    bl_label = "Regenerate"
    bl_description = (
        "Regenerate existing collisions using each "
        "object's own stored settings (type, quality, "
        "hulls, decimation) — convex stays convex, box "
        "stays box. The offset slider applies to all"
    )
    bl_options = {'REGISTER', 'UNDO'}

    offset: FloatProperty(
        name="Offset",
        description="Grow the collisions outward by this distance",
        default=0.0,
        soft_min=-0.5,
        soft_max=1.0,
        subtype='DISTANCE'
    )

    def invoke(self, context, event):

        props = context.scene.cgp

        # Seed from the first stored offset in scope so a
        # plain Regenerate reproduces what's there.
        self.offset = props.offset

        sources, _unresolved = scoped_sources(
            context,
            props.manage_target
        )

        for obj in sources:

            existing = find_existing_collisions(obj)

            if existing:

                stored = existing[0].get("CGP_OFFSET")

                if stored is not None:
                    self.offset = float(stored)

                break

        return self.execute(context)

    def execute(self, context):

        props = context.scene.cgp

        source_objects, _unresolved = scoped_sources(
            context,
            props.manage_target
        )

        regen_targets = []

        for obj in source_objects:

            existing = find_existing_collisions(obj)

            if existing:
                regen_targets.append((obj, existing))

        if not regen_targets:
            self.report(
                {'WARNING'},
                "No existing collisions in the target scope"
            )
            return {'CANCELLED'}

        total_collisions = 0

        wm = context.window_manager
        wm.progress_begin(0, len(regen_targets))

        try:

            with preserved_selection(context):

                for index, (obj, existing) in enumerate(
                        regen_targets):

                    wm.progress_update(index)

                    stored = read_collision_settings(
                        existing[0]
                    )

                    # Per-object stored settings, panel as
                    # fallback for pre-v0.5.0 collisions.
                    collision_type = stored['type']

                    if collision_type not in GENERATORS:
                        collision_type = props.collision_type

                    quality = stored['quality']

                    if quality not in (
                        'LOW', 'MEDIUM', 'HIGH', 'EXTREME'
                    ):
                        quality = props.quality

                    max_hulls = stored['max_hulls']

                    if not isinstance(max_hulls, int) \
                            or max_hulls < 1:
                        max_hulls = props.max_hulls

                    decimate_ratio = stored['decimate_ratio']

                    if not isinstance(
                        decimate_ratio, float
                    ) or not 0.0 < decimate_ratio <= 1.0:
                        decimate_ratio = (
                            props.mesh_decimate_ratio
                        )

                    delete_objects(existing)

                    collision_objects = generate_collision(
                        obj,
                        collision_type,
                        quality=quality,
                        offset=self.offset,
                        decimate_ratio=decimate_ratio,
                        max_hulls=max_hulls
                    )

                    settings = {
                        'quality': quality,
                        'max_hulls': max_hulls,
                        'offset': self.offset,
                        'decimate_ratio': decimate_ratio,
                    }

                    _place_collisions(
                        context,
                        obj,
                        collision_objects,
                        collision_type,
                        settings
                    )

                    total_collisions += len(collision_objects)

        finally:
            wm.progress_end()

        apply_wire_tint_shading(context)

        message = (
            f"Regenerated {total_collisions} collisions "
            f"for {len(regen_targets)} objects "
            f"(each kept its own type)"
        )

        scale_note = _scale_warning(
            [obj for obj, _existing in regen_targets]
        )
        message += scale_note

        self.report(
            {'WARNING' if scale_note else 'INFO'},
            message
        )

        return {'FINISHED'}


classes = (
    CGP_OT_generate_collision,
    CGP_OT_regenerate_collision,
)


def register():

    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
