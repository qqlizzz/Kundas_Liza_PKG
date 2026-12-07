import math
import time
import tkinter as tk
from tkinter import ttk, messagebox

from math3d import Vec3, Mat4
from mesh_generator import ProceduralGearMesh
from rasterizer import SoftwareRenderer


class Lab6App:
    def __init__(self, root):
        self.root = root
        self.root.title("ЛР №6 — Генератор 3D-детали, преобразования и Z-буфер (Вариант 2)")
        self.root.geometry("1420x880")
        self.root.minsize(1200, 760)

        self.mesh = ProceduralGearMesh(seed=42, axial_segments=1)
        self.model_mat = Mat4.identity()

        self.cam_yaw = 35.0
        self.cam_pitch = 25.0
        self.cam_dist = 340.0
        self.cam_fov = 50.0
        self.drag_start = None

        self.persp_w = 560
        self.persp_h = 460
        self.renderer = SoftwareRenderer(self.persp_w, self.persp_h)
        self.photo_img = None

        self._build_ui()
        self.render_all()

    def _build_ui(self):
        main_pane = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True)

        ctrl_container = ttk.Frame(main_pane, width=410)
        main_pane.add(ctrl_container, weight=0)

        ctrl_canvas = tk.Canvas(ctrl_container, width=395, highlightthickness=0)
        scrollbar = ttk.Scrollbar(ctrl_container, orient=tk.VERTICAL, command=ctrl_canvas.yview)
        self.ctrl_frame = ttk.Frame(ctrl_canvas)
        self.ctrl_frame.bind(
            "<Configure>",
            lambda e: ctrl_canvas.configure(scrollregion=ctrl_canvas.bbox("all")),
        )
        ctrl_canvas.create_window((0, 0), window=self.ctrl_frame, anchor="nw")
        ctrl_canvas.configure(yscrollcommand=scrollbar.set)
        ctrl_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        view_frame = ttk.Frame(main_pane)
        main_pane.add(view_frame, weight=1)

        view_frame.rowconfigure(0, weight=3)
        view_frame.rowconfigure(1, weight=2)
        view_frame.columnconfigure(0, weight=3)
        view_frame.columnconfigure(1, weight=2)

        self.canvas_persp = tk.Canvas(view_frame, bg="#141820", highlightthickness=1, highlightbackground="#3a4252")
        self.canvas_persp.grid(row=0, column=0, sticky="nsew", padx=3, pady=3)
        self.canvas_persp.bind("<ButtonPress-1>", self._on_mouse_down)
        self.canvas_persp.bind("<B1-Motion>", self._on_mouse_drag)
        self.canvas_persp.bind("<MouseWheel>", self._on_mouse_wheel)
        self.canvas_persp.bind("<Button-4>", lambda e: self._zoom_camera(-25.0))
        self.canvas_persp.bind("<Button-5>", lambda e: self._zoom_camera(25.0))

        self.canvas_xy = tk.Canvas(view_frame, bg="#1b202b", highlightthickness=1, highlightbackground="#3a4252")
        self.canvas_xy.grid(row=0, column=1, sticky="nsew", padx=3, pady=3)

        self.canvas_xz = tk.Canvas(view_frame, bg="#1b202b", highlightthickness=1, highlightbackground="#3a4252")
        self.canvas_xz.grid(row=1, column=0, sticky="nsew", padx=3, pady=3)

        self.canvas_yz = tk.Canvas(view_frame, bg="#1b202b", highlightthickness=1, highlightbackground="#3a4252")
        self.canvas_yz.grid(row=1, column=1, sticky="nsew", padx=3, pady=3)

        for c in (self.canvas_xy, self.canvas_xz, self.canvas_yz):
            c.bind("<Configure>", lambda e: self.render_ortho_views())

        self._build_controls()

    def _build_controls(self):
        pad = {"padx": 6, "pady": 3}

        gen_box = ttk.LabelFrame(self.ctrl_frame, text="1. Процедурная генерация по Seed")
        gen_box.pack(fill=tk.X, **pad)

        row0 = ttk.Frame(gen_box)
        row0.pack(fill=tk.X, pady=2)
        ttk.Label(row0, text="Seed:").pack(side=tk.LEFT, padx=4)
        self.var_seed = tk.StringVar(value="42")
        ttk.Entry(row0, textvariable=self.var_seed, width=10).pack(side=tk.LEFT, padx=4)
        ttk.Label(row0, text="Сегм. Z:").pack(side=tk.LEFT, padx=4)
        self.var_slices = tk.StringVar(value="1")
        ttk.Spinbox(row0, from_=1, to=24, textvariable=self.var_slices, width=5).pack(side=tk.LEFT, padx=2)
        ttk.Button(row0, text="Сгенерировать", command=self.on_generate).pack(side=tk.LEFT, padx=6)

        self.lbl_params = ttk.Label(gen_box, text="", justify=tk.LEFT, font=("Consolas", 9))
        self.lbl_params.pack(fill=tk.X, padx=4, pady=2)

        topo_box = ttk.LabelFrame(self.ctrl_frame, text="2. Самодиагностика (Эйлер-Пуанкаре и МЦМ)")
        topo_box.pack(fill=tk.X, **pad)
        self.lbl_topo = ttk.Label(topo_box, text="", justify=tk.LEFT, font=("Consolas", 9))
        self.lbl_topo.pack(fill=tk.X, padx=4, pady=2)

        tr_box = ttk.LabelFrame(self.ctrl_frame, text="3. Базовые аффинные преобразования")
        tr_box.pack(fill=tk.X, **pad)

        self.var_dx = tk.StringVar(value="0")
        self.var_dy = tk.StringVar(value="0")
        self.var_dz = tk.StringVar(value="0")
        self._add_vec_row(tr_box, "Перенос (dx, dy, dz):", self.var_dx, self.var_dy, self.var_dz, "Применить T", self.apply_translation)

        self.var_sx = tk.StringVar(value="1.0")
        self.var_sy = tk.StringVar(value="1.0")
        self.var_sz = tk.StringVar(value="1.0")
        self._add_vec_row(tr_box, "Масштаб (Sx, Sy, Sz):", self.var_sx, self.var_sy, self.var_sz, "Применить S", self.apply_scaling)

        self.var_rx = tk.StringVar(value="0")
        self.var_ry = tk.StringVar(value="0")
        self.var_rz = tk.StringVar(value="0")
        self._add_vec_row(tr_box, "Поворот (Rx, Ry, Rz °):", self.var_rx, self.var_ry, self.var_rz, "Применить R", self.apply_euler_rotation)

        arb_box = ttk.LabelFrame(self.ctrl_frame, text="4. Поворот вокруг произвольной оси P1P2")
        arb_box.pack(fill=tk.X, **pad)

        self.var_p1x = tk.StringVar(value="-50")
        self.var_p1y = tk.StringVar(value="-40")
        self.var_p1z = tk.StringVar(value="0")
        self._add_vec_row(arb_box, "Точка P1 (x1, y1, z1):", self.var_p1x, self.var_p1y, self.var_p1z, None, None)

        self.var_p2x = tk.StringVar(value="60")
        self.var_p2y = tk.StringVar(value="50")
        self.var_p2z = tk.StringVar(value="80")
        self._add_vec_row(arb_box, "Точка P2 (x2, y2, z2):", self.var_p2x, self.var_p2y, self.var_p2z, None, None)

        row_ang = ttk.Frame(arb_box)
        row_ang.pack(fill=tk.X, pady=2)
        ttk.Label(row_ang, text="Угол θ (°):").pack(side=tk.LEFT, padx=4)
        self.var_theta = tk.StringVar(value="30")
        ttk.Entry(row_ang, textvariable=self.var_theta, width=8).pack(side=tk.LEFT, padx=4)
        self.var_show_axis = tk.BooleanVar(value=True)
        ttk.Checkbutton(row_ang, text="Ось P1P2", variable=self.var_show_axis, command=self.render_all).pack(side=tk.LEFT, padx=4)
        ttk.Button(row_ang, text="Повернуть вокруг P1P2", command=self.apply_axis_rotation).pack(side=tk.RIGHT, padx=4)

        rend_box = ttk.LabelFrame(self.ctrl_frame, text="5. Освещение Ламберта, Z-буфер и рендер")
        rend_box.pack(fill=tk.X, **pad)

        self.var_lx = tk.StringVar(value="180")
        self.var_ly = tk.StringVar(value="220")
        self.var_lz = tk.StringVar(value="260")
        self._add_vec_row(rend_box, "Источник света L:", self.var_lx, self.var_ly, self.var_lz, "Обновить", self.render_perspective_view)

        row_modes = ttk.Frame(rend_box)
        row_modes.pack(fill=tk.X, pady=2)
        self.var_wireframe = tk.BooleanVar(value=False)
        ttk.Checkbutton(row_modes, text="Каркас (без Z-буф.)", variable=self.var_wireframe, command=self.render_perspective_view).pack(side=tk.LEFT, padx=4)
        self.var_cull = tk.BooleanVar(value=True)
        ttk.Checkbutton(row_modes, text="Back-Face Culling", variable=self.var_cull, command=self.render_perspective_view).pack(side=tk.LEFT, padx=4)

        row_actions = ttk.Frame(rend_box)
        row_actions.pack(fill=tk.X, pady=4)
        ttk.Button(row_actions, text="Сброс преобразований (M = E)", command=self.reset_transforms).pack(side=tk.LEFT, padx=4)
        ttk.Button(row_actions, text="Тест некоммутативности", command=self.test_non_commutativity).pack(side=tk.RIGHT, padx=4)

        mat_box = ttk.LabelFrame(self.ctrl_frame, text="6. Результирующая матрица моделирования M (4×4)")
        mat_box.pack(fill=tk.X, **pad)
        self.lbl_matrix = ttk.Label(mat_box, text="", justify=tk.LEFT, font=("Consolas", 9))
        self.lbl_matrix.pack(fill=tk.X, padx=4, pady=3)

        self.lbl_perf = ttk.Label(self.ctrl_frame, text="Время кадра: 0.0 мс", font=("Consolas", 9))
        self.lbl_perf.pack(fill=tk.X, padx=8, pady=2)

    def _add_vec_row(self, parent, label_text, vx, vy, vz, btn_text, cmd):
        lbl = ttk.Label(parent, text=label_text)
        lbl.pack(anchor="w", padx=4, pady=(2, 0))
        row = ttk.Frame(parent)
        row.pack(fill=tk.X, pady=1)
        for v in (vx, vy, vz):
            ttk.Entry(row, textvariable=v, width=7).pack(side=tk.LEFT, padx=3)
        if btn_text and cmd:
            ttk.Button(row, text=btn_text, command=cmd).pack(side=tk.RIGHT, padx=4)

    def _parse_float(self, var, default=0.0):
        try:
            return float(var.get().replace(",", "."))
        except ValueError:
            return default

    def on_generate(self):
        try:
            seed = int(self.var_seed.get())
        except ValueError:
            seed = 42
            self.var_seed.set("42")
        try:
            slices = max(1, min(40, int(self.var_slices.get())))
        except ValueError:
            slices = 1
            self.var_slices.set("1")
        self.mesh = ProceduralGearMesh(seed=seed, axial_segments=slices)
        self.render_all()

    def apply_translation(self):
        dx = self._parse_float(self.var_dx)
        dy = self._parse_float(self.var_dy)
        dz = self._parse_float(self.var_dz)
        self.model_mat = Mat4.translation(dx, dy, dz) @ self.model_mat
        self.render_all()

    def apply_scaling(self):
        sx = self._parse_float(self.var_sx, 1.0)
        sy = self._parse_float(self.var_sy, 1.0)
        sz = self._parse_float(self.var_sz, 1.0)
        self.model_mat = Mat4.scaling(sx, sy, sz) @ self.model_mat
        self.render_all()

    def apply_euler_rotation(self):
        rx = self._parse_float(self.var_rx)
        ry = self._parse_float(self.var_ry)
        rz = self._parse_float(self.var_rz)
        r = Mat4.rotation_z(rz) @ Mat4.rotation_y(ry) @ Mat4.rotation_x(rx)
        self.model_mat = r @ self.model_mat
        self.render_all()

    def apply_axis_rotation(self):
        p1 = (self._parse_float(self.var_p1x), self._parse_float(self.var_p1y), self._parse_float(self.var_p1z))
        p2 = (self._parse_float(self.var_p2x), self._parse_float(self.var_p2y), self._parse_float(self.var_p2z))
        theta = self._parse_float(self.var_theta)
        r_arb = Mat4.rotation_arbitrary_axis(p1, p2, theta)
        self.model_mat = r_arb @ self.model_mat
        self.render_all()

    def reset_transforms(self):
        self.model_mat = Mat4.identity()
        self.cam_yaw = 35.0
        self.cam_pitch = 25.0
        self.cam_dist = 340.0
        self.render_all()

    def test_non_commutativity(self):
        t = Mat4.translation(40.0, 0.0, 0.0)
        r = Mat4.rotation_z(45.0)
        m1 = r @ t
        m2 = t @ r
        p = (10.0, 0.0, 0.0, 1.0)
        res1 = m1.mul_point(p)
        res2 = m2.mul_point(p)
        msg = (
            "Проверка некоммутативности матричных преобразований:"
            "T = перенос на (40, 0, 0), R = поворот Rz(45°)"
            "Исходная точка P = (10, 0, 0, 1)"
            f"1) Сначала T, затем R (M1 = R · T):"
            f"   P' = ({res1[0]:.2f}, {res1[1]:.2f}, {res1[2]:.2f})"
            f"2) Сначала R, затем T (M2 = T · R):"
            f"   P'' = ({res2[0]:.2f}, {res2[1]:.2f}, {res2[2]:.2f})"
            "Вывод: R · T != T · R, порядок перемножения матриц критичен."
        )
        messagebox.showinfo("Некоммутативность матриц 4×4", msg)

    def _on_mouse_down(self, event):
        self.drag_start = (event.x, event.y)

    def _on_mouse_drag(self, event):
        if self.drag_start is None:
            return
        dx = event.x - self.drag_start[0]
        dy = event.y - self.drag_start[1]
        self.drag_start = (event.x, event.y)
        self.cam_yaw -= dx * 0.5
        self.cam_pitch = max(-85.0, min(85.0, self.cam_pitch + dy * 0.5))
        self.render_perspective_view()

    def _on_mouse_wheel(self, event):
        step = -25.0 if event.delta > 0 else 25.0
        self._zoom_camera(step)

    def _zoom_camera(self, delta):
        self.cam_dist = max(110.0, min(900.0, self.cam_dist + delta))
        self.render_perspective_view()

    def _update_info_panels(self):
        p = self.mesh.params
        self.lbl_params.config(
            text=(
                f"Зубья N={p['N']}, Отверстие M={p['M']}-уг., H={p['H']}"
                f"R_out={p['R_out']}, R_in={p['R_in']}, r_hole={p['r_hole']}"
                f"Сдвиг=({p['dx']}, {p['dy']}), Twist={p['twist']}°, Taper={p['k_taper']}"
            )
        )
        metrics = self.mesh.compute_metrics(self.model_mat)
        cx, cy, cz = metrics["centroid"]
        status = "OK (g=1)" if metrics["euler"] == 0 else "ОШИБКА"
        self.lbl_topo.config(
            text=(
                f"V={metrics['V']}  E={metrics['E']}  F={metrics['F']}"
                f"V - E + F = {metrics['euler']} [{status}]"
                f"Центр масс: ({cx:.2f}, {cy:.2f}, {cz:.2f})"
                f"Площадь поверхности: {metrics['area']:.2f}"
            )
        )
        rows = []
        for r in self.model_mat.m:
            rows.append(f"[{r[0]:7.3f} {r[1]:7.3f} {r[2]:7.3f} {r[3]:7.2f}]")
        self.lbl_matrix.config(text="".join(rows))

    def render_all(self):
        self._update_info_panels()
        self.render_perspective_view()
        self.render_ortho_views()

    def render_perspective_view(self):
        t0 = time.perf_counter()
        cw = self.canvas_persp.winfo_width()
        ch = self.canvas_persp.winfo_height()
        if cw > 50 and ch > 50:
            self.persp_w = min(640, cw)
            self.persp_h = min(520, ch)
        self.renderer.resize(self.persp_w, self.persp_h)

        yaw_r = math.radians(self.cam_yaw)
        pitch_r = math.radians(self.cam_pitch)
        ex = self.cam_dist * math.cos(pitch_r) * math.sin(yaw_r)
        ey = self.cam_dist * math.sin(pitch_r)
        ez = self.cam_dist * math.cos(pitch_r) * math.cos(yaw_r)
        eye = Vec3(ex, ey, ez)
        target = Vec3(0.0, 0.0, self.mesh.params["H"] * 0.4)
        up = Vec3(0.0, 1.0, 0.0)

        view_mat = Mat4.look_at(eye, target, up)
        aspect = self.persp_w / max(1, self.persp_h)
        proj_mat = Mat4.perspective(self.cam_fov, aspect, 10.0, 2000.0)

        light_pos = Vec3(
            self._parse_float(self.var_lx, 180.0),
            self._parse_float(self.var_ly, 220.0),
            self._parse_float(self.var_lz, 260.0),
        )
        p1 = (self._parse_float(self.var_p1x), self._parse_float(self.var_p1y), self._parse_float(self.var_p1z))
        p2 = (self._parse_float(self.var_p2x), self._parse_float(self.var_p2y), self._parse_float(self.var_p2z))

        cbuf, edges_2d, axis_2d = self.renderer.render_perspective(
            self.mesh,
            self.model_mat,
            view_mat,
            proj_mat,
            eye,
            light_pos,
            axis_p1=p1 if self.var_show_axis.get() else None,
            axis_p2=p2 if self.var_show_axis.get() else None,
            wireframe=self.var_wireframe.get(),
            backface_cull=self.var_cull.get(),
        )

        self.canvas_persp.delete("all")
        w, h = self.persp_w, self.persp_h
        ox = max(0, (cw - w) // 2) if cw > 50 else 0
        oy = max(0, (ch - h) // 2) if ch > 50 else 0

        if cbuf is not None:
            self.photo_img = tk.PhotoImage(width=w, height=h)
            bg_hex = "#141820"
            rows_str = []
            for y in range(h):
                row_slice = cbuf[y * w : (y + 1) * w]
                row_colors = " ".join(c if c is not None else bg_hex for c in row_slice)
                rows_str.append("{" + row_colors + "}")
            self.photo_img.put(" ".join(rows_str))
            self.canvas_persp.create_image(ox, oy, image=self.photo_img, anchor="nw")
        else:
            for x0, y0, x1, y1 in edges_2d:
                self.canvas_persp.create_line(ox + x0, oy + y0, ox + x1, oy + y1, fill="#58b4e8", width=1)

        if axis_2d is not None:
            ax0, ay0, ax1, ay1 = axis_2d
            self.canvas_persp.create_line(
                ox + ax0, oy + ay0, ox + ax1, oy + ay1, fill="#ff5555", width=2, dash=(6, 4)
            )
            self.canvas_persp.create_text(
                ox + ax1 + 8, oy + ay1, text="Ось P1P2", fill="#ff7777", anchor="w", font=("Arial", 9, "bold")
            )

        self.canvas_persp.create_text(
            10,
            10,
            text="Перспективная проекция (ЛКМ — орбитальный облет, Колесо — зум)",
            fill="#d0d8e8",
            anchor="nw",
            font=("Arial", 9, "bold"),
        )
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.lbl_perf.config(text=f"Время рендера кадра: {dt_ms:.1f} мс")

    def render_ortho_views(self):
        transformed = []
        for v in self.mesh.vertices:
            tx, ty, tz, tw = self.model_mat.mul_point(v)
            if abs(tw) > 1e-12:
                tx, ty, tz = tx / tw, ty / tw, tz / tw
            transformed.append((tx, ty, tz))

        p1 = (self._parse_float(self.var_p1x), self._parse_float(self.var_p1y), self._parse_float(self.var_p1z))
        p2 = (self._parse_float(self.var_p2x), self._parse_float(self.var_p2y), self._parse_float(self.var_p2z))

        self._draw_single_ortho(self.canvas_xy, transformed, 0, 1, "Вид спереди (Oxy)", "X", "Y", p1, p2)
        self._draw_single_ortho(self.canvas_xz, transformed, 0, 2, "Вид сверху (Oxz)", "X", "Z", p1, p2)
        self._draw_single_ortho(self.canvas_yz, transformed, 1, 2, "Вид сбоку (Oyz)", "Y", "Z", p1, p2)

    def _draw_single_ortho(self, canvas, pts, ix, iy, title, lbl_x, lbl_y, p1, p2):
        canvas.delete("all")
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w < 30 or h < 30:
            w, h = 380, 280

        xs = [p[ix] for p in pts]
        ys = [p[iy] for p in pts]
        min_x, max_x = min(xs + [-110.0]), max(xs + [110.0])
        min_y, max_y = min(ys + [-110.0]), max(ys + [110.0])
        span = max(max_x - min_x, max_y - min_y, 1.0)
        scale = 0.76 * min(w, h) / span
        mid_x = 0.5 * (min_x + max_x)
        mid_y = 0.5 * (min_y + max_y)

        def to_scr(x, y):
            return (w * 0.5 + (x - mid_x) * scale, h * 0.5 - (y - mid_y) * scale)

        ox, oy = to_scr(0.0, 0.0)
        grid_step = 50.0
        for k in range(-6, 7):
            gx, _ = to_scr(k * grid_step, 0.0)
            _, gy = to_scr(0.0, k * grid_step)
            canvas.create_line(gx, 0, gx, h, fill="#262d3d")
            canvas.create_line(0, gy, w, gy, fill="#262d3d")

        canvas.create_line(0, oy, w, oy, fill="#6c7a96", width=1, arrow=tk.LAST)
        canvas.create_line(ox, h, ox, 0, fill="#6c7a96", width=1, arrow=tk.LAST)
        canvas.create_text(w - 14, oy - 10, text=lbl_x, fill="#a5b4cf", font=("Arial", 8, "bold"))
        canvas.create_text(ox + 12, 12, text=lbl_y, fill="#a5b4cf", font=("Arial", 8, "bold"))

        for a, b in self.mesh.edges:
            x0, y0 = to_scr(pts[a][ix], pts[a][iy])
            x1, y1 = to_scr(pts[b][ix], pts[b][iy])
            canvas.create_line(x0, y0, x1, y1, fill="#7ec8e3", width=1)

        if self.var_show_axis.get():
            ax0, ay0 = to_scr(p1[ix], p1[iy])
            ax1, ay1 = to_scr(p2[ix], p2[iy])
            canvas.create_line(ax0, ay0, ax1, ay1, fill="#ff5555", width=2, dash=(5, 3))

        canvas.create_text(8, 8, text=title, fill="#d0d8e8", anchor="nw", font=("Arial", 9, "bold"))
