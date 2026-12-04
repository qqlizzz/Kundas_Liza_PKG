from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

EPS: float = 1e-7
Point = Tuple[float, float]


def eq_eps(a: float, b: float, eps: float = EPS) -> bool:
    return abs(a - b) <= eps


def lt_eps(a: float, b: float, eps: float = EPS) -> bool:
    return (b - a) > eps


def le_eps(a: float, b: float, eps: float = EPS) -> bool:
    return (a - b) <= eps


def gt_eps(a: float, b: float, eps: float = EPS) -> bool:
    return (a - b) > eps


def ge_eps(a: float, b: float, eps: float = EPS) -> bool:
    return (b - a) <= eps


def is_zero_eps(v: float, eps: float = EPS) -> bool:
    return abs(v) <= eps


def cross2d(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


def dot2d(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * bx + ay * by


@dataclass
class OpStats:
    mul: int = 0
    div: int = 0
    comparisons: int = 0

    @property
    def total_arith(self) -> int:
        return self.mul + self.div

    def add(self, other: "OpStats") -> None:
        self.mul += other.mul
        self.div += other.div
        self.comparisons += other.comparisons


@dataclass
class Segment:
    x1: float
    y1: float
    x2: float
    y2: float
    tag: str = ""

    def is_degenerate_point(self) -> bool:
        return eq_eps(self.x1, self.x2) and eq_eps(self.y1, self.y2)

    def bounds(self) -> Tuple[float, float, float, float]:
        return (
            min(self.x1, self.x2),
            min(self.y1, self.y2),
            max(self.x1, self.x2),
            max(self.y1, self.y2),
        )


@dataclass
class RectWindow:
    xmin: float
    ymin: float
    xmax: float
    ymax: float

    def normalized(self) -> "RectWindow":
        x0, x1 = (self.xmin, self.xmax) if le_eps(self.xmin, self.xmax) else (self.xmax, self.xmin)
        y0, y1 = (self.ymin, self.ymax) if le_eps(self.ymin, self.ymax) else (self.ymax, self.ymin)
        return RectWindow(x0, y0, x1, y1)

    @property
    def width(self) -> float:
        return max(0.0, self.xmax - self.xmin)

    @property
    def height(self) -> float:
        return max(0.0, self.ymax - self.ymin)


@dataclass
class Polygon:
    vertices: List[Point]
    holes: List[List[Point]] = field(default_factory=list)
    label: str = "Polygon"

    def signed_area(self, ring: Optional[List[Point]] = None) -> float:
        pts = ring if ring is not None else self.vertices
        if len(pts) < 3:
            return 0.0
        area = 0.0
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            area += x1 * y2 - x2 * y1
        return 0.5 * area

    def is_convex(self) -> bool:
        pts = self.vertices
        n = len(pts)
        if n < 3:
            return False
        sign = 0
        for i in range(n):
            p0 = pts[i]
            p1 = pts[(i + 1) % n]
            p2 = pts[(i + 2) % n]
            cr = cross2d(p1[0] - p0[0], p1[1] - p0[1], p2[0] - p1[0], p2[1] - p1[1])
            if is_zero_eps(cr):
                continue
            cur_sign = 1 if cr > 0 else -1
            if sign == 0:
                sign = cur_sign
            elif sign != cur_sign:
                return False
        return True


def point_in_rect_eps(x: float, y: float, win: RectWindow) -> bool:
    return (
        ge_eps(x, win.xmin)
        and le_eps(x, win.xmax)
        and ge_eps(y, win.ymin)
        and le_eps(y, win.ymax)
    )
