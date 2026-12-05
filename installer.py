#!/usr/bin/env python3
r"""
PythonPanel Windows 11 Installer & Uninstaller
Installs PythonPanel to %LOCALAPPDATA%\Programs\PythonPanel,
configures the base Python 3.12.8 interpreter, creates Start Menu & Desktop shortcuts,
adds to user PATH, registers file associations, and registers Windows Uninstall entry.
"""

import argparse
import ctypes
import json
import os
import shutil
import subprocess
import sys
import winreg
import zipfile
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStyle,
    QStyleOptionButton,
    QVBoxLayout,
)

try:
    from PySide6.QtSvg import QSvgRenderer
    HAS_QSVG = True
except ImportError:
    HAS_QSVG = False

APP_NAME = "PythonPanel"
APP_VERSION = "2.2.0"
PUBLISHER = "kyledeanml"
DEFAULT_BASE_INTERPRETER = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local")),
    "Programs",
    "Python",
    "Python312",
    "python.exe",
)
DEFAULT_INSTALL_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local")),
    "Programs",
    "PythonPanel",
)

INSTALLER_QSS = """
* {
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 12px;
}
QDialog, QMessageBox {
    background-color: #0b101d;
    color: #e2e8f0;
}
QLabel {
    color: #cbd5e1;
}
QLabel#Title {
    color: #00f0ff;
    font-size: 19px;
    font-weight: 700;
}
QLabel#Subtitle {
    color: #94a3b8;
    font-size: 12px;
}
QLabel#FieldLabel {
    color: #e2e8f0;
    font-size: 12px;
    font-weight: 600;
    margin-top: 2px;
}
QLabel#StatusText {
    color: #94a3b8;
    font-size: 11px;
}
QFrame#Divider {
    background-color: rgba(56, 189, 248, 0.16);
    border: none;
    min-height: 1px;
    max-height: 1px;
}
QLineEdit {
    background-color: #080c16;
    color: #f8fafc;
    border: 1px solid rgba(56, 189, 248, 0.28);
    border-radius: 6px;
    padding: 0px 10px;
}
QLineEdit:focus {
    border-color: #00f0ff;
    background-color: #0a1020;
}
QPushButton {
    background-color: #131d33;
    color: #e2e8f0;
    border: 1px solid rgba(56, 189, 248, 0.28);
    border-radius: 6px;
    padding: 0px 16px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #1a2846;
    border-color: #00f0ff;
    color: #00f0ff;
}
QPushButton:disabled {
    background-color: #0f172a;
    color: #475569;
    border-color: rgba(71, 85, 105, 0.22);
}
QPushButton#Primary {
    background-color: #055a85;
    color: #ffffff;
    border: 1px solid #00f0ff;
    font-weight: 600;
}
QPushButton#Primary:hover {
    background-color: #0774ab;
    color: #ffffff;
}
QCheckBox {
    color: #e2e8f0;
    spacing: 9px;
    padding: 2px 0px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid rgba(56, 189, 248, 0.45);
    background-color: #080c16;
}
QCheckBox::indicator:hover {
    border-color: #00f0ff;
}
QCheckBox::indicator:checked {
    background-color: #0284c7;
    border-color: #00f0ff;
}
QProgressBar {
    background-color: #080c16;
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 6px;
    text-align: center;
    color: #f8fafc;
    font-size: 11px;
    font-weight: 600;
}
QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #00f0ff);
    border-radius: 5px;
}
"""


def _resource_path(rel_path: str) -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        cand = os.path.join(base, rel_path)
        if os.path.exists(cand):
            return cand
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), rel_path)


def _create_shortcut(lnk_path: str, target_exe: str, work_dir: str, icon_path: str, desc: str):
    os.makedirs(os.path.dirname(lnk_path), exist_ok=True)
    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{lnk_path.replace(chr(39), chr(39)*2)}'); "
        f"$s.TargetPath = '{target_exe.replace(chr(39), chr(39)*2)}'; "
        f"$s.WorkingDirectory = '{work_dir.replace(chr(39), chr(39)*2)}'; "
        f"$s.IconLocation = '{icon_path.replace(chr(39), chr(39)*2)}'; "
        f"$s.Description = '{desc.replace(chr(39), chr(39)*2)}'; "
        "$s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=True,
    )


def _broadcast_env_change():
    try:
        HWND_BROADCAST = 0xFFFF
        WM_SETTINGCHANGE = 0x001A
        ctypes.windll.user32.SendMessageTimeoutW(
            HWND_BROADCAST, WM_SETTINGCHANGE, 0, "Environment", 0x0002, 2000, None
        )
    except Exception:
        pass


