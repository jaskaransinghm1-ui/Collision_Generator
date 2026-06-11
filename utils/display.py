import bpy


MATERIAL_NAME = "CGP_Collision"


def style_collision_object(obj, color):
    """
    Collision objects display as colored wireframes, never
    solid. The wire tint follows obj.color (visible when
    Viewport Shading > Color is set to 'Object'); the
    shared material covers 'Material' shading + renders.
    Changing the color and regenerating recolors ALL
    collisions (one shared material).
    """

    rgba = (color[0], color[1], color[2], color[3])

    obj.display_type = 'WIRE'
    obj.show_wire = True
    obj.color = rgba

    material = bpy.data.materials.get(MATERIAL_NAME)

    if material is None:
        material = bpy.data.materials.new(MATERIAL_NAME)

    material.diffuse_color = rgba

    if obj.type == 'MESH' and not obj.data.materials:
        obj.data.materials.append(material)


def apply_wire_tint_shading(context):
    """
    Wire overlays only honor per-object color when the
    viewport color mode is 'Object' (or 'Random') -- if it
    is still on the default 'Material', flip the open 3D
    viewports to 'Object' so the collision tint shows.

    Only 'Material' is overridden: a deliberate 'Random'
    (distinct color per hull) or 'Object' choice is left
    untouched, so generating never clobbers the user's
    viewport color mode.
    """

    for area in context.screen.areas:

        if area.type != 'VIEW_3D':
            continue

        for space in area.spaces:

            if space.type != 'VIEW_3D':
                continue

            shading = space.shading

            if (
                shading.type == 'SOLID'
                and shading.color_type == 'MATERIAL'
            ):
                shading.color_type = 'OBJECT'

            elif (
                shading.type == 'WIREFRAME'
                and shading.wireframe_color_type == 'MATERIAL'
            ):
                shading.wireframe_color_type = 'OBJECT'
