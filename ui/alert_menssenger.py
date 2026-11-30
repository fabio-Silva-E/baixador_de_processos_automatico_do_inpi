from PyQt5.QtWidgets import QWidget, QLabel
from PyQt5.QtCore import QTimer, Qt, QPropertyAnimation, QPoint


def show_toast(self, message, duration=2000):
    toast = QWidget(self)
    toast.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
    toast.setAttribute(Qt.WA_TranslucentBackground)

    label = QLabel(message, toast)
    label.setStyleSheet("""
        QLabel {
            background-color: rgba(0, 0, 0, 180);
            color: white;
            padding: 10px;
            border-radius: 8px;
            font-size: 20pt;
        }
    """)
    label.adjustSize()
    toast.resize(label.width(), label.height())

    window_width = self.width()
    window_height = self.height()
    center_x = self.x() + (window_width - label.width()) // 2
    center_y = self.y() + (window_height - label.height()) // 2
    toast.move(center_x, center_y)
    toast.show()
    toast.raise_()
    toast.activateWindow()

    QTimer.singleShot(duration, toast.close)
