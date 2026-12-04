from __future__ import annotations

from typing import Optional

from geometry_eps import (
    OpStats,
    Polygon,
    RectWindow,
    Segment,
    cross2d,
    dot2d,
    eq_eps,
    ge_eps,
    gt_eps,
    is_zero_eps,
    le_eps,
    lt_eps,
    point_in_rect_eps,
)


def liang_barsky_clip(
    seg: Segment, win: RectWindow, stats: Optional[OpStats] = None
) -> Optional[Segment]:
    """
    Параметрический алгоритм Лианга–Барски (Вариант 2, Часть 1)
    с epsilon-устойчивыми сравнениями (EPS = 1e-7) и подсчётом операций.
    """
    st = stats if stats is not None else OpStats()
    w = win.normalized()

    if seg.is_degenerate_point():
        st.comparisons += 4
        if point_in_rect_eps(seg.x1, seg.y1, w):
            return Segment(seg.x1, seg.y1, seg.x1, seg.y1, seg.tag)
        return None

    dx = seg.x2 - seg.x1
    dy = seg.y2 - seg.y1

    p = [-dx, dx, -dy, dy]
    q = [
        seg.x1 - w.xmin,
        w.xmax - seg.x1,
        seg.y1 - w.ymin,
        w.ymax - seg.y1,
    ]

    u1 = 0.0
    u2 = 1.0

    for i in range(4):
        pi = p[i]
        qi = q[i]
        st.comparisons += 2
        if is_zero_eps(pi):
            if lt_eps(qi, 0.0):
                return None
        else:
            t = qi / pi
            st.div += 1
            st.comparisons += 2
            if pi < 0.0:
                if gt_eps(t, u2):
                    return None
                if gt_eps(t, u1):
                    u1 = t
            else:
                if lt_eps(t, u1):
                    return None
                if lt_eps(t, u2):
                    u2 = t

    st.comparisons += 1
    if gt_eps(u1, u2):
        return None

    nx1 = seg.x1 + u1 * dx
    ny1 = seg.y1 + u1 * dy
    nx2 = seg.x1 + u2 * dx
    ny2 = seg.y1 + u2 * dy
    st.mul += 4

    if eq_eps(nx1, w.xmin):
        nx1 = w.xmin
    elif eq_eps(nx1, w.xmax):
        nx1 = w.xmax
    if eq_eps(ny1, w.ymin):
        ny1 = w.ymin
    elif eq_eps(ny1, w.ymax):
        ny1 = w.ymax

    if eq_eps(nx2, w.xmin):
        nx2 = w.xmin
    elif eq_eps(nx2, w.xmax):
        nx2 = w.xmax
    if eq_eps(ny2, w.ymin):
        ny2 = w.ymin
    elif eq_eps(ny2, w.ymax):
        ny2 = w.ymax

    return Segment(nx1, ny1, nx2, ny2, seg.tag)


def _outcode_eps(x: float, y: float, w: RectWindow, st: OpStats) -> int:
    code = 0
    st.comparisons += 4
    if lt_eps(x, w.xmin):
        code |= 1
    elif gt_eps(x, w.xmax):
        code |= 2
    if lt_eps(y, w.ymin):
        code |= 4
    elif gt_eps(y, w.ymax):
        code |= 8
    return code


def cohen_sutherland_clip(
    seg: Segment, win: RectWindow, stats: Optional[OpStats] = None
) -> Optional[Segment]:
    """
    Структурный алгоритм Сазерленда–Коэна с кодами областей и подсчётом операций.
    """
    st = stats if stats is not None else OpStats()
    w = win.normalized()

    x1, y1, x2, y2 = seg.x1, seg.y1, seg.x2, seg.y2
    code1 = _outcode_eps(x1, y1, w, st)
    code2 = _outcode_eps(x2, y2, w, st)

    while True:
        st.comparisons += 2
        if (code1 | code2) == 0:
            return Segment(x1, y1, x2, y2, seg.tag)
        if (code1 & code2) != 0:
            return None

        out = code1 if code1 != 0 else code2
        dx = x2 - x1
        dy = y2 - y1

        st.comparisons += 4
        if out & 8:
            if is_zero_eps(dy):
                return None
            t = (w.ymax - y1) / dy
            st.div += 1
            x = x1 + t * dx
            y = w.ymax
            st.mul += 1
        elif out & 4:
            if is_zero_eps(dy):
                return None
            t = (w.ymin - y1) / dy
            st.div += 1
            x = x1 + t * dx
            y = w.ymin
            st.mul += 1
        elif out & 2:
            if is_zero_eps(dx):
                return None
            t = (w.xmax - x1) / dx
            st.div += 1
            y = y1 + t * dy
            x = w.xmax
            st.mul += 1
        else:
            if is_zero_eps(dx):
                return None
            t = (w.xmin - x1) / dx
            st.div += 1
            y = y1 + t * dy
            x = w.xmin
            st.mul += 1

        if out == code1:
            x1, y1 = x, y
            code1 = _outcode_eps(x1, y1, w, st)
        else:
            x2, y2 = x, y
            code2 = _outcode_eps(x2, y2, w, st)


def clip_segment_convex_polygon(
    seg: Segment, poly: Polygon, stats: Optional[OpStats] = None
) -> Optional[Segment]:
    """
    Вариант 2, Часть 2: отсечение отрезка произвольным выпуклым многоугольником
    (алгоритм Сайруса–Бека с внутренними нормалями).
    """
    st = stats if stats is not None else OpStats()
    pts = poly.vertices
    n = len(pts)
    if n < 3:
        return None

    ring = list(pts) if poly.signed_area() >= 0 else list(reversed(pts))

    if seg.is_degenerate_point():
        px, py = seg.x1, seg.y1
        for i in range(n):
            ax, ay = ring[i]
            bx, by = ring[(i + 1) % n]
            cr = cross2d(bx - ax, by - ay, px - ax, py - ay)
            st.mul += 4
            st.comparisons += 1
            if lt_eps(cr, 0.0):
                return None
        return Segment(px, py, px, py, seg.tag)

    dx = seg.x2 - seg.x1
    dy = seg.y2 - seg.y1

    t_enter = 0.0
    t_leave = 1.0

    for i in range(n):
        ax, ay = ring[i]
        bx, by = ring[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        nx, ny = -ey, ex

        num = dot2d(nx, ny, seg.x1 - ax, seg.y1 - ay)
        den = dot2d(nx, ny, dx, dy)
        st.mul += 4
        st.comparisons += 2

        if is_zero_eps(den):
            if lt_eps(num, 0.0):
                return None
        else:
            t = -num / den
            st.div += 1
            st.comparisons += 2
            if den < 0.0:
                if gt_eps(t, t_enter):
                    t_enter = t
            else:
                if lt_eps(t, t_leave):
                    t_leave = t

    st.comparisons += 1
    if gt_eps(t_enter, t_leave):
        return None

    t_enter = max(0.0, min(1.0, t_enter))
    t_leave = max(0.0, min(1.0, t_leave))

    cx1 = seg.x1 + t_enter * dx
    cy1 = seg.y1 + t_enter * dy
    cx2 = seg.x1 + t_leave * dx
    cy2 = seg.y1 + t_leave * dy
    st.mul += 4

    return Segment(cx1, cy1, cx2, cy2, seg.tag)
