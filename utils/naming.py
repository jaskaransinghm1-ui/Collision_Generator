import re


def strip_lod_suffix(name):
    """
    Remove _LOD0, _LOD1, _LOD2, etc.
    """

    return re.sub(r"_LOD\d+$", "", name)


def get_collision_prefix(collision_type):

    prefixes = {
        'BOX': 'UBX',
        'SPHERE': 'USP',
        'CAPSULE': 'UCP',
        'CONVEX': 'UCX',
        'MESH': 'UCX'
    }

    return prefixes.get(collision_type, 'UCX')


def get_collision_name(source_obj,
                       collision_type='BOX',
                       collision_index=1):

    base_name = strip_lod_suffix(source_obj.name)

    prefix = get_collision_prefix(collision_type)

    return f"{prefix}_{base_name}_{collision_index:02d}"
