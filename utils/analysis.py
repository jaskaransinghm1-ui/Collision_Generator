import bpy
import bmesh

from math import sqrt
from mathutils import Vector


# Geometric reference points for the fill ratio
# (hull volume / bbox volume):
#   box      = 1.0
#   cylinder = pi/4  ~ 0.785
#   capsule  ~ 0.7
#   sphere   = pi/6  ~ 0.524
#
# Footprint circularity (2D hull area of the XY projection
# / footprint rectangle):
#   square cross-section  = 1.0
#   octagonal             ~ 0.83
#   circular              = pi/4 ~ 0.785


# A primitive (sphere/capsule) is only an honest fit when
# the object is close to its own convex hull. Closed meshes
# measure hull/mesh VOLUME; open meshes have no volume, so
# mesh-area/hull-area stands in (recesses and folds add
# surface area that the hull doesn't have).
NEARLY_CONVEX_VOLUME = 1.25
NEARLY_CONVEX_AREA = 1.30

# Hollow enough that even a tight box would seal off most
# of the shape (shelving, furniture, rooms) — decompose
# instead of boxing.
HOLLOW = 3.0

# Footprint circularity at or below this reads as "round".
ROUND_FOOTPRINT = 0.88


def suggest_collision_settings(obj):
    """
    Pick the best-fitting collision type from shape
    analysis (pure geometry, no AI): bbox extents, hull
    volume/area, mesh volume/area, footprint circularity.
    Returns (collision_type, max_hulls_or_None, reason) or
    None when the object can't be analyzed.
    """

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    eval_mesh = eval_obj.to_mesh()

    try:

        if (
            len(eval_mesh.vertices) < 4
            or len(eval_mesh.polygons) == 0
        ):
            return None

        coords = [vertex.co.copy() for vertex in eval_mesh.vertices]

        mesh_area = sum(
            polygon.area for polygon in eval_mesh.polygons
        )

        islands = _count_islands(eval_mesh)

        # Mesh volume is only meaningful on closed meshes.
        bm = bmesh.new()
        bm.from_mesh(eval_mesh)

        is_open = any(
            len(edge.link_faces) != 2 for edge in bm.edges
        )

        mesh_volume = (
            abs(bm.calc_volume(signed=True))
            if not is_open else None
        )

        bm.free()

    finally:
        eval_obj.to_mesh_clear()

    mins = Vector(tuple(
        min(co[i] for co in coords) for i in range(3)
    ))
    maxs = Vector(tuple(
        max(co[i] for co in coords) for i in range(3)
    ))

    dims = maxs - mins
    bbox_volume = dims.x * dims.y * dims.z

    if bbox_volume <= 1e-12:
        return ('BOX', None, "nearly flat — box fits best")

    # Hull volume/area: calc_volume and the faces only sum
    # over hull faces, so leftover input verts don't
    # disturb them. hull['geom'] is read-only here (never
    # delete from the output lists — see CLAUDE.md).
    bm = bmesh.new()

    for co in coords:
        bm.verts.new(co)

    hull = bmesh.ops.convex_hull(bm, input=list(bm.verts))

    hull_volume = abs(bm.calc_volume(signed=True))
    hull_area = sum(face.calc_area() for face in bm.faces)

    hull_points = [
        (element.co.x, element.co.y, element.co.z)
        for element in hull['geom']
        if isinstance(element, bmesh.types.BMVert)
    ]

    bm.free()

    fill = hull_volume / bbox_volume

    concavity = (
        hull_volume / mesh_volume
        if mesh_volume and mesh_volume > 1e-12 else None
    )

    area_concavity = (
        mesh_area / hull_area if hull_area > 1e-12 else 1.0
    )

    # Hull-projection circularity per axis: index 0 =
    # looking down X (YZ plane), 1 = down Y, 2 = down Z.
    circularity = (
        _footprint_circularity(
            [(p[1], p[2]) for p in hull_points],
            dims.y * dims.z,
        ),
        _footprint_circularity(
            [(p[0], p[2]) for p in hull_points],
            dims.x * dims.z,
        ),
        _footprint_circularity(
            [(p[0], p[1]) for p in hull_points],
            dims.x * dims.y,
        ),
    )

    return _classify(
        fill, dims, concavity, area_concavity, circularity,
        islands
    )


