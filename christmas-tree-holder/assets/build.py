"""Build, verify, and package the two-half Christmas tree holder in millimeters."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import zipfile

import manifold3d as md
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "modular-shelf-bracket/assets/scripts"))
import a1mini
import ams_export as ams
from bambu import native_save
from bracket import mesh

# Nominal geometry parameters (all in millimeters).
HEIGHT = 100.0
OUTER_RADIUS = 23.0
INNER_RADIUS = 20.0
STEM_RADIUS = 10.0
FLOOR_HEIGHT = 4.0

REVOLVE_SEGMENTS = 256
OUTER_CHAMFER_BOTTOM = 0.5
TOP_OUTER_FILLET = 1.0
TOP_INNER_BEVEL = 1.0
STEM_CHAMFER_BOTTOM = 0.5
STEM_CHAMFER_TOP = 0.45
STEM_CHAMFER_TOP_R = 10.45  # Unscaled; leaves 0.05 mm margin inside X_IN = 10.50.
SEAM_CHAMFER_BOTTOM = 0.5

BOSS_X_INNER = 10.5
SCREW_X = 16.0
SCREW_Z_LOW = 12.0
SCREW_Z_HIGH = 88.0
LOWER_BOSS_TOP = 21.0
UPPER_BOSS_KNEE = 80.5
UPPER_RAMP_SUM = BOSS_X_INNER + UPPER_BOSS_KNEE  # |x| + z = 91.0 (45 deg ramp).
BOSS_TOP_BEVEL = 1.0

# Y-axis screw stack-up (Müller 4.0 x 16 mm countersunk wood screws).
TEARDROP_SEGMENTS = 64
ACCESS_RADIUS = 4.3
ACCESS_BRIDGE_HALF = 0.5
CLEARANCE_RADIUS = 2.2
CLEARANCE_BRIDGE_HALF = 0.4
PILOT_RADIUS = 1.7
PILOT_BRIDGE_HALF = 0.4
CSINK_START_Y = -7.1
CSINK_END_Y = -5.0
LEADIN_END_Y = 0.5
PILOT_END_Y = 10.8

# Seam registration lugs (Half B -> -Y) and pockets (Half A).
LUG_Z_POSITIONS = (4.5, 95.5)
LUG_WIDTH = 4.80
LUG_HEIGHT = 4.40
LUG_DEPTH = 1.40
LUG_SIDE_DRAFT_DEG = 30.0
LUG_NORMAL_CLEARANCE = 0.25
POCKET_DEPTH = 1.80

# Bambu Lab A1 mini single-plate packaging settings.
STEM = "christmas-tree-holder"
FILAMENT_COLOR = "#2E6F40"  # Pine green PLA
BED_TYPE = "Textured PEI Plate"
PROCESS_OVERRIDES = {
    "layer_height": "0.2",
    "initial_layer_print_height": "0.2",
    "wall_loops": "4",
    "top_shell_layers": "5",
    "bottom_shell_layers": "5",
    "sparse_infill_density": "20%",
    "sparse_infill_pattern": "gyroid",
    "skeleton_infill_density": "20%",
    "skin_infill_density": "20%",
    "enable_support": "0",
    "enable_prime_tower": "0",
    "brim_type": "outer_only",
    "brim_width": "5",
}
PROCESS_KEYS = frozenset(PROCESS_OVERRIDES)
FORBIDDEN_PROCESS_KEYS = frozenset({
    "support_type",
    "support_threshold_angle",
    "support_top_z_distance",
    "support_bottom_z_distance",
    "support_interface_top_layers",
    "flush_into_support",
})

ROT_Z90 = np.array([
    [0.0, -1.0, 0.0, 0.0],
    [1.0,  0.0, 0.0, 0.0],
    [0.0,  0.0, 1.0, 0.0],
    [0.0,  0.0, 0.0, 1.0],
], dtype=float)
HALF_A_CENTER = (68.0, 90.0)
HALF_B_CENTER = (112.0, 90.0)


def arc(cx: float, cy: float, radius: float, start_deg: float, end_deg: float, count: int):
    return [
        (cx + radius * math.cos(t), cy + radius * math.sin(t))
        for t in np.linspace(math.radians(start_deg), math.radians(end_deg), count + 1)
    ]


def loft_y(sections: list[tuple[float, list[tuple[float, float]]]]) -> md.Manifold:
    """Loft matching CCW (x, z) profiles in order of increasing y."""
    ys = [y for y, _ in sections]
    if any(ys[i + 1] <= ys[i] for i in range(len(ys) - 1)):
        raise ValueError("Sections must have strictly increasing y")
    n = len(sections[0][1])
    vertices = [(x, y, z) for y, profile in sections for x, z in profile]
    # In (x, z), CCW has right-hand normal x cross z = -Y (outward at y_min).
    faces = md.triangulate([np.array(sections[0][1])]).tolist()
    for k in range(len(sections) - 1):
        base0 = k * n
        base1 = (k + 1) * n
        for i in range(n):
            a = base0 + i
            b = base0 + (i + 1) % n
            a2 = base1 + i
            b2 = base1 + (i + 1) % n
            faces.extend([(a, a2, b2), (a, b2, b)])
    end_offset = len(vertices) - n
    end_tris = md.triangulate([np.array(sections[-1][1])])[:, ::-1] + end_offset
    faces.extend(end_tris.tolist())
    solid = mesh(vertices, faces)
    if solid.volume() <= 0:
        raise ValueError(f"Non-positive loft volume: {solid.volume()}")
    return solid


def teardrop_profile(radius: float, bridge_half: float, n: int = TEARDROP_SEGMENTS):
    """CCW (x, z) teardrop: 270 deg circumscribed arc + 45 deg roof + flat bridge."""
    r_c = radius / math.cos(math.pi / n)
    arc_steps = (3 * n) // 4  # 48 segments for n=64 (exact 5.625 deg steps).
    pts = arc(0.0, 0.0, r_c, 135.0, 405.0, arc_steps)
    z_top = r_c * math.sqrt(2.0) - bridge_half
    pts.append((bridge_half, z_top))
    pts.append((-bridge_half, z_top))
    return pts


def rect_profile(half_w: float, half_h: float):
    """CCW rectangle in (x, z) centered at (0, 0)."""
    return [
        (-half_w, -half_h),
        (half_w, -half_h),
        (half_w, half_h),
        (-half_w, half_h),
    ]


def extrude_xz_along_y(profile_xz: list[tuple[float, float]], y_min: float, y_max: float) -> md.Manifold:
    return loft_y([(y_min, profile_xz), (y_max, profile_xz)])


def build_base_body() -> md.Manifold:
    """Build the unsplit cup + internal screw bosses + bottom seam chamfer."""
    scale_rev = 1.0 / math.cos(math.pi / REVOLVE_SEGMENTS)
    r_i = INNER_RADIUS * scale_rev
    r_s = STEM_RADIUS * scale_rev

    # Outer revolved solid (exact bottom 0.5 mm chamfer and top 1.0 mm quarter-round).
    outer_profile = [
        (0.0, 0.0),
        (OUTER_RADIUS - OUTER_CHAMFER_BOTTOM, 0.0),
        (OUTER_RADIUS, OUTER_CHAMFER_BOTTOM),
        *arc(
            OUTER_RADIUS - TOP_OUTER_FILLET,
            HEIGHT - TOP_OUTER_FILLET,
            TOP_OUTER_FILLET,
            0.0,
            90.0,
            12,
        ),
        (0.0, HEIGHT),
    ]
    outer = md.CrossSection([outer_profile]).revolve(REVOLVE_SEGMENTS)

    # Revolved interior void (stem bore + floor step + Ø40 cavity + top inner bevel).
    inner_void_profile = [
        (0.0, -1.0),
        (r_s + STEM_CHAMFER_BOTTOM + 1.0, -1.0),
        (r_s + STEM_CHAMFER_BOTTOM, 0.0),
        (r_s, STEM_CHAMFER_BOTTOM),
        (r_s, FLOOR_HEIGHT - STEM_CHAMFER_TOP),
        (STEM_CHAMFER_TOP_R, FLOOR_HEIGHT),
        (r_i, FLOOR_HEIGHT),
        (r_i, HEIGHT - TOP_INNER_BEVEL),
        (r_i + TOP_INNER_BEVEL, HEIGHT),
        (r_i + TOP_INNER_BEVEL + 1.0, HEIGHT + 1.0),
        (0.0, HEIGHT + 1.0),
    ]
    inner_void = md.CrossSection([inner_void_profile]).revolve(REVOLVE_SEGMENTS)

    # Boss slabs in (x, z) extruded across Y (trimmed out of inner_void so outer shell is seamless).
    lower_pos_xz = [
        (BOSS_X_INNER, -2.0),
        (25.0, -2.0),
        (25.0, LOWER_BOSS_TOP),
        (BOSS_X_INNER + BOSS_TOP_BEVEL, LOWER_BOSS_TOP),
        (BOSS_X_INNER, LOWER_BOSS_TOP - BOSS_TOP_BEVEL),
    ]
    # Extend 45 deg ramp to x = 21.0 (z = 70.0) so it cleanly intersects r_i = 20.0015.
    upper_pos_xz = [
        (BOSS_X_INNER, UPPER_BOSS_KNEE),
        (21.0, UPPER_RAMP_SUM - 21.0),
        (25.0, UPPER_RAMP_SUM - 21.0),
        (25.0, HEIGHT + 1.0),
        (BOSS_X_INNER + BOSS_TOP_BEVEL + 1.0, HEIGHT + 1.0),
        (BOSS_X_INNER + BOSS_TOP_BEVEL, HEIGHT),
        (BOSS_X_INNER, HEIGHT - BOSS_TOP_BEVEL),
    ]
    lower_pos = extrude_xz_along_y(lower_pos_xz, -25.0, 25.0)
    upper_pos = extrude_xz_along_y(upper_pos_xz, -25.0, 25.0)
    boss_slabs = lower_pos + lower_pos.mirror((1, 0, 0)) + upper_pos + upper_pos.mirror((1, 0, 0))

    body = outer - (inner_void - boss_slabs)

    # Bottom 0.5 mm x 45 deg mating seam chamfer (|y| + z <= 0.5) along y = 0, z = 0.
    seam_chamfer_yz = [
        (-SEAM_CHAMFER_BOTTOM, -1.0),
        (SEAM_CHAMFER_BOTTOM, -1.0),
        (SEAM_CHAMFER_BOTTOM, 0.0),
        (0.0, SEAM_CHAMFER_BOTTOM),
        (-SEAM_CHAMFER_BOTTOM, 0.0),
    ]
    # Extrude in Z then rotate so (y, z) profile spans x in [-25, +25].
    seam_chamfer = (
        md.CrossSection([seam_chamfer_yz])
        .extrude(50.0)
        .rotate((90.0, 0.0, 90.0))
        .translate((-25.0, 0.0, 0.0))
    )
    # Verify seam chamfer sits in x in [-25, 25], y in [-0.5, 0.5], z in [-1, 0.5].
    bb = seam_chamfer.bounding_box()
    assert np.allclose(bb, (-25.0, -0.5, -1.0, 25.0, 0.5, 0.5), atol=1e-6), bb
    return body - seam_chamfer


def screw_cut_half_a(x_center: float, z_center: float) -> md.Manifold:
    sections = [
        (-25.0, teardrop_profile(ACCESS_RADIUS, ACCESS_BRIDGE_HALF)),
        (CSINK_START_Y, teardrop_profile(ACCESS_RADIUS, ACCESS_BRIDGE_HALF)),
        (CSINK_END_Y, teardrop_profile(CLEARANCE_RADIUS, CLEARANCE_BRIDGE_HALF)),
        (0.5, teardrop_profile(CLEARANCE_RADIUS, CLEARANCE_BRIDGE_HALF)),
    ]
    return loft_y(sections).translate((x_center, 0.0, z_center))


def screw_cut_half_b(x_center: float, z_center: float) -> md.Manifold:
    sections = [
        (-0.5, teardrop_profile(CLEARANCE_RADIUS, CLEARANCE_BRIDGE_HALF)),
        (0.0, teardrop_profile(CLEARANCE_RADIUS, CLEARANCE_BRIDGE_HALF)),
        (LEADIN_END_Y, teardrop_profile(PILOT_RADIUS, PILOT_BRIDGE_HALF)),
        (PILOT_END_Y, teardrop_profile(PILOT_RADIUS, PILOT_BRIDGE_HALF)),
    ]
    return loft_y(sections).translate((x_center, 0.0, z_center))


def registration_lug(x_center: float, z_center: float) -> md.Manifold:
    tan_side = math.tan(math.radians(LUG_SIDE_DRAFT_DEG))
    w0 = LUG_WIDTH / 2.0
    h0 = LUG_HEIGHT / 2.0
    w_tip = w0 - LUG_DEPTH * tan_side
    h_tip = h0 - LUG_DEPTH
    sections = [
        (-LUG_DEPTH, rect_profile(w_tip, h_tip)),
        (0.0, rect_profile(w0, h0)),
        (0.5, rect_profile(w0, h0)),
    ]
    return loft_y(sections).translate((x_center, 0.0, z_center))


def registration_pocket(x_center: float, z_center: float) -> md.Manifold:
    tan_side = math.tan(math.radians(LUG_SIDE_DRAFT_DEG))
    cos_side = math.cos(math.radians(LUG_SIDE_DRAFT_DEG))
    w0 = LUG_WIDTH / 2.0 + LUG_NORMAL_CLEARANCE / cos_side
    h0 = LUG_HEIGHT / 2.0 + LUG_NORMAL_CLEARANCE * math.sqrt(2.0)
    w_back = w0 - POCKET_DEPTH * tan_side
    h_back = h0 - POCKET_DEPTH
    sections = [
        (-POCKET_DEPTH, rect_profile(w_back, h_back)),
        (0.0, rect_profile(w0, h0)),
        (0.5, rect_profile(w0, h0)),
    ]
    return loft_y(sections).translate((x_center, 0.0, z_center))


def build_halves() -> tuple[md.Manifold, md.Manifold]:
    body = build_base_body()
    clip_a = md.Manifold.cube((60.0, 30.0, 120.0)).translate((-30.0, -30.0, -10.0))
    clip_b = md.Manifold.cube((60.0, 30.0, 120.0)).translate((-30.0, 0.0, -10.0))

    half_a = body ^ clip_a
    half_b = body ^ clip_b

    for x_b in (-SCREW_X, SCREW_X):
        for z_c in (SCREW_Z_LOW, SCREW_Z_HIGH):
            half_a -= screw_cut_half_a(x_b, z_c)
            half_b -= screw_cut_half_b(x_b, z_c)

    for x_b in (-SCREW_X, SCREW_X):
        for z_l in LUG_Z_POSITIONS:
            half_a -= registration_pocket(x_b, z_l)
            half_b += registration_lug(x_b, z_l)

    return half_a, half_b


def ray_hits_sorted(solid: md.Manifold, p0, p1, axis: int) -> list[float]:
    hits = solid.ray_cast(p0, p1)
    return sorted(float(h.position[axis]) for h in hits)


def verify_overhangs(name: str, v: np.ndarray, f: np.ndarray) -> dict:
    """Check every downward-facing triangle is <= 46 deg or inside teardrop crown bridges."""
    tri = v[f]
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    norms = np.linalg.norm(cross, axis=1)
    normals = cross / norms[:, None]
    centroids = tri.mean(axis=1)
    max_z = tri[:, :, 2].max(axis=1)

    down = (max_z > 0.05) & (normals[:, 2] < -1e-3)
    steep_mask = down & (-normals[:, 2] > 0.72)  # > ~46.05 deg from vertical

    bridge_count = 0
    bad_faces = []
    for idx in np.flatnonzero(steep_mask):
        cx, cy, cz = centroids[idx]
        nz = normals[idx, 2]
        xs = tri[idx, :, 0]
        zs = tri[idx, :, 2]
        in_bridge_x = bool(np.all(np.minimum(np.abs(xs - SCREW_X), np.abs(xs + SCREW_X)) <= 0.55))
        # Teardrop crowns sit strictly above the screw axes at z = 12 and z = 88.
        in_bridge_z = any(
            bool(np.all((zs > zc + 1.5) & (zs <= zc + 6.0)))
            for zc in (SCREW_Z_LOW, SCREW_Z_HIGH)
        )
        if in_bridge_x and in_bridge_z:
            bridge_count += 1
        else:
            bad_faces.append((int(idx), (float(cx), float(cy), float(cz)), float(nz)))

    if bad_faces:
        raise AssertionError(f"{name}: {len(bad_faces)} unsupported overhang faces, first 5: {bad_faces[:5]}")

    non_bridge_down = down & ~steep_mask
    max_non_bridge_deg = (
        float(math.degrees(math.asin(min(1.0, float((-normals[non_bridge_down, 2]).max())))))
        if np.any(non_bridge_down)
        else 0.0
    )
    return {
        "downward_faces": int(np.count_nonzero(down)),
        "bridge_crown_faces": bridge_count,
        "max_non_bridge_overhang_deg": round(max_non_bridge_deg, 2),
    }


def make_screw_access_gauge(x_center: float, z_center: float) -> md.Manifold:
    """Continuous Ø8.2 access cylinder + 90 deg head cone from (y=-6.90, r=4.10) + Ø4.0 shank."""
    # Revolve in (r, z_local) then rotate -90 deg around X so +z_local maps to +y.
    # Let's check: rotate((-90, 0, 0)) maps (x, y, z) -> (x, z, -y).
    # For a solid symmetric in (x, y_local), z_local maps directly to +Y!
    profile = [
        (0.0, -30.0),
        (4.10, -30.0),
        (4.10, -6.90),
        (2.00, -4.80),
        (2.00, 0.0),
        (0.0, 0.0),
    ]
    gauge = md.CrossSection([profile]).revolve(128).rotate((-90.0, 0.0, 0.0))
    return gauge.translate((x_center, 0.0, z_center))


def make_y_cylinder(radius: float, y_start: float, y_end: float, x_center: float, z_center: float) -> md.Manifold:
    length = y_end - y_start
    cyl = md.Manifold.cylinder(length, radius, radius, 128).rotate((-90.0, 0.0, 0.0))
    return cyl.translate((x_center, y_start, z_center))


def verify_geometry(stl_a: Path, stl_b: Path) -> dict:
    """Run all Section 6 (#1-#5) geometry, ray-cast, boolean gauge, and overhang checks."""
    va, fa = ams.read_stl(stl_a)
    vb, fb = ams.read_stl(stl_b)
    half_a = mesh(va, fa)
    half_b = mesh(vb, fb)

    # #1 Single-shell check (watertight + winding already enforced by write_binary_stl).
    assert len(half_a.decompose()) == 1, f"Half A has {len(half_a.decompose())} shells"
    assert len(half_b.decompose()) == 1, f"Half B has {len(half_b.decompose())} shells"

    # #2 Bounding boxes.
    bb_a = half_a.bounding_box()
    bb_b = half_b.bounding_box()
    assert np.allclose(bb_a, (-23.0, -23.0, 0.0, 23.0, 0.0, 100.0), atol=1e-3), bb_a
    assert np.allclose(bb_b, (-23.0, -1.4, 0.0, 23.0, 23.0, 100.0), atol=1e-3), bb_b

    # #3 Ray-cast dimensional checks.
    # Mid-cavity (z = 50): X-axis (just inside each half to avoid grazing y = 0 seam) and Y-axis.
    for solid, y_probe in ((half_a, -0.01), (half_b, 0.01)):
        xs = ray_hits_sorted(solid, (-30.0, y_probe, 50.0), (30.0, y_probe, 50.0), 0)
        assert np.allclose(xs, [-23.0, -20.0, 20.0, 23.0], atol=0.01), (y_probe, xs)
    ys_mid = sorted(
        ray_hits_sorted(half_a, (0.0, -30.0, 50.0), (0.0, 30.0, 50.0), 1)
        + ray_hits_sorted(half_b, (0.0, -30.0, 50.0), (0.0, 30.0, 50.0), 1)
    )
    assert np.allclose(ys_mid, [-23.0, -20.0, 20.0, 23.0], atol=0.01), ys_mid

    # Bottom floor (z = 2.0 on Half B & Y-axis; z = 1.5 on Half A below lower pocket z = 1.95).
    for solid, y_probe, z_probe in (
        (half_a, -0.01, 1.5),
        (half_b, 0.01, 1.5),
        (half_b, 0.01, 2.0),
    ):
        xs = ray_hits_sorted(solid, (-30.0, y_probe, z_probe), (30.0, y_probe, z_probe), 0)
        assert np.allclose(xs, [-23.0, -10.0, 10.0, 23.0], atol=0.01), (y_probe, z_probe, xs)
    xs_a2 = ray_hits_sorted(half_a, (-30.0, -0.01, 2.0), (30.0, -0.01, 2.0), 0)
    assert len(xs_a2) == 8 and np.allclose([xs_a2[0], xs_a2[3], xs_a2[4], xs_a2[7]], [-23.0, -10.0, 10.0, 23.0], atol=0.01), xs_a2
    ys_bot = sorted(
        ray_hits_sorted(half_a, (0.0, -30.0, 2.0), (0.0, 30.0, 2.0), 1)
        + ray_hits_sorted(half_b, (0.0, -30.0, 2.0), (0.0, 30.0, 2.0), 1)
    )
    assert np.allclose(ys_bot, [-23.0, -10.0, 10.0, 23.0], atol=0.01), ys_bot

    # Vertical bottom annular floor probes (Plan Review Nit #1): (0, +-15) and (+-8, +-12).
    for px, py in ((0.0, -15.0), (0.0, 15.0), (-8.0, -12.0), (8.0, -12.0), (-8.0, 12.0), (8.0, 12.0)):
        solid = half_a if py < 0 else half_b
        zs = ray_hits_sorted(solid, (px, py, 10.0), (px, py, -1.0), 2)
        assert np.allclose(zs, [0.0, 4.0], atol=1e-3), ((px, py), zs)

    # Bottom seam chamfer (z = 0.25, x = +-15).
    for px in (-15.0, 15.0):
        ya = ray_hits_sorted(half_a, (px, -30.0, 0.25), (px, 5.0, 0.25), 1)
        yb = ray_hits_sorted(half_b, (px, -5.0, 0.25), (px, 30.0, 0.25), 1)
        assert np.isclose(ya[-1], -0.25, atol=0.01), (px, ya)
        assert np.isclose(yb[0], 0.25, atol=0.01), (px, yb)

    # Opposing boss clear span (z = 12, 88, y = +-2).
    for zc in (SCREW_Z_LOW, SCREW_Z_HIGH):
        for solid, py in ((half_a, -2.0), (half_b, 2.0)):
            xs = ray_hits_sorted(solid, (-15.0, py, zc), (15.0, py, zc), 0)
            # Filter hits inside the cavity (the two innermost faces around x = 0).
            neg = max(x for x in xs if x < 0)
            pos = min(x for x in xs if x > 0)
            assert np.allclose([neg, pos], [-10.50, 10.50], atol=0.01), ((zc, py), xs)

    # Upper boss 45 deg ramp (z = 73, 76, 79, y = +2).
    for zr, expected_x in ((73.0, 18.0), (76.0, 15.0), (79.0, 12.0)):
        xs = ray_hits_sorted(half_b, (-24.0, 2.0, zr), (24.0, 2.0, zr), 0)
        assert np.allclose(xs[1:3], [-expected_x, expected_x], atol=0.02), (zr, xs)

    # All 4 screw axes (+-16, 12/88).
    axis_backing_expected = math.sqrt(OUTER_RADIUS**2 - SCREW_X**2) - PILOT_END_Y
    edge_x = SCREW_X + PILOT_RADIUS
    edge_backing_expected = math.sqrt(OUTER_RADIUS**2 - edge_x**2) - PILOT_END_Y
    for xb in (-SCREW_X, SCREW_X):
        for zc in (SCREW_Z_LOW, SCREW_Z_HIGH):
            # Half A: unobstructed along axis y = -25..0.
            hits_a = ray_hits_sorted(half_a, (xb, -25.0, zc), (xb, 0.5, zc), 1)
            assert len(hits_a) == 0, ((xb, zc), hits_a)
            # Ray at r = 3.2 below axis (z = zc - 3.2) hits 90 deg countersink at y = -6.0 +- 0.05.
            csink_hits = ray_hits_sorted(half_a, (xb, -25.0, zc - 3.2), (xb, 0.5, zc - 3.2), 1)
            assert any(abs(y - (-6.0)) <= 0.05 for y in csink_hits), ((xb, zc), csink_hits)

            # Half B: axis ray hits pilot blind end y = +10.80 and outer shell y = +16.52.
            hits_b = ray_hits_sorted(half_b, (xb, -2.0, zc), (xb, 25.0, zc), 1)
            assert np.allclose(hits_b, [PILOT_END_Y, math.sqrt(OUTER_RADIUS**2 - SCREW_X**2)], atol=0.02), (
                (xb, zc),
                hits_b,
            )
            # Outer-edge ray at x = +-17.7 hits pilot end +10.80 and outer shell +14.69.
            # Probe at r = 1.69 (0.01 mm inside pilot cylinder wall so ray passes down the bore).
            x_edge_probe = xb + (1.69 if xb > 0 else -1.69)
            hits_edge = ray_hits_sorted(half_b, (x_edge_probe, -2.0, zc), (x_edge_probe, 25.0, zc), 1)
            assert np.allclose(
                hits_edge,
                [PILOT_END_Y, math.sqrt(OUTER_RADIUS**2 - x_edge_probe**2)],
                atol=0.02,
            ), ((x_edge_probe, zc), hits_edge)

    # #4 Solid boolean gauge & clearance checks.
    assembled_overlap = float((half_a ^ half_b).volume())
    assert assembled_overlap < 1e-4, f"Assembled overlap: {assembled_overlap}"

    # Isolated lug solid (Half B clipped at y <= -1e-4 to exclude coplanar seam shells) vs Half A.
    neg_y_box = md.Manifold.cube((60.0, 20.0, 120.0)).translate((-30.0, -20.0 - 1e-4, -10.0))
    lugs_only = half_b ^ neg_y_box
    assert len(lugs_only.decompose()) == 4, f"Expected 4 isolated lugs, got {len(lugs_only.decompose())}"
    assert lugs_only.volume() > 50.0, f"Unexpected lugs volume: {lugs_only.volume()}"

    lug_clear_shifts = [
        (0.28, 0.0, 0.0),
        (-0.28, 0.0, 0.0),
        (0.0, 0.0, 0.35),
        (0.0, 0.0, -0.35),
        (0.0, -0.35, 0.0),
    ]
    lug_clear_max = 0.0
    for shift in lug_clear_shifts:
        ov = float((lugs_only.translate(shift) ^ half_a).volume())
        lug_clear_max = max(lug_clear_max, ov)
        assert ov < 1e-4, f"Lug clearance failed at shift {shift}: {ov} mm^3"

    lug_engage_shifts = [
        (0.35, 0.0, 0.0),
        (-0.35, 0.0, 0.0),
        (0.0, 0.0, 0.45),
        (0.0, 0.0, -0.45),
    ]
    lug_engage_min = float("inf")
    for shift in lug_engage_shifts:
        ov = float((lugs_only.translate(shift) ^ half_a).volume())
        lug_engage_min = min(lug_engage_min, ov)
        assert ov > 0.05, f"Lug engagement too weak at shift {shift}: {ov} mm^3"

    # Ø20.0 mm stem gauge.
    stem_gauge = md.Manifold.cylinder(110.0, STEM_RADIUS, STEM_RADIUS, 160).translate((0.0, 0.0, -5.0))
    stem_ov_a = float((stem_gauge ^ half_a).volume())
    stem_ov_b = float((stem_gauge ^ half_b).volume())
    assert stem_ov_a < 1e-4 and stem_ov_b < 1e-4, (stem_ov_a, stem_ov_b)

    # 4x Half A continuous screw + screwdriver access gauge (Plan Review Nit #2).
    access_overlaps = []
    core_overlaps = []
    thread_engagements = []
    for xb in (-SCREW_X, SCREW_X):
        for zc in (SCREW_Z_LOW, SCREW_Z_HIGH):
            acc = make_screw_access_gauge(xb, zc)
            ov_acc = float((acc ^ half_a).volume())
            access_overlaps.append(ov_acc)
            assert ov_acc < 1e-4, f"Half A access gauge overlap at {(xb, zc)}: {ov_acc}"

            core = make_y_cylinder(1.6, 0.0, 9.50, xb, zc)
            ov_core = float((core ^ half_b).volume())
            core_overlaps.append(ov_core)
            assert ov_core < 1e-4, f"Half B core gauge overlap at {(xb, zc)}: {ov_core}"

            thread = make_y_cylinder(2.0, 0.0, 9.20, xb, zc)
            eng = float((thread ^ half_b).volume())
            thread_engagements.append(eng)
            assert 22.0 <= eng <= 32.0, f"Half B thread engagement out of range at {(xb, zc)}: {eng}"

    # Minimum radial outer wall around pilot holes measured directly from exported Half B STL vertices.
    near_pilot_end = np.abs(vb[:, 1] - PILOT_END_Y) <= 0.05
    near_pilot_x = np.minimum(np.abs(vb[:, 0] - SCREW_X), np.abs(vb[:, 0] + SCREW_X)) <= 2.2
    near_pilot_z = np.minimum(np.abs(vb[:, 2] - SCREW_Z_LOW), np.abs(vb[:, 2] - SCREW_Z_HIGH)) <= 2.5
    pilot_verts = vb[near_pilot_end & near_pilot_x & near_pilot_z]
    assert len(pilot_verts) >= 4 * 40, f"Expected 4 pilot end rings in Half B STL, found {len(pilot_verts)} vertices"
    min_radial_wall = float(np.min(OUTER_RADIUS - np.hypot(pilot_verts[:, 0], pilot_verts[:, 1])))
    assert min_radial_wall >= 2.26, f"Pilot radial outer wall too thin: {min_radial_wall:.4f} mm"

    # #5 Per-triangle support-free overhang audit.
    overhang_a = verify_overhangs("Half A", va, fa)
    overhang_b = verify_overhangs("Half B", vb, fb)

    summary = {
        "half_a_volume_mm3": round(float(half_a.volume()), 2),
        "half_b_volume_mm3": round(float(half_b.volume()), 2),
        "total_volume_cm3": round(float(half_a.volume() + half_b.volume()) / 1000.0, 2),
        "assembled_overlap_mm3": assembled_overlap,
        "lug_clear_max_mm3": lug_clear_max,
        "lug_engage_min_mm3": round(lug_engage_min, 4),
        "stem_overlap_mm3": [stem_ov_a, stem_ov_b],
        "half_a_access_overlap_max_mm3": max(access_overlaps),
        "half_b_core_overlap_max_mm3": max(core_overlaps),
        "half_b_thread_engagement_mm3": [round(x, 2) for x in thread_engagements],
        "pilot_axis_backing_mm": round(axis_backing_expected, 2),
        "pilot_outer_edge_backing_mm": round(edge_backing_expected, 2),
        "pilot_min_radial_wall_mm": round(min_radial_wall, 3),
        "overhang_a": overhang_a,
        "overhang_b": overhang_b,
    }
    print("Geometry verification passed:", json.dumps(summary, indent=2), flush=True)
    return summary


def local_profile_options(executable: Path, tmp: Path) -> tuple[str, ...]:
    """Load stock Bambu Lab A1 mini presets and apply ONLY this project's 13 overrides."""
    profiles = executable.parents[1] / "Resources/profiles/BBL"
    machine = a1mini.preset(profiles / "machine", a1mini.PRINTER)
    process = a1mini.preset(profiles / "process", a1mini.PROCESS)
    filament = a1mini.preset(profiles / "filament", a1mini.FILAMENT)
    assert len(machine["machine_start_gcode"]) > 1000
    process.update(PROCESS_OVERRIDES)
    paths = []
    for key, data in (("machine", machine), ("process", process), ("filament", filament)):
        out = tmp / f"{key}.json"
        out.write_text(json.dumps(data))
        paths.append(str(out))
    return ("--load-settings", f"{paths[0]};{paths[1]}", "--load-filaments", paths[2])


def xml_metadata(node: ET.Element) -> dict[str, str]:
    return {m.get("key"): m.get("value") for m in node.findall("metadata")}


def verify_process_settings(settings: dict) -> None:
    """Assert metadata, all 13 process overrides, and zero stale bracket keys."""
    assert settings["printer_settings_id"] == a1mini.PRINTER, settings["printer_settings_id"]
    assert settings["nozzle_diameter"] == ["0.4"], settings["nozzle_diameter"]
    assert settings["filament_settings_id"] == [a1mini.FILAMENT], settings["filament_settings_id"]
    assert settings["filament_colour"] == [FILAMENT_COLOR], settings["filament_colour"]
    assert settings["curr_bed_type"] == BED_TYPE, settings["curr_bed_type"]

    assert math.isclose(float(settings["layer_height"]), 0.2, abs_tol=1e-6), settings["layer_height"]
    assert math.isclose(float(settings["initial_layer_print_height"]), 0.2, abs_tol=1e-6), (
        settings["initial_layer_print_height"]
    )
    for key in (
        "wall_loops",
        "top_shell_layers",
        "bottom_shell_layers",
        "sparse_infill_density",
        "sparse_infill_pattern",
        "skeleton_infill_density",
        "skin_infill_density",
        "enable_support",
        "enable_prime_tower",
        "brim_type",
        "brim_width",
    ):
        assert settings[key] == PROCESS_OVERRIDES[key], (key, settings.get(key), PROCESS_OVERRIDES[key])

    diff_keys = set(settings["different_settings_to_system"][0].split(";")) - {""}
    missing = PROCESS_KEYS - diff_keys
    assert not missing, f"Missing keys in different_settings_to_system[0]: {sorted(missing)}"
    stale = FORBIDDEN_PROCESS_KEYS & diff_keys
    assert not stale, f"Stale bracket support keys leaked into different_settings_to_system[0]: {sorted(stale)}"


def verify_3mf_package(path: Path, expected_objects: list[dict]) -> dict:
    """Reopen and validate native 3MF geometry, placement, and all 13 process overrides."""
    with zipfile.ZipFile(path) as archive:
        settings = json.loads(archive.read("Metadata/project_settings.config"))
        verify_process_settings(settings)

        config = ET.fromstring(archive.read("Metadata/model_settings.config"))
        model = ET.fromstring(archive.read(ams.MODEL_PATH))
        assert model.get("unit") == "millimeter", model.get("unit")

        plates = config.findall("plate")
        assert len(plates) == 1, f"Expected 1 plate, got {len(plates)}"
        plate_meta = xml_metadata(plates[0])
        assert plate_meta["plater_id"] == "1", plate_meta

        plate_obj_ids = [xml_metadata(inst)["object_id"] for inst in plates[0].findall("model_instance")]
        objects = {o.get("id"): o for o in config.findall("object")}
        items = {i.get("objectid"): i for i in model.findall(".//" + ams.q("item"))}
        assert len(plate_obj_ids) == len(expected_objects) == len(objects) == len(items)
        assert set(plate_obj_ids) == objects.keys() == items.keys()

        expected_by_name = {obj["name"]: obj for obj in expected_objects}
        assert {xml_metadata(o)["name"] for o in objects.values()} == expected_by_name.keys()

        bounds_by_name = {}
        max_error = 0.0
        for oid, obj_cfg in objects.items():
            name = xml_metadata(obj_cfg)["name"]
            spec = expected_by_name[name]
            comp_root = model.find(".//" + ams.q("object") + f"[@id='{oid}']")
            components = {c.get("objectid"): c for c in comp_root.iter(ams.q("component"))}
            cfg_parts = obj_cfg.findall("part")
            assert len(components) == len(cfg_parts) == 1
            part_cfg = cfg_parts[0]
            comp = components[part_cfg.get("id")]
            uri = comp.get("{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path").lstrip("/")
            child = ET.fromstring(archive.read(uri)).find(
                ".//" + ams.q("object") + f"[@id='{part_cfg.get('id')}']"
            )
            v = np.array([[float(p.get(k)) for k in "xyz"] for p in child.iter(ams.q("vertex"))])
            f = np.array([[int(p.get(k)) for k in ("v1", "v2", "v3")] for p in child.iter(ams.q("triangle"))])
            for node in (comp, items[oid]):
                tx = np.fromstring(node.get("transform"), sep=" ").reshape(4, 3)
                v = v @ tx[:3] + tx[3]

            stl_v, stl_f = ams.read_stl(spec["stl"])
            rot_v = stl_v @ ROT_Z90[:3, :3].T
            delta = v[f] - rot_v[stl_f]
            translation = delta[0, 0]
            err = float(np.max(np.abs(delta - translation)))
            max_error = max(max_error, err)
            assert err < 3e-5, (name, err)

            lo, hi = v.min(axis=0), v.max(axis=0)
            assert abs(lo[2]) < 3e-5, (name, lo)
            assert np.allclose((lo[:2] + hi[:2]) / 2.0, spec["center_xy"], atol=1e-3), (name, lo, hi)
            assert lo[0] >= 0.0 and lo[1] >= 0.0 and hi[0] <= 180.0 and hi[1] <= 180.0, (name, lo, hi)
            bounds_by_name[name] = (lo.tolist(), hi.tolist())

        # Check non-overlapping XY footprints on Plate 1.
        names = list(bounds_by_name)
        for i in range(len(names)):
            for j in range(i):
                alo, ahi = np.asarray(bounds_by_name[names[i]])
                blo, bhi = np.asarray(bounds_by_name[names[j]])
                overlap_xy = np.all(np.minimum(ahi[:2], bhi[:2]) - np.maximum(alo[:2], blo[:2]) > 1e-6)
                assert not overlap_xy, (names[i], names[j], bounds_by_name)

        return {"max_mesh_error_mm": max_error, "bounds": bounds_by_name}


def package_single_plate(executable: Path, target: Path, stl_a: Path, stl_b: Path) -> dict:
    """Package both halves onto Plate 1 as 2 separate objects and verify reopen roundtrip."""
    specs = [
        {"name": "Half A (Front)", "stl": stl_a, "center_xy": HALF_A_CENTER},
        {"name": "Half B (Back)", "stl": stl_b, "center_xy": HALF_B_CENTER},
    ]
    export_objects = [
        {
            "name": s["name"],
            "parts": [{"name": s["name"], "file": str(s["stl"]), "color": 0}],
            "transform": ROT_Z90,
            "center_xy": s["center_xy"],
        }
        for s in specs
    ]

    with TemporaryDirectory(prefix="xmas-tree-3mf-") as dirname:
        tmp = Path(dirname)
        portable = tmp / "layout.3mf"
        ams.export_3mf(
            portable,
            export_objects,
            palette=[{"name": "Pine Green PLA", "color": FILAMENT_COLOR + "FF"}],
            title="Christmas tree holder",
            margin=10.0,
            write_report=False,
        )

        imported = tmp / "imported.3mf"
        native_save(executable, portable, imported, "--arrange", "0", *local_profile_options(executable, tmp))

        seed = tmp / "seed.3mf"
        with zipfile.ZipFile(imported) as src, zipfile.ZipFile(seed, "w", zipfile.ZIP_DEFLATED) as dst:
            for entry in src.infolist():
                if entry.filename.endswith(".png"):
                    continue  # Let Bambu Studio regenerate fresh thumbnails with pine green color.
                data = src.read(entry)
                if entry.filename == "Metadata/project_settings.config":
                    settings = json.loads(data)
                    settings.update(
                        filament_colour=[FILAMENT_COLOR],
                        curr_bed_type=BED_TYPE,
                        **PROCESS_OVERRIDES,
                    )
                    overrides = settings.setdefault("different_settings_to_system", ["", "", ""])
                    existing = set(overrides[0].split(";")) - {""} - FORBIDDEN_PROCESS_KEYS
                    overrides[0] = ";".join(sorted(existing | (PROCESS_KEYS & settings.keys())))
                    data = json.dumps(settings).encode()
                elif entry.filename == "Metadata/model_settings.config":
                    cfg = ET.fromstring(data)
                    for plate in cfg.findall("plate"):
                        cfg.remove(plate)
                    by_name = {xml_metadata(obj)["name"]: obj for obj in cfg.findall("object")}
                    plate = ET.SubElement(cfg, "plate")
                    ET.SubElement(plate, "metadata", key="plater_id", value="1")
                    ET.SubElement(plate, "metadata", key="plater_name", value="Christmas tree holder")
                    for idx, s in enumerate(specs, 1):
                        obj = by_name[s["name"]]
                        inst = ET.SubElement(plate, "model_instance")
                        ET.SubElement(inst, "metadata", key="object_id", value=obj.get("id"))
                        ET.SubElement(inst, "metadata", key="instance_id", value="0")
                        ET.SubElement(inst, "metadata", key="identify_id", value=str(idx))
                    data = ET.tostring(cfg, encoding="utf-8", xml_declaration=True)
                dst.writestr(entry, data)

        final = tmp / target.name
        native_save(executable, seed, final)
        verify_3mf_package(final, specs)

        reopened = tmp / "reopened.3mf"
        native_save(executable, final, reopened)
        roundtrip = verify_3mf_package(reopened, specs)

        # Copy atomically into target directory (never creates macos-preview/ in repo).
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(final.read_bytes())

    print("3MF native roundtrip verified:", json.dumps(roundtrip, indent=2), flush=True)
    return roundtrip


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_temporary_slice(executable: Path, project: Path, stl_a: Path, stl_b: Path) -> dict:
    """Slice a temporary copy on Plate 1 and verify zero supports, brim, and bounds."""
    with TemporaryDirectory(prefix="xmas-tree-slice-") as dirname:
        sliced = Path(dirname) / project.name
        native_save(executable, project, sliced, "--slice", "1")
        with zipfile.ZipFile(sliced) as archive:
            settings = json.loads(archive.read("Metadata/project_settings.config"))
            verify_process_settings(settings)

            plates = ET.fromstring(archive.read("Metadata/slice_info.config")).findall("plate")
            assert len(plates) == 1, f"Expected 1 sliced plate, got {len(plates)}"
            plate = plates[0]
            info = xml_metadata(plate)
            objs = plate.findall("object")
            assert len(objs) == 2, f"Expected 2 objects in slice_info, got {len(objs)}"
            for obj in objs:
                assert obj.get("skipped") == "false", ET.tostring(obj, encoding="unicode")
            assert info["outside"] == "false", info

            warnings = list(dict.fromkeys(w.get("msg") for w in plate.findall("warning")))
            gcode = archive.read("Metadata/plate_1.gcode")
            assert b"; FEATURE: Outer wall" in gcode, "Missing outer wall paths"
            assert b"; FEATURE: Support" not in gcode, "Unexpected support paths in 100% support-free model!"
            assert b"; FEATURE: Brim" in gcode or b"; TYPE:Skirt/Brim" in gcode, "Missing brim paths"

            report = {
                "printer": settings["printer_settings_id"],
                "filament": settings["filament_settings_id"][0],
                "filament_colour": settings["filament_colour"][0],
                "bed_type": settings["curr_bed_type"],
                "weight_g": float(info["weight"]),
                "seconds": int(info["prediction"]),
                "layer_height_mm": float(settings["layer_height"]),
                "wall_loops": int(settings["wall_loops"]),
                "sparse_infill_density": settings["sparse_infill_density"],
                "sparse_infill_pattern": settings["sparse_infill_pattern"],
                "brim_type": settings["brim_type"],
                "brim_width_mm": float(settings["brim_width"]),
                "support_paths": b"; FEATURE: Support" in gcode,
                "brim_paths": (b"; FEATURE: Brim" in gcode) or (b"; TYPE:Skirt/Brim" in gcode),
                "warnings": warnings,
                "sha256": {
                    stl_a.name: sha256_file(stl_a),
                    stl_b.name: sha256_file(stl_b),
                    project.name: sha256_file(project),
                },
            }
            (ROOT / "assets/slice.json").write_text(json.dumps(report, indent=2) + "\n")
            print("Slice verification passed:", json.dumps(report, indent=2), flush=True)
            return report


def build(executable: Path) -> None:
    half_a, half_b = build_halves()

    stl_a = ROOT / f"{STEM}-half-a.stl"
    stl_b = ROOT / f"{STEM}-half-b.stl"
    mesh_a = half_a.to_mesh64()
    mesh_b = half_b.to_mesh64()
    ams.write_binary_stl(stl_a, mesh_a.vert_properties[:, :3], mesh_a.tri_verts)
    ams.write_binary_stl(stl_b, mesh_b.vert_properties[:, :3], mesh_b.tri_verts)

    verify_geometry(stl_a, stl_b)

    project = ROOT / f"{STEM}.3mf"
    package_single_plate(executable, project, stl_a, stl_b)
    verify_temporary_slice(executable, project, stl_a, stl_b)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
