from .naming import strip_lod_suffix


def tag_collision(collision_obj,
                  source_obj,
                  collision_type):

    collision_obj["CGP_COLLISION"] = True
    collision_obj["CGP_SOURCE"] = strip_lod_suffix(source_obj.name)
    collision_obj["CGP_TYPE"] = collision_type