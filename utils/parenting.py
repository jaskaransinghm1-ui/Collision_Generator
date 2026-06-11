def parent_collision(source_obj, collision_obj):

    collision_obj.parent = source_obj

    collision_obj.matrix_parent_inverse = (
        source_obj.matrix_world.inverted()
    )
    