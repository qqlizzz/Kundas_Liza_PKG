from __future__ import annotations

import math
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional, Tuple

from geometry_eps import (
    EPS,
    OpStats,
    Point,
    Polygon,
    RectWindow,
    Segment,
    eq_eps,
    point_in_rect_eps,
)
from io_and_benchmarks import (
    DEFAULT_SAMPLE_INPUT,
    build_corner_case_table,
    generate_stream_segments,
    parse_input_file_content,
    run_analytical_benchmarks,
)
from polygon_clipping import weiler_atherton_clip_polygon
from segment_clipping import (
    clip_segment_convex_polygon,
    cohen_sutherland_clip,
    liang_barsky_clip,
)
from spatial_index import SegmentQuadtree


class ClippingLabApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("ЛР №5 — Отсечение отрезков и многоугольников (Вариант 2, 9–10 баллов)")
        self.root.geometry("1320x820")

        self.view_cx = 0.0
        self.view_cy = 0.0
        self.scale = 1.6

        self.win = RectWindow(-120.0, -120.0, 120.0, 120.0)
        self.file_segments: List[Segment] = []
        self.load_text_data(DEFAULT_SAMPLE_INPUT, show_popup=False)

        self.convex_poly = Polygon(
            vertices=[(-70.0, -60.0), (85.0, -55.0), (110.0, 45.0), (-20.0, 95.0), (-95.0, 20.0)],
            label="ConvexPoly",
        )
        self.subj_poly = Polygon(
            vertices=[
                (-160.0, -120.0),
                (140.0, -120.0),
                (140.0, 120.0),
                (20.0, 120.0),
                (20.0, 20.0),
                (-40.0, 20.0),
                (-40.0, 120.0),
                (-160.0, 120.0),
            ],
            holes=[[(-110.0, -70.0), (-60.0, -70.0), (-60.0, -20.0), (-110.0, -20.0)]],
            label="ConcaveWithHole",
        )

        self.stream_count_var = tk.IntVar(value=500_000)
        self.qt_depth_var = tk.IntVar(value=10)
        self.mode_var = tk.StringVar(value="quadtree_500k")
        self.auto_move_var = tk.BooleanVar(value=False)

        self.stream_segments: List[Segment] = []
        self.quadtree: Optional[SegmentQuadtree] = None
        self.rebuild_stream_and_qt()

        self.drag_target: Optional[str] = None
        self.drag_start_world: Point = (0.0, 0.0)
        self.drag_start_win: Optional[RectWindow] = None
        self.drag_start_view: Point = (0.0, 0.0)

        self._last_frame_ts = time.perf_counter()
        self._fps = 60.0
        self._anim_phase = 0.0

        self._build_ui()
        self._schedule_loop()

    def load_text_data(self, content: str, show_popup: bool = True) -> None:
        segs, win = parse_input_file_content(content)
        self.file_segments = segs
        self.win = win
        if show_popup:
            messagebox.showinfo(
                "Загрузка",
                f"Загружено отрезков: {len(segs)}, окно: [{win.xmin}, {win.ymin}]..[{win.xmax}, {win.ymax}]",
            )

    def rebuild_stream_and_qt(self) -> None:
        n = max(1000, int(self.stream_count_var.get()))
        depth = max(2, min(16, int(self.qt_depth_var.get())))
        self.stream_segments = generate_stream_segments(n, span=1000.0, seed=42)
        self.quadtree = SegmentQuadtree(bounds=(-1000.0, -1000.0, 1000.0, 1000.0), max_depth=depth, capacity=32)
        self.quadtree.build(self.stream_segments)

    def _build_ui(self) -> None:
        top_bar = ttk.Frame(self.root, padding=6)
        top_bar.pack(side=tk.TOP, fill=tk.X)

        ttk.Button(top_bar, text="Открыть файл (.txt)", command=self.on_open_file).pack(side=tk.LEFT, padx=3)
        ttk.Button(top_bar, text="Демо-файл", command=lambda: self.load_text_data(DEFAULT_SAMPLE_INPUT)).pack(
            side=tk.LEFT, padx=3
        )

        ttk.Label(top_bar, text="Режим:").pack(side=tk.LEFT, padx=(10, 2))
        mode_cb = ttk.Combobox(
            top_bar,
            textvariable=self.mode_var,
            state="readonly",
            width=26,
            values=[
                "quadtree_500k",
                "liang_barsky_vs_cs",
                "convex_poly_seg",
                "weiler_atherton_poly",
            ],
        )
        mode_cb.pack(side=tk.LEFT, padx=3)

        ttk.Label(top_bar, text="N отрезков:").pack(side=tk.LEFT, padx=(10, 2))
        ttk.Entry(top_bar, textvariable=self.stream_count_var, width=9).pack(side=tk.LEFT, padx=2)
        ttk.Label(top_bar, text="Depth:").pack(side=tk.LEFT, padx=(6, 2))
        ttk.Spinbox(top_bar, from_=3, to=15, textvariable=self.qt_depth_var, width=4).pack(side=tk.LEFT, padx=2)
        ttk.Button(top_bar, text="Перестроить QT", command=self.rebuild_stream_and_qt).pack(side=tk.LEFT, padx=3)

        ttk.Checkbutton(top_bar, text="Авто-движение окна (60 FPS)", variable=self.auto_move_var).pack(
            side=tk.LEFT, padx=8
        )
        ttk.Button(top_bar, text="Тест-кейсы", command=self.open_corner_cases_window).pack(side=tk.LEFT, padx=3)
        ttk.Button(top_bar, text="Аналит. отчёт", command=self.open_report_window).pack(side=tk.LEFT, padx=3)

        main_pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(main_pane, bg="#0f172a", highlightthickness=0)
        main_pane.add(self.canvas, weight=4)

        side_panel = ttk.Frame(main_pane, width=330, padding=8)
        main_pane.add(side_panel, weight=1)

        ttk.Label(side_panel, text="Телеметрия и статистика", font=("TkDefaultFont", 11, "bold")).pack(anchor=tk.W)
        self.stats_text = tk.Text(side_panel, height=34, width=38, bg="#1e293b", fg="#e2e8f0", font=("Consolas", 9))
        self.stats_text.pack(fill=tk.BOTH, expand=True, pady=6)

        hint = (
            "Управление мышкой:
"
            "• ЛКМ внутри окна — перетаскивать окно
"
            "• ЛКМ у правого-нижнего угла — менять размер
"
            "• ЛКМ на фоне — панорамирование
"
            "• Колёсико мыши — масштаб (zoom)"
        )
        ttk.Label(side_panel, text=hint, justify=tk.LEFT).pack(anchor=tk.W)

        self.canvas.bind("<ButtonPress-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        self.canvas.bind("<Button-4>", lambda e: self._zoom_at(e.x, e.y, 1.15))
        self.canvas.bind("<Button-5>", lambda e: self._zoom_at(e.x, e.y, 1 / 1.15))

    def on_open_file(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.load_text_data(f.read(), show_popup=True)
        except Exception as exc:
            messagebox.showerror("Ошибка чтения файла", str(exc))

    def world_to_screen(self, wx: float, wy: float) -> Point:
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        sx = 0.5 * cw + (wx - self.view_cx) * self.scale
        sy = 0.5 * ch - (wy - self.view_cy) * self.scale
        return (sx, sy)

    def screen_to_world(self, sx: float, sy: float) -> Point:
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        wx = self.view_cx + (sx - 0.5 * cw) / self.scale
        wy = self.view_cy - (sy - 0.5 * ch) / self.scale
        return (wx, wy)

    def _zoom_at(self, sx: float, sy: float, factor: float) -> None:
        wx_before, wy_before = self.screen_to_world(sx, sy)
        self.scale = max(0.05, min(50.0, self.scale * factor))
        wx_after, wy_after = self.screen_to_world(sx, sy)
        self.view_cx += wx_before - wx_after
        self.view_cy += wy_before - wy_after

    def on_mouse_wheel(self, event: tk.Event) -> None:
        factor = 1.15 if event.delta > 0 else 1 / 1.15
        self._zoom_at(event.x, event.y, factor)

    def on_mouse_down(self, event: tk.Event) -> None:
        wx, wy = self.screen_to_world(event.x, event.y)
        self.drag_start_world = (wx, wy)
        self.drag_start_win = RectWindow(self.win.xmin, self.win.ymin, self.win.xmax, self.win.ymax)
        self.drag_start_view = (self.view_cx, self.view_cy)

        handle_r = 12.0 / max(0.1, self.scale)
        if abs(wx - self.win.xmax) <= handle_r and abs(wy - self.win.ymin) <= handle_r:
            self.drag_target = "resize_se"
        elif point_in_rect_eps(wx, wy, self.win):
            self.drag_target = "win"
        else:
            self.drag_target = "pan"

    def on_mouse_drag(self, event: tk.Event) -> None:
        wx, wy = self.screen_to_world(event.x, event.y)
        dx = wx - self.drag_start_world[0]
        dy = wy - self.drag_start_world[1]

        if self.drag_target == "win" and self.drag_start_win is not None:
            w0 = self.drag_start_win
            self.win = RectWindow(w0.xmin + dx, w0.ymin + dy, w0.xmax + dx, w0.ymax + dy)
        elif self.drag_target == "resize_se" and self.drag_start_win is not None:
            w0 = self.drag_start_win
            nx = max(w0.xmin + 10.0, w0.xmax + dx)
            ny = min(w0.ymax - 10.0, w0.ymin + dy)
            self.win = RectWindow(w0.xmin, ny, nx, w0.ymax)
        elif self.drag_target == "pan":
            self.view_cx = self.drag_start_view[0] - dx
            self.view_cy = self.drag_start_view[1] - dy

    def on_mouse_up(self, _event: tk.Event) -> None:
        self.drag_target = None

    def _draw_coordinate_system(self) -> None:
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())

        raw_step = 90.0 / max(0.05, self.scale)
        mag = 10 ** math.floor(math.log10(max(1e-6, raw_step)))
        for mult in (1, 2, 5, 10):
            step = mult * mag
            if step * self.scale >= 60:
                break
        else:
            step = 10 * mag

        w_left, w_top = self.screen_to_world(0, 0)
        w_right, w_bottom = self.screen_to_world(cw, ch)

        gx = math.floor(w_left / step) * step
        while gx <= w_right:
            sx, _ = self.world_to_screen(gx, 0)
            is_axis = eq_eps(gx, 0.0, 1e-5)
            self.canvas.create_line(
                sx,
                0,
                sx,
                ch,
                fill="#475569" if is_axis else "#1e293b",
                width=2 if is_axis else 1,
            )
            if not is_axis:
                self.canvas.create_text(
                    sx + 3, ch - 12, text=f"{gx:g}", fill="#64748b", font=("Consolas", 8), anchor="w"
                )
            gx += step

        gy = math.floor(w_bottom / step) * step
        while gy <= w_top:
            _, sy = self.world_to_screen(0, gy)
            is_axis = eq_eps(gy, 0.0, 1e-5)
            self.canvas.create_line(
                0,
                sy,
                cw,
                sy,
                fill="#475569" if is_axis else "#1e293b",
                width=2 if is_axis else 1,
            )
            if not is_axis:
                self.canvas.create_text(
                    6, sy - 8, text=f"{gy:g}", fill="#64748b", font=("Consolas", 8), anchor="w"
                )
            gy += step

    def _draw_window(self) -> None:
        x0, y1 = self.world_to_screen(self.win.xmin, self.win.ymax)
        x1, y0 = self.world_to_screen(self.win.xmax, self.win.ymin)
        self.canvas.create_rectangle(x0, y1, x1, y0, outline="#38bdf8", width=2, dash=(6, 3))
        self.canvas.create_rectangle(x1 - 5, y0 - 5, x1 + 5, y0 + 5, fill="#38bdf8", outline="")

    def _draw_segment(self, seg: Segment, color: str, width: int = 2) -> None:
        p1 = self.world_to_screen(seg.x1, seg.y1)
        p2 = self.world_to_screen(seg.x2, seg.y2)
        if seg.is_degenerate_point():
            r = max(3, width + 1)
            self.canvas.create_oval(p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r, fill=color, outline=color)
        else:
            self.canvas.create_line(p1[0], p1[1], p2[0], p2[1], fill=color, width=width)

    def _draw_polygon_ring(
        self,
        ring: List[Point],
        outline: str,
        fill: str = "",
        width: int = 2,
        dash: Optional[Tuple[int, int]] = None,
    ) -> None:
        if len(ring) < 2:
            return
        flat: List[float] = []
        for vx, vy in ring:
            sx, sy = self.world_to_screen(vx, vy)
            flat.extend([sx, sy])
        kw = {"outline": outline, "width": width}
        if fill:
            kw["fill"] = fill
        if dash:
            kw["dash"] = dash
        self.canvas.create_polygon(flat, **kw)

    def _schedule_loop(self) -> None:
        now = time.perf_counter()
        dt = max(1e-4, now - self._last_frame_ts)
        self._last_frame_ts = now
        inst_fps = 1.0 / dt
        self._fps = 0.85 * self._fps + 0.15 * inst_fps

        if self.auto_move_var.get():
            self._anim_phase += dt * 1.1
            hw = 0.5 * self.win.width
            hh = 0.5 * self.win.height
            cx = 550.0 * math.cos(self._anim_phase)
            cy = 420.0 * math.sin(1.4 * self._anim_phase)
            self.win = RectWindow(cx - hw, cy - hh, cx + hw, cy + hh)

        self._render_frame()
        self.root.after(16, self._schedule_loop)

    def _render_frame(self) -> None:
        self.canvas.delete("all")
        self._draw_coordinate_system()
        self._draw_window()

        mode = self.mode_var.get()
        info_lines = [
            f"FPS: {self._fps:5.1f} (target 60)",
            f"EPS: {EPS:.0e}",
            f"Window: [{self.win.xmin:.1f}, {self.win.ymin:.1f}] .. [{self.win.xmax:.1f}, {self.win.ymax:.1f}]",
            f"Scale: {self.scale:.2f} px/unit",
            "-" * 34,
        ]

        if mode == "quadtree_500k" and self.quadtree is not None:
            clipped, qst, op_lb = self.quadtree.query_clip(self.win, liang_barsky_clip)
            for s in clipped[:4000]:
                self._draw_segment(s, "#22c55e", width=2)
            info_lines.extend([
                "Режим: Quadtree + AABB + LB",
                f"Всего в индексе: {qst.total_segments:,}",
                f"Построение QT:   {qst.build_ms:.2f} мс",
                f"Глубина QT:      {qst.max_depth_reached}/{self.quadtree.max_depth}",
                f"Запрос QT:       {qst.query_ms:.3f} мс",
                f"Узлов посещено:  {qst.nodes_visited}",
                f"Кандидатов:      {qst.candidate_segments}",
                f"Отсечено AABB:   {qst.aabb_rejected}",
                f"Видимых частей:  {qst.clipped_segments}",
                f"LB mul/div:      {op_lb.mul}/{op_lb.div}",
            ])

        elif mode == "liang_barsky_vs_cs":
            st_lb = OpStats()
            st_cs = OpStats()
            visible_lb: List[Segment] = []
            for s in self.file_segments:
                self._draw_segment(s, "#64748b", width=1)
                c_lb = liang_barsky_clip(s, self.win, st_lb)
                cohen_sutherland_clip(s, self.win, st_cs)
                if c_lb is not None:
                    visible_lb.append(c_lb)
            for c_s in visible_lb:
                self._draw_segment(c_s, "#22c55e", width=3)
            info_lines.extend([
                "Режим: Лианг–Барски vs Сазерленд–Коэн",
                f"Исходных отрезков: {len(self.file_segments)}",
                f"Видимых частей:    {len(visible_lb)}",
                f"LB: mul={st_lb.mul}, div={st_lb.div}, cmp={st_lb.comparisons}",
                f"CS: mul={st_cs.mul}, div={st_cs.div}, cmp={st_cs.comparisons}",
            ])

        elif mode == "convex_poly_seg":
            self._draw_polygon_ring(self.convex_poly.vertices, outline="#f59e0b", width=2)
            st_cv = OpStats()
            vis_cnt = 0
            for s in self.file_segments:
                self._draw_segment(s, "#64748b", width=1)
                res = clip_segment_convex_polygon(s, self.convex_poly, st_cv)
                if res is not None:
                    self._draw_segment(res, "#a855f7", width=3)
                    vis_cnt += 1
            info_lines.extend([
                "Режим: Выпуклый многоугольник (Вар. 2)",
                f"Вершин отсекателя: {len(self.convex_poly.vertices)}",
                f"Видимых отрезков:  {vis_cnt}",
                f"mul={st_cv.mul}, div={st_cv.div}, cmp={st_cv.comparisons}",
            ])

        elif mode == "weiler_atherton_poly":
            self._draw_polygon_ring(self.subj_poly.vertices, outline="#94a3b8", width=2, dash=(4, 2))
            for h in self.subj_poly.holes:
                self._draw_polygon_ring(h, outline="#f43f5e", width=1, dash=(2, 2))

            win_poly = Polygon(
                vertices=[
                    (self.win.xmin, self.win.ymin),
                    (self.win.xmax, self.win.ymin),
                    (self.win.xmax, self.win.ymax),
                    (self.win.xmin, self.win.ymax),
                ],
                label="WinPoly",
            )
            wa_res = weiler_atherton_clip_polygon(self.subj_poly, win_poly)
            if wa_res.vertices:
                self._draw_polygon_ring(wa_res.vertices, outline="#22c55e", fill="#166534", width=2)
            for h in wa_res.holes:
                self._draw_polygon_ring(h, outline="#38bdf8", fill="#0f172a", width=2)

            info_lines.extend([
                "Режим: Уайлер–Атертон (вогнутость/дыры)",
                f"Исходный полигон: v={len(self.subj_poly.vertices)}, holes={len(self.subj_poly.holes)}",
                f"Результат WA:     v={len(wa_res.vertices)}, holes/parts={len(wa_res.holes)}",
            ])

        self.stats_text.delete("1.0", tk.END)
        self.stats_text.insert(tk.END, "
".join(info_lines))

    def open_corner_cases_window(self) -> None:
        rows = build_corner_case_table(self.win, self.convex_poly, self.subj_poly)

        dlg = tk.Toplevel(self.root)
        dlg.title("Таблица тест-кейсов (вырожденные случаи, EPS = 1e-7)")
        dlg.geometry("920x320")

        cols = ("case", "input", "lb", "cs", "status")
        tree = ttk.Treeview(dlg, columns=cols, show="headings", height=10)
        tree.heading("case", text="Вырожденный случай / Маркер")
        tree.heading("input", text="Входные данные")
        tree.heading("lb", text="Лианг–Барски / PolyClip")
        tree.heading("cs", text="Сазерленд–Коэн / Доп.")
        tree.heading("status", text="Статус")

        tree.column("case", width=290)
        tree.column("input", width=220)
        tree.column("lb", width=180)
        tree.column("cs", width=150)
        tree.column("status", width=70)

        for r in rows:
            tree.insert("", tk.END, values=(r["case"], r["input"], r["lb"], r["cs"], r["status"]))
        tree.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

    def open_report_window(self) -> None:
        data = run_analytical_benchmarks(self.stream_segments, self.win)
        dlg = tk.Toplevel(self.root)
        dlg.title("Аналитический отчёт и графики (9–10 баллов)")
        dlg.geometry("780x560")

        txt = tk.Text(dlg, height=22, font=("Consolas", 9))
        txt.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        txt.insert(tk.END, data["report_text"])

        if data["chart_path"]:
            ttk.Label(dlg, text=f"Графики сохранены в файл: {data['chart_path']}").pack(pady=(0, 8))
        else:
            ttk.Label(dlg, text="Установите matplotlib для сохранения PNG-графиков.").pack(pady=(0, 8))
