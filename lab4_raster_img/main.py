import math
import random
import time
import tkinter as tk
from tkinter import ttk
import traceback

try:
    import matplotlib

    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure

    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


def _cell_rect(canvas, col, row, scale, fill, outline="", stipple=""):
    x0 = col * scale
    y0 = row * scale
    canvas.create_rectangle(
        x0, y0, x0 + scale, y0 + scale,
        fill=fill, outline=outline, stipple=stipple
    )


def _gray_hex(intensity):
    """Переводит интенсивность [0..1] в оттенок серого от белого (#ffffff) к чёрному (#111111)."""
    val = max(0.0, min(1.0, float(intensity)))
    g = int(round(255.0 * (1.0 - val)))
    return f"#{g:02x}{g:02x}{g:02x}"


def draw_step_by_step(canvas, x1, y1, x2, y2, color="black", scale=20):
    """Простейший алгоритм через уравнение прямой y = kx + b"""
    dx = x2 - x1
    dy = y2 - y1

    if dx == 0 and dy == 0:
        _cell_rect(canvas, x1, y1, scale, color)
        return

    if dx == 0:
        for y in range(min(y1, y2), max(y1, y2) + 1):
            _cell_rect(canvas, x1, y, scale, color)
        return

    k = dy / dx
    b = y1 - k * x1

    if abs(k) <= 1:
        start, end = (x1, x2) if x1 < x2 else (x2, x1)
        for x in range(start, end + 1):
            y = round(k * x + b)
            _cell_rect(canvas, x, y, scale, color)
    else:
        start, end = (y1, y2) if y1 < y2 else (y2, y1)
        for y in range(start, end + 1):
            x = round((y - b) / k)
            _cell_rect(canvas, x, y, scale, color)


def draw_dda(canvas, x1, y1, x2, y2, color="blue", scale=20):
    """ЦДА: целое число шагов, дробные приращения, округление через +0.5"""
    dx = x2 - x1
    dy = y2 - y1
    steps = max(abs(dx), abs(dy))

    if steps == 0:
        _cell_rect(canvas, x1, y1, scale, color)
        return

    x_inc = dx / steps
    y_inc = dy / steps

    x = float(x1) + 0.5
    y = float(y1) + 0.5

    for _ in range(int(steps) + 1):
        px = int(x)
        py = int(y)
        _cell_rect(canvas, px, py, scale, color)
        x += x_inc
        y += y_inc


def draw_bresenham_line(canvas, x1, y1, x2, y2, color="red", scale=20):
    """Обобщённый алгоритм Брезенхема для отрезка"""
    dx = abs(x2 - x1)
    dy = abs(y2 - y1)
    sx = 1 if x1 < x2 else -1
    sy = 1 if y1 < y2 else -1
    err = dx - dy

    while True:
        _cell_rect(canvas, x1, y1, scale, color)
        if x1 == x2 and y1 == y2:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x1 += sx
        if e2 < dx:
            err += dx
            y1 += sy


