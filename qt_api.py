"""选择一套 Qt 6 绑定。Windows 发布版使用 PySide6。"""
from importlib.util import find_spec
import sys

if find_spec("PySide6") is not None:
    if sys.platform == 'win32' and 'anaconda' in sys.version.lower() and not getattr(sys,'frozen',False):
        # Conda 的同名 ICU 使用版本化符号，Qt 6.10 需要 Windows 的系统实现。
        import ctypes
        _icu=ctypes.WinDLL('icuuc.dll',winmode=0x800)
    from PySide6.QtCore import Qt, QSize, QRectF, QTimer, QEvent
    from PySide6.QtGui import QColor, QImage, QFont, QFontDatabase, QFontMetrics, QIcon, QPainter, QPixmap, QLinearGradient
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import (QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QLayout, QPushButton,
                                QScrollArea, QSizeGrip, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
                                QGridLayout, QLineEdit, QCheckBox, QListWidget, QListWidgetItem, QMessageBox, QFileDialog)

else:
    from PyQt6.QtCore import Qt, QSize, QRectF, QTimer, QEvent
    from PyQt6.QtGui import QColor, QImage, QFont, QFontDatabase, QFontMetrics, QIcon, QPainter, QPixmap, QLinearGradient
    from PyQt6.QtSvg import QSvgRenderer
    from PyQt6.QtWidgets import (QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QLayout, QPushButton,
                                QScrollArea, QSizeGrip, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
                                QGridLayout, QLineEdit, QCheckBox, QListWidget, QListWidgetItem, QMessageBox, QFileDialog)