def _classify(
        fill, dims, concavity, area_concavity, circularity,
        islands):
    """
    Decide the collision type from measured ratios. Pure
    math — no bpy — so the heuristics are testable outside
    Blender (tests/test_analysis.py). `circularity` is a
    3-tuple of hull-projection circularities indexed by
    axis; `islands` is the loose-part count. Returns
    (collision_type, max_hulls_or_None, reason).
    """

    if concavity is not None:
        hollowness = concavity
        nearly_convex = concavity <= NEARLY_CONVEX_VOLUME
    else:
        hollowness = area_concavity
        nearly_convex = area_concavity <= NEARLY_CONVEX_AREA

    # Box: the bbox itself is the collision, so interior
    # detail doesn't matter — unless the shape is mostly
    # air (shelving, furniture), where a box seals it shut.
    if fill >= 0.90 and hollowness < HOLLOW:
        return (
            'BOX', None,
            f"fills {fill:.0%} of its bounds — box"
        )

    # Sphere/capsule only when the object is actually close
    # to its hull — a chair shares a capsule's bbox
    # proportions but is mostly air, and must fall through
    # to convex.
    if nearly_convex:

        extents = sorted((dims.x, dims.y, dims.z))

        if (
            extents[2] / max(extents[0], 1e-9) < 1.35
            and 0.40 <= fill <= 0.62
            and max(circularity) <= ROUND_FOOTPRINT
        ):
            return (
                'SPHERE', None, "round and compact — sphere"
            )

        # Capsule runs along the LONGEST extent — the axis
        # the capsule generator will build along (ties
        # prefer Z, same key as the generator).
        sizes = (dims.x, dims.y, dims.z)
        axis = max(range(3), key=lambda i: (sizes[i], i))

        footprint = sorted(
            sizes[i] for i in range(3) if i != axis
        )

        if (
            footprint[1] / max(footprint[0], 1e-9) < 1.4
            and sizes[axis] > 1.5 * footprint[1]
            and 0.55 <= fill <= 0.95
            and circularity[axis] <= ROUND_FOOTPRINT
        ):
            reason = (
                "tall, round and solid — capsule"
                if axis == 2 else
                f"long and round along {'XYZ'[axis]} "
                f"— capsule"
            )
            return ('CAPSULE', None, reason)

        return (
            'CONVEX', 1,
            "already nearly convex — single hull"
        )

    # Concave: decompose. sqrt damping — concavity ratios
    # blow up fast on thin-membered shapes (a chair is
    # 4-6x) but the part count grows much slower. When the
    # mesh is built from loose parts, a hull per part beats
    # the ratio estimate (kitbashed props decompose exactly
    # along their parts).
    hulls = 2 + round(2.0 * sqrt(max(hollowness - 1.0, 0.0)))

    parts_based = islands >= 2 and islands > hulls

    if parts_based:
        hulls = islands

    hulls = int(min(16, max(2, hulls)))

    if parts_based:
        return (
            'CONVEX', hulls,
            f"{islands} loose parts — {hulls} hulls"
        )

    if concavity is not None:
        return (
            'CONVEX', hulls,
            f"hollow (hull {concavity:.1f}x the mesh "
            f"volume) — {hulls} hulls"
        )

    return (
        'CONVEX', hulls,
        f"open and concave (surface {area_concavity:.1f}x "
        f"its hull) — {hulls} hulls"
    )


def _count_islands(eval_mesh):
    """
    Number of connected face-islands (loose parts), via
    union-find over polygon corners. Wire edges and loose
    verts don't count — only geometry that can collide.
    """

    parent = list(range(len(eval_mesh.vertices)))

    def find(index):

        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]

        return index

    in_face = [False] * len(eval_mesh.vertices)

    for polygon in eval_mesh.polygons:

        corners = polygon.vertices

        root = find(corners[0])
        in_face[corners[0]] = True

        for vert_index in corners[1:]:

            in_face[vert_index] = True

            other = find(vert_index)

            if other != root:
                parent[other] = root

    return len({
        find(index)
        for index, used in enumerate(in_face) if used
    })


def _footprint_circularity(points, rect_area):
    """
    Area of the 2D convex hull of the XY-projected points
    over the footprint rectangle: 1.0 = square
    cross-section, pi/4 (~0.785) = circular. Separates
    pillars/bottles from posts/crates. Pure math (Andrew's
    monotone chain + shoelace), no bpy.
    """

    if rect_area <= 1e-12:
        return 1.0

    pts = sorted(set(points))

    if len(pts) < 3:
        return 1.0

    def cross(o, a, b):
        return (
            (a[0] - o[0]) * (b[1] - o[1])
            - (a[1] - o[1]) * (b[0] - o[0])
        )

    hull = []

    for sweep in (pts, list(reversed(pts))):

        start = len(hull)

        for p in sweep:

            while (
                len(hull) - start >= 2
                and cross(hull[-2], hull[-1], p) <= 0
            ):
                hull.pop()

            hull.append(p)

        # Last point of each chain is the first point of
        # the other.
        hull.pop()

    if len(hull) < 3:
        return 1.0

    area = 0.0

    for i in range(len(hull)):
        x1, y1 = hull[i]
        x2, y2 = hull[(i + 1) % len(hull)]
        area += x1 * y2 - x2 * y1

    return abs(area) / 2.0 / rect_area