def draw_wu_line(canvas, x1, y1, x2, y2, scale=20):
    """Алгоритм Ву: сглаживание за счёт расчёта веса соседних пикселей"""
    def fpart(val):
        return val - math.floor(val)

    def rfpart(val):
        return 1.0 - fpart(val)

    x0, y0, x1f, y1f = float(x1), float(y1), float(x2), float(y2)
    steep = abs(y1f - y0) > abs(x1f - x0)
    if steep:
        x0, y0 = y0, x0
        x1f, y1f = y1f, x1f
    if x0 > x1f:
        x0, x1f = x1f, x0
        y0, y1f = y1f, y0

    dx = x1f - x0
    dy = y1f - y0
    gradient = dy / dx if dx != 0 else 1.0

    # Первая конечная точка
    xend = round(x0)
    yend = y0 + gradient * (xend - x0)
    xgap = rfpart(x0 + 0.5)
    xpxl1 = int(xend)
    ypxl1 = int(math.floor(yend))
    if steep:
        _cell_rect(canvas, ypxl1, xpxl1, scale, _gray_hex(rfpart(yend) * xgap), outline="#d0d0d0")
        _cell_rect(canvas, ypxl1 + 1, xpxl1, scale, _gray_hex(fpart(yend) * xgap), outline="#d0d0d0")
    else:
        _cell_rect(canvas, xpxl1, ypxl1, scale, _gray_hex(rfpart(yend) * xgap), outline="#d0d0d0")
        _cell_rect(canvas, xpxl1, ypxl1 + 1, scale, _gray_hex(fpart(yend) * xgap), outline="#d0d0d0")
    intery = yend + gradient

    # Вторая конечная точка
    xend = round(x1f)
    yend = y1f + gradient * (xend - x1f)
    xgap = fpart(x1f + 0.5)
    xpxl2 = int(xend)
    ypxl2 = int(math.floor(yend))
    if steep:
        _cell_rect(canvas, ypxl2, xpxl2, scale, _gray_hex(rfpart(yend) * xgap), outline="#d0d0d0")
        _cell_rect(canvas, ypxl2 + 1, xpxl2, scale, _gray_hex(fpart(yend) * xgap), outline="#d0d0d0")
    else:
        _cell_rect(canvas, xpxl2, ypxl2, scale, _gray_hex(rfpart(yend) * xgap), outline="#d0d0d0")
        _cell_rect(canvas, xpxl2, ypxl2 + 1, scale, _gray_hex(fpart(yend) * xgap), outline="#d0d0d0")

    # Основной цикл
    if steep:
        for x in range(xpxl1 + 1, xpxl2):
            fy = int(math.floor(intery))
            _cell_rect(canvas, fy, x, scale, _gray_hex(rfpart(intery)), outline="#d0d0d0")
            _cell_rect(canvas, fy + 1, x, scale, _gray_hex(fpart(intery)), outline="#d0d0d0")
            intery += gradient
    else:
        for x in range(xpxl1 + 1, xpxl2):
            fy = int(math.floor(intery))
            _cell_rect(canvas, x, fy, scale, _gray_hex(rfpart(intery)), outline="#d0d0d0")
            _cell_rect(canvas, x, fy + 1, scale, _gray_hex(fpart(intery)), outline="#d0d0d0")
            intery += gradient


def draw_bresenham_circle(canvas, xc, yc, r, color="green", scale=20):
    """Целочисленный алгоритм Брезенхема для окружности"""
    r = abs(int(r))
    if r == 0:
        _cell_rect(canvas, xc, yc, scale, color)
        return

    x = 0
    y = r
    d = 3 - 2 * r

    while x <= y:
        points = [
            (xc + x, yc + y), (xc - x, yc + y),
            (xc + x, yc - y), (xc - x, yc - y),
            (xc + y, yc + x), (xc - y, yc + x),
            (xc + y, yc - x), (xc - y, yc - x),
        ]
        for px, py in points:
            _cell_rect(canvas, px, py, scale, color)

        if d < 0:
            d += 4 * x + 6
        else:
            d += 4 * (x - y) + 10
            y -= 1
        x += 1


