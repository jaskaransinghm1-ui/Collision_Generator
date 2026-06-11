from .box_generator import generate_box_collision
from .sphere_generator import generate_sphere_collision
from .capsule_generator import generate_capsule_collision
from .convex_generator import generate_convex_collision
from .mesh_generator import generate_mesh_collision


GENERATORS = {
    'BOX': generate_box_collision,
    'SPHERE': generate_sphere_collision,
    'CAPSULE': generate_capsule_collision,
    'CONVEX': generate_convex_collision,
    'MESH': generate_mesh_collision,
}


def generate_collision(obj,
                       collision_type,
                       quality='MEDIUM',
                       offset=0.0,
                       decimate_ratio=1.0,
                       max_hulls=1):
    """
    Always returns a LIST of collision objects -- convex
    decomposition produces several hulls, everything else
    one object.
    """

    generator = GENERATORS.get(collision_type)

    if generator is None:
        raise ValueError(
            f"Unknown collision type: {collision_type}"
        )

    result = generator(
        obj,
        collision_type,
        quality=quality,
        offset=offset,
        decimate_ratio=decimate_ratio,
        max_hulls=max_hulls
    )

    if isinstance(result, list):
        return result

    return [result]
