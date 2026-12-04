from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

from geometry_eps import (
    EPS,
    Point,
    Polygon,
    cross2d,
    eq_eps,
    ge_eps,
    gt_eps,
    is_zero_eps,
    le_eps,
    lt_eps,
)


def _ring_area(pts: List[Point]) -> float:
    if len(pts) < 3:
        return 0.0
    s = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return 0.5 * s


def _rings_similar(a: List[Point], b: List[Point]) -> bool:
    if len(a) != len(b):
        return False
    ca = (sum(p[0] for p in a) / len(a), sum(p[1] for p in a) / len(a))
    cb = (sum(p[0] for p in b) / len(b), sum(p[1] for p in b) / len(b))
    return (
        eq_eps(ca[0], cb[0], 1e-4)
        and eq_eps(ca[1], cb[1], 1e-4)
        and eq_eps(abs(_ring_area(a)), abs(_ring_area(b)), 1e-4)
    )


def _seg_intersection_point(
    p1: Point, p2: Point, q1: Point, q2: Point
) -> Optional[Tuple[float, float, float]]:
    rx, ry = p2[0] - p1[0], p2[1] - p1[1]
    sx, sy = q2[0] - q1[0], q2[1] - q1[1]
    denom = cross2d(rx, ry, sx, sy)
    qpx, qpy = q1[0] - p1[0], q1[1] - p1[1]

    if is_zero_eps(denom):
        return None

    t = cross2d(qpx, qpy, sx, sy) / denom
    u = cross2d(qpx, qpy, rx, ry) / denom

    if ge_eps(t, 0.0) and le_eps(t, 1.0) and ge_eps(u, 0.0) and le_eps(u, 1.0):
        t_clamped = max(0.0, min(1.0, t))
        ix = p1[0] + t_clamped * rx
        iy = p1[1] + t_clamped * ry
        return (t_clamped, ix, iy)
    return None


def _point_in_ring(pt: Point, ring: List[Point]) -> bool:
    x, y = pt
    n = len(ring)
    if n < 3:
        return False

    for i in range(n):
        ax, ay = ring[i]
        bx, by = ring[(i + 1) % n]
        cr = cross2d(bx - ax, by - ay, x - ax, y - ay)
        if is_zero_eps(cr):
            dot = (x - ax) * (bx - ax) + (y - ay) * (by - ay)
            len_sq = (bx - ax) ** 2 + (by - ay) ** 2
            if ge_eps(dot, 0.0) and le_eps(dot, len_sq):
                return True

    inside = False
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        cond_y = gt_eps(y1, y) != gt_eps(y2, y)
        if cond_y:
            dy = y2 - y1
            if not is_zero_eps(dy):
                x_int = x1 + (y - y1) * (x2 - x1) / dy
                if lt_eps(x, x_int):
                    inside = not inside
    return inside


def _split_self_intersecting_ring(ring: List[Point]) -> List[List[Point]]:
    """
    Разбивает самопересекающийся контур многоугольника на простые непересекающиеся циклы.
    """
    n = len(ring)
    if n < 4:
        return [ring]

    edge_splits: List[List[Tuple[float, Point]]] = [[] for _ in range(n)]
    for i in range(n):
        a1, a2 = ring[i], ring[(i + 1) % n]
        for j in range(i + 1, n):
            if abs(i - j) <= 1 or (i == 0 and j == n - 1):
                continue
            b1, b2 = ring[j], ring[(j + 1) % n]
            hit = _seg_intersection_point(a1, a2, b1, b2)
            if hit is not None:
                t_a, ix, iy = hit
                hit_b = _seg_intersection_point(b1, b2, a1, a2)
                t_b = hit_b[0] if hit_b is not None else 0.5
                pt = (ix, iy)
                edge_splits[i].append((t_a, pt))
                edge_splits[j].append((t_b, pt))

    if all(len(s) == 0 for s in edge_splits):
        return [ring]

    expanded: List[Point] = []
    for i in range(n):
        expanded.append(ring[i])
        splits = sorted(edge_splits[i], key=lambda item: item[0])
        for _, sp in splits:
            if not (eq_eps(sp[0], expanded[-1][0]) and eq_eps(sp[1], expanded[-1][1])):
                expanded.append(sp)

    visited_edges = set()
    subrings: List[List[Point]] = []
    m = len(expanded)
    for start in range(m):
        cur = start
        path: List[Point] = [expanded[cur]]
        while True:
            nxt = (cur + 1) % m
            edge_key = (cur, nxt)
            if edge_key in visited_edges:
                break
            visited_edges.add(edge_key)
            pt_nxt = expanded[nxt]

            loop_idx = None
            for idx_p, existing_pt in enumerate(path):
                if eq_eps(existing_pt[0], pt_nxt[0]) and eq_eps(existing_pt[1], pt_nxt[1]):
                    loop_idx = idx_p
                    break

            if loop_idx is not None:
                cycle = path[loop_idx:]
                if len(cycle) >= 3 and abs(_ring_area(cycle)) > EPS:
                    subrings.append(cycle)
                path = path[:loop_idx] + [pt_nxt]
            else:
                path.append(pt_nxt)
            cur = nxt
            if cur == start:
                break

        if len(path) >= 3 and abs(_ring_area(path)) > EPS:
            subrings.append(path)

    unique: List[List[Point]] = []
    for r in subrings:
        if not any(_rings_similar(r, u) for u in unique):
            unique.append(r)
    return unique if unique else [ring]