def draw_castle_piteway_ellipse(canvas, xc, yc, rx, ry, color="teal", scale=20):
    """Целочисленный алгоритм Кастла-Питвея (midpoint) для эллипса"""
    rx, ry = abs(int(rx)), abs(int(ry))
    if rx == 0 and ry == 0:
        _cell_rect(canvas, xc, yc, scale, color)
        return
    if rx == 0:
        draw_bresenham_line(canvas, xc, yc - ry, xc, yc + ry, color, scale)
        return
    if ry == 0:
        draw_bresenham_line(canvas, xc - rx, yc, xc + rx, yc, color, scale)
        return

    x = 0
    y = ry
    rx2 = rx * rx
    ry2 = ry * ry

    d1 = 4 * ry2 - 4 * rx2 * ry + rx2
    dx = 2 * ry2 * x
    dy = 2 * rx2 * y

    # Область 1
    while dx < dy:
        for px, py in (
            (xc + x, yc + y), (xc - x, yc + y),
            (xc + x, yc - y), (xc - x, yc - y),
        ):
            _cell_rect(canvas, px, py, scale, color)
        x += 1
        dx += 2 * ry2
        if d1 < 0:
            d1 += 4 * dx + 4 * ry2
        else:
            y -= 1
            dy -= 2 * rx2
            d1 += 4 * (dx - dy) + 4 * ry2

    # Область 2
    d2 = ry2 * (2 * x + 1) * (2 * x + 1) + 4 * rx2 * (y - 1) * (y - 1) - 4 * rx2 * ry2
    while y >= 0:
        for px, py in (
            (xc + x, yc + y), (xc - x, yc + y),
            (xc + x, yc - y), (xc - x, yc - y),
        ):
            _cell_rect(canvas, px, py, scale, color)
        y -= 1
        dy -= 2 * rx2
        if d2 > 0:
            d2 += 4 * rx2 - 4 * dy
        else:
            x += 1
            dx += 2 * ry2
            d2 += 4 * (dx - dy) + 4 * rx2


