import bpy
from bpy.types import PropertyGroup
from bpy.props import (
    EnumProperty,
    FloatProperty,
    PointerProperty,
    IntProperty,
)


class CGP_Properties(PropertyGroup):

    collision_type: EnumProperty(
        name="Collision Type",
        items=[
            ('BOX', "Box", "Generate box collisions"),
            ('SPHERE', "Sphere", "Generate sphere collisions"),
            ('CAPSULE', "Capsule", "Generate capsule collisions"),
            ('CONVEX', "Convex Hull", "Generate convex hull collisions"),
            ('MESH', "Mesh", "Generate mesh collision"),
        ],
        default='BOX'
    )

    offset: FloatProperty(
        name="Offset",
        description=(
            "Grow the collision outward by this distance "
            "(negative shrinks). Also adjustable live in "
            "the redo panel after generating"
        ),
        default=0.0,
        soft_min=-0.5,
        soft_max=1.0,
        subtype='DISTANCE'
    )

    quality: EnumProperty(
        name="Quality",
        items=[
            ('LOW', "Low", "Fastest"),
            ('MEDIUM', "Medium", "Balanced"),
            ('HIGH', "High", "More accurate"),
            ('EXTREME', "Extreme", "Maximum accuracy"),
        ],
        default='MEDIUM'
    )

    max_hulls: IntProperty(
        name="Max Hulls",
        description=(
            "Maximum number of convex hulls. 1 = a single "
            "convex hull; above 1 the shape is decomposed "
            "into near-convex parts with V-HACD"
        ),
        default=8,
        min=1,
        max=64
    )

    manage_target: EnumProperty(
        name="Target",
        description=(
            "Which objects the generate, regenerate and "
            "manage actions act on"
        ),
        items=[
            ('SCENE', "Entire Scene",
             "Every source mesh / collision in the scene"),
            ('COLLECTION', "Active Collection",
             "Sources / collisions under the active "
             "collection"),
            ('SELECTED', "Selected Objects",
             "The selected sources (selected collisions "
             "resolve to their source)"),
        ],
        default='SELECTED'
    )

    mesh_decimate_ratio: FloatProperty(
        name="Decimate Ratio",
        description=(
            "Collapse-decimate the mesh collision to this "
            "fraction of its triangles (1.0 = no decimation)"
        ),
        default=1.0,
        min=0.01,
        max=1.0,
        subtype='FACTOR'
    )


classes = (
    CGP_Properties,
)


def register():

    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.Scene.cgp = PointerProperty(
        type=CGP_Properties
    )


def unregister():

    del bpy.types.Scene.cgp

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
