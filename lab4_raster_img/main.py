import math
import random
import sys
import time
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QGraphicsScene,
    QGraphicsView,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

try:
    import matplotlib

    matplotlib.use("Qt5Agg")
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure

    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


# ==========================================
# 1. ВИРТУАЛЬНЫЙ РАСТР (IRasterTarget)
# ==========================================
class VirtualGrid:
    def __init__(self, width=800, height=600):
        self.width = width
        self.height = height
        self.grid = [[0.0 for _ in range(width)] for _ in range(height)]

    def clear(self):
        for y in range(self.height):
            row = self.grid[y]
            for x in range(self.width):
                row[x] = 0.0

    def set_pixel(self, x, y, intensity=1.0):
        ix, iy = int(x), int(y)
        if 0 <= ix < self.width and 0 <= iy < self.height:
            clamped = max(0.0, min(1.0, float(intensity)))
            if clamped > self.grid[iy][ix]:
                self.grid[iy][ix] = clamped

    def get_pixel(self, x, y):
        ix, iy = int(x), int(y)
        if 0 <= ix < self.width and 0 <= iy < self.height:
            return self.grid[iy][ix]
        return 0.0


# ==========================================
# 2. РАСТРОВЫЕ АЛГОРИТМЫ (RasterEngine)
# ==========================================
class RasterEngine:
    @staticmethod
    def step_by_step_line(x0, y0, x1, y1, target):
        """Пошаговый алгоритм растеризации отрезка (y = kx + b)"""
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        dx = x1 - x0
        dy = y1 - y0
        if dx == 0 and dy == 0:
            target.set_pixel(x0, y0, 1.0)
            return

        if abs(dx) >= abs(dy):
            if x0 > x1:
                x0, x1 = x1, x0
                y0, y1 = y1, y0
            k = (y1 - y0) / (x1 - x0)
            b = y0 - k * x0
            for x in range(x0, x1 + 1):
                y = round(k * x + b)
                target.set_pixel(x, y, 1.0)
        else:
            if y0 > y1:
                x0, x1 = x1, x0
                y0, y1 = y1, y0
            k_inv = (x1 - x0) / (y1 - y0)
            b_inv = x0 - k_inv * y0
            for y in range(y0, y1 + 1):
                x = round(k_inv * y + b_inv)
                target.set_pixel(x, y, 1.0)

    @staticmethod
    def dda_line(x0, y0, x1, y1, target):
        """Алгоритм ЦДА (цифрового дифференциального анализатора)"""
        dx = x1 - x0
        dy = y1 - y0
        steps = max(abs(dx), abs(dy))
        if steps == 0:
            target.set_pixel(round(x0), round(y0), 1.0)
            return
        x_inc = dx / steps
        y_inc = dy / steps
        x = float(x0)
        y = float(y0)
        for _ in range(int(steps) + 1):
            target.set_pixel(round(x), round(y), 1.0)
            x += x_inc
            y += y_inc

    @staticmethod
    def bresenham_line(x0, y0, x1, y1, target):
        """Обобщённый целочисленный алгоритм Брезенхема (все 8 октантов)"""
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            target.set_pixel(x0, y0, 1.0)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    @staticmethod
    def wu_line(x0, y0, x1, y1, target):
        """Алгоритм Ву (сглаживание с честным расчётом прозрачности Alpha)"""
        def fpart(val):
            return val - math.floor(val)

        def rfpart(val):
            return 1.0 - fpart(val)

        x0, y0, x1, y1 = float(x0), float(y0), float(x1), float(y1)
        steep = abs(y1 - y0) > abs(x1 - x0)
        if steep:
            x0, y0 = y0, x0
            x1, y1 = y1, x1
        if x0 > x1:
            x0, x1 = x1, x0
            y0, y1 = y1, y0

        dx = x1 - x0
        dy = y1 - y0
        gradient = dy / dx if dx != 0 else 1.0

        # Первая конечная точка
        xend = round(x0)
        yend = y0 + gradient * (xend - x0)
        xgap = rfpart(x0 + 0.5)
        xpxl1 = int(xend)
        ypxl1 = int(math.floor(yend))
        if steep:
            target.set_pixel(ypxl1, xpxl1, rfpart(yend) * xgap)
            target.set_pixel(ypxl1 + 1, xpxl1, fpart(yend) * xgap)
        else:
            target.set_pixel(xpxl1, ypxl1, rfpart(yend) * xgap)
            target.set_pixel(xpxl1, ypxl1 + 1, fpart(yend) * xgap)
        intery = yend + gradient

        # Вторая конечная точка
        xend = round(x1)
        yend = y1 + gradient * (xend - x1)
        xgap = fpart(x1 + 0.5)
        xpxl2 = int(xend)
        ypxl2 = int(math.floor(yend))
        if steep:
            target.set_pixel(ypxl2, xpxl2, rfpart(yend) * xgap)
            target.set_pixel(ypxl2 + 1, xpxl2, fpart(yend) * xgap)
        else:
            target.set_pixel(xpxl2, ypxl2, rfpart(yend) * xgap)
            target.set_pixel(xpxl2, ypxl2 + 1, fpart(yend) * xgap)

        # Основной цикл
        if steep:
            for x in range(xpxl1 + 1, xpxl2):
                floor_y = int(math.floor(intery))
                target.set_pixel(floor_y, x, rfpart(intery))
                target.set_pixel(floor_y + 1, x, fpart(intery))
                intery += gradient
        else:
            for x in range(xpxl1 + 1, xpxl2):
                floor_y = int(math.floor(intery))
                target.set_pixel(x, floor_y, rfpart(intery))
                target.set_pixel(x, floor_y + 1, fpart(intery))
                intery += gradient

    @staticmethod
    def bresenham_circle(xc, yc, r, target):
        """Целочисленный алгоритм Брезенхема для окружности (8-симметрия)"""
        xc, yc, r = int(xc), int(yc), abs(int(r))
        if r == 0:
            target.set_pixel(xc, yc, 1.0)
            return
        x = 0
        y = r
        d = 3 - 2 * r
        while y >= x:
            target.set_pixel(xc + x, yc + y, 1.0)
            target.set_pixel(xc - x, yc + y, 1.0)
            target.set_pixel(xc + x, yc - y, 1.0)
            target.set_pixel(xc - x, yc - y, 1.0)
            target.set_pixel(xc + y, yc + x, 1.0)
            target.set_pixel(xc - y, yc + x, 1.0)
            target.set_pixel(xc + y, yc - x, 1.0)
            target.set_pixel(xc - y, yc - x, 1.0)
            if d < 0:
                d += 4 * x + 6
            else:
                d += 4 * (x - y) + 10
                y -= 1
            x += 1

    @staticmethod
    def castle_piteway_ellipse(xc, yc, rx, ry, target):
        """Полностью целочисленный алгоритм Кастла-Питвея (midpoint) для эллипса"""
        xc, yc = int(xc), int(yc)
        rx, ry = abs(int(rx)), abs(int(ry))
        if rx == 0 and ry == 0:
            target.set_pixel(xc, yc, 1.0)
            return
        if rx == 0:
            RasterEngine.bresenham_line(xc, yc - ry, xc, yc + ry, target)
            return
        if ry == 0:
            RasterEngine.bresenham_line(xc - rx, yc, xc + rx, yc, target)
            return

        x = 0
        y = ry
        rx2 = rx * rx
        ry2 = ry * ry

        # Умножено на 4 для полного исключения вещественной арифметики (без 0.25 и 0.5)
        d1 = 4 * ry2 - 4 * rx2 * ry + rx2
        dx = 2 * ry2 * x
        dy = 2 * rx2 * y

        # Область 1
        while dx < dy:
            target.set_pixel(xc + x, yc + y, 1.0)
            target.set_pixel(xc - x, yc + y, 1.0)
            target.set_pixel(xc + x, yc - y, 1.0)
            target.set_pixel(xc - x, yc - y, 1.0)
            x += 1
            dx += 2 * ry2
            if d1 < 0:
                d1 += 4 * dx + 4 * ry2
            else:
                y -= 1
                dy -= 2 * rx2
                d1 += 4 * (dx - dy) + 4 * ry2

        # Область 2: 4 * (ry^2*(x + 0.5)^2 + rx^2*(y - 1)^2 - rx^2*ry^2)
        d2 = (
            ry2 * (2 * x + 1) * (2 * x + 1)
            + 4 * rx2 * (y - 1) * (y - 1)
            - 4 * rx2 * ry2
        )
        while y >= 0:
            target.set_pixel(xc + x, yc + y, 1.0)
            target.set_pixel(xc - x, yc + y, 1.0)
            target.set_pixel(xc + x, yc - y, 1.0)
            target.set_pixel(xc - x, yc - y, 1.0)
            y -= 1
            dy -= 2 * rx2
            if d2 > 0:
                d2 += 4 * rx2 - 4 * dy
            else:
                x += 1
                dx += 2 * ry2
                d2 += 4 * (dx - dy) + 4 * rx2


