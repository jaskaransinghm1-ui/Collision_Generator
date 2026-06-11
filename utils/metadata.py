from .naming import strip_lod_suffix


def tag_collision(collision_obj,
                  source_obj,
                  collision_type,
                  settings=None):
    """
    Identity tags drive duplicate detection and source
    lookup; the optional settings snapshot is what lets
    Regenerate reuse each object's own type/quality/hulls
    instead of whatever the panel currently says.
    """

    collision_obj["CGP_COLLISION"] = True
    collision_obj["CGP_SOURCE"] = strip_lod_suffix(source_obj.name)
    collision_obj["CGP_TYPE"] = collision_type

    if settings:
        collision_obj["CGP_QUALITY"] = settings['quality']
        collision_obj["CGP_MAX_HULLS"] = settings['max_hulls']
        collision_obj["CGP_OFFSET"] = settings['offset']
        collision_obj["CGP_DECIMATE_RATIO"] = settings['decimate_ratio']


def read_collision_settings(collision_obj):
    """
    The settings snapshot stamped at generation time.
    Values may be None on collisions created before
    v0.5.0 (callers fall back to the panel).
    """

    return {
        'type': collision_obj.get("CGP_TYPE"),
        'quality': collision_obj.get("CGP_QUALITY"),
        'max_hulls': collision_obj.get("CGP_MAX_HULLS"),
        'offset': collision_obj.get("CGP_OFFSET"),
        'decimate_ratio': collision_obj.get("CGP_DECIMATE_RATIO"),
    }
