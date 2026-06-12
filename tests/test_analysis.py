"""Regression test for the pure parts of utils/analysis.py.

Runs with plain Python -- no Blender. bpy/bmesh/mathutils
are stubbed (only touched inside the bpy-bound measurement
function, which is not under test); the decision logic
(_classify), footprint circularity and island counting are
pure math and are driven here with analytically-derived
ratios for known shapes.

Run:  py -3 tests/test_analysis.py
"""

import sys
import os
import types
import math
import importlib.util

bpy_stub = types.ModuleType("bpy")
bmesh_stub = types.ModuleType("bmesh")
bmesh_stub.types = types.SimpleNamespace(BMVert=type("BMVert", (), {}))
bmesh_stub.ops = types.SimpleNamespace()
mathutils_stub = types.ModuleType("mathutils")
mathutils_stub.Vector = type("Vector", (), {})
sys.modules["bpy"] = bpy_stub
sys.modules["bmesh"] = bmesh_stub
sys.modules["mathutils"] = mathutils_stub

PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "utils", "analysis.py",
)
spec = importlib.util.spec_from_file_location("analysis", PATH)
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


def dims(x, y, z):
    return types.SimpleNamespace(x=x, y=y, z=z)


failures = []


def check(name, got, want_type, want_hulls=None):
    ctype, hulls, reason = got
    ok = ctype == want_type and (
        want_hulls is None or hulls == want_hulls
    )
    status = "PASS" if ok else "FAIL"
    print(f"  [{status}] {name}: {ctype} hulls={hulls} -- {reason}")
    if not ok:
        failures.append(
            f"{name}: wanted {want_type}/{want_hulls}, "
            f"got {ctype}/{hulls}"
        )


# _classify(fill, dims, concavity, area_concavity,
#           circularity_xyz, islands)
print("=== _classify ===")

# THE original bug: chair. Tall, square footprint, hull
# fill ~0.74, but the hull is 4x the actual wood volume.
# Pre-v0.5.2 this suggested CAPSULE.
check(
    "chair (closed, single island)",
    analysis._classify(
        0.74, dims(0.45, 0.45, 1.0), 4.0, 2.2,
        (1.0, 1.0, 0.95), 1,
    ),
    'CONVEX', 5,
)

# Same chair kitbashed from 6 loose cuboids: a hull per
# part beats the concavity estimate.
check(
    "chair (6 loose parts)",
    analysis._classify(
        0.74, dims(0.45, 0.45, 1.0), 4.0, 2.2,
        (1.0, 1.0, 0.95), 6,
    ),
    'CONVEX', 6,
)

# Islands only RAISE the estimate: 2 parts but 4x hollow
# still decomposes by the curve (a part may be concave).
check(
    "2 parts but deeply hollow (curve wins)",
    analysis._classify(
        0.74, dims(0.45, 0.45, 1.0), 4.0, 2.2,
        (1.0, 1.0, 0.95), 2,
    ),
    'CONVEX', 5,
)

# Part count is capped at the 16-hull suggestion budget.
check(
    "20 loose parts (capped)",
    analysis._classify(
        0.5, dims(1.0, 1.0, 1.0), 5.0, 3.0,
        (1.0, 1.0, 1.0), 20,
    ),
    'CONVEX', 16,
)

# Open-mesh chair: no volume; the area proxy must catch it.
check(
    "chair (open mesh)",
    analysis._classify(
        0.74, dims(0.45, 0.45, 1.0), None, 2.2,
        (1.0, 1.0, 0.95), 1,
    ),
    'CONVEX', 4,
)

check(
    "cube / crate",
    analysis._classify(
        1.0, dims(1, 1, 1), 1.0, 1.0, (1.0, 1.0, 1.0), 1,
    ),
    'BOX',
)

# Standing cylinder: round looking down Z, rectangular
# from the sides.
check(
    "tall round pillar (Z capsule)",
    analysis._classify(
        0.785, dims(0.8, 0.8, 2.0), 1.0, 1.0,
        (1.0, 1.0, 0.785), 1,
    ),
    'CAPSULE',
)

# Lying log: longest axis X, round looking down X.
check(
    "lying log (X capsule)",
    analysis._classify(
        0.785, dims(2.0, 0.4, 0.4), 1.0, 1.0,
        (0.785, 1.0, 1.0), 1,
    ),
    'CAPSULE',
)

check(
    "uv sphere",
    analysis._classify(
        0.524, dims(1, 1, 1), 1.0, 1.0,
        (0.785, 0.785, 0.785), 1,
    ),
    'SPHERE',
)

