"""Main GUI - the parking control center.

Usage:  python gui.py

Shows, live, everything that happens in the system:
  * last alert banner + status window (Info / Warning / Alarm from the manager)
  * free-spots counter and a map of the 5 spots
  * free spots over time (chart)
  * gate state, last car, and the online/offline state of every device
  * DB history tab - the last messages stored by the manager in SQLite
  * manual gate control (operator override)

It listens to hit65348/parking/# - thanks to retained messages it shows the
current state immediately, even if it starts after everything else.
"""

import json
import time

from PyQt5.QtCore import QPointF, QTimer, Qt
from PyQt5.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import (QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                             QPushButton, QSizePolicy, QTableWidget, QTableWidgetItem,
                             QTabWidget, QVBoxLayout, QWidget)

import data_acq
import mqtt_init as cfg
from emulator_base import EmulatorWindow, run
from manager import WARNING_FREE

LEVEL_COLORS = {'Info': '#3498db', 'Warning': '#f39c12', 'Alarm': '#e74c3c'}
ROW_COLORS = {'Info': '#eaf2fb', 'Warning': '#fef5e7', 'Alarm': '#fdedec'}
DEVICES = ['manager', 'gate_relay', 'entry_button'] + [f'spot{i}' for i in range(1, cfg.NUM_SPOTS + 1)]
MAX_ALERT_ROWS = 200


class FreeSpotsChart(QWidget):
    """Step chart of the number of free spots during the last WINDOW_SEC seconds."""
    WINDOW_SEC = 120

    def __init__(self, max_value):
        super().__init__()
        self.max_value = max_value
        self.points = []                         # (time, free)
        self.setMinimumHeight(140)
        timer = QTimer(self)
        timer.timeout.connect(self.update)       # repaint every second -> the line moves
        timer.start(1000)

    def add(self, free):
        now = time.time()
        if self.points and now - self.points[-1][0] < 0.5:
            # a burst (e.g. the retained states right after connecting) -> keep only the final value
            self.points[-1] = (self.points[-1][0], free)
        elif not self.points or self.points[-1][1] != free:
            self.points.append((now, free))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        left, right, top, bottom = 30, 12, 10, 22
        pw, ph = w - left - right, h - top - bottom
        p.fillRect(self.rect(), QColor('white'))

        def y_of(v):
            return top + ph - v * ph / self.max_value

        # horizontal grid + values, warning zone in light orange
        p.fillRect(left, int(y_of(WARNING_FREE)), pw, int(y_of(0) - y_of(WARNING_FREE)), QColor('#fef5e7'))
        for v in range(self.max_value + 1):
            p.setPen(QPen(QColor('#dddddd')))
            p.drawLine(left, int(y_of(v)), w - right, int(y_of(v)))
            p.setPen(QColor('#555555'))
            p.drawText(8, int(y_of(v)) + 4, str(v))
        p.drawText(left, h - 5, f'-{self.WINDOW_SEC}s')
        p.drawText(w - right - 25, h - 5, 'now')

        now = time.time()
        t0 = now - self.WINDOW_SEC
        while len(self.points) > 1 and self.points[1][0] < t0:   # keep one point before the window
            self.points.pop(0)
        if not self.points:
            return

        def x_of(t):
            return left + (max(t, t0) - t0) / self.WINDOW_SEC * pw

        line = QPolygonF()
        prev = None
        for t, v in self.points:
            if prev is not None:
                line.append(QPointF(x_of(t), y_of(prev)))        # horizontal step...
            line.append(QPointF(x_of(t), y_of(v)))               # ...then vertical
            prev = v
        line.append(QPointF(x_of(now), y_of(prev)))
        p.setPen(QPen(QColor('#2c3e50'), 2))
        p.drawPolyline(line)