def _add_to_user_path(install_dir: str):
    norm_target = os.path.normcase(os.path.normpath(install_dir))
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            cur_path, reg_type = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            cur_path, reg_type = "", winreg.REG_EXPAND_SZ
        parts = [p for p in cur_path.split(";") if p.strip()]
        if not any(os.path.normcase(os.path.normpath(p)) == norm_target for p in parts):
            parts.append(install_dir)
            winreg.SetValueEx(key, "Path", 0, reg_type, ";".join(parts))
            _broadcast_env_change()


def _remove_from_user_path(install_dir: str):
    norm_target = os.path.normcase(os.path.normpath(install_dir))
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            cur_path, reg_type = winreg.QueryValueEx(key, "Path")
            parts = [p for p in cur_path.split(";") if p.strip() and os.path.normcase(os.path.normpath(p)) != norm_target]
            winreg.SetValueEx(key, "Path", 0, reg_type, ";".join(parts))
            _broadcast_env_change()
    except OSError:
        pass


def _register_file_associations(exe_path: str):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\Applications\PythonPanel.exe\shell\open\command") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f'"{exe_path}" "%1"')
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\Applications\PythonPanel.exe") as k:
        winreg.SetValueEx(k, "FriendlyAppName", 0, winreg.REG_SZ, APP_NAME)
    for ext in (".py", ".pyw", ".txt"):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{ext}\OpenWithList\PythonPanel.exe"):
            pass


def _configure_base_interpreter(interp_path: str):
    cfg_dir = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "PythonPanel")
    os.makedirs(cfg_dir, exist_ok=True)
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
    data["default_interpreter"] = os.path.abspath(interp_path)
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\PythonPanel") as k:
        winreg.SetValueEx(k, "DefaultInterpreter", 0, winreg.REG_SZ, os.path.abspath(interp_path))


def perform_install(
    install_dir: str,
    interpreter_path: str,
    create_desktop: bool = True,
    create_start_menu: bool = True,
    add_to_path: bool = True,
    register_open_with: bool = True,
    progress_cb=None,
) -> str:
    payload_zip = _resource_path("PythonPanel.zip")
    if not os.path.isfile(payload_zip):
        raise FileNotFoundError(f"Installer payload not found: {payload_zip}")

    if progress_cb:
        progress_cb(15, "Extracting PythonPanel files...")

    os.makedirs(install_dir, exist_ok=True)
    with zipfile.ZipFile(payload_zip, "r") as zf:
        zf.extractall(install_dir)

    exe_path = os.path.join(install_dir, "PythonPanel.exe")
    ico_path = os.path.join(install_dir, "pythonpanel.ico")
    if not os.path.isfile(ico_path):
        ico_path = exe_path

    if progress_cb:
        progress_cb(45, "Configuring base Python interpreter...")
    if interpreter_path:
        _configure_base_interpreter(interpreter_path)

    if progress_cb:
        progress_cb(65, "Creating Windows shortcuts...")
    if create_start_menu:
        sm_dir = os.path.join(
            os.environ.get("APPDATA", os.path.expanduser(r"~\AppData\Roaming")),
            "Microsoft",
            "Windows",
            "Start Menu",
            "Programs",
        )
        _create_shortcut(
            os.path.join(sm_dir, "PythonPanel.lnk"),
            exe_path,
            install_dir,
            ico_path,
            "PythonPanel IDE & Code Editor",
        )
    if create_desktop:
        desktop_dir = os.path.join(os.path.expanduser("~"), "Desktop")
        _create_shortcut(
            os.path.join(desktop_dir, "PythonPanel.lnk"),
            exe_path,
            install_dir,
            ico_path,
            "PythonPanel IDE & Code Editor",
        )

    if progress_cb:
        progress_cb(80, "Updating PATH and file associations...")
    if add_to_path:
        _add_to_user_path(install_dir)
    if register_open_with:
        _register_file_associations(exe_path)

    # Copy installer as Uninstall.exe and register in Windows Apps & Features
    uninstall_exe = os.path.join(install_dir, "Uninstall.exe")
    if getattr(sys, "frozen", False) and os.path.abspath(sys.executable) != os.path.abspath(uninstall_exe):
        try:
            shutil.copy2(sys.executable, uninstall_exe)
        except Exception:
            uninstall_exe = sys.executable
    else:
        uninstall_exe = exe_path

    uninst_cmd = f'"{uninstall_exe}" --uninstall --dir "{install_dir}"'
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PythonPanel") as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(k, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(k, "InstallLocation", 0, winreg.REG_SZ, install_dir)
        winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ, ico_path)
        winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ, uninst_cmd)
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\PythonPanel") as k:
        winreg.SetValueEx(k, "InstallDir", 0, winreg.REG_SZ, install_dir)

    if progress_cb:
        progress_cb(100, "Installation complete!")
    return exe_path


