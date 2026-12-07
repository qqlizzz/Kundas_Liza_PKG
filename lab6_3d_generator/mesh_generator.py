import math
import random
from math3d import Vec3


def _cross2d(ax, ay, bx, by, cx, cy):
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _point_in_triangle_2d(px, py, ax, ay, bx, by, cx, cy):
    c1 = _cross2d(ax, ay, bx, by, px, py)
    c2 = _cross2d(bx, by, cx, cy, px, py)
    c3 = _cross2d(cx, cy, ax, ay, px, py)
    has_neg = (c1 < -1e-9) or (c2 < -1e-9) or (c3 < -1e-9)
    has_pos = (c1 > 1e-9) or (c2 > 1e-9) or (c3 > 1e-9)
    return not (has_neg and has_pos)


def _ear_clip_polygon(poly_2d, indices):
    n = len(indices)
    if n < 3:
        return []
    work = list(range(n))
    tris = []
    guard = 0
    while len(work) > 3 and guard < n * n + 10:
        guard += 1
        ear_found = False
        m = len(work)
        for i in range(m):
            i_prev = work[(i - 1) % m]
            i_curr = work[i]
            i_next = work[(i + 1) % m]
            ax, ay = poly_2d[i_prev]
            bx, by = poly_2d[i_curr]
            cx, cy = poly_2d[i_next]
            if _cross2d(ax, ay, bx, by, cx, cy) <= 1e-9:
                continue
            is_ear = True
            for j in range(m):
                if j in ((i - 1) % m, i, (i + 1) % m):
                    continue
                px, py = poly_2d[work[j]]
                if _point_in_triangle_2d(px, py, ax, ay, bx, by, cx, cy):
                    is_ear = False
                    break
            if is_ear:
                tris.append((indices[i_prev], indices[i_curr], indices[i_next]))
                work.pop(i)
                ear_found = True
                break
        if not ear_found:
            break
    if len(work) == 3:
        tris.append((indices[work[0]], indices[work[1]], indices[work[2]]))
    return tris


def _segments_intersect_proper(a, b, c, d):
    d1 = _cross2d(a[0], a[1], b[0], b[1], c[0], c[1])
    d2 = _cross2d(a[0], a[1], b[0], b[1], d[0], d[1])
    d3 = _cross2d(c[0], c[1], d[0], d[1], a[0], a[1])
    d4 = _cross2d(c[0], c[1], d[0], d[1], b[0], b[1])
    if ((d1 > 1e-9 and d2 < -1e-9) or (d1 < -1e-9 and d2 > 1e-9)) and (
        (d3 > 1e-9 and d4 < -1e-9) or (d3 < -1e-9 and d4 > 1e-9)
    ):
        return True
    return False


def _triangulate_polygon_with_hole(outer_pts, outer_idx, hole_pts, hole_idx):
    n_out = len(outer_pts)
    n_hole = len(hole_pts)
    best_pair = None
    best_dist = float("inf")
    for hi in range(n_hole):
        hx, hy = hole_pts[hi]
        for oi in range(n_out):
            ox, oy = outer_pts[oi]
            dist = (ox - hx) ** 2 + (oy - hy) ** 2
            if dist >= best_dist:
                continue
            blocked = False
            for k in range(n_out):
                a = outer_pts[k]
                b = outer_pts[(k + 1) % n_out]
                if k == oi or (k + 1) % n_out == oi:
                    continue
                if _segments_intersect_proper((hx, hy), (ox, oy), a, b):
                    blocked = True
                    break
            if blocked:
                continue
            for k in range(n_hole):
                a = hole_pts[k]
                b = hole_pts[(k + 1) % n_hole]
                if k == hi or (k + 1) % n_hole == hi:
                    continue
                if _segments_intersect_proper((hx, hy), (ox, oy), a, b):
                    blocked = True
                    break
            if not blocked:
                best_dist = dist
                best_pair = (oi, hi)
    if best_pair is None:
        best_pair = (0, 0)
    oi, hi = best_pair
    merged_pts = []
    merged_idx = []
    for step in range(n_out + 1):
        idx = (oi + step) % n_out
        merged_pts.append(outer_pts[idx])
        merged_idx.append(outer_idx[idx])
    for step in range(n_hole + 1):
        idx = (hi - step) % n_hole
        merged_pts.append(hole_pts[idx])
        merged_idx.append(hole_idx[idx])
    return _ear_clip_polygon(merged_pts, merged_idx)


