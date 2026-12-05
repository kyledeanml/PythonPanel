#!/usr/bin/env python3
"""
PythonPanel - Python IDE and Code Editor (Windows 11 / PySide6)
With Retina Vision, Line Numbers, Interactive Python Shell,
Advanced Code Editing Tools, and System Base Python Interpreter Execution.
"""

import ctypes
import json
import os
import re
import shlex
import stat
import sys
import tempfile
import uuid
from typing import List, Optional

sys.dont_write_bytecode = True

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QColor, QFont, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFontDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStatusBar,
    QTabBar,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from editor import HAS_QSVG, RetinaEditor, resource_path
from project_tree import ProjectSidebar
from pylint_panel import PythonWorkspacePanel
from python_tools import InterpreterManager, PythonLinter
from search_bar import SearchBar
from ui_icons import make_icon

if HAS_QSVG:
    from PySide6.QtSvg import QSvgRenderer


if sys.platform == "win32":
    from ctypes import wintypes

    _GWL_STYLE = -16
    _WS_CAPTION = 0x00C00000
    _WS_THICKFRAME = 0x00040000
    _WS_MINIMIZEBOX = 0x00020000
    _WS_MAXIMIZEBOX = 0x00010000
    _WS_SYSMENU = 0x00080000
    _SWP_NOSIZE = 0x0001
    _SWP_NOMOVE = 0x0002
    _SWP_NOZORDER = 0x0004
    _SWP_NOACTIVATE = 0x0010
    _SWP_FRAMECHANGED = 0x0020

    _WM_NCCALCSIZE = 0x0083
    _WM_NCHITTEST = 0x0084
    _WM_NCMOUSEMOVE = 0x00A0
    _WM_NCLBUTTONDOWN = 0x00A1
    _WM_NCLBUTTONUP = 0x00A2
    _WM_NCMOUSELEAVE = 0x02A2

    _HTCAPTION = 2
    _HTMAXBUTTON = 9
    _HTLEFT = 10
    _HTRIGHT = 11
    _HTTOP = 12
    _HTTOPLEFT = 13
    _HTTOPRIGHT = 14
    _HTBOTTOM = 15
    _HTBOTTOMLEFT = 16
    _HTBOTTOMRIGHT = 17

    _SM_CXSIZEFRAME = 32
    _SM_CYSIZEFRAME = 33
    _SM_CXPADDEDBORDER = 92

    _DWMWA_USE_IMMERSIVE_DARK_MODE = 20
    _DWMWA_WINDOW_CORNER_PREFERENCE = 33
    _DWMWA_BORDER_COLOR = 34
    _DWMWCP_ROUND = 2
    _TME_LEAVE = 0x00000002
    _TME_NONCLIENT = 0x00000010

    class _MARGINS(ctypes.Structure):
        _fields_ = [
            ("cxLeftWidth", ctypes.c_int),
            ("cxRightWidth", ctypes.c_int),
            ("cyTopHeight", ctypes.c_int),
            ("cyBottomHeight", ctypes.c_int),
        ]

    class _NCCALCSIZE_PARAMS(ctypes.Structure):
        _fields_ = [
            ("rgrc", wintypes.RECT * 3),
            ("lppos", ctypes.c_void_p),
        ]

    class _TRACKMOUSEEVENT(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("hwndTrack", wintypes.HWND),
            ("dwHoverTime", wintypes.DWORD),
        ]


DARK_NEON_QSS = """
* {
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 12px;
}
QDialog, QMessageBox, QInputDialog {
    background-color: #0b101d;
    color: #e2e8f0;
}
QToolTip {
    background-color: #0f172a;
    color: #e2e8f0;
    border: 1px solid rgba(56, 189, 248, 0.42);
    border-radius: 5px;
    padding: 5px 8px;
    font-size: 11px;
}
#RootFrame {
    background-color: #0a0e1a;
    border: 1px solid rgba(56, 189, 248, 0.24);
    border-radius: 12px;
}
#RootFrame[winNative="true"] {
    border-radius: 0px;
    border: none;
}
#RootFrame[winNative="true"] #TitleHeaderBar,
#RootFrame[winNative="true"] #FloatingStatusBar {
    border-radius: 0px;
}
#RootFrame[maximized="true"] {
    border-radius: 0px;
    border: none;
}
#RootFrame[maximized="true"] #TitleHeaderBar,
#RootFrame[maximized="true"] #FloatingStatusBar {
    border-radius: 0px;
}
QWidget {
    color: #e2e8f0;
}
#TitleHeaderBar {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #111829, stop:1 #0b101d);
    border-top-left-radius: 11px;
    border-top-right-radius: 11px;
    border-bottom: 1px solid rgba(56, 189, 248, 0.14);
}
#AppTitleLabel {
    color: #f1f5f9;
    font-weight: 600;
    font-size: 12px;
    padding-left: 2px;
    padding-right: 4px;
}
#ToolbarDivider {
    background-color: rgba(148, 163, 184, 0.22);
    border: none;
    min-width: 1px;
    max-width: 1px;
    min-height: 18px;
    max-height: 18px;
    margin: 0px 3px;
}
QPushButton, QToolButton {
    background-color: rgba(19, 29, 51, 200);
    color: #e2e8f0;
    border: 1px solid rgba(56, 189, 248, 0.18);
    border-radius: 6px;
    padding: 4px 10px;
    font-weight: 500;
}
QPushButton:hover, QToolButton:hover {
    background-color: rgba(26, 40, 70, 240);
    border-color: rgba(0, 240, 255, 0.65);
    color: #00f0ff;
}
QPushButton:checked, QToolButton:checked, QPushButton:pressed {
    background-color: rgba(3, 75, 117, 215);
    border-color: #00f0ff;
    color: #ffffff;
}
QPushButton:disabled, QToolButton:disabled {
    background-color: rgba(15, 23, 42, 120);
    color: #475569;
    border-color: rgba(71, 85, 105, 0.18);
}
#ToolbarBtn, #ToolbarMenuBtn {
    background-color: transparent;
    color: #cbd5e1;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 0px 7px;
    font-size: 12px;
    font-weight: 500;
}
#ToolbarBtn:hover, #ToolbarMenuBtn:hover {
    background-color: rgba(30, 46, 78, 185);
    border-color: rgba(56, 189, 248, 0.30);
    color: #ffffff;
}
#ToolbarBtn:checked, #ToolbarBtn:pressed, #ToolbarMenuBtn:pressed {
    background-color: rgba(3, 75, 117, 190);
    border-color: rgba(0, 240, 255, 0.65);
    color: #ffffff;
}
#ToolbarMenuBtn::menu-indicator {
    image: none;
    width: 0px;
    height: 0px;
}
#RunActionBtn {
    background-color: rgba(6, 95, 138, 220);
    color: #ffffff;
    border: 1px solid rgba(0, 240, 255, 0.55);
    border-radius: 6px;
    padding: 0px 10px;
    font-size: 12px;
    font-weight: 600;
}
#RunActionBtn:hover {
    background-color: rgba(8, 118, 170, 245);
    border-color: #00f0ff;
    color: #ffffff;
}
#RunActionBtn:pressed {
    background-color: rgba(3, 75, 117, 255);
}
#ZoomLeftBtn {
    background-color: rgba(15, 23, 42, 170);
    border: 1px solid rgba(56, 189, 248, 0.18);
    border-right: none;
    border-top-left-radius: 6px;
    border-bottom-left-radius: 6px;
    border-top-right-radius: 0px;
    border-bottom-right-radius: 0px;
    padding: 0px;
}
#ZoomMidBtn {
    background-color: rgba(15, 23, 42, 170);
    color: #cbd5e1;
    border: 1px solid rgba(56, 189, 248, 0.18);
    border-radius: 0px;
    padding: 0px 4px;
    font-size: 11px;
    font-weight: 600;
}
#ZoomRightBtn {
    background-color: rgba(15, 23, 42, 170);
    border: 1px solid rgba(56, 189, 248, 0.18);
    border-left: none;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
    border-top-left-radius: 0px;
    border-bottom-left-radius: 0px;
    padding: 0px;
}
#ZoomLeftBtn:hover, #ZoomMidBtn:hover, #ZoomRightBtn:hover {
    background-color: rgba(26, 40, 70, 230);
    border-color: rgba(0, 240, 255, 0.55);
    color: #00f0ff;
}
#WinCtrlBtn, #WinCloseBtn {
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 0px;
}
#WinCtrlBtn:hover, #WinCtrlBtn[ncHovered="true"] {
    background: rgba(255, 255, 255, 0.09);
}
#WinCloseBtn:hover {
    background: rgba(239, 68, 68, 0.88);
}
#FlatIconBtn, #SidebarIconBtn {
    background: transparent;
    border: none;
    border-radius: 5px;
    padding: 0px;
}
#FlatIconBtn:hover, #SidebarIconBtn:hover {
    background: rgba(56, 189, 248, 0.15);
}
#FlatIconBtn:pressed, #SidebarIconBtn:pressed {
    background: rgba(56, 189, 248, 0.25);
}
QTabWidget::pane {
    background-color: #0a0e1a;
    border: none;
}
QTabWidget::tab-bar {
    alignment: left;
}
#EditorTabWidget {
    background-color: #080c16;
}
#EditorTabBar {
    background-color: #080c16;
    border-bottom: 1px solid rgba(56, 189, 248, 0.12);
}
#EditorTabBar::tab {
    background-color: #080c16;
    color: #94a3b8;
    border: none;
    border-right: 1px solid rgba(56, 189, 248, 0.08);
    border-bottom: 1px solid rgba(56, 189, 248, 0.12);
    min-height: 35px;
    max-height: 35px;
    min-width: 110px;
    max-width: 240px;
    padding: 0px 10px 0px 14px;
    margin: 0px;
    font-size: 12px;
}
#EditorTabBar::tab:hover {
    background-color: rgba(19, 29, 51, 180);
    color: #e2e8f0;
}
#EditorTabBar::tab:selected {
    background-color: #0a0e1a;
    color: #ffffff;
    font-weight: 600;
    border-top: 2px solid #00f0ff;
    border-bottom: 1px solid #0a0e1a;
}
#TabCloseBtn {
    background: transparent;
    border: none;
    padding: 0px;
    margin: 0px 2px 0px 4px;
    border-radius: 4px;
}
#TabCloseBtn:hover {
    background: rgba(56, 189, 248, 0.20);
}
QSplitter::handle {
    background-color: rgba(56, 189, 248, 0.10);
    border: none;
}
QSplitter::handle:horizontal {
    width: 1px;
}
QSplitter::handle:vertical {
    height: 1px;
}
QSplitter::handle:hover {
    background-color: rgba(0, 240, 255, 0.65);
}
#ProjectSidebar {
    background-color: #080c16;
    border: none;
}
#SidebarHeader {
    background-color: #080c16;
    border-bottom: 1px solid rgba(56, 189, 248, 0.12);
}
#SidebarTitle {
    color: #7dd3fc;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.9px;
}
#ProjectTree {
    background-color: #080c16;
    color: #e2e8f0;
    border: none;
    outline: none;
    padding: 4px 4px 6px 4px;
    font-size: 12px;
}
#ProjectTree::item {
    padding: 4px 6px;
    border-radius: 5px;
    margin: 1px 2px;
}
#ProjectTree::item:selected {
    background-color: rgba(3, 75, 117, 210);
    color: #ffffff;
}
#ProjectTree::item:hover:!selected {
    background-color: rgba(23, 35, 62, 195);
    color: #ffffff;
}
#SearchBar {
    background-color: #0d1424;
    border-bottom: 1px solid rgba(56, 189, 248, 0.16);
}
#SearchFieldLabel {
    color: #94a3b8;
    font-size: 12px;
    font-weight: 500;
}
#SearchNavBtn, #SearchOptionBtn {
    background-color: rgba(19, 29, 51, 200);
    color: #cbd5e1;
    border: 1px solid rgba(56, 189, 248, 0.20);
    border-radius: 5px;
    padding: 0px;
    font-size: 11px;
    font-weight: 600;
}
#SearchNavBtn:hover, #SearchOptionBtn:hover {
    background-color: rgba(26, 40, 70, 240);
    border-color: rgba(0, 240, 255, 0.65);
    color: #00f0ff;
}
#SearchOptionBtn:checked {
    background-color: rgba(3, 75, 117, 225);
    border-color: #00f0ff;
    color: #ffffff;
}
#SearchStatusLabel {
    color: #94a3b8;
    font-size: 11px;
    padding-right: 4px;
}
#SearchStatusLabel[state="ok"] {
    color: #7dd3fc;
}
#SearchStatusLabel[state="error"] {
    color: #fb7185;
}
#BottomPanelBar {
    background-color: #0b1120;
    border-top: 1px solid rgba(56, 189, 248, 0.16);
    border-bottom: 1px solid rgba(56, 189, 248, 0.12);
}
#PanelTabBtn {
    background: transparent;
    color: #94a3b8;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0px;
    padding: 0px 12px;
    font-size: 12px;
    font-weight: 500;
}
#PanelTabBtn:hover {
    color: #e2e8f0;
    background: rgba(30, 46, 78, 90);
}
#PanelTabBtn:checked {
    color: #00f0ff;
    font-weight: 600;
    border-bottom: 2px solid #00f0ff;
    background: rgba(10, 14, 26, 95);
}
#PanelActionBtn {
    background-color: rgba(19, 29, 51, 185);
    color: #cbd5e1;
    border: 1px solid rgba(56, 189, 248, 0.18);
    border-radius: 5px;
    padding: 0px 10px;
    font-size: 11px;
    font-weight: 500;
}
#PanelActionBtn:hover {
    background-color: rgba(26, 40, 70, 235);
    border-color: rgba(0, 240, 255, 0.65);
    color: #00f0ff;
}
#PanelRunBtn {
    background-color: rgba(6, 95, 138, 210);
    color: #ffffff;
    border: 1px solid rgba(0, 240, 255, 0.50);
    border-radius: 5px;
    padding: 0px 10px;
    font-size: 11px;
    font-weight: 600;
}
#PanelRunBtn:hover {
    background-color: rgba(8, 118, 170, 240);
    border-color: #00f0ff;
}
#PanelStatusLabel {
    color: #64748b;
    font-size: 11px;
    padding: 0px 4px;
}
#ConsoleInputBar {
    background-color: #080c16;
    border-top: 1px solid rgba(56, 189, 248, 0.14);
}
#ShellPrompt {
    color: #00f0ff;
    font-weight: 700;
}
QLineEdit, QComboBox, QSpinBox {
    background-color: #0a0e1a;
    color: #f8fafc;
    border: 1px solid rgba(56, 189, 248, 0.24);
    border-radius: 5px;
    padding: 4px 9px;
    selection-background-color: #034b75;
    selection-color: #ffffff;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-color: #00f0ff;
    background-color: #0c1222;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background-color: #0d1424;
    color: #f8fafc;
    border: 1px solid rgba(56, 189, 248, 0.35);
    selection-background-color: #034b75;
    selection-color: #ffffff;
    outline: none;
    padding: 4px;
}
QPlainTextEdit {
    background-color: #0a0e1a;
    color: #ffffff;
    border: none;
}
#LintTable {
    background-color: #0a0e1a;
    alternate-background-color: #0d1323;
    color: #e2e8f0;
    border: none;
    outline: none;
}
#LintTable::item {
    padding: 2px 8px;
    border-bottom: 1px solid rgba(56, 189, 248, 0.06);
}
#LintTable::item:selected {
    background-color: #034b75;
    color: #ffffff;
}
QHeaderView::section {
    background-color: #0c1220;
    color: #7dd3fc;
    border: none;
    border-bottom: 1px solid rgba(56, 189, 248, 0.16);
    padding: 6px 8px;
    font-size: 11px;
    font-weight: 600;
}
QMenu {
    background-color: #0d1424;
    color: #e2e8f0;
    border: 1px solid rgba(56, 189, 248, 0.32);
    border-radius: 8px;
    padding: 5px;
}
QMenu::item {
    padding: 6px 24px 6px 14px;
    border-radius: 5px;
}
QMenu::item:selected {
    background-color: #034b75;
    color: #ffffff;
}
QMenu::separator {
    height: 1px;
    background: rgba(56, 189, 248, 0.14);
    margin: 5px 8px;
}
QStatusBar, #FloatingStatusBar {
    background-color: #070a14;
    border-top: 1px solid rgba(56, 189, 248, 0.12);
    border-bottom-left-radius: 11px;
    border-bottom-right-radius: 11px;
    color: #94a3b8;
    font-size: 11px;
}
QStatusBar::item {
    border: none;
}
QStatusBar QLabel {
    color: #94a3b8;
    font-size: 11px;
    padding: 0px 8px;
}
#StatusAccentLabel {
    color: #7dd3fc;
    font-weight: 500;
}
#StatusDivider {
    background-color: rgba(148, 163, 184, 0.22);
    border: none;
    min-width: 1px;
    max-width: 1px;
    min-height: 12px;
    max-height: 12px;
    margin: 0px 2px;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px 2px 2px 0px;
}
QScrollBar::handle:vertical {
    background: rgba(51, 65, 85, 185);
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #0284c7;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 0px 2px 2px 2px;
}
QScrollBar::handle:horizontal {
    background: rgba(51, 65, 85, 185);
    border-radius: 4px;
    min-width: 28px;
}
QScrollBar::handle:horizontal:hover {
    background: #0284c7;
}
QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {
    background: transparent;
    width: 0px;
    height: 0px;
}
"""