@dataclass
class _WANode:
    x: float
    y: float
    alpha: float = 0.0
    is_intersect: bool = False
    is_entry: bool = False
    visited: bool = False
    neighbor: Optional["_WANode"] = None
    next_node: Optional["_WANode"] = None
    prev_node: Optional["_WANode"] = None


def _build_wa_list(ring: List[Point], other_ring: List[Point]) -> List[_WANode]:
    n = len(ring)
    edge_nodes: List[List[_WANode]] = [[] for _ in range(n)]

    for i in range(n):
        p1 = ring[i]
        p2 = ring[(i + 1) % n]
        for j in range(len(other_ring)):
            q1 = other_ring[j]
            q2 = other_ring[(j + 1) % len(other_ring)]
            hit = _seg_intersection_point(p1, p2, q1, q2)
            if hit is not None:
                t_val, ix, iy = hit
                edge_nodes[i].append(_WANode(ix, iy, alpha=t_val, is_intersect=True))

    nodes: List[_WANode] = []
    for i in range(n):
        p1 = ring[i]
        base = _WANode(p1[0], p1[1], alpha=0.0, is_intersect=False)
        nodes.append(base)
        for nd in sorted(edge_nodes[i], key=lambda item: item.alpha):
            if not (eq_eps(nd.x, base.x) and eq_eps(nd.y, base.y)):
                nodes.append(nd)

    m = len(nodes)
    for k in range(m):
        nodes[k].next_node = nodes[(k + 1) % m]
        nodes[k].prev_node = nodes[(k - 1) % m]

    for nd in nodes:
        if nd.is_intersect and nd.next_node is not None:
            mid = (0.5 * (nd.x + nd.next_node.x), 0.5 * (nd.y + nd.next_node.y))
            nd.is_entry = _point_in_ring(mid, other_ring)

    return nodes


def _sutherland_hodgman_fallback(subject: List[Point], clip: List[Point]) -> List[List[Point]]:
    if _ring_area(clip) < 0:
        clip = list(reversed(clip))

    def inside(p: Point, a: Point, b: Point) -> bool:
        return ge_eps(cross2d(b[0] - a[0], b[1] - a[1], p[0] - a[0], p[1] - a[1]), 0.0)

    def intersect(p1: Point, p2: Point, a: Point, b: Point) -> Point:
        dc = (a[0] - b[0], a[1] - b[1])
        dp = (p1[0] - p2[0], p1[1] - p2[1])
        n1 = cross2d(a[0], a[1], b[0], b[1])
        n2 = cross2d(p1[0], p1[1], p2[0], p2[1])
        den = cross2d(dp[0], dp[1], dc[0], dc[1])
        if is_zero_eps(den):
            return p2
        x = (n1 * dp[0] - n2 * dc[0]) / den
        y = (n1 * dp[1] - n2 * dc[1]) / den
        return (x, y)

    out = list(subject)
    n = len(clip)
    for i in range(n):
        if not out:
            break
        inp = out
        out = []
        a = clip[i]
        b = clip[(i + 1) % n]
        s = inp[-1]
        for p in inp:
            if inside(p, a, b):
                if not inside(s, a, b):
                    out.append(intersect(s, p, a, b))
                out.append(p)
            elif inside(s, a, b):
                out.append(intersect(s, p, a, b))
            s = p
    return [out] if len(out) >= 3 and abs(_ring_area(out)) > EPS else []