class ProceduralGearMesh:
    def __init__(self, seed=42, axial_segments=1):
        self.seed = int(seed)
        self.axial_segments = max(1, int(axial_segments))
        self.params = {}
        self.vertices = []
        self.triangles = []
        self.edges = []
        self.euler_char = 0
        self.is_manifold_valid = False
        self.generate()

    def generate(self):
        rng = random.Random(self.seed)
        n_teeth = rng.choice([5, 6, 7, 8])
        m_hole = rng.choice([3, 4, 5, 6])
        r_out = 100.0
        r_in = rng.uniform(55.0, 75.0)
        r_hole = rng.uniform(0.28 * r_in, 0.52 * r_in)
        max_shift = max(0.0, (r_in - r_hole) * 0.65)
        shift_angle = rng.uniform(0.0, 2.0 * math.pi)
        shift_r = rng.uniform(0.15 * max_shift, max_shift)
        dx = shift_r * math.cos(shift_angle)
        dy = shift_r * math.sin(shift_angle)
        height = rng.uniform(40.0, 80.0)
        twist_deg = rng.uniform(15.0, 45.0)
        k_taper = rng.uniform(0.75, 0.95)

        self.params = {
            "seed": self.seed,
            "N": n_teeth,
            "M": m_hole,
            "R_out": round(r_out, 2),
            "R_in": round(r_in, 2),
            "r_hole": round(r_hole, 2),
            "dx": round(dx, 2),
            "dy": round(dy, 2),
            "H": round(height, 2),
            "twist": round(twist_deg, 2),
            "k_taper": round(k_taper, 3),
            "slices": self.axial_segments,
        }

        n_outer = 2 * n_teeth
        outer_base = []
        for i in range(n_outer):
            ang = 2.0 * math.pi * i / n_outer
            rad = r_out if (i % 2 == 0) else r_in
            outer_base.append((rad * math.cos(ang), rad * math.sin(ang)))

        hole_base = []
        for j in range(m_hole):
            ang = 2.0 * math.pi * j / m_hole
            hole_base.append((dx + r_hole * math.cos(ang), dy + r_hole * math.sin(ang)))

        self.vertices = []
        outer_rings = []
        hole_rings = []
        s_count = self.axial_segments

        for s in range(s_count + 1):
            t = s / s_count
            z = height * t
            scale = 1.0 + (k_taper - 1.0) * t
            ang_rad = math.radians(twist_deg * t)
            ca = math.cos(ang_rad)
            sa = math.sin(ang_rad)

            o_ring = []
            for x0, y0 in outer_base:
                xs = x0 * scale
                ys = y0 * scale
                xr = xs * ca - ys * sa
                yr = xs * sa + ys * ca
                o_ring.append(len(self.vertices))
                self.vertices.append([xr, yr, z, 1.0])
            outer_rings.append(o_ring)

            h_ring = []
            for x0, y0 in hole_base:
                xs = x0 * scale
                ys = y0 * scale
                xr = xs * ca - ys * sa
                yr = xs * sa + ys * ca
                h_ring.append(len(self.vertices))
                self.vertices.append([xr, yr, z, 1.0])
            hole_rings.append(h_ring)

        self.triangles = []

        for s in range(s_count):
            r0 = outer_rings[s]
            r1 = outer_rings[s + 1]
            for i in range(n_outer):
                inext = (i + 1) % n_outer
                v00 = r0[i]
                v10 = r0[inext]
                v11 = r1[inext]
                v01 = r1[i]
                self.triangles.append((v00, v10, v11))
                self.triangles.append((v00, v11, v01))

        for s in range(s_count):
            r0 = hole_rings[s]
            r1 = hole_rings[s + 1]
            for j in range(m_hole):
                jnext = (j + 1) % m_hole
                v00 = r0[j]
                v10 = r0[jnext]
                v11 = r1[jnext]
                v01 = r1[j]
                self.triangles.append((v00, v11, v10))
                self.triangles.append((v00, v01, v11))

        front_outer_2d = [(self.vertices[idx][0], self.vertices[idx][1]) for idx in outer_rings[0]]
        front_hole_2d = [(self.vertices[idx][0], self.vertices[idx][1]) for idx in hole_rings[0]]
        front_tris_ccw = _triangulate_polygon_with_hole(
            front_outer_2d, outer_rings[0], front_hole_2d, hole_rings[0]
        )
        for a, b, c in front_tris_ccw:
            self.triangles.append((a, c, b))

        back_outer_2d = [(self.vertices[idx][0], self.vertices[idx][1]) for idx in outer_rings[-1]]
        back_hole_2d = [(self.vertices[idx][0], self.vertices[idx][1]) for idx in hole_rings[-1]]
        back_tris_ccw = _triangulate_polygon_with_hole(
            back_outer_2d, outer_rings[-1], back_hole_2d, hole_rings[-1]
        )
        for a, b, c in back_tris_ccw:
            self.triangles.append((a, b, c))

        edge_set = set()
        for a, b, c in self.triangles:
            edge_set.add((min(a, b), max(a, b)))
            edge_set.add((min(b, c), max(b, c)))
            edge_set.add((min(c, a), max(c, a)))
        self.edges = sorted(edge_set)

        v_cnt = len(self.vertices)
        e_cnt = len(self.edges)
        f_cnt = len(self.triangles)
        self.euler_char = v_cnt - e_cnt + f_cnt
        self.is_manifold_valid = (self.euler_char == 0)

    def compute_metrics(self, model_mat):
        transformed = []
        cx = cy = cz = 0.0
        for v in self.vertices:
            tx, ty, tz, tw = model_mat.mul_point(v)
            if abs(tw) > 1e-12:
                tx, ty, tz = tx / tw, ty / tw, tz / tw
            transformed.append(Vec3(tx, ty, tz))
            cx += tx
            cy += ty
            cz += tz
        n = max(1, len(transformed))
        centroid = (cx / n, cy / n, cz / n)

        total_area = 0.0
        for a, b, c in self.triangles:
            p0 = transformed[a]
            p1 = transformed[b]
            p2 = transformed[c]
            e1 = p1 - p0
            e2 = p2 - p0
            total_area += 0.5 * e1.cross(e2).length()

        return {
            "V": len(self.vertices),
            "E": len(self.edges),
            "F": len(self.triangles),
            "euler": self.euler_char,
            "centroid": centroid,
            "area": total_area,
        }