class PythonPanelWindow(QMainWindow):
    """Main application window for PythonPanel on Windows 11."""

    APP_NAME = "PythonPanel"
    APP_VERSION = "2.2-win11"
    MAX_SESSION_TABS = 50
    _DRAFT_NAME_RE = re.compile(r"^draft_[0-9]+_[0-9a-f]{8,32}\.txt$")

    def __init__(self, initial_files: Optional[List[str]] = None):
        super().__init__()
        self._win_native_snap = sys.platform == "win32"
        self._win_frame_hwnd: Optional[int] = None
        self._nc_max_hovered = False
        self._compact_toolbar = False
        self._compact_tb_buttons = []

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        if not self._win_native_snap:
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle(self.APP_NAME)
        self.setMinimumSize(640, 480)
        self.resize(1240, 800)
        self._initializing = True
        self._restoring_tabs = False
        self._has_explicit_project = False
        self._drag_pos: Optional[QPoint] = None
        self._resize_margin = 6

        self._apply_app_icon()
        self._load_session_state()
        self.current_theme = self._session_state.get("theme", "pythonpanel-neon")

        self._stats_timer = QTimer(self)
        self._stats_timer.setSingleShot(True)
        self._stats_timer.setInterval(180)
        self._stats_timer.timeout.connect(self._update_stats_now)

        # On Windows 11, let DWM provide native shadow, rounded corners, and Aero Snap
        self._outer_widget = QWidget()
        self._outer_layout = QVBoxLayout(self._outer_widget)
        if self._win_native_snap:
            self._outer_layout.setContentsMargins(0, 0, 0, 0)
        else:
            self._outer_layout.setContentsMargins(12, 12, 12, 12)
        self._outer_layout.setSpacing(0)

        self._root_frame = QFrame()
        self._root_frame.setObjectName("RootFrame")
        self._root_frame.setProperty("winNative", self._win_native_snap)
        self._root_frame.setProperty("maximized", False)
        if not self._win_native_snap:
            shadow = QGraphicsDropShadowEffect(self._root_frame)
            shadow.setBlurRadius(28)
            shadow.setOffset(0, 6)
            shadow.setColor(QColor(0, 0, 0, 190))
            self._root_frame.setGraphicsEffect(shadow)

        self._frame_layout = QVBoxLayout(self._root_frame)
        self._frame_layout.setContentsMargins(0, 0, 0, 0)
        self._frame_layout.setSpacing(0)

        self._outer_layout.addWidget(self._root_frame)
        self.setCentralWidget(self._outer_widget)

        self._build_toolbar()
        self._build_central_area()
        self._build_status_bar()
        self._setup_shortcuts()

        self._open_initial_targets(initial_files or [])
        self._sync_active_editor_ui()
        self.toggle_project_sidebar(
            True if self._has_explicit_project else self._session_state.get("sidebar_visible", True)
        )
        self._initializing = False

    def _apply_app_icon(self):
        for name in ("pythonpanel.ico", "pythonpanel.svg"):
            p = resource_path(name)
            if os.path.isfile(p):
                icon = QIcon(p)
                if not icon.isNull():
                    self.setWindowIcon(icon)
                    if QApplication.instance():
                        QApplication.instance().setWindowIcon(icon)
                    break

    # --------------------------------------------------------------------------
    # Config & Session Persistence
    # --------------------------------------------------------------------------
    def _get_config_dir(self) -> str:
        env_dir = os.environ.get("PYTHONPANEL_CONFIG_DIR")
        if env_dir and isinstance(env_dir, str) and "\x00" not in env_dir:
            d = os.path.abspath(os.path.expanduser(env_dir))
        elif sys.platform == "win32":
            d = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "PythonPanel")
        else:
            d = os.path.expanduser("~/.config/pythonpanel")
        os.makedirs(d, exist_ok=True)
        return d

    def _get_drafts_dir(self) -> str:
        d = os.path.join(self._get_config_dir(), "drafts")
        os.makedirs(d, exist_ok=True)
        return d

    def _save_default_interpreter_config(self, interp_path: str):
        cfg_dir = self._get_config_dir()
        cfg_path = os.path.join(cfg_dir, "config.json")
        data = {}
        if os.path.isfile(cfg_path):
            try:
                with open(cfg_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    data = loaded
            except Exception:
                pass
        data["default_interpreter"] = interp_path
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def _load_session_state(self):
        path = os.path.join(self._get_config_dir(), "session.json")
        default_font = "Cascadia Mono" if RetinaEditor._font_exists("Cascadia Mono") else "Consolas"
        self._session_state = {
            "sidebar_visible": True,
            "sidebar_position": 256,
            "last_project": None,
            "active_tab": 0,
            "open_tabs": [],
            "show_line_numbers": True,
            "word_wrap": True,
            "theme": "pythonpanel-neon",
            "font_family": default_font,
            "font_size": 11,
        }
        try:
            st = os.lstat(path)
            if stat.S_ISREG(st.st_mode) and st.st_size <= 5 * 1024 * 1024:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    if isinstance(data.get("sidebar_visible"), bool):
                        self._session_state["sidebar_visible"] = data["sidebar_visible"]
                    pos = data.get("sidebar_position")
                    if isinstance(pos, int) and not isinstance(pos, bool):
                        self._session_state["sidebar_position"] = max(150, min(800, pos))
                    lp = data.get("last_project")
                    app_dir = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
                    if (
                        isinstance(lp, str)
                        and "\x00" not in lp
                        and os.path.isdir(lp)
                        and os.path.normcase(os.path.abspath(lp)) != os.path.normcase(app_dir)
                    ):
                        self._session_state["last_project"] = os.path.abspath(lp)
                    at = data.get("active_tab")
                    if isinstance(at, int) and not isinstance(at, bool) and at >= 0:
                        self._session_state["active_tab"] = at
                    rt = data.get("open_tabs")
                    if isinstance(rt, list):
                        self._session_state["open_tabs"] = [
                            x for x in rt[: self.MAX_SESSION_TABS] if isinstance(x, dict)
                        ]
                    if isinstance(data.get("show_line_numbers"), bool):
                        self._session_state["show_line_numbers"] = data["show_line_numbers"]
                    if isinstance(data.get("word_wrap"), bool):
                        self._session_state["word_wrap"] = data["word_wrap"]
                    theme = data.get("theme")
                    if isinstance(theme, str) and theme:
                        self._session_state["theme"] = theme
                    ff = data.get("font_family")
                    if isinstance(ff, str) and 1 <= len(ff) <= 80:
                        self._session_state["font_family"] = RetinaEditor._sanitize_font_family(ff)
                    fs = data.get("font_size")
                    if isinstance(fs, int) and not isinstance(fs, bool):
                        self._session_state["font_size"] = max(6, min(96, fs))
        except Exception:
            pass
        self._saved_sidebar_pos = self._session_state.get("sidebar_position", 256)

    def _read_draft_file(self, draft_name: str) -> Optional[str]:
        if not isinstance(draft_name, str) or not self._DRAFT_NAME_RE.match(draft_name):
            return None
        draft_path = os.path.join(self._get_config_dir(), "drafts", draft_name)
        try:
            st = os.lstat(draft_path)
            if not stat.S_ISREG(st.st_mode) or st.st_size > RetinaEditor.MAX_FILE_SIZE_BYTES:
                return None
            with open(draft_path, "rb") as f:
                raw = f.read(RetinaEditor.MAX_FILE_SIZE_BYTES + 1)
            if len(raw) > RetinaEditor.MAX_FILE_SIZE_BYTES:
                return None
            return raw.replace(b"\x00", b"\xef\xbf\xbd").decode("utf-8", errors="replace")
        except OSError:
            return None

    def _write_draft_file(self, idx: int, text: str) -> str:
        drafts_dir = self._get_drafts_dir()
        encoded = (text or "").replace("\x00", "\ufffd").encode("utf-8")
        if len(encoded) > RetinaEditor.MAX_FILE_SIZE_BYTES:
            raise ValueError("Draft exceeds maximum editor size limit.")
        draft_name = f"draft_{idx}_{uuid.uuid4().hex[:16]}.txt"
        target_path = os.path.join(drafts_dir, draft_name)
        fd, tmp_path = tempfile.mkstemp(prefix=".tmp_draft_", dir=drafts_dir)
        fd_closed = False
        try:
            with os.fdopen(fd, "wb") as f:
                fd_closed = True
                f.write(encoded)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, target_path)
            return draft_name
        except Exception:
            if not fd_closed:
                try:
                    os.close(fd)
                except OSError:
                    pass
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise

    @staticmethod
    def _is_loadable_regular_file(path: str) -> bool:
        try:
            if not path or not isinstance(path, str) or "\x00" in path:
                return False
            st = os.stat(path)
            return stat.S_ISREG(st.st_mode) and st.st_size <= RetinaEditor.MAX_FILE_SIZE_BYTES
        except OSError:
            return False

    def _save_session_state(self, include_documents: bool = False) -> bool:
        if getattr(self, "_initializing", False):
            return True
        cfg_dir = self._get_config_dir()
        path = os.path.join(cfg_dir, "session.json")
        created_drafts = []
        referenced_drafts = set()
        try:
            cur_ed = self.get_current_editor()
            font_family = cur_ed.base_font_family if cur_ed else self._session_state.get("font_family", "Consolas")
            font_size = cur_ed.base_font_size if cur_ed else self._session_state.get("font_size", 11)

            if include_documents:
                open_tabs = []
                n_pages = self.tabs.count()
                for i in range(min(n_pages, self.MAX_SESSION_TABS)):
                    ed = self.tabs.widget(i)
                    if not isinstance(ed, RetinaEditor):
                        continue
                    if n_pages == 1 and not ed.file_path and len(ed.get_text()) == 0:
                        break
                    text = ed.get_text()
                    needs_draft = (
                        (ed.file_path is None and len(text) > 0)
                        or (ed.file_path is not None and (ed.is_modified() or not os.path.isfile(ed.file_path)))
                    )
                    if needs_draft:
                        draft_name = self._write_draft_file(i, text)
                        created_drafts.append(draft_name)
                        referenced_drafts.add(draft_name)
                        is_mod = True
                    else:
                        draft_name = None
                        is_mod = False
                    line, col = ed.get_cursor_position()
                    open_tabs.append({
                        "file_path": os.path.abspath(ed.file_path) if ed.file_path else None,
                        "draft_file": draft_name,
                        "is_modified": is_mod,
                        "cursor_line": line,
                        "cursor_col": col,
                        "zoom_index": ed.zoom_index,
                        "encoding": ed.file_encoding,
                        "line_ending": ed.line_ending,
                    })
                active_tab = max(0, self.tabs.currentIndex()) if open_tabs else 0
            else:
                open_tabs = self._session_state.get("open_tabs", [])
                active_tab = self._session_state.get("active_tab", 0)

            sizes = self.h_splitter.sizes()
            sidebar_pos = sizes[0] if sizes and sizes[0] > 50 else getattr(self, "_saved_sidebar_pos", 240)
            state = {
                "sidebar_visible": self.project_sidebar.isVisible(),
                "sidebar_position": max(150, min(800, sidebar_pos)),
                "last_project": self.project_sidebar.get_project_root(),
                "active_tab": active_tab,
                "open_tabs": open_tabs,
                "show_line_numbers": self.btn_line_numbers.isChecked(),
                "word_wrap": self.act_word_wrap.isChecked(),
                "theme": self.current_theme,
                "font_family": font_family,
                "font_size": font_size,
            }

            fd, tmp_path = tempfile.mkstemp(prefix=".tmp_session_", dir=cfg_dir)
            fd_closed = False
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    fd_closed = True
                    json.dump(state, f, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_path, path)
            except Exception:
                if not fd_closed:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                raise

            self._session_state = state
            if include_documents:
                drafts_dir = os.path.join(cfg_dir, "drafts")
                if os.path.isdir(drafts_dir):
                    for existing in os.listdir(drafts_dir):
                        if existing not in referenced_drafts and (
                            self._DRAFT_NAME_RE.match(existing) or existing.startswith(".tmp_draft_")
                        ):
                            try:
                                os.remove(os.path.join(drafts_dir, existing))
                            except OSError:
                                pass
            return True
        except Exception:
            drafts_dir = os.path.join(cfg_dir, "drafts")
            for dname in created_drafts:
                try:
                    os.remove(os.path.join(drafts_dir, dname))
                except OSError:
                    pass
            return False

    # --------------------------------------------------------------------------
    # UI Construction
    # --------------------------------------------------------------------------
    @staticmethod
    def _make_divider(object_name: str = "ToolbarDivider") -> QFrame:
        div = QFrame()
        div.setObjectName(object_name)
        div.setFrameShape(QFrame.Shape.NoFrame)
        return div

    @staticmethod
    def _render_app_logo_pixmap(size: int = 20) -> Optional[QPixmap]:
        svg_path = resource_path("pythonpanel.svg")
        if HAS_QSVG and os.path.isfile(svg_path):
            try:
                renderer = QSvgRenderer(svg_path)
                if renderer.isValid():
                    dpr = 2
                    pm = QPixmap(size * dpr, size * dpr)
                    pm.setDevicePixelRatio(dpr)
                    pm.fill(Qt.GlobalColor.transparent)
                    p = QPainter(pm)
                    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                    renderer.render(p, QRectF(0, 0, size, size))
                    p.end()
                    return pm
            except Exception:
                pass
        icon_file = resource_path("pythonpanel.ico")
        if os.path.isfile(icon_file):
            return QIcon(icon_file).pixmap(size, size)
        return None

    def _build_toolbar(self):
        self.title_bar = QWidget()
        self.title_bar.setObjectName("TitleHeaderBar")
        self.title_bar.setFixedHeight(48)
        tb = QHBoxLayout(self.title_bar)
        tb.setContentsMargins(12, 0, 8, 0)
        tb.setSpacing(3)

        self.lbl_app_icon = QLabel()
        self.lbl_app_icon.setFixedSize(22, 22)
        self.lbl_app_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_pm = self._render_app_logo_pixmap(20)
        if logo_pm is not None:
            self.lbl_app_icon.setPixmap(logo_pm)
        tb.addWidget(self.lbl_app_icon)

        self.lbl_app_title = QLabel(self.APP_NAME)
        self.lbl_app_title.setObjectName("AppTitleLabel")
        self.lbl_app_title.setMaximumWidth(160)
        tb.addWidget(self.lbl_app_title)

        tb.addWidget(self._make_divider())

        def _make_tb_btn(text: str, tip: str, slot, icon_name: Optional[str] = None, checkable: bool = False):
            btn = QPushButton(text)
            btn.setObjectName("ToolbarBtn")
            btn.setFixedHeight(28)
            btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if icon_name:
                btn.setIcon(make_icon(icon_name, color="#94a3b8", size=14, active_color="#00f0ff"))
                btn.setIconSize(QSize(13, 13))
            if checkable:
                btn.setCheckable(True)
            btn.setToolTip(tip)
            btn.clicked.connect(slot)
            return btn

        self.btn_sidebar = _make_tb_btn(
            "Sidebar",
            "Toggle Project Sidebar (Ctrl+B or F9)",
            lambda checked: self.toggle_project_sidebar(checked),
            icon_name="sidebar",
            checkable=True,
        )
        self.btn_sidebar.setChecked(True)
        tb.addWidget(self.btn_sidebar)

        self.btn_new = _make_tb_btn(
            "New",
            "New Document (Ctrl+N or Ctrl+T)",
            lambda: self.new_tab(),
            icon_name="plus",
        )
        tb.addWidget(self.btn_new)

        self.btn_open = _make_tb_btn(
            "Open",
            "Open File (Ctrl+O)",
            self.on_open,
            icon_name="folder_open",
        )
        tb.addWidget(self.btn_open)

        self.btn_save = _make_tb_btn(
            "Save",
            "Save File (Ctrl+S)",
            lambda: self.on_save(),
            icon_name="save",
        )
        tb.addWidget(self.btn_save)

        tb.addStretch(1)

        # Compact segmented Retina Zoom control
        zoom_group = QWidget()
        zoom_group.setFixedSize(92, 28)
        zg = QHBoxLayout(zoom_group)
        zg.setContentsMargins(0, 0, 0, 0)
        zg.setSpacing(0)

        self.btn_zoom_out = QPushButton()
        self.btn_zoom_out.setObjectName("ZoomLeftBtn")
        self.btn_zoom_out.setIcon(make_icon("minus", color="#cbd5e1", size=13, active_color="#00f0ff"))
        self.btn_zoom_out.setIconSize(QSize(11, 11))
        self.btn_zoom_out.setFixedSize(24, 28)
        self.btn_zoom_out.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zoom_out.setToolTip("Retina Zoom Out (Ctrl+-)")
        self.btn_zoom_out.clicked.connect(lambda: self.zoom_active(out=True))
        zg.addWidget(self.btn_zoom_out)

        self.btn_zoom_reset = QPushButton("100%")
        self.btn_zoom_reset.setObjectName("ZoomMidBtn")
        self.btn_zoom_reset.setFixedSize(44, 28)
        self.btn_zoom_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zoom_reset.setToolTip("Reset Retina Zoom (Ctrl+0)")
        self.btn_zoom_reset.clicked.connect(lambda: self.zoom_active(reset=True))
        zg.addWidget(self.btn_zoom_reset)

        self.btn_zoom_in = QPushButton()
        self.btn_zoom_in.setObjectName("ZoomRightBtn")
        self.btn_zoom_in.setIcon(make_icon("plus", color="#cbd5e1", size=13, active_color="#00f0ff"))
        self.btn_zoom_in.setIconSize(QSize(11, 11))
        self.btn_zoom_in.setFixedSize(24, 28)
        self.btn_zoom_in.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_zoom_in.setToolTip("Retina Zoom In (Ctrl++)")
        self.btn_zoom_in.clicked.connect(lambda: self.zoom_active(out=False))
        zg.addWidget(self.btn_zoom_in)

        tb.addWidget(zoom_group)
        tb.addWidget(self._make_divider())

        self.btn_search = _make_tb_btn(
            "Find",
            "Find and Replace (Ctrl+F)",
            self.on_show_find,
            icon_name="search",
        )
        tb.addWidget(self.btn_search)

        self.btn_run = QPushButton("Run")
        self.btn_run.setObjectName("RunActionBtn")
        self.btn_run.setIcon(make_icon("run", color="#00f0ff", size=13, active_color="#ffffff"))
        self.btn_run.setIconSize(QSize(12, 12))
        self.btn_run.setFixedHeight(28)
        self.btn_run.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.btn_run.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_run.setToolTip("Run Script in Base Interpreter (F5)")
        self.btn_run.clicked.connect(self.run_active_script)
        tb.addWidget(self.btn_run)

        self.btn_shell = _make_tb_btn(
            "Shell",
            "Interactive Python Shell",
            lambda: self.toggle_bottom_panel(tab_index=0),
            icon_name="shell",
        )
        tb.addWidget(self.btn_shell)

        self.btn_lint = _make_tb_btn(
            "Lint",
            "Pylint Diagnostics & Syntax Check (F8)",
            lambda: self.toggle_bottom_panel(tab_index=2),
            icon_name="lint",
        )
        tb.addWidget(self.btn_lint)

        self.btn_line_numbers = _make_tb_btn(
            "# Lines",
            "Toggle Line Numbers",
            self._on_toggle_line_numbers,
            checkable=True,
        )
        self.btn_line_numbers.setChecked(self._session_state.get("show_line_numbers", True))
        tb.addWidget(self.btn_line_numbers)

        self.btn_menu = QToolButton()
        self.btn_menu.setObjectName("ToolbarMenuBtn")
        self.btn_menu.setText("Menu")
        self.btn_menu.setIcon(make_icon("menu", color="#94a3b8", size=14, active_color="#00f0ff"))
        self.btn_menu.setIconSize(QSize(13, 13))
        self.btn_menu.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.btn_menu.setFixedHeight(28)
        self.btn_menu.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.btn_menu.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_menu.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.btn_menu.setMenu(self._build_main_menu())
        tb.addWidget(self.btn_menu)

        tb.addWidget(self._make_divider())

        # Frameless Window Controls (crisp HiDPI vector icons)
        self.btn_min = QPushButton()
        self.btn_min.setObjectName("WinCtrlBtn")
        self.btn_min.setIcon(make_icon("win_min", color="#94a3b8", size=14, active_color="#ffffff"))
        self.btn_min.setIconSize(QSize(13, 13))
        self.btn_min.setFixedSize(32, 28)
        self.btn_min.setToolTip("Minimize")
        self.btn_min.clicked.connect(self.showMinimized)
        tb.addWidget(self.btn_min)

        self.btn_max = QPushButton()
        self.btn_max.setObjectName("WinCtrlBtn")
        self.btn_max.setIcon(make_icon("win_max", color="#94a3b8", size=14, active_color="#ffffff"))
        self.btn_max.setIconSize(QSize(13, 13))
        self.btn_max.setFixedSize(32, 28)
        self.btn_max.setToolTip("Maximize / Restore")
        self.btn_max.clicked.connect(self._toggle_maximize)
        tb.addWidget(self.btn_max)

        self.btn_win_close = QPushButton()
        self.btn_win_close.setObjectName("WinCloseBtn")
        self.btn_win_close.setIcon(make_icon("win_close", color="#94a3b8", size=14, active_color="#ffffff"))
        self.btn_win_close.setIconSize(QSize(13, 13))
        self.btn_win_close.setFixedSize(32, 28)
        self.btn_win_close.setToolTip("Close (Ctrl+Q)")
        self.btn_win_close.clicked.connect(self.close)
        tb.addWidget(self.btn_win_close)

        self._compact_tb_buttons = [
            (self.btn_sidebar, "Sidebar", ""),
            (self.btn_new, "New", ""),
            (self.btn_open, "Open", ""),
            (self.btn_save, "Save", ""),
            (self.btn_search, "Find", ""),
            (self.btn_shell, "Shell", ""),
            (self.btn_lint, "Lint", ""),
            (self.btn_line_numbers, "# Lines", "#"),
        ]

        self._frame_layout.addWidget(self.title_bar)

    def _update_toolbar_compact_mode(self):
        w = self.width()
        compact = w < 1020
        ultra_compact = w < 720
        if compact != self._compact_toolbar:
            self._compact_toolbar = compact
            for btn, full_txt, compact_txt in self._compact_tb_buttons:
                btn.setText(compact_txt if compact else full_txt)
            if compact:
                self.btn_menu.setText("")
                self.btn_menu.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
                self.lbl_app_title.setMaximumWidth(120)
            else:
                self.btn_menu.setText("Menu")
                self.btn_menu.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                self.lbl_app_title.setMaximumWidth(160)
        if hasattr(self, "lbl_app_title"):
            self.lbl_app_title.setVisible(not ultra_compact)
        if hasattr(self, "lbl_stats"):
            self.lbl_stats.setVisible(not ultra_compact)

    def _build_main_menu(self) -> QMenu:
        menu = QMenu(self)

        menu.addAction("Open Project Folder...\tCtrl+Shift+O", self.on_open_folder)
        menu.addAction("Save As...\tCtrl+Shift+S", self.on_save_as)
        menu.addAction("Close Tab\tCtrl+W", self.close_current_tab)
        menu.addSeparator()

        run_menu = menu.addMenu("Python Execution")
        run_menu.addAction("Run Module\tF5", self.run_active_script)
        run_menu.addAction("Run with Arguments...\tShift+F5", self.on_run_with_args)
        run_menu.addAction("Check Module Syntax\tAlt+X", self.on_check_syntax)
        run_menu.addAction("Python Interactive Shell", lambda: self.toggle_bottom_panel(force_show=True, tab_index=0))
        run_menu.addAction("Restart Shell\tCtrl+F6", lambda: self.panel.restart_shell())
        run_menu.addSeparator()
        run_menu.addAction("Select Python Interpreter...", self.on_select_interpreter)

        edit_menu = menu.addMenu("Code Editing Tools")
        edit_menu.addAction("Duplicate Line\tCtrl+D", lambda: self._call_editor("duplicate_line"))
        edit_menu.addAction("Delete Line\tCtrl+Shift+K", lambda: self._call_editor("delete_line"))
        edit_menu.addAction("Toggle Line Comment\tCtrl+/", lambda: self._call_editor("toggle_comment"))
        edit_menu.addAction("Move Line Up\tAlt+Up", lambda: self._call_editor("move_line_up"))
        edit_menu.addAction("Move Line Down\tAlt+Down", lambda: self._call_editor("move_line_down"))
        edit_menu.addAction("Join Lines\tCtrl+J", lambda: self._call_editor("join_lines"))
        edit_menu.addSeparator()
        edit_menu.addAction("Convert to UPPERCASE\tCtrl+Shift+U", lambda: self._call_editor("convert_case", True))
        edit_menu.addAction("Convert to lowercase\tCtrl+U", lambda: self._call_editor("convert_case", False))
        edit_menu.addAction("Indent Block\tCtrl+]", lambda: self._call_editor("indent_block"))
        edit_menu.addAction("Unindent Block\tCtrl+[", lambda: self._call_editor("unindent_block"))

        menu.addSeparator()
        menu.addAction("Go to Line...\tCtrl+G", self.on_goto_line)

        self.act_word_wrap = QAction("Word Wrap", self, checkable=True)
        self.act_word_wrap.setChecked(self._session_state.get("word_wrap", True))
        self.act_word_wrap.toggled.connect(self._set_all_word_wrap)
        menu.addAction(self.act_word_wrap)

        self.act_sidebar = QAction("Project Sidebar\tCtrl+B", self, checkable=True)
        self.act_sidebar.setChecked(True)
        self.act_sidebar.toggled.connect(self.toggle_project_sidebar)
        menu.addAction(self.act_sidebar)

        menu.addAction("Font Selection...", self.on_choose_font)

        theme_menu = menu.addMenu("Color Theme")
        theme_group = QActionGroup(self)
        theme_group.setExclusive(True)
        for s_id, title in RetinaEditor.get_available_themes():
            act = QAction(title, self, checkable=True)
            if s_id == self.current_theme:
                act.setChecked(True)
            act.triggered.connect(lambda _chk, tid=s_id: self._apply_theme_to_all(tid))
            theme_group.addAction(act)
            theme_menu.addAction(act)

        menu.addSeparator()
        menu.addAction("Retina Vision / HiDPI Info", self.on_retina_info)
        menu.addAction("About PythonPanel", self.on_about)
        return menu

    def _build_central_area(self):
        central = QWidget()
        v = QVBoxLayout(central)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.search_bar = SearchBar(None, self)
        v.addWidget(self.search_bar)

        self.h_splitter = QSplitter(Qt.Orientation.Horizontal)

        self.project_sidebar = ProjectSidebar()
        self.project_sidebar.get_active_file_callback = self._get_current_file_path
        self.project_sidebar.file_activated.connect(self.open_file_from_tree)
        self.project_sidebar.file_renamed.connect(self._on_tree_file_renamed)
        self.project_sidebar.file_deleted.connect(self._on_tree_file_deleted)
        self.project_sidebar.project_changed.connect(self._on_project_changed)
        self.project_sidebar.close_requested.connect(lambda: self.toggle_project_sidebar(False))
        self.h_splitter.addWidget(self.project_sidebar)

        self.v_splitter = QSplitter(Qt.Orientation.Vertical)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("EditorTabWidget")
        self.tabs.setDocumentMode(True)
        self.tabs.setTabsClosable(False)
        self.tabs.setMovable(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.tabBar().setObjectName("EditorTabBar")
        self.tabs.tabBar().setFixedHeight(36)
        self.tabs.tabBar().setExpanding(False)
        self.tabs.tabBar().setDrawBase(True)
        self.tabs.currentChanged.connect(self._on_tab_switched)
        self.v_splitter.addWidget(self.tabs)

        self.panel = PythonWorkspacePanel(self.get_current_editor)
        self.panel.goto_location.connect(self._goto_editor_location)
        self.panel.close_requested.connect(lambda: self.toggle_bottom_panel(force_show=False))
        self.panel.setVisible(False)
        self.v_splitter.addWidget(self.panel)
        self.v_splitter.setStretchFactor(0, 3)
        self.v_splitter.setStretchFactor(1, 1)

        self.h_splitter.addWidget(self.v_splitter)
        self.h_splitter.setStretchFactor(0, 0)
        self.h_splitter.setStretchFactor(1, 1)
        self.h_splitter.setSizes([self._saved_sidebar_pos, 900])

        v.addWidget(self.h_splitter, 1)
        self._frame_layout.addWidget(central, 1)

    @staticmethod
    def _format_interpreter_badge(ver: str) -> str:
        clean = (ver or "Python 3").strip()
        if not clean.lower().startswith("python"):
            clean = f"Python {clean}"
        return f"{clean} (Base)"

    def _build_status_bar(self):
        sb = QStatusBar()
        self.status_bar = sb
        sb.setObjectName("FloatingStatusBar")
        sb.setFixedHeight(28)
        sb.setContentsMargins(10, 0, 10, 0)
        sb.setSizeGripEnabled(False)
        self._frame_layout.addWidget(sb)

        self.lbl_pos = QLabel("Ln 1, Col 1")
        self.lbl_stats = QLabel("1 line, 0 words, 0 chars")
        sb.addWidget(self.lbl_pos)
        sb.addWidget(self._make_divider("StatusDivider"))
        sb.addWidget(self.lbl_stats)

        self.lbl_zoom = QLabel("Retina: 100%")
        self.lbl_encoding = QLabel("UTF-8 | CRLF")
        interp_name = InterpreterManager.get_interpreter_version()
        self.lbl_interp = QLabel(self._format_interpreter_badge(interp_name))
        self.lbl_interp.setObjectName("StatusAccentLabel")
        self.lbl_interp.setToolTip(InterpreterManager.get_active_interpreter())

        sb.addPermanentWidget(self.lbl_zoom)
        sb.addPermanentWidget(self._make_divider("StatusDivider"))
        sb.addPermanentWidget(self.lbl_encoding)
        sb.addPermanentWidget(self._make_divider("StatusDivider"))
        sb.addPermanentWidget(self.lbl_interp)

    # --------------------------------------------------------------------------
    # Initial Files & Session Restore
    # --------------------------------------------------------------------------
    def _open_initial_targets(self, initial_files: List[str]):
        dir_to_open = None
        files_to_open = []
        for item in initial_files:
            if not item or not isinstance(item, str) or "\x00" in item:
                continue
            abs_i = os.path.abspath(os.path.expanduser(item))
            if os.path.isdir(abs_i):
                dir_to_open = abs_i
            else:
                files_to_open.append(abs_i)

        if dir_to_open:
            self.open_project_folder(dir_to_open)
            self._has_explicit_project = True
        elif not files_to_open:
            lp = self._session_state.get("last_project")
            if isinstance(lp, str) and os.path.isdir(lp):
                self.project_sidebar.set_project_root(lp)

        if not dir_to_open and not files_to_open:
            self._restore_session_tabs(unsaved_only=False)
        else:
            self._restore_session_tabs(unsaved_only=True)

        for f in files_to_open:
            self.new_tab(f)
            if not dir_to_open and not self._has_explicit_project:
                p_dir = os.path.dirname(f)
                if os.path.isdir(p_dir):
                    self.project_sidebar.set_project_root(p_dir)
                    self._has_explicit_project = True

        if not self.project_sidebar.get_project_root():
            cwd = os.getcwd()
            app_dir = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
            if (
                cwd
                and os.path.isdir(cwd)
                and os.path.normcase(os.path.abspath(cwd)) != os.path.normcase(os.path.expanduser("~"))
                and os.path.normcase(os.path.abspath(cwd)) != os.path.normcase(app_dir)
            ):
                self.project_sidebar.set_project_root(cwd)
            else:
                self.project_sidebar.refresh()

        if self.tabs.count() == 0:
            self.new_tab()

    def _restore_session_tabs(self, unsaved_only: bool = False):
        raw_tabs = self._session_state.get("open_tabs") or []
        if not raw_tabs:
            return
        saved_active = self._session_state.get("active_tab", 0)
        target_ed = None
        self._restoring_tabs = True
        try:
            for idx, entry in enumerate(raw_tabs[: self.MAX_SESSION_TABS]):
                if not isinstance(entry, dict):
                    continue
                raw_path = entry.get("file_path")
                file_path = None
                if isinstance(raw_path, str) and raw_path.strip() and "\x00" not in raw_path:
                    cand = os.path.abspath(os.path.expanduser(raw_path))
                    if not os.path.isdir(cand):
                        file_path = cand
                draft_name = entry.get("draft_file")
                draft_text = self._read_draft_file(draft_name) if draft_name else None
                is_unsaved = draft_text is not None

                if unsaved_only and not is_unsaved:
                    continue
                if draft_name and draft_text is None and (not file_path or not self._is_loadable_regular_file(file_path)):
                    continue

                ed = None
                if is_unsaved:
                    if file_path and self._is_loadable_regular_file(file_path):
                        ed = self.new_tab(file_path, reuse_empty=False, silent_error=True)
                    if ed is None:
                        ed = self.new_tab(None, reuse_empty=False, silent_error=True)
                        if ed is not None and file_path:
                            ed.file_path = file_path
                            ed.set_syntax_from_filename(file_path)
                    if ed is not None:
                        ed.apply_unsaved_draft(draft_text)
                        self._update_tab_label(ed)
                else:
                    if file_path:
                        if not self._is_loadable_regular_file(file_path):
                            continue
                        ed = self.new_tab(file_path, reuse_empty=False, silent_error=True)
                    else:
                        ed = self.new_tab(None, reuse_empty=False, silent_error=True)

                if ed is None:
                    continue
                z_idx = entry.get("zoom_index")
                if isinstance(z_idx, int) and 0 <= z_idx < len(RetinaEditor.ZOOM_STEPS):
                    ed.zoom_index = z_idx
                    ed.apply_retina_font()
                c_line = entry.get("cursor_line", 1)
                c_col = entry.get("cursor_col", 1)
                ed.goto_line_col(max(1, int(c_line or 1)), max(1, int(c_col or 1)))
                if idx == saved_active:
                    target_ed = ed
        finally:
            self._restoring_tabs = False

        if not unsaved_only and self.tabs.count() > 0:
            if target_ed is not None:
                idx = self.tabs.indexOf(target_ed)
                if idx != -1:
                    self.tabs.setCurrentIndex(idx)
            else:
                self.tabs.setCurrentIndex(max(0, min(saved_active, self.tabs.count() - 1)))

    # --------------------------------------------------------------------------
    # Tab Management
    # --------------------------------------------------------------------------
    def new_tab(self, file_path: Optional[str] = None, reuse_empty: bool = True, silent_error: bool = False) -> Optional[RetinaEditor]:
        if file_path:
            abs_path = os.path.abspath(os.path.expanduser(file_path))
            for i in range(self.tabs.count()):
                existing = self.tabs.widget(i)
                if isinstance(existing, RetinaEditor) and existing.file_path and os.path.abspath(existing.file_path) == abs_path:
                    self.tabs.setCurrentIndex(i)
                    return existing

            if reuse_empty and self.tabs.count() == 1:
                first_ed = self.tabs.widget(0)
                if (
                    isinstance(first_ed, RetinaEditor)
                    and not first_ed.file_path
                    and not first_ed.is_modified()
                    and len(first_ed.get_text()) == 0
                ):
                    try:
                        if os.path.isfile(abs_path):
                            first_ed.load_file(abs_path)
                        else:
                            first_ed.file_path = abs_path
                            first_ed.set_syntax_from_filename(abs_path)
                        self._update_tab_label(first_ed)
                        self._sync_active_editor_ui()
                        if not self._initializing:
                            self._save_session_state(include_documents=True)
                        return first_ed
                    except Exception as e:
                        if not silent_error:
                            QMessageBox.critical(self, "Error", f"Could not open file:\n{e}")
                        return None if silent_error else first_ed

        try:
            editor = RetinaEditor(file_path=file_path)
        except Exception as e:
            if not silent_error:
                QMessageBox.critical(self, "Error", f"Could not open file:\n{e}")
            return None

        fam = self._session_state.get("font_family", "Consolas")
        sz = self._session_state.get("font_size", 11)
        editor.set_font_family_and_size(fam, sz)
        editor.set_theme(self.current_theme)
        editor.set_show_line_numbers(self.btn_line_numbers.isChecked())
        editor.set_word_wrap(self.act_word_wrap.isChecked())

        editor.cursor_moved.connect(lambda l, c, ed=editor: self._on_cursor_moved(ed, l, c))
        editor.content_modified.connect(lambda m, ed=editor: self._on_content_modified(ed, m))
        editor.zoom_changed.connect(lambda pct, ed=editor: self._on_zoom_changed(ed, pct))
        editor.file_saved.connect(lambda p, ed=editor: self._on_file_saved(ed, p))

        title = os.path.basename(editor.file_path) if editor.file_path else "Untitled"
        idx = self.tabs.addTab(editor, title)

        btn_close = QPushButton()
        btn_close.setObjectName("TabCloseBtn")
        btn_close.setIcon(make_icon("close_sm", color="#64748b", size=12, active_color="#00f0ff"))
        btn_close.setIconSize(QSize(11, 11))
        btn_close.setFixedSize(18, 18)
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.setToolTip("Close Tab (Ctrl+W)")
        btn_close.clicked.connect(lambda _chk=False, ed=editor: self.close_tab_by_editor(ed))
        self.tabs.tabBar().setTabButton(idx, QTabBar.ButtonPosition.RightSide, btn_close)

        self.tabs.setCurrentIndex(idx)
        self._sync_active_editor_ui()

        if file_path and not self._initializing:
            self._save_session_state(include_documents=True)
        return editor

    def get_current_editor(self) -> Optional[RetinaEditor]:
        w = self.tabs.currentWidget()
        return w if isinstance(w, RetinaEditor) else None

    def close_current_tab(self):
        idx = self.tabs.currentIndex()
        if idx != -1:
            self.close_tab(idx)

    def close_tab_by_editor(self, editor: RetinaEditor):
        idx = self.tabs.indexOf(editor)
        if idx != -1:
            self.close_tab(idx)

    def close_tab(self, index: int):
        ed = self.tabs.widget(index)
        if not isinstance(ed, RetinaEditor):
            return
        if ed.is_modified():
            fname = os.path.basename(ed.file_path) if ed.file_path else "Untitled"
            resp = QMessageBox.warning(
                self,
                "Unsaved Changes",
                f'Save changes to "{fname}" before closing?',
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )
            if resp == QMessageBox.StandardButton.Save:
                if not self.on_save(ed):
                    return
            elif resp != QMessageBox.StandardButton.Discard:
                return

        self.tabs.removeTab(index)
        ed.deleteLater()
        if self.tabs.count() == 0:
            self.new_tab()
        else:
            self.update_title()
        self._save_session_state(include_documents=True)

    def _on_tab_switched(self, _index: int):
        self._sync_active_editor_ui()

    def _sync_active_editor_ui(self):
        ed = self.get_current_editor()
        if not ed:
            return
        self.search_bar.set_editor(ed)
        self.update_title()
        line, col = ed.get_cursor_position()
        self.lbl_pos.setText(f"Ln {line}, Col {col}")
        self.lbl_encoding.setText(f"{ed.file_encoding} | {ed.line_ending}")
        self._update_stats_now()
        pct = ed.get_zoom_percent()
        self.btn_zoom_reset.setText(f"{pct}%")
        self.lbl_zoom.setText(f"Retina: {pct}%")
        if ed.file_path and self.project_sidebar.isVisible() and self.project_sidebar.get_project_root():
            self.project_sidebar.highlight_file(ed.file_path)
        ed.source_view.setFocus()

    def _update_tab_label(self, ed: RetinaEditor):
        idx = self.tabs.indexOf(ed)
        if idx == -1:
            return
        name = os.path.basename(ed.file_path) if ed.file_path else "Untitled"
        if ed.is_modified():
            name = "● " + name
        self.tabs.setTabText(idx, name)
        self.tabs.setTabToolTip(idx, ed.file_path or "Unsaved document")

    def update_title(self):
        ed = self.get_current_editor()
        if not ed:
            self.setWindowTitle(self.APP_NAME)
            if hasattr(self, "lbl_app_title"):
                self.lbl_app_title.setText(self.APP_NAME)
            return
        name = os.path.basename(ed.file_path) if ed.file_path else "Untitled"
        mod = "* " if ed.is_modified() else ""
        full_title = f"{mod}{name} - {self.APP_NAME}"
        self.setWindowTitle(full_title)
        if hasattr(self, "lbl_app_title"):
            self.lbl_app_title.setText(f"{mod}{name}")

    def _on_cursor_moved(self, ed: RetinaEditor, line: int, col: int):
        if ed is self.get_current_editor():
            self.lbl_pos.setText(f"Ln {line}, Col {col}")

    def _on_content_modified(self, ed: RetinaEditor, _modified: bool):
        self._update_tab_label(ed)
        if ed is self.get_current_editor():
            self.update_title()
            self._stats_timer.start()

    def _on_zoom_changed(self, ed: RetinaEditor, pct: int):
        if ed is self.get_current_editor():
            self.btn_zoom_reset.setText(f"{pct}%")
            self.lbl_zoom.setText(f"Retina: {pct}%")

    def _on_file_saved(self, ed: RetinaEditor, path: str):
        self._update_tab_label(ed)
        if ed is self.get_current_editor():
            self.update_title()
            self.lbl_encoding.setText(f"{ed.file_encoding} | {ed.line_ending}")
        if self.project_sidebar.get_project_root():
            self.project_sidebar.refresh()
            self.project_sidebar.highlight_file(path)
        self._save_session_state(include_documents=True)

    def _update_stats_now(self):
        ed = self.get_current_editor()
        if not ed:
            return
        lines = ed.get_line_count()
        words = ed.get_word_count()
        chars = ed.get_char_count()
        l_lbl = "line" if lines == 1 else "lines"
        w_lbl = "word" if words == 1 else "words"
        c_lbl = "char" if chars == 1 else "chars"
        self.lbl_stats.setText(f"{lines:,} {l_lbl}, {words:,} {w_lbl}, {chars:,} {c_lbl}")

    # --------------------------------------------------------------------------
    # File Actions
    # --------------------------------------------------------------------------
    def on_open(self):
        start_dir = self.project_sidebar.get_project_root() or os.path.expanduser("~")
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Open File",
            start_dir,
            "Python & Text Files (*.py *.pyw *.txt *.md *.json *.xml *.yaml *.yml);;All Files (*)",
        )
        for p in paths:
            self.new_tab(p)

    def on_open_folder(self):
        self.project_sidebar.on_open_folder_dialog()
        self.toggle_project_sidebar(True)

    def open_project_folder(self, folder_path: str):
        self.project_sidebar.set_project_root(folder_path)
        self.toggle_project_sidebar(True)

    def open_file_from_tree(self, path: str):
        self.new_tab(path)

    def _get_current_file_path(self) -> Optional[str]:
        ed = self.get_current_editor()
        return ed.file_path if ed else None

    def _on_tree_file_renamed(self, old_path: str, new_path: str):
        abs_old = os.path.abspath(old_path)
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, RetinaEditor) and ed.file_path and os.path.abspath(ed.file_path) == abs_old:
                ed.file_path = os.path.abspath(new_path)
                ed.set_syntax_from_filename(new_path)
                self._update_tab_label(ed)
                self.update_title()

    def _on_tree_file_deleted(self, path: str):
        abs_del = os.path.abspath(path)
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, RetinaEditor) and ed.file_path and os.path.abspath(ed.file_path) == abs_del:
                ed.set_modified(True)
                self._update_tab_label(ed)

    def _on_project_changed(self, _path: str):
        if not self._initializing:
            self._save_session_state(include_documents=False)

    def on_save(self, editor: Optional[RetinaEditor] = None) -> bool:
        ed = editor or self.get_current_editor()
        if not ed:
            return False
        if not ed.file_path:
            return self.on_save_as(ed)
        try:
            ed.save_file()
            return True
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Could not save file:\n{e}")
            return False

    def on_save_as(self, editor: Optional[RetinaEditor] = None) -> bool:
        ed = editor or self.get_current_editor()
        if not ed:
            return False
        start_dir = ed.file_path or self.project_sidebar.get_project_root() or os.path.expanduser("~")
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save File As",
            start_dir,
            "Python Files (*.py);;Text Files (*.txt);;All Files (*)",
        )
        if not path:
            return False
        try:
            ed.save_file(path)
            return True
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Could not save file:\n{e}")
            return False

    # --------------------------------------------------------------------------
    # View, Zoom, Theme & Settings
    # --------------------------------------------------------------------------
    def toggle_project_sidebar(self, force_state: Optional[bool] = None):
        visible = (not self.project_sidebar.isVisible()) if force_state is None else bool(force_state)
        self.project_sidebar.setVisible(visible)
        self.btn_sidebar.blockSignals(True)
        self.btn_sidebar.setChecked(visible)
        self.btn_sidebar.blockSignals(False)
        if hasattr(self, "act_sidebar"):
            self.act_sidebar.blockSignals(True)
            self.act_sidebar.setChecked(visible)
            self.act_sidebar.blockSignals(False)
        if not self._initializing:
            self._save_session_state(include_documents=False)

    def toggle_bottom_panel(self, force_show: Optional[bool] = None, tab_index: Optional[int] = None):
        if force_show is False:
            self.panel.setVisible(False)
            return
        if not self.panel.isVisible() or force_show is True:
            self.panel.setVisible(True)
            if tab_index is not None:
                self.panel.select_tab(tab_index)
                if tab_index == 2:
                    self.panel.run_lint()
        else:
            if tab_index is not None and self.panel.stack.currentIndex() != tab_index:
                self.panel.select_tab(tab_index)
                if tab_index == 2:
                    self.panel.run_lint()
            else:
                self.panel.setVisible(False)

    def zoom_active(self, out: bool = False, reset: bool = False):
        ed = self.get_current_editor()
        if not ed:
            return
        if reset:
            ed.reset_zoom()
        elif out:
            ed.zoom_out()
        else:
            ed.zoom_in()

    def _on_toggle_line_numbers(self, checked: bool):
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, RetinaEditor):
                ed.set_show_line_numbers(checked)
        self._save_session_state(include_documents=False)

    def _set_all_word_wrap(self, checked: bool):
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, RetinaEditor):
                ed.set_word_wrap(checked)
        self._save_session_state(include_documents=False)

    def _apply_theme_to_all(self, scheme_id: str):
        self.current_theme = scheme_id
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, RetinaEditor):
                ed.set_theme(scheme_id)
        self._save_session_state(include_documents=False)

    def on_choose_font(self):
        ed = self.get_current_editor()
        cur_font = QFont(ed.base_font_family, ed.base_font_size) if ed else QFont("Consolas", 11)
        ok, font = QFontDialog.getFont(cur_font, self, "Select Editor Font")
        if ok:
            fam = font.family()
            sz = max(6, min(96, font.pointSize() or 11))
            for i in range(self.tabs.count()):
                tab_ed = self.tabs.widget(i)
                if isinstance(tab_ed, RetinaEditor):
                    tab_ed.set_font_family_and_size(fam, sz)
            self._save_session_state(include_documents=False)

    # --------------------------------------------------------------------------
    # Search, Navigation, Execution & Dialogs
    # --------------------------------------------------------------------------
    def on_show_find(self):
        self.search_bar.show_find()

    def on_show_replace(self):
        self.search_bar.show_replace()

    def on_goto_line(self):
        ed = self.get_current_editor()
        if not ed:
            return
        cur_line, _ = ed.get_cursor_position()
        val, ok = QInputDialog.getInt(
            self,
            "Go to Line",
            f"Line number (1 - {ed.get_line_count()}):",
            value=cur_line,
            minValue=1,
            maxValue=max(1, ed.get_line_count()),
        )
        if ok:
            ed.goto_line(val)

    def _goto_editor_location(self, line: int, col: int):
        ed = self.get_current_editor()
        if ed:
            ed.goto_line_col(line, col)

    def _call_editor(self, method_name: str, *args):
        ed = self.get_current_editor()
        if ed and hasattr(ed, method_name):
            getattr(ed, method_name)(*args)

    def run_active_script(self):
        self.toggle_bottom_panel(force_show=True, tab_index=1)
        self.panel.run_script()

    def on_run_with_args(self):
        text, ok = QInputDialog.getText(
            self,
            "Run with Arguments",
            "Command-line arguments:",
        )
        if not ok:
            return
        try:
            args = shlex.split(text, posix=(sys.platform != "win32"))
        except ValueError as e:
            QMessageBox.warning(self, "Invalid Arguments", str(e))
            return
        self.toggle_bottom_panel(force_show=True, tab_index=1)
        self.panel.run_script(script_args=args)

    def on_check_syntax(self):
        ed = self.get_current_editor()
        if not ed:
            return
        diags = PythonLinter._check_ast_syntax(ed.get_text(), ed.file_path)
        if not diags:
            QMessageBox.information(self, "Syntax Check", "No syntax errors found.")
        else:
            d = diags[0]
            QMessageBox.warning(self, "Syntax Error", f"Line {d.line}, Col {d.column}:\n{d.message}")
            ed.goto_line_col(d.line, d.column)

    def on_select_interpreter(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Select Python Interpreter")
        dlg.setMinimumSize(560, 220)
        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        lbl_det = QLabel("Detected Python Interpreters:")
        lbl_det.setStyleSheet("color: #cbd5e1; font-weight: 600;")
        layout.addWidget(lbl_det)

        combo = QComboBox()
        combo.setFixedHeight(32)
        detected = InterpreterManager.detect_system_interpreters()
        current = InterpreterManager.get_active_interpreter()
        cur_idx = 0
        for i, (path, ver) in enumerate(detected):
            combo.addItem(f"{ver}  —  {path}", path)
            if os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(current)):
                cur_idx = i
        if detected:
            combo.setCurrentIndex(cur_idx)
        layout.addWidget(combo)

        lbl_custom = QLabel("Interpreter Executable Path:")
        lbl_custom.setStyleSheet("color: #cbd5e1; font-weight: 600; margin-top: 4px;")
        layout.addWidget(lbl_custom)

        row = QHBoxLayout()
        row.setSpacing(8)
        custom_edit = QLineEdit(current)
        custom_edit.setFixedHeight(32)
        btn_browse = QPushButton("Browse...")
        btn_browse.setFixedHeight(32)
        btn_browse.setMinimumWidth(88)
        btn_browse.setCursor(Qt.CursorShape.PointingHandCursor)

        def _browse():
            p, _ = QFileDialog.getOpenFileName(
                dlg,
                "Select python.exe",
                os.path.dirname(custom_edit.text() or current),
                "Python Executable (python*.exe);;All Files (*)",
            )
            if p:
                custom_edit.setText(p)

        btn_browse.clicked.connect(_browse)
        combo.currentIndexChanged.connect(
            lambda idx: custom_edit.setText(combo.itemData(idx) or "") if idx >= 0 else None
        )
        row.addWidget(custom_edit, 1)
        row.addWidget(btn_browse)
        layout.addLayout(row)

        layout.addSpacing(8)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            chosen = custom_edit.text().strip()
            if InterpreterManager.set_active_interpreter(chosen):
                resolved = InterpreterManager.get_active_interpreter()
                self._save_default_interpreter_config(resolved)
                ver = InterpreterManager.get_interpreter_version(resolved)
                self.lbl_interp.setText(self._format_interpreter_badge(ver))
                self.lbl_interp.setToolTip(resolved)
                self.panel.refresh_interpreter_label()
            else:
                QMessageBox.warning(self, "Invalid Interpreter", f"Not a valid Python executable:\n{chosen}")

    def on_retina_info(self):
        screen = self.screen() or QApplication.primaryScreen()
        geo = screen.geometry()
        dpr = screen.devicePixelRatio()
        dpi = screen.logicalDotsPerInch()
        ed = self.get_current_editor()
        zoom_pct = ed.get_zoom_percent() if ed else 100
        info = (
            f"Display Resolution: {geo.width()} × {geo.height()}\n"
            f"Windows DPI Scale Factor: {dpr:.2f}x ({int(round(dpr * 100))}%)\n"
            f"Logical DPI: {dpi:.1f}\n"
            f"Editor Retina Zoom: {zoom_pct}%\n"
            f"Active Interpreter: {InterpreterManager.get_active_interpreter()}"
        )
        QMessageBox.information(self, "Retina Vision / HiDPI Info", info)

    def on_about(self):
        QMessageBox.about(
            self,
            f"About {self.APP_NAME}",
            f"<b>{self.APP_NAME}</b> v{self.APP_VERSION}<br><br>"
            "Fast Python IDE & Code Editor ported for Windows 11.<br>"
            f"Active Base Interpreter:<br><code>{InterpreterManager.get_active_interpreter()}</code>",
        )

    # --------------------------------------------------------------------------
    # Shortcuts & Close Handling
    # --------------------------------------------------------------------------
    def _setup_shortcuts(self):
        bindings = [
            ("Ctrl+N", lambda: self.new_tab()),
            ("Ctrl+T", lambda: self.new_tab()),
            ("Ctrl+O", self.on_open),
            ("Ctrl+Shift+O", self.on_open_folder),
            ("Ctrl+S", lambda: self.on_save()),
            ("Ctrl+Shift+S", lambda: self.on_save_as()),
            ("Ctrl+W", self.close_current_tab),
            ("Ctrl+Q", self.close),
            ("Ctrl+B", lambda: self.toggle_project_sidebar()),
            ("F9", lambda: self.toggle_project_sidebar()),
            ("F5", self.run_active_script),
            ("Shift+F5", self.on_run_with_args),
            ("Alt+X", self.on_check_syntax),
            ("Ctrl+F6", lambda: self.panel.restart_shell()),
            ("F8", lambda: self.toggle_bottom_panel(tab_index=2)),
            ("Ctrl+Shift+L", lambda: self.toggle_bottom_panel(tab_index=2)),
            ("Ctrl+F", self.on_show_find),
            ("Ctrl+H", self.on_show_replace),
            ("Ctrl+G", self.on_goto_line),
            ("Ctrl+/", lambda: self._call_editor("toggle_comment")),
            ("Ctrl+D", lambda: self._call_editor("duplicate_line")),
            ("Ctrl+Shift+K", lambda: self._call_editor("delete_line")),
            ("Alt+Up", lambda: self._call_editor("move_line_up")),
            ("Alt+Down", lambda: self._call_editor("move_line_down")),
            ("Ctrl+J", lambda: self._call_editor("join_lines")),
            ("Ctrl+Shift+U", lambda: self._call_editor("convert_case", True)),
            ("Ctrl+U", lambda: self._call_editor("convert_case", False)),
            ("Ctrl+]", lambda: self._call_editor("indent_block")),
            ("Ctrl+[", lambda: self._call_editor("unindent_block")),
            ("Ctrl++", lambda: self.zoom_active(out=False)),
            ("Ctrl+=", lambda: self.zoom_active(out=False)),
            ("Ctrl+-", lambda: self.zoom_active(out=True)),
            ("Ctrl+0", lambda: self.zoom_active(reset=True)),
        ]
        for seq, cb in bindings:
            sc = QShortcut(QKeySequence(seq), self)
            sc.activated.connect(cb)

    def _apply_win32_native_frame(self):
        """Enable native Windows 11 Aero Snap, Snap Layouts, DWM shadow, and rounded corners."""
        if not self._win_native_snap:
            return
        try:
            hwnd = int(self.winId())
            if not hwnd or hwnd == self._win_frame_hwnd:
                return
            user32 = ctypes.windll.user32
            dwmapi = ctypes.windll.dwmapi

            if ctypes.sizeof(ctypes.c_void_p) == 8:
                get_long = user32.GetWindowLongPtrW
                set_long = user32.SetWindowLongPtrW
                long_ptr_t = ctypes.c_longlong
            else:
                get_long = user32.GetWindowLongW
                set_long = user32.SetWindowLongW
                long_ptr_t = ctypes.c_long

            get_long.argtypes = [wintypes.HWND, ctypes.c_int]
            get_long.restype = long_ptr_t
            set_long.argtypes = [wintypes.HWND, ctypes.c_int, long_ptr_t]
            set_long.restype = long_ptr_t

            style = get_long(hwnd, _GWL_STYLE)
            desired = _WS_THICKFRAME | _WS_CAPTION | _WS_MAXIMIZEBOX | _WS_MINIMIZEBOX | _WS_SYSMENU
            if (style & desired) != desired:
                set_long(hwnd, _GWL_STYLE, style | desired)

            # Extend 1px DWM frame into top edge to keep native Windows 11 drop shadow & snap frame
            margins = _MARGINS(0, 0, 1, 0)
            dwmapi.DwmExtendFrameIntoClientArea(wintypes.HWND(hwnd), ctypes.byref(margins))

            dark_val = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(
                wintypes.HWND(hwnd),
                _DWMWA_USE_IMMERSIVE_DARK_MODE,
                ctypes.byref(dark_val),
                ctypes.sizeof(dark_val),
            )
            corner_pref = ctypes.c_int(_DWMWCP_ROUND)
            dwmapi.DwmSetWindowAttribute(
                wintypes.HWND(hwnd),
                _DWMWA_WINDOW_CORNER_PREFERENCE,
                ctypes.byref(corner_pref),
                ctypes.sizeof(corner_pref),
            )
            # Subtle dark cyan-slate native DWM border (COLORREF BGR: #14304a -> 0x004a3014)
            border_color = ctypes.c_uint(0x004A3014)
            dwmapi.DwmSetWindowAttribute(
                wintypes.HWND(hwnd),
                _DWMWA_BORDER_COLOR,
                ctypes.byref(border_color),
                ctypes.sizeof(border_color),
            )

            user32.SetWindowPos(
                wintypes.HWND(hwnd),
                None,
                0,
                0,
                0,
                0,
                _SWP_FRAMECHANGED | _SWP_NOMOVE | _SWP_NOSIZE | _SWP_NOZORDER | _SWP_NOACTIVATE,
            )
            self._win_frame_hwnd = hwnd
        except Exception:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_win32_native_frame()
        self._update_toolbar_compact_mode()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_toolbar_compact_mode()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self._sync_window_state_ui()

    def _sync_window_state_ui(self):
        maximized = self.isMaximized()
        if not self._win_native_snap:
            self._outer_layout.setContentsMargins(0, 0, 0, 0) if maximized else self._outer_layout.setContentsMargins(12, 12, 12, 12)
        self._root_frame.setProperty("maximized", maximized)
        self.btn_max.setIcon(
            make_icon("win_restore" if maximized else "win_max", color="#94a3b8", size=14, active_color="#ffffff")
        )
        for w in (self._root_frame, self.title_bar, self.status_bar):
            w.style().unpolish(w)
            w.style().polish(w)

    def _set_nc_max_hovered(self, hovered: bool):
        if self._nc_max_hovered == hovered:
            return
        self._nc_max_hovered = hovered
        self.btn_max.setProperty("ncHovered", hovered)
        self.btn_max.style().unpolish(self.btn_max)
        self.btn_max.style().polish(self.btn_max)

    def _toggle_maximize(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self._sync_window_state_ui()

    def mousePressEvent(self, event):
        if not self._win_native_snap and event.button() == Qt.MouseButton.LeftButton and hasattr(self, "title_bar"):
            pos_in_bar = self.title_bar.mapFromGlobal(event.globalPosition().toPoint())
            if self.title_bar.rect().contains(pos_in_bar):
                child = self.title_bar.childAt(pos_in_bar)
                if child is None or isinstance(child, QLabel):
                    self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                    event.accept()
                    return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not self._win_native_snap and self._drag_pos is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            if self.isMaximized():
                self._toggle_maximize()
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if not self._win_native_snap and event.button() == Qt.MouseButton.LeftButton and hasattr(self, "title_bar"):
            pos_in_bar = self.title_bar.mapFromGlobal(event.globalPosition().toPoint())
            if self.title_bar.rect().contains(pos_in_bar):
                child = self.title_bar.childAt(pos_in_bar)
                if child is None or isinstance(child, QLabel):
                    self._toggle_maximize()
                    event.accept()
                    return
        super().mouseDoubleClickEvent(event)

    def _is_title_drag_child(self, child: Optional[QWidget]) -> bool:
        return child is None or isinstance(child, QLabel) or child.objectName() == "ToolbarDivider"

    def nativeEvent(self, eventType, message):
        if self._win_native_snap and eventType == b"windows_generic_MSG":
            try:
                msg = wintypes.MSG.from_address(int(message))
                hwnd = msg.hWnd
                user32 = ctypes.windll.user32

                if msg.message == _WM_NCCALCSIZE:
                    if msg.wParam:
                        if user32.IsZoomed(hwnd):
                            params = _NCCALCSIZE_PARAMS.from_address(int(msg.lParam))
                            try:
                                dpi = user32.GetDpiForWindow(hwnd)
                                pad_x = user32.GetSystemMetricsForDpi(_SM_CXSIZEFRAME, dpi) + user32.GetSystemMetricsForDpi(_SM_CXPADDEDBORDER, dpi)
                                pad_y = user32.GetSystemMetricsForDpi(_SM_CYSIZEFRAME, dpi) + user32.GetSystemMetricsForDpi(_SM_CXPADDEDBORDER, dpi)
                            except Exception:
                                pad_x = user32.GetSystemMetrics(_SM_CXSIZEFRAME) + user32.GetSystemMetrics(_SM_CXPADDEDBORDER)
                                pad_y = user32.GetSystemMetrics(_SM_CYSIZEFRAME) + user32.GetSystemMetrics(_SM_CXPADDEDBORDER)
                            params.rgrc[0].left += pad_x
                            params.rgrc[0].top += pad_y
                            params.rgrc[0].right -= pad_x
                            params.rgrc[0].bottom -= pad_y
                        return True, 0

                elif msg.message == _WM_NCHITTEST:
                    x = ctypes.c_short(msg.lParam & 0xFFFF).value
                    y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
                    win_rect = wintypes.RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(win_rect))
                    dpr = self.devicePixelRatioF() or 1.0

                    if not user32.IsZoomed(hwnd):
                        border = max(5, int(round(self._resize_margin * dpr)))
                        left = x < win_rect.left + border
                        right = x >= win_rect.right - border
                        top = y < win_rect.top + border
                        bottom = y >= win_rect.bottom - border
                        if top and left:
                            return True, _HTTOPLEFT
                        if top and right:
                            return True, _HTTOPRIGHT
                        if bottom and left:
                            return True, _HTBOTTOMLEFT
                        if bottom and right:
                            return True, _HTBOTTOMRIGHT
                        if left:
                            return True, _HTLEFT
                        if right:
                            return True, _HTRIGHT
                        if top:
                            return True, _HTTOP
                        if bottom:
                            return True, _HTBOTTOM

                    if hasattr(self, "title_bar"):
                        local_x = int((x - win_rect.left) / dpr)
                        local_y = int((y - win_rect.top) / dpr)
                        # Account for maximized NCCALCSIZE inset when mapping into Qt client area
                        if user32.IsZoomed(hwnd):
                            try:
                                dpi = user32.GetDpiForWindow(hwnd)
                                pad_x = user32.GetSystemMetricsForDpi(_SM_CXSIZEFRAME, dpi) + user32.GetSystemMetricsForDpi(_SM_CXPADDEDBORDER, dpi)
                                pad_y = user32.GetSystemMetricsForDpi(_SM_CYSIZEFRAME, dpi) + user32.GetSystemMetricsForDpi(_SM_CXPADDEDBORDER, dpi)
                            except Exception:
                                pad_x = user32.GetSystemMetrics(_SM_CXSIZEFRAME) + user32.GetSystemMetrics(_SM_CXPADDEDBORDER)
                                pad_y = user32.GetSystemMetrics(_SM_CYSIZEFRAME) + user32.GetSystemMetrics(_SM_CXPADDEDBORDER)
                            local_x = int((x - (win_rect.left + pad_x)) / dpr)
                            local_y = int((y - (win_rect.top + pad_y)) / dpr)

                        local_pt = QPoint(local_x, local_y)
                        pos_in_bar = self.title_bar.mapFrom(self, local_pt)
                        if self.title_bar.rect().contains(pos_in_bar):
                            child = self.title_bar.childAt(pos_in_bar)
                            if child is self.btn_max:
                                return True, _HTMAXBUTTON
                            if self._is_title_drag_child(child):
                                return True, _HTCAPTION

                elif msg.message == _WM_NCMOUSEMOVE:
                    if msg.wParam == _HTMAXBUTTON:
                        self._set_nc_max_hovered(True)
                        tme = _TRACKMOUSEEVENT(
                            ctypes.sizeof(_TRACKMOUSEEVENT),
                            _TME_LEAVE | _TME_NONCLIENT,
                            hwnd,
                            0,
                        )
                        user32.TrackMouseEvent(ctypes.byref(tme))
                    else:
                        self._set_nc_max_hovered(False)

                elif msg.message == _WM_NCMOUSELEAVE:
                    self._set_nc_max_hovered(False)

                elif msg.message == _WM_NCLBUTTONDOWN:
                    if msg.wParam == _HTMAXBUTTON:
                        return True, 0

                elif msg.message == _WM_NCLBUTTONUP:
                    if msg.wParam == _HTMAXBUTTON:
                        self._set_nc_max_hovered(False)
                        self._toggle_maximize()
                        return True, 0
            except Exception:
                pass
        return super().nativeEvent(eventType, message)

    def closeEvent(self, event):
        self._save_session_state(include_documents=True)
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, RetinaEditor) and ed.is_modified():
                fname = os.path.basename(ed.file_path) if ed.file_path else "Untitled"
                resp = QMessageBox.warning(
                    self,
                    "Unsaved Changes",
                    f'Save changes to "{fname}" before quitting?',
                    QMessageBox.StandardButton.Save
                    | QMessageBox.StandardButton.Discard
                    | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Save,
                )
                if resp == QMessageBox.StandardButton.Save:
                    if not self.on_save(ed):
                        event.ignore()
                        return
                elif resp != QMessageBox.StandardButton.Discard:
                    event.ignore()
                    return
        self.panel.runner.stop()
        self._save_session_state(include_documents=True)
        event.accept()


def main(argv: Optional[List[str]] = None) -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PythonPanel.IDE.Win11")
        except Exception:
            pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("PythonPanel")
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_NEON_QSS)

    cli_files = [a for a in app.arguments()[1:] if not a.startswith("-")]
    win = PythonPanelWindow(initial_files=cli_files)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