def weiler_atherton_clip_simple(subj_ring: List[Point], clip_ring: List[Point]) -> List[List[Point]]:
    """
    Алгоритм Уайлера–Атертона для простых контуров (поддерживает вогнутые фигуры
    и распад на несколько изолированных контуров).
    """
    if len(subj_ring) < 3 or len(clip_ring) < 3:
        return []

    s_ccw = list(subj_ring) if _ring_area(subj_ring) >= 0 else list(reversed(subj_ring))
    c_ccw = list(clip_ring) if _ring_area(clip_ring) >= 0 else list(reversed(clip_ring))

    subj_nodes = _build_wa_list(s_ccw, c_ccw)
    clip_nodes = _build_wa_list(c_ccw, s_ccw)

    subj_ints = [nd for nd in subj_nodes if nd.is_intersect]
    clip_ints = [nd for nd in clip_nodes if nd.is_intersect]

    if not subj_ints:
        if _point_in_ring(s_ccw[0], c_ccw):
            return [s_ccw]
        if _point_in_ring(c_ccw[0], s_ccw):
            return [c_ccw]
        return []

    for s_nd in subj_ints:
        best_c: Optional[_WANode] = None
        best_d = float("inf")
        for c_nd in clip_ints:
            if c_nd.neighbor is not None:
                continue
            d = math.hypot(s_nd.x - c_nd.x, s_nd.y - c_nd.y)
            if d < best_d and le_eps(d, 1e-4):
                best_d = d
                best_c = c_nd
        if best_c is not None:
            s_nd.neighbor = best_c
            best_c.neighbor = s_nd

    results: List[List[Point]] = []
    for start_nd in subj_ints:
        if start_nd.visited or not start_nd.is_entry:
            continue

        poly_pts: List[Point] = []
        cur: Optional[_WANode] = start_nd
        guard = 0

        while cur is not None and guard < 2000:
            guard += 1
            if cur.visited and cur is start_nd:
                break
            cur.visited = True
            if cur.neighbor is not None:
                cur.neighbor.visited = True

            if not poly_pts or not (eq_eps(poly_pts[-1][0], cur.x) and eq_eps(poly_pts[-1][1], cur.y)):
                poly_pts.append((cur.x, cur.y))

            if cur.is_intersect and len(poly_pts) > 1:
                cur = cur.neighbor.next_node if (cur.neighbor and cur.neighbor.next_node) else cur.next_node
            else:
                cur = cur.next_node

            if cur is not None and eq_eps(cur.x, start_nd.x) and eq_eps(cur.y, start_nd.y) and len(poly_pts) >= 3:
                break

        if len(poly_pts) >= 3 and abs(_ring_area(poly_pts)) > EPS:
            if not any(_rings_similar(poly_pts, r) for r in results):
                results.append(poly_pts)

    if not results:
        return _sutherland_hodgman_fallback(s_ccw, c_ccw)

    return results


def weiler_atherton_clip_polygon(subject: Polygon, clipper: Polygon) -> Polygon:
    """
    Отсекает сложный многоугольник (вогнутый, с самопересечениями и внутренними «дырами»).
    """
    subj_rings = _split_self_intersecting_ring(subject.vertices)
    clip_rings = _split_self_intersecting_ring(clipper.vertices)

    outer_rings: List[List[Point]] = []
    hole_rings: List[List[Point]] = []

    for sr in subj_rings:
        for cr in clip_rings:
            pieces = weiler_atherton_clip_simple(sr, cr)
            for pc in pieces:
                area = _ring_area(pc)
                if area > EPS:
                    outer_rings.append(pc)
                elif area < -EPS:
                    hole_rings.append(list(reversed(pc)))

    for sh in subject.holes:
        for cr in clip_rings:
            h_pieces = weiler_atherton_clip_simple(sh, cr)
            for hp in h_pieces:
                if abs(_ring_area(hp)) > EPS:
                    hole_rings.append(hp)

    if not outer_rings:
        return Polygon(vertices=[], holes=[], label=f"{subject.label} ∩ {clipper.label}")

    outer_rings.sort(key=lambda r: abs(_ring_area(r)), reverse=True)
    primary = outer_rings[0]
    extra_parts = outer_rings[1:]
    return Polygon(
        vertices=primary,
        holes=hole_rings + extra_parts,
        label=f"{subject.label} ∩ {clipper.label}",
    )