# ==========================================
# 3. ОТРИСОВКА РАСТРА (GridPainter)
# ==========================================
class GridPainter(QGraphicsView):
    def __init__(self, grid, parent=None):
        super().__init__(parent)
        self.grid = grid
        self.pixel_size = 1
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.setRenderHint(QPainter.Antialiasing, False)
        self.render_grid()

    def set_pixel_size(self, size):
        self.pixel_size = max(1, int(size))
        self.render_grid()

    def render_grid(self):
        self.scene.clear()
        w = self.grid.width
        h = self.grid.height
        ps = self.pixel_size

        img = QImage(w, h, QImage.Format_ARGB32)
        img.fill(Qt.white)

        for y in range(h):
            row = self.grid.grid[y]
            for x in range(w):
                intensity = row[x]
                if intensity > 0.0:
                    img.setPixelColor(x, y, QColor(0, 0, 0, int(round(intensity * 255))))

        pixmap = QPixmap.fromImage(img).scaled(
            w * ps, h * ps, Qt.IgnoreAspectRatio, Qt.FastTransformation
        )
        self.scene.addPixmap(pixmap)

        if ps >= 6:
            grid_pen = QPen(QColor(215, 215, 215))
            step = 10
            for x in range(0, w + 1, step):
                self.scene.addLine(x * ps, 0, x * ps, h * ps, grid_pen)
            for y in range(0, h + 1, step):
                self.scene.addLine(0, y * ps, w * ps, y * ps, grid_pen)

        self.scene.addLine(0, 0, w * ps, 0, QPen(Qt.red, 2))
        self.scene.addLine(0, 0, 0, h * ps, QPen(Qt.green, 2))

        font = QFont("Arial", 10)
        text_x = self.scene.addText("X", font)
        text_x.setPos(max(0, w * ps - 22), 4)
        text_x.setDefaultTextColor(Qt.red)

        text_y = self.scene.addText("Y", font)
        text_y.setPos(4, max(0, h * ps - 22))
        text_y.setDefaultTextColor(Qt.green)

        rect = QRectF(0, 0, w * ps, h * ps)
        self.scene.setSceneRect(rect)
        self.setSceneRect(rect)


