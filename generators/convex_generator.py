import os
import shutil
import subprocess
import tempfile

import bpy
import bmesh

from math import radians
from mathutils import Vector

from ..utils.naming import get_collision_name
from ..utils.geometry import (
    collision_object_from_bmesh,
    inflate_bmesh,
    local_offset_distance,
    reduce_to_hull,
)


# V-HACD v4 tuning per quality level (bin/TestVHACD.exe).
# error_percent maps to m_minimumVolumePercentErrorAllowed,
# the v4 successor of the HACD paper's concavity threshold
# (Mamou & Ghorbel, ICIP 2009: concavity <= epsilon, scaled
# by the bbox diagonal). find_best_plane searches for the
# optimal split plane instead of bisecting (slower, better).
VHACD_QUALITY_PARAMS = {
    'LOW': {
        'resolution': 50000,
        'error_percent': 5.0,
        'max_hull_verts': 32,
        'find_best_plane': False,
        'min_edge_length': 2,
    },
    'MEDIUM': {
        'resolution': 200000,
        'error_percent': 1.0,
        'max_hull_verts': 64,
        'find_best_plane': True,
        'min_edge_length': 2,
    },
    'HIGH': {
        'resolution': 800000,
        'error_percent': 0.5,
        'max_hull_verts': 64,
        'find_best_plane': True,
        'min_edge_length': 1,
    },
    'EXTREME': {
        'resolution': 4000000,
        'error_percent': 0.1,
        'max_hull_verts': 128,
        'find_best_plane': True,
        'min_edge_length': 1,
    },
}

# Single-hull simplification: weld input verts within this
# fraction of the local bbox diagonal BEFORE hulling.
# (Dissolving the hull AFTERWARDS deformed it -- the v0.2.0
# "barely covers the object" bug. A hull of welded input
# always wraps the object; never reshape the hull itself.)
QUALITY_WELD_FRACTIONS = {
    'LOW': 0.04,
    'MEDIUM': 0.02,
    'HIGH': 0.01,
    'EXTREME': 0.0,
}


def generate_convex_collision(
        obj,
        collision_type='CONVEX',
        quality='MEDIUM',
        offset=0.0,
        decimate_ratio=1.0,
        max_hulls=1):

    if max_hulls > 1:

        hulls = _vhacd_decompose(obj, quality, max_hulls)

        if hulls:
            return [
                _hull_object(
                    obj,
                    collision_type,
                    points,
                    faces,
                    index,
                    offset
                )
                for index, (points, faces)
                in enumerate(hulls, start=1)
            ]

        print(
            "CGP: V-HACD unavailable or failed -- "
            "falling back to a single convex hull"
        )

    return [_single_hull(obj, collision_type, quality, offset)]


def _single_hull(obj, collision_type, quality, offset):

    # Evaluated mesh so modifiers are included.
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    eval_mesh = eval_obj.to_mesh()

    bm = bmesh.new()

    for vertex in eval_mesh.vertices:
        bm.verts.new(vertex.co)

    eval_obj.to_mesh_clear()

    weld_fraction = QUALITY_WELD_FRACTIONS.get(quality, 0.0)

    if weld_fraction > 0:

        diagonal = (
            Vector(obj.bound_box[6]) - Vector(obj.bound_box[0])
        ).length

        if diagonal > 0:
            bmesh.ops.remove_doubles(
                bm,
                verts=bm.verts,
                dist=weld_fraction * diagonal
            )

    hull = bmesh.ops.convex_hull(
        bm,
        input=list(bm.verts)
    )

    reduce_to_hull(bm, hull)

    # Merge coplanar facets only -- tiny fixed angle,
    # never reshapes the hull.
    bmesh.ops.dissolve_limit(
        bm,
        angle_limit=radians(1.0),
        verts=bm.verts,
        edges=bm.edges
    )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    inflate_bmesh(bm, local_offset_distance(obj, offset))

    return collision_object_from_bmesh(
        get_collision_name(obj, collision_type),
        bm,
        obj.matrix_world
    )


