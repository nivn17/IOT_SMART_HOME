"""Emulator #2 - INPUT: the button at the parking entrance.

A driver arrives and presses the button -> 'pressed' is published to
hit65348/parking/entry/button. The button does NOT open the gate itself:
the manager decides (is there a free spot?) and commands the gate.
"""

from PyQt5.QtWidgets import QPushButton

import mqtt_init as cfg
from emulator_base import EmulatorWindow, run


class EntryButton(EmulatorWindow):

    def __init__(self):
        super().__init__('entry_button', 'Entry Button')

        self.btn = QPushButton('Car arrived\n(press to enter)')
        self.btn.setMinimumHeight(70)
        self.btn.setStyleSheet('background-color: #3498db; color: white; font-size: 16px')
        self.btn.clicked.connect(self.press)
        self.box.addWidget(self.btn)

        self.move(20, 260)
        self.start_mqtt()

    def press(self):
        # Not retained: a button press is a one-time event, not a state.
        self.publish(cfg.BUTTON_TOPIC, 'pressed')


if __name__ == '__main__':
    run(EntryButton)