# ==========================================
# 4. ГЛАВНОЕ ОКНО
# ==========================================
class MainWindow(QMainWindow):
    ALGORITHMS = [
        "Пошаговый",
        "ЦДА (DDA)",
        "Брезенхем (Линия)",
        "Ву (Сглаживание)",
        "Брезенхем (Окружность)",
        "Кастл-Питвей (Эллипс)",
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ЛР № 4 — Базовые растровые алгоритмы (на 9–10)")
        self.resize(1280, 760)
        self.grid = VirtualGrid(800, 600)
        self.painter = GridPainter(self.grid)
        self.init_ui()
        self.on_algo_changed(self.algo_combo.currentText())

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)

        algo_group = QGroupBox("Алгоритм")
        algo_layout = QVBoxLayout(algo_group)
        self.algo_combo = QComboBox()
        self.algo_combo.addItems(self.ALGORITHMS)
        self.algo_combo.currentTextChanged.connect(self.on_algo_changed)
        algo_layout.addWidget(self.algo_combo)
        left_layout.addWidget(algo_group)

        coord_group = QGroupBox("Параметры")
        coord_layout = QFormLayout(coord_group)
        self.in_p1 = QLineEdit("50")
        self.in_p2 = QLineEdit("50")
        self.in_p3 = QLineEdit("750")
        self.in_p4 = QLineEdit("550")
        self.lbl_p1 = QLabel("X1:")
        self.lbl_p2 = QLabel("Y1:")
        self.lbl_p3 = QLabel("X2:")
        self.lbl_p4 = QLabel("Y2:")
        coord_layout.addRow(self.lbl_p1, self.in_p1)
        coord_layout.addRow(self.lbl_p2, self.in_p2)
        coord_layout.addRow(self.lbl_p3, self.in_p3)
        coord_layout.addRow(self.lbl_p4, self.in_p4)
        left_layout.addWidget(coord_group)

        btn_layout = QVBoxLayout()
        self.btn_draw = QPushButton("Нарисовать")
        self.btn_draw.clicked.connect(self.draw_single)
        btn_layout.addWidget(self.btn_draw)

        self.btn_fan = QPushButton("Тест (веер отрезков / сглаживание)")
        self.btn_fan.clicked.connect(self.draw_test_fan)
        btn_layout.addWidget(self.btn_fan)

        self.btn_bench = QPushButton("Бенчмарк (100k линий + 50k окр.)")
        self.btn_bench.clicked.connect(self.run_benchmark)
        btn_layout.addWidget(self.btn_bench)

        self.btn_clear = QPushButton("Очистить")
        self.btn_clear.clicked.connect(self.clear_grid)
        btn_layout.addWidget(self.btn_clear)
        left_layout.addLayout(btn_layout)

        zoom_group = QGroupBox("Масштаб")
        zoom_layout = QHBoxLayout(zoom_group)
        self.zoom_spin = QSpinBox()
        self.zoom_spin.setRange(1, 24)
        self.zoom_spin.setValue(1)
        self.zoom_spin.valueChanged.connect(self.change_zoom)
        zoom_layout.addWidget(QLabel("Размер пикселя:"))
        zoom_layout.addWidget(self.zoom_spin)
        left_layout.addWidget(zoom_group)

        self.info_label = QLabel("Время: --")
        self.info_label.setStyleSheet("font-weight: bold; color: #1a5fb4;")
        self.info_label.setWordWrap(True)
        left_layout.addWidget(self.info_label)

        help_text = QLabel(
            "Подсказка: целочисленные координаты (x, y) привязаны к ячейке "
            "[x, y] двумерного массива VirtualGrid; при масштабе ≥ 6 рисуется сетка."
        )
        help_text.setWordWrap(True)
        left_layout.addWidget(help_text)

        left_layout.addStretch()
        left_panel.setFixedWidth(330)

        right_panel = QSplitter(Qt.Vertical)
        right_panel.addWidget(self.painter)

        if HAS_MATPLOTLIB:
            self.figure = Figure(figsize=(8, 3.0), tight_layout=True)
            self.canvas = FigureCanvas(self.figure)
            right_panel.addWidget(self.canvas)
        else:
            placeholder = QLabel(
                "Для отображения графиков установите matplotlib:\npip install matplotlib"
            )
            placeholder.setAlignment(Qt.AlignCenter)
            right_panel.addWidget(placeholder)

        right_panel.setSizes([450, 290])
        layout.addWidget(left_panel)
        layout.addWidget(right_panel)

    def on_algo_changed(self, algo_name):
        if algo_name in ("Пошаговый", "ЦДА (DDA)", "Брезенхем (Линия)", "Ву (Сглаживание)"):
            self.lbl_p1.setText("X1:")
            self.lbl_p2.setText("Y1:")
            self.lbl_p3.setText("X2:")
            self.lbl_p4.setText("Y2:")
            self.in_p4.setEnabled(True)
        elif algo_name == "Брезенхем (Окружность)":
            self.lbl_p1.setText("Центр X:")
            self.lbl_p2.setText("Центр Y:")
            self.lbl_p3.setText("Радиус R:")
            self.lbl_p4.setText("Не используется:")
            self.in_p4.setEnabled(False)
        elif algo_name == "Кастл-Питвей (Эллипс)":
            self.lbl_p1.setText("Центр X:")
            self.lbl_p2.setText("Центр Y:")
            self.lbl_p3.setText("Полуось Rx:")
            self.lbl_p4.setText("Полуось Ry:")
            self.in_p4.setEnabled(True)

    def _run_algorithm(self, algo, p1, p2, p3, p4, target):
        if algo == "Пошаговый":
            RasterEngine.step_by_step_line(p1, p2, p3, p4, target)
        elif algo == "ЦДА (DDA)":
            RasterEngine.dda_line(p1, p2, p3, p4, target)
        elif algo == "Брезенхем (Линия)":
            RasterEngine.bresenham_line(p1, p2, p3, p4, target)
        elif algo == "Ву (Сглаживание)":
            RasterEngine.wu_line(p1, p2, p3, p4, target)
        elif algo == "Брезенхем (Окружность)":
            RasterEngine.bresenham_circle(p1, p2, p3, target)
        elif algo == "Кастл-Питвей (Эллипс)":
            RasterEngine.castle_piteway_ellipse(p1, p2, p3, p4, target)

    def clear_grid(self):
        self.grid.clear()
        self.painter.render_grid()
        self.info_label.setText("Холст очищен")

    def change_zoom(self):
        self.painter.set_pixel_size(self.zoom_spin.value())

    def draw_single(self):
        self.grid.clear()
        algo = self.algo_combo.currentText()
        try:
            p1 = int(self.in_p1.text())
            p2 = int(self.in_p2.text())
            p3 = int(self.in_p3.text())
            p4 = int(self.in_p4.text()) if self.in_p4.isEnabled() else 0
        except ValueError:
            self.info_label.setText("Ошибка: введите целые числа.")
            return

        start = time.perf_counter()
        self._run_algorithm(algo, p1, p2, p3, p4, self.grid)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        self.painter.render_grid()
        self.info_label.setText(f"{algo}: {elapsed_ms:.3f} мс")

    def draw_test_fan(self):
        self.grid.clear()
        algo = self.algo_combo.currentText()
        cx, cy = self.grid.width // 2, self.grid.height // 2
        radius = min(cx, cy) - 40

        start = time.perf_counter()
        if algo == "Брезенхем (Окружность)":
            for r in range(20, radius, 25):
                RasterEngine.bresenham_circle(cx, cy, r, self.grid)
        elif algo == "Кастл-Питвей (Эллипс)":
            for rx in range(40, radius + 1, 35):
                RasterEngine.castle_piteway_ellipse(cx, cy, rx, max(15, rx // 2), self.grid)
        else:
            for deg in range(0, 360, 15):
                rad = math.radians(deg)
                x1 = round(cx + radius * math.cos(rad))
                y1 = round(cy + radius * math.sin(rad))
                self._run_algorithm(algo, cx, cy, x1, y1, self.grid)

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        self.painter.render_grid()
        self.info_label.setText(f"Тест ({algo}): {elapsed_ms:.3f} мс")

    def run_benchmark(self):
        self.grid.clear()
        rng = random.Random(42)

        # --- Часть 1: 100 000 случайных отрезков + 50 000 окружностей ---
        counts = [20000, 40000, 60000, 80000, 100000]
        line_algos = ["Пошаговый", "ЦДА (DDA)", "Брезенхем (Линия)", "Ву (Сглаживание)"]

        segments = [
            (
                rng.randint(0, self.grid.width - 1),
                rng.randint(0, self.grid.height - 1),
                rng.randint(0, self.grid.width - 1),
                rng.randint(0, self.grid.height - 1),
            )
            for _ in range(100000)
        ]
        circles = [
            (
                rng.randint(0, self.grid.width - 1),
                rng.randint(0, self.grid.height - 1),
                rng.randint(5, 100),
            )
            for _ in range(50000)
        ]

        results_count = {name: [] for name in line_algos}
        circle_times = []

        # Прогрев
        for x0, y0, x1, y1 in segments[:200]:
            RasterEngine.bresenham_line(x0, y0, x1, y1, self.grid)

        for n in counts:
            self.info_label.setText(f"Бенчмарк... N = {n} линий / {n // 2} окружностей")
            QApplication.processEvents()

            for name in line_algos:
                t0 = time.perf_counter()
                for x0, y0, x1, y1 in segments[:n]:
                    self._run_algorithm(name, x0, y0, x1, y1, self.grid)
                results_count[name].append((time.perf_counter() - t0) * 1000.0)

            t0 = time.perf_counter()
            for xc, yc, r in circles[: n // 2]:
                RasterEngine.bresenham_circle(xc, yc, r, self.grid)
            circle_times.append((time.perf_counter() - t0) * 1000.0)

        # --- Часть 2: зависимость времени от длины линий (фиксируем 2000 отрезков) ---
        lengths = [50, 100, 200, 350, 500]
        results_len = {name: [] for name in line_algos}
        cx, cy = self.grid.width // 2, self.grid.height // 2
        n_len = 2000

        for length in lengths:
            self.info_label.setText(f"Бенчмарк по длине... L = {length} px")
            QApplication.processEvents()
            half = length / 2.0
            len_segments = []
            for _ in range(n_len):
                ang = rng.uniform(0, 2 * math.pi)
                dx = math.cos(ang) * half
                dy = math.sin(ang) * half
                len_segments.append((round(cx - dx), round(cy - dy), round(cx + dx), round(cy + dy)))

            for name in line_algos:
                t0 = time.perf_counter()
                for x0, y0, x1, y1 in len_segments:
                    self._run_algorithm(name, x0, y0, x1, y1, self.grid)
                results_len[name].append((time.perf_counter() - t0) * 1000.0)

        self.painter.render_grid()
        summary = " | ".join(f"{k}: {results_count[k][-1]:.0f} мс" for k in line_algos)
        self.info_label.setText(
            f"Готово (100k линий + 50k окр.):\n{summary}\nОкружность: {circle_times[-1]:.0f} мс"
        )

        if HAS_MATPLOTLIB:
            self.figure.clear()
            ax1 = self.figure.add_subplot(121)
            for name in line_algos:
                ax1.plot(counts, results_count[name], marker="o", label=name)
            ax1.plot(
                counts, circle_times, marker="s", linestyle="--", label="Окружн. (N/2)"
            )
            ax1.set_title("Время от количества примитивов")
            ax1.set_xlabel("Количество линий (окр. = N/2)")
            ax1.set_ylabel("Время (мс)")
            ax1.grid(True)
            ax1.legend(fontsize=8)

            ax2 = self.figure.add_subplot(122)
            for name in line_algos:
                ax2.plot(lengths, results_len[name], marker="o", label=name)
            ax2.set_title(f"Время от длины линии (N={n_len})")
            ax2.set_xlabel("Длина линии (пиксели)")
            ax2.set_ylabel("Время (мс)")
            ax2.grid(True)
            ax2.legend(fontsize=8)
            self.canvas.draw()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
