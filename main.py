import sys
import socket
import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()


import ctypes

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import logging
from logging.handlers import RotatingFileHandler
import threading
import traceback
import faulthandler

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import qInstallMessageHandler, QtMsgType
from ui.app import MainApp
from ui.licenca_ui import check_or_request_license
import psutil
import os

process = psutil.Process(os.getpid())


crash_logger = logging.getLogger("CRASH")
crash_logger.setLevel(logging.DEBUG)
_crash_handler = RotatingFileHandler(
    "crash.log", maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
)
_crash_handler.setFormatter(
    logging.Formatter("%(asctime)s | %(levelname)s | %(threadName)s | %(message)s")
)
crash_logger.addHandler(_crash_handler)

crash_logger.info(f"RAM: {process.memory_info().rss / 1024 / 1024:.1f} MB")


def _qt_message(exception_type, context, message):

    try:
        if exception_type == QtMsgType.QtFatalMsg:
            level = logging.CRITICAL
        elif exception_type == QtMsgType.QtCriticalMsg:
            level = logging.ERROR
        elif exception_type == QtMsgType.QtWarningMsg:
            level = logging.WARNING
        else:
            return
        crash_logger.log(
            level, "[Qt] %s (%s:%s)", message, context.file, context.line
        )
        for h in crash_logger.handlers:
            h.flush()
    except Exception:
        pass


qInstallMessageHandler(_qt_message)


def global_exception(exception_type, value, tb):
    error = "".join(traceback.format_exception(exception_type, value, tb))
    crash_logger.critical(f"GLOBAL FATAL ERROR\n{error}")


sys.excepthook = global_exception


def thread_exception(args):
    error = "".join(
        traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)
    )
    crash_logger.critical(f"FATAL THREAD ERROR: {args.thread.name}\n{error}")


threading.excepthook = thread_exception


if __name__ == "__main__":

    try:

        app = QApplication(sys.argv)

        if not check_or_request_license():
            sys.exit(0)

        window = MainApp()
        window.show()

        exit_code = app.exec_()

        crash_logger.info(f"Application closed. ExitCode={exit_code}")

        sys.exit(exit_code)

    except Exception:
        crash_logger.exception("FATAL ERROR IN MAIN LOOP")
        raise