class RasterApp:
    MARGIN = 2  # отступ осей от края холста в клетках
    MIN_SCALE = 5
    MAX_SCALE = 80

    def __init__(self, root):
        self.root = root
        self.root.title("ЛР4: Базовые растровые алгоритмы (на 9–10)")
        self.root.geometry("1120x780")

        self.points = []  # точки в математических координатах (X вправо, Y вверх)
        self.chart_win = None

        # --- верхняя панель управления ---
        ctrl = ttk.Frame(root, padding=(8, 6))
        ctrl.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(ctrl, text="Алгоритм:").pack(side=tk.LEFT)
        self.algo_var = tk.StringVar(value="Брезенхем (Линия)")
        algos = [
            "Пошаговый",
            "ЦДА",
            "Брезенхем (Линия)",
            "Ву (Сглаживание)",
            "Брезенхем (Окружность)",
            "Кастл-Питвей (Эллипс)",
        ]
        combo = ttk.Combobox(
            ctrl, textvariable=self.algo_var, values=algos, state="readonly", width=22
        )
        combo.pack(side=tk.LEFT, padx=5)
        combo.bind("<<ComboboxSelected>>", lambda e: self.redraw())

        ttk.Button(ctrl, text="Сбросить точки", command=self.reset_points).pack(side=tk.LEFT, padx=3)
        ttk.Button(ctrl, text="Пример", command=self.draw_example).pack(side=tk.LEFT, padx=3)
        ttk.Button(ctrl, text="Бенчмарк", command=self.run_benchmark_with_chart).pack(
            side=tk.LEFT, padx=3
        )

        # --- масштаб со стрелками вверх/вниз ---
        ttk.Label(ctrl, text="Масштаб:").pack(side=tk.LEFT, padx=(14, 4))
        self.scale_var = tk.IntVar(value=5)
        self.scale_spin = ttk.Spinbox(
            ctrl,
            from_=self.MIN_SCALE,
            to=self.MAX_SCALE,
            increment=5,
            width=4,
            textvariable=self.scale_var,
            command=self.on_scale_change,
        )
        self.scale_spin.pack(side=tk.LEFT)
        self.scale_spin.bind("<Return>", self.on_scale_change)
        self.scale_spin.bind("<FocusOut>", self.on_scale_change)
        ttk.Label(ctrl, text="px").pack(side=tk.LEFT, padx=(3, 0))

        # --- панель координат точек (ручной ввод + отображение) ---
        pts_bar = ttk.Frame(root, padding=(8, 0, 8, 6))
        pts_bar.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(pts_bar, text="Точка 1 (X1, Y1):").pack(side=tk.LEFT)
        self.x1_entry = ttk.Entry(pts_bar, width=5, justify="right")
        self.x1_entry.pack(side=tk.LEFT, padx=(4, 2))
        self.y1_entry = ttk.Entry(pts_bar, width=5, justify="right")
        self.y1_entry.pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(pts_bar, text="Точка 2 (X2, Y2):").pack(side=tk.LEFT)
        self.x2_entry = ttk.Entry(pts_bar, width=5, justify="right")
        self.x2_entry.pack(side=tk.LEFT, padx=(4, 2))
        self.y2_entry = ttk.Entry(pts_bar, width=5, justify="right")
        self.y2_entry.pack(side=tk.LEFT, padx=(0, 8))

        ttk.Button(pts_bar, text="Построить", command=self.apply_points_from_inputs).pack(
            side=tk.LEFT, padx=(0, 14)
        )
        self.x1_entry.bind("<Return>", lambda e: self.apply_points_from_inputs())
        self.y1_entry.bind("<Return>", lambda e: self.apply_points_from_inputs())
        self.x2_entry.bind("<Return>", lambda e: self.apply_points_from_inputs())
        self.y2_entry.bind("<Return>", lambda e: self.apply_points_from_inputs())

        self.coords_display_var = tk.StringVar(value="P1: — | P2: —")
        ttk.Label(
            pts_bar, textvariable=self.coords_display_var,
            font=("Consolas", 9, "bold"), foreground="#1f3a5f"
        ).pack(side=tk.LEFT)

        # --- статус-бар ---
        self.status_var = tk.StringVar(value="Кликните по сетке или введите X1, Y1 и X2, Y2")
        ttk.Label(
            root, textvariable=self.status_var, relief="sunken", anchor="w"
        ).pack(side=tk.BOTTOM, fill=tk.X)

        # --- холст ---
        self.canvas = tk.Canvas(root, bg="white", cursor="crosshair")
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Motion>", self.on_move)
        self.canvas.bind("<Configure>", lambda e: self.redraw())

        self.root.after(50, self.redraw)

    # ---------- масштаб и синхронизация координат ----------
    def on_scale_change(self, event=None):
        try:
            val = int(round(float(str(self.scale_var.get()).strip().replace(",", "."))))
        except (tk.TclError, ValueError):
            val = self.MIN_SCALE
        clamped = max(self.MIN_SCALE, min(self.MAX_SCALE, val))
        self.scale_var.set(clamped)
        self.redraw()

    def sync_point_inputs(self):
        """Обновляет поля ввода и строку отображения координат по self.points."""
        p1_str = f"({self.points[0][0]}, {self.points[0][1]})" if len(self.points) >= 1 else "—"
        p2_str = f"({self.points[1][0]}, {self.points[1][1]})" if len(self.points) >= 2 else "—"
        self.coords_display_var.set(f"P1: {p1_str}  |  P2: {p2_str}")

        for entry, idx, axis in (
            (self.x1_entry, 0, 0),
            (self.y1_entry, 0, 1),
            (self.x2_entry, 1, 0),
            (self.y2_entry, 1, 1),
        ):
            entry.delete(0, tk.END)
            if len(self.points) > idx:
                entry.insert(0, str(self.points[idx][axis]))

    def apply_points_from_inputs(self):
        raw_x1 = self.x1_entry.get().strip()
        raw_y1 = self.y1_entry.get().strip()
        raw_x2 = self.x2_entry.get().strip()
        raw_y2 = self.y2_entry.get().strip()

        if not (raw_x1 and raw_y1):
            self.status_var.set("Введите координаты первой точки X1 и Y1.")
            return

        try:
            x1 = int(raw_x1)
            y1 = int(raw_y1)
        except ValueError:
            self.status_var.set("Ошибка: X1 и Y1 должны быть целыми числами.")
            return

        if raw_x2 or raw_y2:
            if not (raw_x2 and raw_y2):
                self.status_var.set("Введите обе координаты второй точки X2 и Y2.")
                return
            try:
                x2 = int(raw_x2)
                y2 = int(raw_y2)
            except ValueError:
                self.status_var.set("Ошибка: X2 и Y2 должны быть целыми числами.")
                return
            self.points = [(x1, y1), (x2, y2)]
        else:
            self.points = [(x1, y1)]

        self.sync_point_inputs()
        self.redraw()
        if len(self.points) == 1:
            self.status_var.set(f"Задана точка 1: ({x1}, {y1}). Введите X2, Y2 или кликните по сетке.")

    def cells(self):
        s = self.scale_var.get()
        return s, self.canvas.winfo_width(), self.canvas.winfo_height()

    def s2m(self, c, r):
        """клетка экрана (col, row сверху) -> математические (x, y вверх)"""
        s, _, h = self.cells()
        oy = max(self.MARGIN + 1, h // s - self.MARGIN)
        return c - self.MARGIN, oy - 1 - r

    def m2s(self, x, y):
        """математические (x, y) -> клетка экрана (col, row сверху)"""
        s, _, h = self.cells()
        oy = max(self.MARGIN + 1, h // s - self.MARGIN)
        return x + self.MARGIN, oy - 1 - y

    # ---------- обработка мыши ----------
    def on_move(self, event):
        s, _, _ = self.cells()
        x, y = self.s2m(event.x // s, event.y // s)
        need = "точку 2 (или радиус / полуоси)" if len(self.points) == 1 else "точку 1"
        self.status_var.set(f"Курсор: ({x}, {y}) | поставьте {need}")

    def on_click(self, event):
        s, _, _ = self.cells()
        x, y = self.s2m(event.x // s, event.y // s)

        if len(self.points) >= 2:
            self.points = []
        self.points.append((x, y))
        self.sync_point_inputs()
        self.redraw()

        if len(self.points) == 1:
            self.status_var.set(f"Точка 1: ({x}, {y}). Поставьте вторую точку.")
        else:
            self.status_var.set(
                f"Точка 2: ({x}, {y}). Фигура построена. Следующий клик — новая фигура."
            )

    def reset_points(self):
        self.points = []
        self.sync_point_inputs()
        self.status_var.set("Точки сброшены. Кликните: точка 1.")
        self.redraw()

    # ---------- отрисовка ----------
    def redraw(self, *args):
        s, w, h = self.cells()
        if w < 20 or h < 20:
            return
        self.canvas.delete("all")

        # сетка
        for px in range(0, w, s):
            self.canvas.create_line(px, 0, px, h, fill="#e6e6e6")
        for py in range(0, h, s):
            self.canvas.create_line(0, py, w, py, fill="#e6e6e6")

        # оси
        ox_px = self.MARGIN * s
        oy_px = max(self.MARGIN + 1, h // s - self.MARGIN) * s
        self.canvas.create_line(ox_px, 0, ox_px, h, fill="black", width=2)
        self.canvas.create_line(0, oy_px, w, oy_px, fill="black", width=2)

        # подписи
        step = 1 if s >= 14 else (2 if s >= 8 else 5)
        for i in range(0, w // s - self.MARGIN, step):
            self.canvas.create_text(
                ox_px + i * s + s // 2, oy_px + 10,
                text=str(i), font=("Arial", 7), fill="gray"
            )
        for j in range(step, max(1, oy_px // s), step):
            self.canvas.create_text(
                ox_px - 8, oy_px - j * s - s // 2,
                text=str(j), font=("Arial", 7), fill="gray", anchor=tk.E
            )

        # маркеры точек пользователя
        for idx, (x, y) in enumerate(self.points):
            c, r = self.m2s(x, y)
            color = "orange" if idx == 0 else "purple"
            self.canvas.create_rectangle(
                c * s + 2, r * s + 2, (c + 1) * s - 2, (r + 1) * s - 2,
                fill=color, outline="darkred", width=2
            )
            self.canvas.create_text(
                c * s + s // 2, r * s + s // 2,
                text=str(idx + 1), font=("Arial", 8, "bold"), fill="white"
            )

        # фигура
        if len(self.points) == 2:
            self.draw_figure()

    def draw_figure(self):
        s, _, _ = self.cells()
        (x1, y1), (x2, y2) = self.points
        algo = self.algo_var.get()
        try:
            if "Окружность" in algo:
                r = int(round(math.hypot(x2 - x1, y2 - y1)))
                if r == 0:
                    self.status_var.set("Радиус = 0: вторая точка совпала с центром.")
                    return
                c, row = self.m2s(x1, y1)
                draw_bresenham_circle(self.canvas, c, row, r, "green", s)
                self.status_var.set(f"Окружность: центр ({x1}, {y1}), R = {r}")
            elif "Эллипс" in algo:
                rx = abs(x2 - x1)
                ry = abs(y2 - y1)
                c, row = self.m2s(x1, y1)
                draw_castle_piteway_ellipse(self.canvas, c, row, rx, ry, "teal", s)
                self.status_var.set(f"Эллипс: центр ({x1}, {y1}), Rx = {rx}, Ry = {ry}")
            else:
                c1, r1 = self.m2s(x1, y1)
                c2, r2 = self.m2s(x2, y2)
                if "Пошаговый" in algo:
                    draw_step_by_step(self.canvas, c1, r1, c2, r2, "black", s)
                elif "ЦДА" in algo:
                    draw_dda(self.canvas, c1, r1, c2, r2, "blue", s)
                elif "Ву" in algo:
                    draw_wu_line(self.canvas, c1, r1, c2, r2, s)
                    self.status_var.set(f"Отрезок (Ву): ({x1}, {y1}) -> ({x2}, {y2})")
                else:
                    draw_bresenham_line(self.canvas, c1, r1, c2, r2, "red", s)
        except Exception as ex:
            traceback.print_exc()
            self.status_var.set(f"ОШИБКА отрисовки: {ex}")

    def draw_example(self):
        algo = self.algo_var.get()
        if "Окружность" in algo:
            self.points = [(8, 8), (12, 8)]   # R = 4
        elif "Эллипс" in algo:
            self.points = [(10, 9), (16, 12)]  # Rx = 6, Ry = 3
        elif "Ву" in algo:
            self.points = [(2, 2), (14, 7)]
        else:
            self.points = [(2, 2), (9, 7)]
        self.sync_point_inputs()
        self.redraw()
        self.status_var.set("Показан пример. Клик — своя точка 1.")

    def _make_dummy_canvas(self):
        class DummyCanvas:
            def create_rectangle(self, *args, **kwargs):
                pass
        return DummyCanvas()

    def run_benchmark_with_chart(self):
        """Замер времени алгоритмов на случайных наборах и построение графиков в отдельном окне."""
        rng = random.Random(42)
        counts = [1000, 2000, 4000, 6000, 8000]
        lengths = [30, 70, 140, 220, 320]
        n_len = 500

        max_n = counts[-1]
        segments = [
            (
                rng.randint(0, 400), rng.randint(0, 400),
                rng.randint(0, 400), rng.randint(0, 400)
            )
            for _ in range(max_n)
        ]
        circles = [
            (
                rng.randint(80, 320), rng.randint(80, 320),
                rng.randint(5, 60)
            )
            for _ in range(max_n // 2)
        ]
        ellipses = [
            (
                rng.randint(100, 300), rng.randint(100, 300),
                rng.randint(10, 70), rng.randint(8, 50)
            )
            for _ in range(max_n // 2)
        ]

        dummy = self._make_dummy_canvas()
        line_algos = [
            ("Пошаговый", lambda x0, y0, x1, y1: draw_step_by_step(dummy, x0, y0, x1, y1, scale=1)),
            ("ЦДА", lambda x0, y0, x1, y1: draw_dda(dummy, x0, y0, x1, y1, scale=1)),
            ("Брезенхем", lambda x0, y0, x1, y1: draw_bresenham_line(dummy, x0, y0, x1, y1, scale=1)),
            ("Ву", lambda x0, y0, x1, y1: draw_wu_line(dummy, x0, y0, x1, y1, scale=1)),
        ]

        results_count = {name: [] for name, _ in line_algos}
        circle_times = []
        ellipse_times = []

        for n in counts:
            self.status_var.set(f"Бенчмарк по количеству: N = {n}...")
            self.root.update_idletasks()

            for name, fn in line_algos:
                batch = segments[:n]
                t0 = time.perf_counter()
                for x0, y0, x1, y1 in batch:
                    fn(x0, y0, x1, y1)
                results_count[name].append((time.perf_counter() - t0) * 1000.0)

            c_batch = circles[: n // 2]
            t0 = time.perf_counter()
            for xc, yc, r in c_batch:
                draw_bresenham_circle(dummy, xc, yc, r, scale=1)
            circle_times.append((time.perf_counter() - t0) * 1000.0)

            e_batch = ellipses[: n // 2]
            t0 = time.perf_counter()
            for xc, yc, rx, ry in e_batch:
                draw_castle_piteway_ellipse(dummy, xc, yc, rx, ry, scale=1)
            ellipse_times.append((time.perf_counter() - t0) * 1000.0)

        len_batches = {}
        cx, cy = 220, 220
        for length in lengths:
            half = length / 2.0
            arr = []
            for _ in range(n_len):
                ang = rng.uniform(0, 2 * math.pi)
                dx = math.cos(ang) * half
                dy = math.sin(ang) * half
                arr.append((round(cx - dx), round(cy - dy), round(cx + dx), round(cy + dy)))
            len_batches[length] = arr

        results_len = {name: [] for name, _ in line_algos}
        for length in lengths:
            self.status_var.set(f"Бенчмарк по длине отрезка: L = {length} px...")
            self.root.update_idletasks()
            arr = len_batches[length]
            for name, fn in line_algos:
                t0 = time.perf_counter()
                for x0, y0, x1, y1 in arr:
                    fn(x0, y0, x1, y1)
                results_len[name].append((time.perf_counter() - t0) * 1000.0)

        summary = " | ".join(f"{k}: {results_count[k][-1]:.1f} мс" for k, _ in line_algos)
        self.status_var.set(
            f"Готово (N={counts[-1]}): {summary} | Окр(N/2): {circle_times[-1]:.1f} мс | Элл(N/2): {ellipse_times[-1]:.1f} мс"
        )

        if not HAS_MATPLOTLIB:
            self.status_var.set(
                self.status_var.get() + " (для графика установите matplotlib)"
            )
            return

        self._show_benchmark_window(
            counts, results_count, circle_times, ellipse_times, lengths, results_len, n_len
        )

    def _show_benchmark_window(
        self, counts, results_count, circle_times, ellipse_times, lengths, results_len, n_len
    ):
        if self.chart_win is not None and self.chart_win.winfo_exists():
            self.chart_win.destroy()

        win = tk.Toplevel(self.root)
        win.title("Графики производительности алгоритмов")
        win.geometry("960x440")
        self.chart_win = win

        fig = Figure(figsize=(9.6, 4.4), dpi=100, tight_layout=True)

        ax1 = fig.add_subplot(121)
        for name, _ in [
            ("Пошаговый", None),
            ("ЦДА", None),
            ("Брезенхем", None),
            ("Ву", None),
        ]:
            ax1.plot(counts, results_count[name], marker="o", label=name)
        ax1.plot(counts, circle_times, marker="s", linestyle="--", label="Окружность (N/2)")
        ax1.plot(counts, ellipse_times, marker="^", linestyle=":", label="Эллипс (N/2)")
        ax1.set_title("Время от числа примитивов")
        ax1.set_xlabel("N отрезков (окр./элл. = N/2)")
        ax1.set_ylabel("Время (мс)")
        ax1.grid(True)
        ax1.legend(fontsize=8)

        ax2 = fig.add_subplot(122)
        for name, _ in [
            ("Пошаговый", None),
            ("ЦДА", None),
            ("Брезенхем", None),
            ("Ву", None),
        ]:
            ax2.plot(lengths, results_len[name], marker="o", label=name)
        ax2.set_title(f"Время от длины отрезка (N={n_len})")
        ax2.set_xlabel("Длина отрезка (клетки)")
        ax2.set_ylabel("Время (мс)")
        ax2.grid(True)
        ax2.legend(fontsize=8)

        canvas = FigureCanvasTkAgg(fig, master=win)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)


if __name__ == "__main__":
    root = tk.Tk()
    app = RasterApp(root)
    root.mainloop()
