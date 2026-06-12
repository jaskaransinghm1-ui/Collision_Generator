bl_info = {
    "name": "Collision Generator Pro",
    "author": "Kryzmara",
    "version": (0, 5, 4),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > Collision",
    "description": "Production collision workflow addon",
    "category": "Object",
}

from . import properties
from .operators import generate_collision
from .operators import manage_collisions
from .operators import suggest_type
from .panels import main_panel

modules = (
    properties,
    generate_collision,
    manage_collisions,
    suggest_type,
    main_panel,
)


def register():
    for module in modules:
        module.register()


def unregister():
    for module in reversed(modules):
        module.unregister()


if __name__ == "__main__":
    register()
    