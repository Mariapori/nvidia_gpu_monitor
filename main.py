#!/usr/bin/env python3
"""NVIDIA GPU Monitor - Graafinen työkalu NVIDIA GPU:n tilan tarkasteluun."""
import sys, subprocess, re, csv, io
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QProgressBar, QGridLayout, QFrame, QGroupBox,
)
from PyQt5.QtCore import Qt, QTimer, QRectF
from PyQt5.QtGui import QPainter, QColor, QFont, QPen, QBrush, QLinearGradient

class GPUParseResult:
    def __init__(self):
        self.gpu_index = 0
        self.name = "N/A"
        self.temperature = 0
        self.power_usage = 0.0
        self.power_limit = 0.0
        self.memory_used = 0
        self.memory_total = 0
        self.memory_percent = 0.0
        self.gpu_util = 0.0
        self.processes: list[dict] = []

class CircularGauge(QFrame):
    def __init__(self, parent=None, min_val=0, max_val=100, start_angle=225, span_angle=270, title=""):
        super().__init__(parent)
        self.min_val, self.max_val = min_val, max_val
        self.start_angle, self.span_angle = start_angle, span_angle
        self._value = 0.0
        self._color = QColor(0, 180, 255)
        self._bg_color = QColor(40, 50, 70)
        self._text_color = QColor(255, 255, 255)
        self._unit = ""
        self._title = title
        self.setFixedSize(140, 140)

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, v):
        if v != self._value:
            self._value = v
            self.update()

    def set_color(self, color):
        self._color = color

    def set_unit(self, unit):
        self._unit = unit

    def set_title(self, title):
        self._title = title

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        size = min(rect.width(), rect.height())
        margin = 10
        inner = size - 2 * margin
        rect_bg = QRectF(margin, margin, inner, inner)
        painter.setPen(QPen(self._bg_color, 14, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rect_bg, int(self.start_angle * 16), int(self.span_angle * 16))
        if self._value > self.min_val:
            progress = (self._value - self.min_val) / (self.max_val - self.min_val)
            progress = max(0.0, min(1.0, progress))
            value_angle = int(self.start_angle * 16) + int(progress * self.span_angle * 16)
            painter.setPen(QPen(self._color, 14, Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(rect_bg, int(self.start_angle * 16), value_angle - int(self.start_angle * 16))
        center = rect.center()
        font = QFont("Segoe UI", 28, QFont.Bold)
        painter.setFont(font)
        painter.setPen(QPen(self._text_color, 1, Qt.SolidLine))
        value_text = f"{self._value:.0f}{self._unit}"
        value_rect = QRectF(rect.left(), rect.top() + rect.height() // 4, rect.width(), rect.height() // 2)
        painter.drawText(value_rect, Qt.AlignCenter, value_text)
        if self._title:
            font_small = QFont("Segoe UI", 9, QFont.Normal)
            painter.setFont(font_small)
            painter.setPen(QPen(QColor(180, 190, 200), 1, Qt.SolidLine))
            title_rect = QRectF(rect.left(), rect.top() + rect.height() // 4 + rect.height() // 2 - 12, rect.width(), 18)
            painter.drawText(title_rect, Qt.AlignCenter, self._title)
        painter.end()

class BarGauge(QFrame):
    def __init__(self, parent=None, min_val=0, max_val=100, color=QColor(0, 180, 255)):
        super().__init__(parent)
        self.min_val, self.max_val = min_val, max_val
        self._color = color
        self._value = 0.0
        self._label = ""
        self._unit = ""
        self.setFixedHeight(40)

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, v):
        if v != self._value:
            self._value = v
            self.update()

    def set_label(self, label):
        self._label = label

    def set_unit(self, unit):
        self._unit = unit

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()
        bar_height = 14
        bar_y = (rect.height() - bar_height) // 2
        bar_margin = 4
        bar_width = rect.width() - 2 * bar_margin
        bar_rect = QRectF(bar_margin, bar_y, bar_width, bar_height)
        bg_color = QColor(40, 50, 70)
        painter.setPen(QPen(bg_color, 0, Qt.SolidLine))
        painter.setBrush(QBrush(bg_color))
        painter.drawRoundedRect(bar_rect, 7, 7)
        if self._value > self.min_val:
            progress = (self._value - self.min_val) / (self.max_val - self.min_val)
            progress = max(0.0, min(1.0, progress))
            fill_width = bar_width * progress
            fill_rect = QRectF(bar_margin, bar_y, fill_width, bar_height)
            gradient = QLinearGradient(fill_rect.topLeft(), fill_rect.topRight())
            gradient.setColorAt(0.0, self._color)
            gradient.setColorAt(1.0, self._color.lighter(130))
            painter.setBrush(QBrush(gradient))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(fill_rect, 7, 7)
        font = QFont("Segoe UI", 11, QFont.Bold)
        painter.setFont(font)
        painter.setPen(QPen(QColor(255, 255, 255), 1, Qt.SolidLine))
        text = f"{self._label}: {self._value:.1f}{self._unit}"
        painter.drawText(rect, Qt.AlignCenter, text)
        painter.end()

class GPUCard(QGroupBox):
    def __init__(self, gpu_index: int, parent=None):
        super().__init__(f"GPU {gpu_index}", parent)
        self._gpu_index = gpu_index
        self._gpu_name = "N/A"
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        gauge_layout = QHBoxLayout()
        gauge_layout.setSpacing(10)
        self.util_gauge = CircularGauge(self, title="Käyttö")
        self.util_gauge.set_color(QColor(0, 180, 255))
        self.util_gauge.set_unit("%")
        self.util_gauge.set_title("GPU")
        gauge_layout.addWidget(self.util_gauge)
        self.temp_gauge = CircularGauge(self, title="Lämpö")
        self.temp_gauge.set_color(QColor(0, 220, 80))
        self.temp_gauge.set_unit("°C")
        self.temp_gauge.set_title("Lämpötila")
        gauge_layout.addWidget(self.temp_gauge)
        self.power_gauge = CircularGauge(self, title="Virta")
        self.power_gauge.set_color(QColor(180, 80, 255))
        self.power_gauge.set_unit("W")
        self.power_gauge.set_title("Virta")
        gauge_layout.addWidget(self.power_gauge)
        layout.addLayout(gauge_layout)
        self.name_label = QLabel("N/A")
        self.name_label.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self.name_label.setAlignment(Qt.AlignCenter)
        self.name_label.setStyleSheet("color: #a0b0c0;")
        layout.addWidget(self.name_label)
        self.mem_bar = BarGauge(self, max_val=100, color=QColor(0, 200, 150))
        self.mem_bar.set_label("Muisti")
        self.mem_bar.set_unit("%")
        layout.addWidget(self.mem_bar)
        self.mem_detail = QLabel("0 / 0 MiB")
        self.mem_detail.setAlignment(Qt.AlignCenter)
        self.mem_detail.setFont(QFont("Segoe UI", 9))
        self.mem_detail.setStyleSheet("color: #8090a0;")
        layout.addWidget(self.mem_detail)
        self.power_detail = QLabel("0.0 / 0.0 W")
        self.power_detail.setAlignment(Qt.AlignCenter)
        self.power_detail.setFont(QFont("Segoe UI", 9))
        self.power_detail.setStyleSheet("color: #8090a0;")
        layout.addWidget(self.power_detail)
        self.process_label = QLabel("Ei prosesseja")
        self.process_label.setFont(QFont("Segoe UI", 9))
        self.process_label.setStyleSheet("color: #708090;")
        self.process_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.process_label)

    def update_data(self, gpu_data: GPUParseResult):
        self._gpu_name = gpu_data.name
        self.name_label.setText(gpu_data.name)
        self.util_gauge.value = gpu_data.gpu_util
        if gpu_data.gpu_util > 85:
            self.util_gauge.set_color(QColor(255, 60, 60))
        elif gpu_data.gpu_util > 60:
            self.util_gauge.set_color(QColor(255, 200, 0))
        else:
            self.util_gauge.set_color(QColor(0, 180, 255))
        self.temp_gauge.value = gpu_data.temperature
        if gpu_data.temperature > 80:
            self.temp_gauge.set_color(QColor(255, 60, 60))
        elif gpu_data.temperature > 60:
            self.temp_gauge.set_color(QColor(255, 200, 0))
        else:
            self.temp_gauge.set_color(QColor(0, 220, 80))
        self.power_gauge.value = gpu_data.power_usage
        if gpu_data.power_usage / gpu_data.power_limit * 100 > 90:
            self.power_gauge.set_color(QColor(255, 60, 60))
        elif gpu_data.power_usage / gpu_data.power_limit * 100 > 70:
            self.power_gauge.set_color(QColor(255, 200, 0))
        else:
            self.power_gauge.set_color(QColor(180, 80, 255))
        self.mem_bar.value = gpu_data.memory_percent
        self.mem_bar.set_unit("%")
        self.mem_detail.setText(
            f"{gpu_data.memory_used:,} / {gpu_data.memory_total:,} MiB "
            f"({gpu_data.memory_used/1024:.1f} / {gpu_data.memory_total/1024:.1f} GB)"
        )
        self.power_detail.setText(
            f"{gpu_data.power_usage:.1f} / {gpu_data.power_limit:.0f} W"
        )
        if gpu_data.processes:
            proc_text = "\n".join(
                f"  PID {p['pid']:>7} → {p['name']}" for p in gpu_data.processes
            )
            self.process_label.setText(f"{len(gpu_data.processes)} prosessia:\n{proc_text}")
        else:
            self.process_label.setText("Ei prosesseja")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NVIDIA GPU Monitor")
        self.setMinimumSize(900, 500)
        self.resize(1100, 600)
        self.setStyleSheet("""
            QMainWindow { background-color: #1a1f2e; }
            QGroupBox {
                background-color: #222838;
                border: 1px solid #334055;
                border-radius: 10px;
                font-size: 14px;
                font-weight: bold;
                color: #c0d0e0;
                padding-top: 12px;
                margin-top: 12px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px;
                color: #60a0d0;
            }
            QLabel { color: #c0d0e0; background-color: transparent; }
        """)
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(15, 10, 15, 10)
        main_layout.setSpacing(10)
        title_layout = QHBoxLayout()
        self.title_label = QLabel("NVIDIA GPU Monitor")
        self.title_label.setFont(QFont("Segoe UI", 18, QFont.Bold))
        self.title_label.setStyleSheet("color: #40c0ff;")
        title_layout.addWidget(self.title_label)
        title_layout.addStretch()
        self.update_label = QLabel("")
        self.update_label.setFont(QFont("Segoe UI", 10))
        self.update_label.setStyleSheet("color: #6080a0;")
        title_layout.addWidget(self.update_label)
        main_layout.addLayout(title_layout)
        self.gpu_cards_layout = QGridLayout()
        self.gpu_cards_layout.setSpacing(15)
        self.gpu_cards_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addLayout(self.gpu_cards_layout)
        self.status_bar = QLabel("")
        self.status_bar.setFont(QFont("Segoe UI", 9))
        self.status_bar.setStyleSheet("color: #6080a0;")
        self.status_bar.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(self.status_bar)
        self.gpu_cards: list[GPUCard] = []
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.update_gpu_data)
        self.timer.start()
        self.update_gpu_data()

    def update_gpu_data(self):
        try:
            # Use CSV format - much easier to parse
            result = subprocess.run(
                ["nvidia-smi",
                 "--query-gpu=index,name,temperature.gpu,power.draw,power.limit,utilization.gpu,memory.used,memory.total",
                 "--format=csv"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode != 0:
                self.status_bar.setText(f"Virhe: {result.stderr.strip()}")
                return
            # Get processes too
            proc_result = subprocess.run(
                ["nvidia-smi", "--query-gpu=pid,process_name,memory.used",
                 "--format=csv,noheader"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            processes = {}
            if proc_result.returncode == 0:
                for line in proc_result.stdout.strip().split('\n'):
                    if not line.strip():
                        continue
                    parts = [p.strip() for p in line.split(',')]
                    if len(parts) >= 3:
                        try:
                            pid = int(parts[0])
                            name = parts[1]
                            mem = int(parts[2].replace('MiB', '').strip())
                            if pid not in processes:
                                processes[pid] = {'name': name, 'mem': mem}
                        except ValueError:
                            pass
            # Parse CSV
            reader = csv.reader(io.StringIO(result.stdout))
            header = next(reader)
            gpus = []
            for row in reader:
                if not row or len(row) < 8:
                    continue
                gpu = GPUParseResult()
                gpu.gpu_index = int(row[0].strip())
                gpu.name = row[1].strip()
                gpu.temperature = int(row[2].strip())
                # Power draw: "78.95 W" -> 78.95
                power_match = re.search(r'([\d.]+)\s*W', row[3].strip())
                if power_match:
                    gpu.power_usage = float(power_match.group(1))
                # Power limit: "180.00 W" -> 180
                power_limit_match = re.search(r'([\d.]+)\s*W', row[4].strip())
                if power_limit_match:
                    gpu.power_limit = float(power_limit_match.group(1))
                # GPU util: "79 %" -> 79
                util_match = re.search(r'([\d.]+)\s*%', row[5].strip())
                if util_match:
                    gpu.gpu_util = float(util_match.group(1))
                # Memory used: "14339 MiB" -> 14339
                mem_used_match = re.search(r'([\d.]+)\s*M', row[6].strip())
                if mem_used_match:
                    gpu.memory_used = int(mem_used_match.group(1))
                # Memory total: "16311 MiB" -> 16311
                mem_total_match = re.search(r'([\d.]+)\s*M', row[7].strip())
                if mem_total_match:
                    gpu.memory_total = int(mem_total_match.group(1))
                if gpu.memory_total > 0:
                    gpu.memory_percent = round(gpu.memory_used / gpu.memory_total * 100, 1)
                # Add processes for this GPU
                gpu.processes = [{'pid': pid, 'name': data['name']}
                                 for pid, data in processes.items()]
                gpus.append(gpu)
            if not gpus:
                self.status_bar.setText("Ei GPU-tietoja saatavilla")
                return
            # Update cards
            while self.gpu_cards_layout.count():
                item = self.gpu_cards_layout.takeAt(0)
                if item.widget():
                    item.widget().setParent(None)
            self.gpu_cards.clear()
            for gpu_data in gpus:
                card = GPUCard(gpu_data.gpu_index, self)
                card.update_data(gpu_data)
                self.gpu_cards.append(card)
                row = gpu_data.gpu_index // 2
                col = gpu_data.gpu_index % 2
                self.gpu_cards_layout.addWidget(card, row, col)
            now = datetime.now().strftime("%H:%M:%S")
            self.update_label.setText(f"Päivitetty: {now}")
            self.status_bar.setText(f"{len(gpus)} GPU(a) päivitetty")
        except FileNotFoundError:
            self.status_bar.setText("nvidia-smi ei löydy. Varmista, että NVIDIA-ajurit on asennettu.")
        except subprocess.TimeoutExpired:
            self.status_bar.setText("nvidia-smi-komento aikakatkaistiin")
        except Exception as e:
            self.status_bar.setText(f"Virhe: {e}")

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