# Square-section post at fill 0.85 read as capsule before
# v0.5.2 (band was just 0.55-0.95); circularity blocks it.
check(
    "tall SQUARE post, chamfered (fill 0.85)",
    analysis._classify(
        0.85, dims(0.3, 0.3, 2.0), 1.0, 1.0,
        (1.0, 1.0, 0.97), 1,
    ),
    'CONVEX', 1,
)

# Bookshelf: fills its bounds but is mostly air -- a box
# would seal the shelves; decompose instead.
check(
    "bookshelf (fill 0.95, hollow 6x)",
    analysis._classify(
        0.95, dims(0.8, 0.3, 2.0), 6.0, 3.0,
        (1.0, 1.0, 1.0), 1,
    ),
    'CONVEX', 6,
)

# Open-bottomed bottle prop: open mesh but the area proxy
# says nearly convex -> capsule still allowed.
check(
    "open bottle (tall, round, solid)",
    analysis._classify(
        0.65, dims(0.3, 0.3, 0.9), None, 1.05,
        (1.0, 1.0, 0.79), 1,
    ),
    'CAPSULE',
)

check(
    "ramp / staircase outline (wedge)",
    analysis._classify(
        0.5, dims(1.0, 2.0, 1.0), 1.05, 1.0,
        (1.0, 1.0, 1.0), 1,
    ),
    'CONVEX', 1,
)

check(
    "roundish rock",
    analysis._classify(
        0.55, dims(1.0, 1.1, 0.9), 1.1, 1.0,
        (0.80, 0.80, 0.80), 1,
    ),
    'SPHERE',
)

check(
    "table (fill 0.93, hollow 12x)",
    analysis._classify(
        0.93, dims(1.4, 0.8, 0.75), 12.0, 4.0,
        (1.0, 1.0, 1.0), 1,
    ),
    'CONVEX', 9,
)

print()
print("=== _footprint_circularity ===")


def check_circ(name, points, rect, want, tol=0.02):
    got = analysis._footprint_circularity(points, rect)
    ok = abs(got - want) <= tol
    status = "PASS" if ok else "FAIL"
    print(f"  [{status}] {name}: {got:.3f} (want ~{want:.3f})")
    if not ok:
        failures.append(
            f"circ {name}: got {got:.3f}, want {want:.3f}"
        )


square = [(0, 0), (1, 0), (1, 1), (0, 1)]
check_circ("square", square, 1.0, 1.0)

circle = [
    (math.cos(a), math.sin(a))
    for a in [i * 2 * math.pi / 64 for i in range(64)]
]
check_circ("circle (64-gon)", circle, 4.0, math.pi / 4, tol=0.01)

diamond = [(0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5)]
check_circ("diamond (45deg square)", diamond, 1.0, 0.5)

hexagon = [
    (math.cos(a), math.sin(a))
    for a in [i * 2 * math.pi / 6 for i in range(6)]
]
# bbox 2.0 x sqrt(3); area 3*sqrt(3)/2 -> ratio 0.75
check_circ("hexagon", hexagon, 2.0 * math.sqrt(3), 0.75)

check_circ("degenerate (2 points)", [(0, 0), (1, 1)], 1.0, 1.0)
check_circ(
    "collinear", [(0, 0), (0.5, 0.5), (1, 1)], 1.0, 1.0, tol=1.0
)

noisy_square = square + [(0.5, 0.5), (0.3, 0.7), (0.9, 0.1)]
check_circ("square + interior noise", noisy_square, 1.0, 1.0)

print()
print("=== _count_islands ===")


def fake_mesh(vert_count, faces):
    return types.SimpleNamespace(
        vertices=list(range(vert_count)),
        polygons=[
            types.SimpleNamespace(vertices=face)
            for face in faces
        ],
    )


def check_islands(name, mesh, want):
    got = analysis._count_islands(mesh)
    ok = got == want
    status = "PASS" if ok else "FAIL"
    print(f"  [{status}] {name}: {got} (want {want})")
    if not ok:
        failures.append(
            f"islands {name}: got {got}, want {want}"
        )


check_islands(
    "two disjoint triangles",
    fake_mesh(6, [(0, 1, 2), (3, 4, 5)]),
    2,
)
check_islands(
    "two triangles sharing a vert",
    fake_mesh(5, [(0, 1, 2), (2, 3, 4)]),
    1,
)
check_islands(
    "chain merging late (transitive union)",
    fake_mesh(9, [(0, 1, 2), (3, 4, 5), (6, 7, 8), (2, 5, 8)]),
    1,
)
check_islands(
    "loose verts don't count",
    fake_mesh(8, [(0, 1, 2), (3, 4, 5)]),
    2,
)
check_islands("no faces", fake_mesh(4, []), 0)

print()
if failures:
    print(f"{len(failures)} FAILURE(S):")
    for failure in failures:
        print(f"  - {failure}")
    sys.exit(1)
print("ALL PASS")
