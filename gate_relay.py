"""Emulator #3 - ACTUATOR: relay that drives the entrance gate.

Listens to  hit65348/parking/gate/cmd     ('open' / 'close')
Reports to  hit65348/parking/gate/status  ('open' / 'closed', retained)

Like a real barrier, it closes by itself AUTO_CLOSE_SEC seconds after opening.
"""

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QLabel

import mqtt_init as cfg
from emulator_base import EmulatorWindow, run

AUTO_CLOSE_SEC = 5


class GateRelay(EmulatorWindow):

    def __init__(self):
        super().__init__('gate_relay', 'Gate Relay')
        self.state = 'closed'

        self.state_label = QLabel()
        self.state_label.setMinimumHeight(70)
        self.box.addWidget(self.state_label)
        self._paint()

        self.close_timer = QTimer(self)
        self.close_timer.setSingleShot(True)
        self.close_timer.timeout.connect(lambda: self.set_state('closed'))

        self.move(240, 260)
        self.start_mqtt(subscribe=[cfg.GATE_CMD_TOPIC])

    def on_connected(self):
        self.set_state(self.state)      # report current state after every (re)connect

    def on_message(self, topic, text):
        if text == 'open':
            self.set_state('open')
            self.close_timer.start(AUTO_CLOSE_SEC * 1000)
        elif text == 'close':
            self.close_timer.stop()
            self.set_state('closed')

    def set_state(self, state):
        self.state = state
        self._paint()
        self.publish(cfg.GATE_STATUS_TOPIC, state, retain=True)

    def _paint(self):
        if self.state == 'open':
            self.state_label.setText('GATE OPEN')
            color = '#2ecc71'
        else:
            self.state_label.setText('GATE CLOSED')
            color = '#7f8c8d'
        self.state_label.setStyleSheet(
            f'background-color: {color}; color: white; font-size: 18px; qproperty-alignment: AlignCenter')


if __name__ == '__main__':
    run(GateRelay)