class ParkingGui(EmulatorWindow):

    def __init__(self):
        super().__init__('gui', 'Smart Parking - Control Center')
        self.spots = {}          # spot_id -> 'free' / 'occupied'
        self.devices = {}        # device name -> 'online' / 'offline'
        self.gate = 'unknown'
        data_acq.init_db()

        # ---- last alert banner ----
        self.banner = QLabel('Waiting for the manager...')
        self.banner.setAlignment(Qt.AlignCenter)
        self.banner.setMinimumHeight(48)
        self._paint_banner('#95a5a6')
        self.box.addWidget(self.banner)

        # ---- top row: free counter | gate | devices ----
        top = QHBoxLayout()
        self.free_label = QLabel('?')
        self.free_label.setAlignment(Qt.AlignCenter)
        top.addWidget(self._group('Free spots', self.free_label), 1)

        self.gate_label = QLabel('GATE ?')
        self.gate_label.setAlignment(Qt.AlignCenter)
        self.last_car_label = QLabel('Last car: -')
        self.last_car_label.setAlignment(Qt.AlignCenter)
        gate_box = QVBoxLayout()
        gate_box.addWidget(self.gate_label)
        gate_box.addWidget(self.last_car_label)
        open_btn = QPushButton('Open gate (manual)')
        open_btn.clicked.connect(lambda: self.publish(cfg.GATE_CMD_TOPIC, 'open'))
        close_btn = QPushButton('Close gate')
        close_btn.clicked.connect(lambda: self.publish(cfg.GATE_CMD_TOPIC, 'close'))
        buttons = QHBoxLayout()
        buttons.addWidget(open_btn)
        buttons.addWidget(close_btn)
        gate_box.addLayout(buttons)
        top.addWidget(self._group('Gate', gate_box), 1)

        dev_grid = QGridLayout()
        self.device_labels = {}
        for i, name in enumerate(DEVICES):
            label = QLabel()
            self.device_labels[name] = label
            dev_grid.addWidget(label, i % 4, i // 4)
        top.addWidget(self._group('Devices', dev_grid), 1)
        self.box.addLayout(top)

        # ---- parking map ----
        spots_row = QHBoxLayout()
        self.spot_tiles = {}
        for i in range(1, cfg.NUM_SPOTS + 1):
            tile = QLabel()
            tile.setAlignment(Qt.AlignCenter)
            tile.setMinimumHeight(70)
            tile.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # all tiles same width
            self.spot_tiles[i] = tile
            spots_row.addWidget(tile)
        self.box.addWidget(self._group('Parking map', spots_row))

        # ---- chart ----
        self.chart = FreeSpotsChart(cfg.NUM_SPOTS)
        self.box.addWidget(self._group('Free spots over time', self.chart))

        # ---- status window: alerts | DB history ----
        tabs = QTabWidget()
        self.alerts_table = self._table(['Time', 'Level', 'Message'])
        tabs.addTab(self.alerts_table, 'Status (Info / Warning / Alarm)')
        db_tab = QWidget()
        db_box = QVBoxLayout(db_tab)
        self.db_table = self._table(['Time', 'Topic', 'Payload'])
        refresh_btn = QPushButton('Refresh from DB')
        refresh_btn.clicked.connect(self.load_db_history)
        db_box.addWidget(refresh_btn)
        db_box.addWidget(self.db_table)
        tabs.addTab(db_tab, 'DB history')
        tabs.currentChanged.connect(lambda i: i == 1 and self.load_db_history())
        self.box.addWidget(tabs, 1)

        self.refresh_spots()
        self.refresh_gate()
        self.refresh_devices()
        self.resize(900, 820)
        self.start_mqtt(subscribe=[cfg.ALL_TOPICS])

    # ---------- MQTT -> screen ----------
    def on_message(self, topic, text):
        sub = topic[len(cfg.BASE):]
        if sub.startswith('spot/'):
            self.spots[int(sub.split('/')[1])] = text
            self.refresh_spots()
        elif topic == cfg.GATE_STATUS_TOPIC:
            self.gate = text
            self.refresh_gate()
        elif topic == cfg.BUTTON_TOPIC and text == 'pressed':
            self.last_car_label.setText('Last car: ' + time.strftime('%H:%M:%S'))
        elif sub.startswith('devices/'):
            self.devices[sub.split('/')[1]] = text
            self.refresh_devices()
            self.refresh_spots()
            self.refresh_gate()
        elif topic == cfg.ALARM_TOPIC:
            self.add_alert(text)

    def add_alert(self, text):
        try:
            alert = json.loads(text)
            ts, level, message = alert['ts'], alert['level'], alert['text']
        except (ValueError, KeyError):
            ts, level, message = time.strftime('%H:%M:%S'), 'Info', text
        self._paint_banner(LEVEL_COLORS.get(level, '#95a5a6'))
        self.banner.setText(f'{level.upper()}:  {message}   ({ts})')

        self.alerts_table.insertRow(0)                 # newest on top
        for col, value in enumerate((ts, level, message)):
            item = QTableWidgetItem(value)
            item.setBackground(QColor(ROW_COLORS.get(level, 'white')))
            self.alerts_table.setItem(0, col, item)
        if self.alerts_table.rowCount() > MAX_ALERT_ROWS:
            self.alerts_table.removeRow(MAX_ALERT_ROWS)

    def load_db_history(self):
        rows = data_acq.last_messages(100)
        self.db_table.setRowCount(len(rows))
        for r, (ts, topic, payload) in enumerate(rows):
            for c, value in enumerate((ts, topic[len(cfg.BASE):], payload)):
                self.db_table.setItem(r, c, QTableWidgetItem(value))

    # ---------- refresh parts of the screen ----------
    def refresh_spots(self):
        free = sum(1 for s in self.spots.values() if s == 'free')
        for i, tile in self.spot_tiles.items():
            state = self.spots.get(i, 'unknown')
            online = self.devices.get(f'spot{i}') == 'online'
            color = {'free': '#2ecc71', 'occupied': '#e74c3c'}.get(state, '#bdc3c7')
            border = '3px solid #2c3e50' if online else '3px dashed #7f8c8d'
            tile.setText(f'Spot {i}\n{state.upper()}' + ('' if online else '\n(sensor offline)'))
            tile.setStyleSheet(f'background-color: {color}; color: white; font-size: 15px;'
                               f'font-weight: bold; border: {border}; border-radius: 6px')

        if free == 0:
            color = LEVEL_COLORS['Alarm']
        elif free <= WARNING_FREE:
            color = LEVEL_COLORS['Warning']
        else:
            color = '#2ecc71'
        self.free_label.setText(f'{free} / {cfg.NUM_SPOTS}')
        self.free_label.setStyleSheet(f'font-size: 40px; font-weight: bold; color: {color}')
        if self.spots:
            self.chart.add(free)

    def refresh_gate(self):
        online = self.devices.get('gate_relay') == 'online'
        color = '#2ecc71' if self.gate == 'open' else '#7f8c8d'
        if not online:
            color = '#bdc3c7'
        self.gate_label.setText(f'GATE {self.gate.upper()}' + ('' if online else ' (offline)'))
        self.gate_label.setStyleSheet(f'background-color: {color}; color: white; font-size: 20px;'
                                      'font-weight: bold; padding: 8px; border-radius: 6px')

    def refresh_devices(self):
        for name, label in self.device_labels.items():
            state = self.devices.get(name, 'unknown')
            dot = {'online': '#2ecc71', 'offline': '#e74c3c'}.get(state, '#bdc3c7')
            label.setText(f'<span style="color:{dot}; font-size:16px">&#9679;</span> {name}')

    # ---------- helpers ----------
    def _paint_banner(self, color):
        self.banner.setStyleSheet(f'background-color: {color}; color: white; font-size: 18px;'
                                  'font-weight: bold; border-radius: 6px; padding: 6px')

    @staticmethod
    def _group(title, content):
        group = QGroupBox(title)
        if isinstance(content, QWidget):
            layout = QVBoxLayout()
            layout.addWidget(content)
        else:
            layout = content
        group.setLayout(layout)
        return group

    @staticmethod
    def _table(headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setSectionResizeMode(len(headers) - 1, QHeaderView.Stretch)
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        return table


if __name__ == '__main__':
    run(ParkingGui)