def _hull_object(obj, collision_type, points, faces, index, offset):

    bm = bmesh.new()

    bm_verts = [bm.verts.new(point) for point in points]

    for face in faces:
        try:
            bm.faces.new([bm_verts[i] for i in face])
        except ValueError:
            continue  # degenerate/duplicate face in V-HACD output

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    inflate_bmesh(bm, local_offset_distance(obj, offset))

    return collision_object_from_bmesh(
        get_collision_name(obj, collision_type, index),
        bm,
        obj.matrix_world
    )


def _vhacd_executable():

    addon_root = os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))
    )

    path = os.path.join(addon_root, "bin", "TestVHACD.exe")

    return path if os.path.isfile(path) else None


def _write_input_obj(path, eval_mesh):

    eval_mesh.calc_loop_triangles()

    with open(path, 'w', encoding='ascii') as fp:

        for vertex in eval_mesh.vertices:
            co = vertex.co
            fp.write(f"v {co.x:.9f} {co.y:.9f} {co.z:.9f}\n")

        for triangle in eval_mesh.loop_triangles:
            a, b, c = triangle.vertices
            fp.write(f"f {a + 1} {b + 1} {c + 1}\n")

    return len(eval_mesh.loop_triangles)


def _vhacd_decompose(obj, quality, max_hulls):
    """
    Run the bundled V-HACD v4 executable on the evaluated
    mesh (local space) and return [(points, faces), ...]
    per hull, or None on any failure (caller falls back).
    TestVHACD always writes decomp.obj into its cwd.
    """

    executable = _vhacd_executable()

    if executable is None:
        return None

    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    eval_mesh = eval_obj.to_mesh()

    workdir = tempfile.mkdtemp(prefix="cgp_vhacd_")

    try:

        input_path = os.path.join(workdir, "input.obj")

        triangle_count = _write_input_obj(input_path, eval_mesh)

        eval_obj.to_mesh_clear()

        if triangle_count == 0:
            return None

        params = VHACD_QUALITY_PARAMS.get(
            quality,
            VHACD_QUALITY_PARAMS['MEDIUM']
        )

        command = [
            executable,
            "input.obj",
            "-h", str(max_hulls),
            "-r", str(params['resolution']),
            "-e", str(params['error_percent']),
            "-v", str(params['max_hull_verts']),
            "-p", "true" if params['find_best_plane'] else "false",
            "-l", str(params['min_edge_length']),
            "-a", "false",
            "-g", "false",
        ]

        result = subprocess.run(
            command,
            cwd=workdir,
            capture_output=True,
            text=True,
            timeout=600,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        )

        decomp_path = os.path.join(workdir, "decomp.obj")

        if result.returncode != 0 or not os.path.isfile(decomp_path):
            print(
                f"CGP: V-HACD failed (exit {result.returncode}):\n"
                f"{(result.stdout or '')[-500:]}"
            )
            return None

        return _parse_decomp_obj(decomp_path)

    except (OSError, subprocess.TimeoutExpired, ValueError) as error:
        print(f"CGP: V-HACD run failed: {error}")
        return None

    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _parse_decomp_obj(path):
    """
    decomp.obj layout (see TestVHACD.cpp): one `o <name>`
    per hull, verts global, faces 1-based into the global
    vert list. Returns [(points, faces), ...] with faces
    remapped per hull.
    """

    all_verts = []
    hulls = []
    current_faces = None

    with open(path, 'r', encoding='ascii', errors='ignore') as fp:

        for line in fp:

            parts = line.split()

            if not parts:
                continue

            if parts[0] == 'o':
                current_faces = []
                hulls.append(current_faces)

            elif parts[0] == 'v':
                all_verts.append((
                    float(parts[1]),
                    float(parts[2]),
                    float(parts[3]),
                ))

            elif parts[0] == 'f':

                indices = [
                    int(token.split('/')[0]) - 1
                    for token in parts[1:]
                ]

                if current_faces is None:
                    current_faces = []
                    hulls.append(current_faces)

                current_faces.append(indices)

    results = []

    for faces in hulls:

        if not faces:
            continue

        used = sorted({
            index for face in faces for index in face
        })

        remap = {
            global_index: local_index
            for local_index, global_index in enumerate(used)
        }

        points = [all_verts[i] for i in used]

        local_faces = [
            [remap[i] for i in face] for face in faces
        ]

        results.append((points, local_faces))

    return results