def perform_uninstall(install_dir: str):
    _remove_from_user_path(install_dir)
    for lnk in (
        os.path.join(
            os.environ.get("APPDATA", os.path.expanduser(r"~\AppData\Roaming")),
            "Microsoft",
            "Windows",
            "Start Menu",
            "Programs",
            "PythonPanel.lnk",
        ),
        os.path.join(os.path.expanduser("~"), "Desktop", "PythonPanel.lnk"),
    ):
        if os.path.isfile(lnk):
            try:
                os.remove(lnk)
            except OSError:
                pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\PythonPanel")
    except OSError:
        pass
    if os.path.isdir(install_dir):
        shutil.rmtree(install_dir, ignore_errors=True)


class NeonCheckBox(QCheckBox):
    """QCheckBox that draws a crisp HiDPI white checkmark when checked."""

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.isChecked():
            opt = QStyleOptionButton()
            self.initStyleOption(opt)
            ind = self.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, opt, self)
            if ind.isValid():
                p = QPainter(self)
                p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                pen = QPen(
                    QColor("#ffffff"),
                    2.0,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
                p.setPen(pen)
                x, y, w, h = ind.x(), ind.y(), ind.width(), ind.height()
                p.drawLine(QPointF(x + w * 0.24, y + h * 0.52), QPointF(x + w * 0.44, y + h * 0.72))
                p.drawLine(QPointF(x + w * 0.44, y + h * 0.72), QPointF(x + w * 0.78, y + h * 0.30))
                p.end()


class InstallerWizard(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} Setup (Windows 11)")
        self.setMinimumSize(580, 456)
        self.resize(580, 464)
        ico = _resource_path("pythonpanel.ico")
        if os.path.isfile(ico):
            self.setWindowIcon(QIcon(ico))

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(24, 22, 24, 20)

        # Header with vector app logo + title + subtitle
        header_row = QHBoxLayout()
        header_row.setSpacing(14)

        logo_lbl = QLabel()
        logo_lbl.setFixedSize(44, 44)
        logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        svg_path = _resource_path("pythonpanel.svg")
        if HAS_QSVG and os.path.isfile(svg_path):
            renderer = QSvgRenderer(svg_path)
            if renderer.isValid():
                pm = QPixmap(88, 88)
                pm.setDevicePixelRatio(2)
                pm.fill(Qt.GlobalColor.transparent)
                p = QPainter(pm)
                p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                renderer.render(p, QRectF(0, 0, 44, 44))
                p.end()
                logo_lbl.setPixmap(pm)
        elif os.path.isfile(ico):
            logo_lbl.setPixmap(QIcon(ico).pixmap(42, 42))
        header_row.addWidget(logo_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title = QLabel(f"Install {APP_NAME} v{APP_VERSION}")
        title.setObjectName("Title")
        title_col.addWidget(title)

        sub = QLabel("Fast Python IDE & Code Editor for Windows 11 with Retina Vision and Interactive Shell.")
        sub.setObjectName("Subtitle")
        sub.setWordWrap(True)
        title_col.addWidget(sub)
        header_row.addLayout(title_col, 1)
        layout.addLayout(header_row)

        div_top = QFrame()
        div_top.setObjectName("Divider")
        div_top.setFrameShape(QFrame.Shape.NoFrame)
        layout.addSpacing(4)
        layout.addWidget(div_top)
        layout.addSpacing(2)

        lbl_dir = QLabel("Install Location")
        lbl_dir.setObjectName("FieldLabel")
        layout.addWidget(lbl_dir)

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        self.edit_dir = QLineEdit(DEFAULT_INSTALL_DIR)
        self.edit_dir.setFixedHeight(34)
        btn_dir = QPushButton("Browse...")
        btn_dir.setFixedHeight(34)
        btn_dir.setMinimumWidth(92)
        btn_dir.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_dir.clicked.connect(self._browse_dir)
        r1.addWidget(self.edit_dir, 1)
        r1.addWidget(btn_dir)
        layout.addLayout(r1)

        lbl_interp = QLabel("Base Python Interpreter")
        lbl_interp.setObjectName("FieldLabel")
        layout.addWidget(lbl_interp)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        self.edit_interp = QLineEdit(DEFAULT_BASE_INTERPRETER)
        self.edit_interp.setFixedHeight(34)
        btn_interp = QPushButton("Browse...")
        btn_interp.setFixedHeight(34)
        btn_interp.setMinimumWidth(92)
        btn_interp.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_interp.clicked.connect(self._browse_interp)
        r2.addWidget(self.edit_interp, 1)
        r2.addWidget(btn_interp)
        layout.addLayout(r2)

        layout.addSpacing(4)
        opts_box = QVBoxLayout()
        opts_box.setSpacing(6)
        self.chk_desktop = NeonCheckBox("Create Desktop shortcut")
        self.chk_desktop.setChecked(True)
        self.chk_start = NeonCheckBox("Create Start Menu shortcut")
        self.chk_start.setChecked(True)
        self.chk_path = NeonCheckBox("Add PythonPanel to user PATH")
        self.chk_path.setChecked(True)
        self.chk_assoc = NeonCheckBox("Register 'Open with PythonPanel' for .py / .txt files")
        self.chk_assoc.setChecked(True)

        for c in (self.chk_desktop, self.chk_start, self.chk_path, self.chk_assoc):
            c.setCursor(Qt.CursorShape.PointingHandCursor)
            opts_box.addWidget(c)
        layout.addLayout(opts_box)

        layout.addSpacing(6)
        self.progress = QProgressBar()
        self.progress.setFixedHeight(22)
        self.progress.setValue(0)
        self.lbl_status = QLabel("Ready to install.")
        self.lbl_status.setObjectName("StatusText")
        layout.addWidget(self.progress)
        layout.addWidget(self.lbl_status)

        layout.addStretch(1)

        div_bot = QFrame()
        div_bot.setObjectName("Divider")
        div_bot.setFrameShape(QFrame.Shape.NoFrame)
        layout.addWidget(div_bot)
        layout.addSpacing(4)

        btns = QHBoxLayout()
        btns.setSpacing(10)
        btns.addStretch(1)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setFixedHeight(34)
        self.btn_cancel.setMinimumWidth(92)
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_install = QPushButton("Install")
        self.btn_install.setObjectName("Primary")
        self.btn_install.setFixedHeight(34)
        self.btn_install.setMinimumWidth(110)
        self.btn_install.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_install.clicked.connect(self._on_install)
        btns.addWidget(self.btn_cancel)
        btns.addWidget(self.btn_install)
        layout.addLayout(btns)

    def _browse_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Select Install Directory", self.edit_dir.text())
        if d:
            self.edit_dir.setText(d)

    def _browse_interp(self):
        p, _ = QFileDialog.getOpenFileName(
            self,
            "Select Base python.exe",
            os.path.dirname(self.edit_interp.text()),
            "Python Executable (python*.exe);;All Files (*)",
        )
        if p:
            self.edit_interp.setText(p)

    def _on_install(self):
        self.btn_install.setEnabled(False)
        self.btn_cancel.setEnabled(False)

        def _prog(pct: int, msg: str):
            self.progress.setValue(pct)
            self.lbl_status.setText(msg)
            QApplication.processEvents()

        try:
            exe_path = perform_install(
                install_dir=self.edit_dir.text().strip() or DEFAULT_INSTALL_DIR,
                interpreter_path=self.edit_interp.text().strip() or DEFAULT_BASE_INTERPRETER,
                create_desktop=self.chk_desktop.isChecked(),
                create_start_menu=self.chk_start.isChecked(),
                add_to_path=self.chk_path.isChecked(),
                register_open_with=self.chk_assoc.isChecked(),
                progress_cb=_prog,
            )
            QMessageBox.information(
                self,
                "Installation Complete",
                f"{APP_NAME} has been installed to:\n{os.path.dirname(exe_path)}\n\n"
                f"Base Interpreter:\n{self.edit_interp.text().strip()}",
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Installation Failed", str(e))
            self.btn_install.setEnabled(True)
            self.btn_cancel.setEnabled(True)


def main():
    parser = argparse.ArgumentParser(description="PythonPanel Windows 11 Installer")
    parser.add_argument("--silent", action="store_true", help="Install silently with defaults")
    parser.add_argument("--uninstall", action="store_true", help="Uninstall PythonPanel")
    parser.add_argument("--dir", default=DEFAULT_INSTALL_DIR, help="Install directory")
    parser.add_argument("--interpreter", default=DEFAULT_BASE_INTERPRETER, help="Base Python interpreter")
    args = parser.parse_args()

    if args.uninstall:
        perform_uninstall(args.dir)
        print(f"Uninstalled {APP_NAME} from {args.dir}")
        return 0

    if args.silent:
        exe_path = perform_install(args.dir, args.interpreter)
        print(f"Installed {APP_NAME} to {exe_path}")
        print(f"Configured base interpreter: {args.interpreter}")
        return 0

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(INSTALLER_QSS)
    wiz = InstallerWizard()
    return 0 if wiz.exec() == QDialog.DialogCode.Accepted else 1


if __name__ == "__main__":
    sys.exit(main())
