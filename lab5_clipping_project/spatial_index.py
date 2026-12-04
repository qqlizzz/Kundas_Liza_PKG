from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional, Tuple

from geometry_eps import OpStats, RectWindow, Segment, ge_eps, gt_eps, le_eps, lt_eps


def _point_mask_9(x: float, y: float, w: RectWindow) -> int:
    """
    4-битная / 9-зонная битовая маска положения точки относительно окна w:
      bit 0 (1): левее xmin
      bit 1 (2): правее xmax
      bit 2 (4): ниже ymin
      bit 3 (8): выше ymax
    """
    m = 0
    if lt_eps(x, w.xmin):
        m |= 1
    elif gt_eps(x, w.xmax):
        m |= 2
    if lt_eps(y, w.ymin):
        m |= 4
    elif gt_eps(y, w.ymax):
        m |= 8
    return m


def aabb_bitmask_reject(seg: Segment, w: RectWindow) -> bool:
    """
    Быстрый пре-фильтр по габаритам (AABB) на базе битовых масок.
    Возвращает True, если габаритный прямоугольник отрезка гарантированно вне окна.
    """
    xmin, ymin, xmax, ymax = seg.bounds()
    if gt_eps(xmin, w.xmax) or lt_eps(xmax, w.xmin) or gt_eps(ymin, w.ymax) or lt_eps(ymax, w.ymin):
        return True

    m_min = _point_mask_9(xmin, ymin, w)
    m_max = _point_mask_9(xmax, ymax, w)
    return (m_min & m_max) != 0


@dataclass
class QuadtreeStats:
    nodes_visited: int = 0
    aabb_rejected: int = 0
    candidate_segments: int = 0
    clipped_segments: int = 0
    query_ms: float = 0.0
    build_ms: float = 0.0
    total_segments: int = 0
    max_depth_reached: int = 0


class QuadtreeNode:
    def __init__(
        self,
        xmin: float,
        ymin: float,
        xmax: float,
        ymax: float,
        depth: int,
        max_depth: int,
        capacity: int,
    ) -> None:
        self.xmin = xmin
        self.ymin = ymin
        self.xmax = xmax
        self.ymax = ymax
        self.cx = 0.5 * (xmin + xmax)
        self.cy = 0.5 * (ymin + ymax)
        self.depth = depth
        self.max_depth = max_depth
        self.capacity = capacity
        self.segments: List[Segment] = []
        self.children: Optional[List["QuadtreeNode"]] = None

    def intersects_rect(self, w: RectWindow) -> bool:
        return not (
            gt_eps(self.xmin, w.xmax)
            or lt_eps(self.xmax, w.xmin)
            or gt_eps(self.ymin, w.ymax)
            or lt_eps(self.ymax, w.ymin)
        )

    def _subdivide(self) -> None:
        nd = self.depth + 1
        cap = self.capacity
        md = self.max_depth
        self.children = [
            QuadtreeNode(self.xmin, self.cy, self.cx, self.ymax, nd, md, cap),  # NW
            QuadtreeNode(self.cx, self.cy, self.xmax, self.ymax, nd, md, cap),  # NE
            QuadtreeNode(self.xmin, self.ymin, self.cx, self.cy, nd, md, cap),  # SW
            QuadtreeNode(self.cx, self.ymin, self.xmax, self.cy, nd, md, cap),  # SE
        ]

    def _fitting_child_index(self, seg: Segment) -> int:
        sxmin, symin, sxmax, symax = seg.bounds()
        left = le_eps(sxmax, self.cx)
        right = ge_eps(sxmin, self.cx)
        bottom = le_eps(symax, self.cy)
        top = ge_eps(symin, self.cy)

        if top and left:
            return 0
        if top and right:
            return 1
        if bottom and left:
            return 2
        if bottom and right:
            return 3
        return -1

    def insert(self, seg: Segment) -> int:
        max_d = self.depth
        if self.children is None:
            self.segments.append(seg)
            if len(self.segments) > self.capacity and self.depth < self.max_depth:
                old_segs = self.segments
                self.segments = []
                self._subdivide()
                for s in old_segs:
                    idx = self._fitting_child_index(s)
                    if idx >= 0 and self.children is not None:
                        d_c = self.children[idx].insert(s)
                        if d_c > max_d:
                            max_d = d_c
                    else:
                        self.segments.append(s)
            return max_d

        idx = self._fitting_child_index(seg)
        if idx >= 0 and self.children is not None:
            d_c = self.children[idx].insert(seg)
            return max(max_d, d_c)
        self.segments.append(seg)
        return max_d

    def query(
        self,
        win: RectWindow,
        clip_fn: Callable[[Segment, RectWindow, Optional[OpStats]], Optional[Segment]],
        out_clipped: List[Segment],
        qstats: QuadtreeStats,
        op_stats: OpStats,
    ) -> None:
        qstats.nodes_visited += 1
        if not self.intersects_rect(win):
            qstats.aabb_rejected += len(self.segments)
            return

        for seg in self.segments:
            qstats.candidate_segments += 1
            if aabb_bitmask_reject(seg, win):
                qstats.aabb_rejected += 1
                continue
            res = clip_fn(seg, win, op_stats)
            if res is not None:
                out_clipped.append(res)
                qstats.clipped_segments += 1

        if self.children is not None:
            for ch in self.children:
                ch.query(win, clip_fn, out_clipped, qstats, op_stats)


class SegmentQuadtree:
    def __init__(
        self,
        bounds: Tuple[float, float, float, float] = (-1000.0, -1000.0, 1000.0, 1000.0),
        max_depth: int = 10,
        capacity: int = 32,
    ) -> None:
        self.bounds = bounds
        self.max_depth = max_depth
        self.capacity = capacity
        self.root = QuadtreeNode(*bounds, depth=0, max_depth=max_depth, capacity=capacity)
        self.total_segments = 0
        self.build_ms = 0.0
        self.max_depth_reached = 0

    def build(self, segments: Iterable[Segment]) -> None:
        t0 = time.perf_counter()
        xmin, ymin, xmax, ymax = self.bounds
        self.root = QuadtreeNode(xmin, ymin, xmax, ymax, 0, self.max_depth, self.capacity)
        count = 0
        max_d = 0
        for s in segments:
            d = self.root.insert(s)
            if d > max_d:
                max_d = d
            count += 1
        self.total_segments = count
        self.max_depth_reached = max_d
        self.build_ms = (time.perf_counter() - t0) * 1000.0

    def query_clip(
        self,
        win: RectWindow,
        clip_fn: Callable[[Segment, RectWindow, Optional[OpStats]], Optional[Segment]],
    ) -> Tuple[List[Segment], QuadtreeStats, OpStats]:
        t0 = time.perf_counter()
        clipped: List[Segment] = []
        qstats = QuadtreeStats(
            total_segments=self.total_segments,
            max_depth_reached=self.max_depth_reached,
            build_ms=self.build_ms,
        )
        op_stats = OpStats()
        self.root.query(win, clip_fn, clipped, qstats, op_stats)
        qstats.query_ms = (time.perf_counter() - t0) * 1000.0
        return clipped, qstats, op_stats
