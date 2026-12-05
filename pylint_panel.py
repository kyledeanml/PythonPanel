#!/usr/bin/env python3
"""
PythonPanel - Bottom Workspace Panel (Windows 11 / PySide6)
Provides:
  1. Interactive Python Shell (REPL with persistent session and history)
  2. Script Runner Console (executing with system base interpreter + interactive stdin)
  3. Pylint & Diagnostics Viewer (error/warning inspection with click-to-jump)
"""

import os
import threading
from typing import List, Optional

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QKeyEvent, QPainter, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from python_tools import (
    Diagnostic,
    InteractiveShellSession,
    InterpreterManager,
    PythonLinter,
    PythonRunner,
)
from ui_icons import make_icon


class ElidedLabel(QLabel):
    """Single-line label that elides gracefully instead of clipping mid-character."""

    def __init__(self, text: str = "", mode: Qt.TextElideMode = Qt.TextElideMode.ElideMiddle, parent=None):
        super().__init__(parent)
        self._full_text = text
        self._elide_mode = mode
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)
        if text:
            self.setToolTip(text)

    def setText(self, text: str):
        self._full_text = text or ""
        self.setToolTip(self._full_text)
        self.update()

    def text(self) -> str:
        return self._full_text

    def paintEvent(self, _event):
        painter = QPainter(self)
        rect = self.contentsRect()
        fm = self.fontMetrics()
        elided = fm.elidedText(self._full_text, self._elide_mode, max(0, rect.width()))
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(rect, int(self.alignment() | Qt.AlignmentFlag.AlignVCenter), elided)


class ShellInputLineEdit(QLineEdit):
    """QLineEdit with Up/Down command history navigation."""

    history_up = Signal()
    history_down = Signal()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Up:
            self.history_up.emit()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Down:
            self.history_down.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class PythonWorkspacePanel(QWidget):
    """Bottom docked workspace panel housing Shell, Script Runner, and Pylint Diagnostics."""

    goto_location = Signal(int, int)
    close_requested = Signal()

    _runner_output = Signal(str, bool)
    _runner_finished = Signal(int)
    _lint_ready = Signal(int, object, str, bool)

    MAX_CONSOLE_CHARS = 500_000

    def __init__(self, editor_getter, parent=None):
        super().__init__(parent)
        self.setObjectName("WorkspacePanel")
        self.editor_getter = editor_getter
        self.runner = PythonRunner()
        self.shell_session = InteractiveShellSession(input_handler=self._prompt_shell_input)
        self.history: List[str] = []
        self.history_idx = -1
        self.is_continuation = False
        self._lint_generation = 0

        self._runner_output.connect(self._append_console_text)
        self._runner_finished.connect(self._on_runner_finished_ui)
        self._lint_ready.connect(self._on_lint_ready_ui)

        self.setMinimumHeight(180)
        self._build_ui()
        self._init_shell_banner()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header / Tab Bar
        tab_bar = QWidget()
        tab_bar.setObjectName("BottomPanelBar")
        tab_bar.setFixedHeight(38)
        tb = QHBoxLayout(tab_bar)
        tb.setContentsMargins(10, 0, 8, 0)
        tb.setSpacing(4)

        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)

        self.tab_btn_shell = QPushButton("Python Shell")
        self.tab_btn_shell.setObjectName("PanelTabBtn")
        self.tab_btn_shell.setCheckable(True)
        self.tab_btn_shell.setChecked(True)
        self.tab_btn_shell.setFixedHeight(38)
        self.tab_btn_shell.setCursor(Qt.CursorShape.PointingHandCursor)

        self.tab_btn_run = QPushButton("Script Runner")
        self.tab_btn_run.setObjectName("PanelTabBtn")
        self.tab_btn_run.setCheckable(True)
        self.tab_btn_run.setFixedHeight(38)
        self.tab_btn_run.setCursor(Qt.CursorShape.PointingHandCursor)

        self.tab_btn_lint = QPushButton("Pylint Diagnostics")
        self.tab_btn_lint.setObjectName("PanelTabBtn")
        self.tab_btn_lint.setCheckable(True)
        self.tab_btn_lint.setFixedHeight(38)
        self.tab_btn_lint.setCursor(Qt.CursorShape.PointingHandCursor)

        self._tab_group.addButton(self.tab_btn_shell, 0)
        self._tab_group.addButton(self.tab_btn_run, 1)
        self._tab_group.addButton(self.tab_btn_lint, 2)

        self.tab_btn_shell.clicked.connect(lambda: self._switch_tab(0))
        self.tab_btn_run.clicked.connect(lambda: self._switch_tab(1))
        self.tab_btn_lint.clicked.connect(self._on_lint_tab_clicked)

        tb.addWidget(self.tab_btn_shell)
        tb.addWidget(self.tab_btn_run)
        tb.addWidget(self.tab_btn_lint)
        tb.addSpacing(8)

        self.lbl_status = ElidedLabel("", Qt.TextElideMode.ElideMiddle)
        self.lbl_status.setObjectName("PanelStatusLabel")
        self.refresh_interpreter_label()
        tb.addWidget(self.lbl_status, 1)
        tb.addSpacing(6)

        self.btn_clear_output = QPushButton("Clear")
        self.btn_clear_output.setObjectName("PanelActionBtn")
        self.btn_clear_output.setFixedHeight(26)
        self.btn_clear_output.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_output.setToolTip("Clear View")
        self.btn_clear_output.clicked.connect(self._clear_active_view)
        tb.addWidget(self.btn_clear_output)

        self.btn_shell_restart = QPushButton("Restart Shell")
        self.btn_shell_restart.setObjectName("PanelActionBtn")
        self.btn_shell_restart.setIcon(make_icon("refresh", color="#cbd5e1", size=13, active_color="#00f0ff"))
        self.btn_shell_restart.setIconSize(QSize(13, 13))
        self.btn_shell_restart.setFixedHeight(26)
        self.btn_shell_restart.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_shell_restart.setToolTip("Restart Shell / Reset Environment (Ctrl+F6)")
        self.btn_shell_restart.clicked.connect(self.restart_shell)
        tb.addWidget(self.btn_shell_restart)

        self.btn_run_script = QPushButton("Run")
        self.btn_run_script.setObjectName("PanelRunBtn")
        self.btn_run_script.setIcon(make_icon("run", color="#00f0ff", size=12, active_color="#ffffff"))
        self.btn_run_script.setIconSize(QSize(12, 12))
        self.btn_run_script.setFixedHeight(26)
        self.btn_run_script.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_run_script.setToolTip("Run Active Script (F5)")
        self.btn_run_script.clicked.connect(lambda: self.run_script())
        tb.addWidget(self.btn_run_script)

        self.btn_stop_script = QPushButton("Stop")
        self.btn_stop_script.setObjectName("PanelActionBtn")
        self.btn_stop_script.setIcon(make_icon("stop", color="#f43f5e", size=12, active_color="#fda4af"))
        self.btn_stop_script.setIconSize(QSize(12, 12))
        self.btn_stop_script.setFixedHeight(26)
        self.btn_stop_script.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop_script.setToolTip("Stop Running Script")
        self.btn_stop_script.setEnabled(False)
        self.btn_stop_script.clicked.connect(self.runner.stop)
        tb.addWidget(self.btn_stop_script)

        self.btn_lint_refresh = QPushButton("Re-check")
        self.btn_lint_refresh.setObjectName("PanelActionBtn")
        self.btn_lint_refresh.setIcon(make_icon("refresh", color="#cbd5e1", size=13, active_color="#00f0ff"))
        self.btn_lint_refresh.setIconSize(QSize(13, 13))
        self.btn_lint_refresh.setFixedHeight(26)
        self.btn_lint_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_lint_refresh.setToolTip("Re-run Pylint Diagnostics (F8)")
        self.btn_lint_refresh.clicked.connect(self.run_lint)
        tb.addWidget(self.btn_lint_refresh)

        self.btn_close = QPushButton()
        self.btn_close.setObjectName("FlatIconBtn")
        self.btn_close.setIcon(make_icon("close_sm", color="#94a3b8", size=14, active_color="#00f0ff"))
        self.btn_close.setIconSize(QSize(13, 13))
        self.btn_close.setFixedSize(26, 26)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.setToolTip("Hide Panel")
        self.btn_close.clicked.connect(self.close_requested.emit)
        tb.addWidget(self.btn_close)

        layout.addWidget(tab_bar)

        self.stack = QStackedWidget()
        self._build_shell_view()
        self._build_console_view()
        self._build_lint_view()
        layout.addWidget(self.stack, 1)

        self._switch_tab(0)

    def _console_font(self) -> QFont:
        fam = "Cascadia Mono" if "Cascadia Mono" in QFontDatabase.families() else "Consolas"
        f = QFont(fam, 10)
        f.setStyleHint(QFont.StyleHint.Monospace)
        return f

    # --------------------------------------------------------------------------
    # 1. Interactive Shell View
    # --------------------------------------------------------------------------
    def _build_shell_view(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.shell_view = QPlainTextEdit()
        self.shell_view.setReadOnly(True)
        self.shell_view.setFont(self._console_font())
        self.shell_view.document().setDocumentMargin(10)
        v.addWidget(self.shell_view, 1)

        input_bar = QWidget()
        input_bar.setObjectName("ConsoleInputBar")
        input_bar.setFixedHeight(40)
        row = QHBoxLayout(input_bar)
        row.setContentsMargins(12, 5, 12, 5)
        row.setSpacing(8)

        self.lbl_prompt = QLabel(">>>")
        self.lbl_prompt.setObjectName("ShellPrompt")
        self.lbl_prompt.setFont(self._console_font())
        row.addWidget(self.lbl_prompt)

        self.shell_entry = ShellInputLineEdit()
        self.shell_entry.setFixedHeight(28)
        self.shell_entry.setFont(self._console_font())
        self.shell_entry.setPlaceholderText("Enter Python expression or command...")
        self.shell_entry.returnPressed.connect(self._on_shell_submit)
        self.shell_entry.history_up.connect(lambda: self._navigate_history(-1))
        self.shell_entry.history_down.connect(lambda: self._navigate_history(1))
        row.addWidget(self.shell_entry, 1)

        v.addWidget(input_bar)
        self.stack.addWidget(w)

    def _init_shell_banner(self):
        self._append_styled(self.shell_view, self.shell_session.banner + "\n", "#38bdf8", italic=True)

    def _prompt_shell_input(self, prompt: str = "") -> Optional[str]:
        val, ok = QInputDialog.getText(
            self,
            "Python Shell Input",
            prompt or "Enter input:",
        )
        return val if ok else None

    def _on_shell_submit(self):
        line = self.shell_entry.text()
        self.shell_entry.clear()

        if line.strip():
            if not self.history or self.history[-1] != line:
                self.history.append(line)
        self.history_idx = -1

        prompt = "... " if self.is_continuation else ">>> "
        self._append_styled(self.shell_view, prompt, "#00f0ff", bold=True)
        self._append_styled(self.shell_view, line + "\n", "#ffffff", bold=True)

        output, more = self.shell_session.push_line(line)
        self.is_continuation = more
        self.lbl_prompt.setText("..." if more else ">>>")

        if output:
            is_err = "Traceback" in output or "Error:" in output or "SyntaxError" in output
            self._append_styled(
                self.shell_view,
                output if output.endswith("\n") else output + "\n",
                "#f43f5e" if is_err else "#e0f2fe",
            )

    def _navigate_history(self, delta: int):
        if not self.history:
            return
        if self.history_idx == -1:
            if delta < 0:
                self.history_idx = len(self.history) - 1
            else:
                return
        else:
            self.history_idx = max(0, min(len(self.history) - 1, self.history_idx + delta))
            if delta > 0 and self.history_idx == len(self.history) - 1:
                self.shell_entry.setText(self.history[self.history_idx])
                return
        self.shell_entry.setText(self.history[self.history_idx])

    def restart_shell(self):
        msg = self.shell_session.restart()
        self.is_continuation = False
        self.lbl_prompt.setText(">>>")
        self._append_styled(self.shell_view, "\n" + msg, "#38bdf8", italic=True)

    # --------------------------------------------------------------------------
    # 2. Script Runner Console View
    # --------------------------------------------------------------------------
    def _build_console_view(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.console_view = QPlainTextEdit()
        self.console_view.setReadOnly(True)
        self.console_view.setFont(self._console_font())
        self.console_view.document().setDocumentMargin(10)
        v.addWidget(self.console_view, 1)

        input_bar = QWidget()
        input_bar.setObjectName("ConsoleInputBar")
        input_bar.setFixedHeight(40)
        row = QHBoxLayout(input_bar)
        row.setContentsMargins(12, 5, 12, 5)
        row.setSpacing(8)

        lbl = QLabel("stdin >")
        lbl.setObjectName("ShellPrompt")
        lbl.setFont(self._console_font())
        row.addWidget(lbl)

        self.console_input = QLineEdit()
        self.console_input.setFixedHeight(28)
        self.console_input.setFont(self._console_font())
        self.console_input.setPlaceholderText("Send line to running script stdin...")
        self.console_input.returnPressed.connect(self._on_console_stdin_submit)
        row.addWidget(self.console_input, 1)

        v.addWidget(input_bar)
        self.stack.addWidget(w)

    def _on_console_stdin_submit(self):
        text = self.console_input.text()
        self.console_input.clear()
        if self.runner.send_input(text):
            self._append_styled(self.console_view, f"> {text}\n", "#38bdf8")

    def run_script(self, script_args: Optional[List[str]] = None):
        ed = self.editor_getter()
        if not ed:
            return
        if not ed.file_path:
            self._append_styled(
                self.console_view,
                "Please save the script to disk before running.\n",
                "#f43f5e",
            )
            self.select_tab(1)
            return

        if ed.is_modified():
            try:
                ed.save_file()
            except Exception as e:
                self._append_styled(self.console_view, f"Save failed: {e}\n", "#f43f5e")
                self.select_tab(1)
                return

        self.select_tab(1)
        interp = InterpreterManager.get_active_interpreter()
        ver = InterpreterManager.get_interpreter_version(interp)
        self.lbl_status.setText(f"Running with {ver} ({interp})")
        self._append_styled(
            self.console_view,
            f"\n=== Running: {ed.file_path} ===\n[{interp}]\n",
            "#38bdf8",
            italic=True,
        )

        self.btn_run_script.setEnabled(False)
        self.btn_stop_script.setEnabled(True)

        started = self.runner.run(
            ed.file_path,
            on_output=lambda txt, is_err: self._runner_output.emit(txt, is_err),
            on_finished=lambda rc: self._runner_finished.emit(rc),
            script_args=script_args,
        )
        if not started:
            self.btn_run_script.setEnabled(True)
            self.btn_stop_script.setEnabled(False)

    def _append_console_text(self, text: str, is_err: bool):
        self._append_styled(
            self.console_view,
            text,
            "#f43f5e" if is_err else "#e0f2fe",
        )

    def _on_runner_finished_ui(self, rc: int):
        self.btn_run_script.setEnabled(True)
        self.btn_stop_script.setEnabled(False)
        color = "#22d3ee" if rc == 0 else "#f43f5e"
        self._append_styled(self.console_view, f"\n=== Process exited with code {rc} ===\n", color, bold=True)
        self.refresh_interpreter_label()

    # --------------------------------------------------------------------------
    # 3. Pylint & Code Diagnostics View
    # --------------------------------------------------------------------------
    def _build_lint_view(self):
        self.lint_table = QTableWidget(0, 5)
        self.lint_table.setObjectName("LintTable")
        self.lint_table.setHorizontalHeaderLabels(["Severity", "Line", "Col", "Code", "Message"])
        self.lint_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.lint_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.lint_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.lint_table.setShowGrid(False)
        self.lint_table.setAlternatingRowColors(True)
        self.lint_table.verticalHeader().setVisible(False)
        self.lint_table.verticalHeader().setDefaultSectionSize(28)

        header = self.lint_table.horizontalHeader()
        header.setHighlightSections(False)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.lint_table.setColumnWidth(0, 102)
        self.lint_table.setColumnWidth(1, 58)
        self.lint_table.setColumnWidth(2, 54)
        self.lint_table.setColumnWidth(3, 76)

        for col_idx in (1, 2):
            hi = self.lint_table.horizontalHeaderItem(col_idx)
            if hi:
                hi.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lint_table.itemDoubleClicked.connect(self._on_lint_row_activated)
        self.stack.addWidget(self.lint_table)

    def run_lint(self):
        ed = self.editor_getter()
        if not ed:
            return
        self._lint_generation += 1
        gen = self._lint_generation
        file_path = ed.file_path
        content = ed.get_text()
        self.lbl_status.setText("Running diagnostics...")

        def _worker():
            diags, summary, used = PythonLinter.lint(file_path=file_path, content=content)
            self._lint_ready.emit(gen, diags, summary, used)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_lint_ready_ui(self, gen: int, diagnostics: List[Diagnostic], summary: str, _used: bool):
        if gen != self._lint_generation:
            return
        self.lbl_status.setText(summary)
        self.lint_table.setRowCount(0)
        bold_font = QFont(self.lint_table.font())
        bold_font.setWeight(QFont.Weight.DemiBold)
        for d in diagnostics:
            row = self.lint_table.rowCount()
            self.lint_table.insertRow(row)

            sev_item = QTableWidgetItem(d.severity.upper())
            sev_item.setFont(bold_font)
            if d.severity == "error":
                sev_item.setForeground(QColor("#f43f5e"))
            elif d.severity == "warning":
                sev_item.setForeground(QColor("#facc15"))
            else:
                sev_item.setForeground(QColor("#38bdf8"))

            line_item = QTableWidgetItem(str(d.line))
            line_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            col_item = QTableWidgetItem(str(d.column))
            col_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            code_item = QTableWidgetItem(d.code)
            code_item.setForeground(QColor("#94a3b8"))
            msg_item = QTableWidgetItem(d.message)

            self.lint_table.setItem(row, 0, sev_item)
            self.lint_table.setItem(row, 1, line_item)
            self.lint_table.setItem(row, 2, col_item)
            self.lint_table.setItem(row, 3, code_item)
            self.lint_table.setItem(row, 4, msg_item)

    def _on_lint_row_activated(self, item: QTableWidgetItem):
        row = item.row()
        try:
            line = int(self.lint_table.item(row, 1).text())
            col = int(self.lint_table.item(row, 2).text())
            self.goto_location.emit(line, col)
        except Exception:
            pass

    # --------------------------------------------------------------------------
    # Tab & Helper Methods
    # --------------------------------------------------------------------------
    def _on_lint_tab_clicked(self):
        self._switch_tab(2)
        self.run_lint()

    def select_tab(self, index: int):
        idx = max(0, min(2, int(index)))
        if idx == 0:
            self.tab_btn_shell.setChecked(True)
        elif idx == 1:
            self.tab_btn_run.setChecked(True)
        else:
            self.tab_btn_lint.setChecked(True)
        self._switch_tab(idx)

    def _switch_tab(self, index: int):
        self.stack.setCurrentIndex(index)
        self.btn_shell_restart.setVisible(index == 0)
        self.btn_run_script.setVisible(index == 1)
        self.btn_stop_script.setVisible(index == 1)
        self.btn_lint_refresh.setVisible(index == 2)
        self.btn_clear_output.setVisible(index in (0, 1))
        if index == 0:
            self.shell_entry.setFocus()

    def _clear_active_view(self):
        idx = self.stack.currentIndex()
        if idx == 0:
            self.shell_view.clear()
            self._init_shell_banner()
        elif idx == 1:
            self.console_view.clear()

    def refresh_interpreter_label(self):
        interp = InterpreterManager.get_active_interpreter()
        ver = InterpreterManager.get_interpreter_version(interp)
        self.lbl_status.setText(f"{ver}  ·  {interp}")

    def _append_styled(self, widget: QPlainTextEdit, text: str, color_hex: str, bold: bool = False, italic: bool = False):
        cur = widget.textCursor()
        cur.movePosition(QTextCursor.MoveOperation.End)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color_hex))
        if bold:
            fmt.setFontWeight(QFont.Weight.Bold)
        if italic:
            fmt.setFontItalic(True)
        cur.insertText(text, fmt)
        widget.setTextCursor(cur)
        widget.ensureCursorVisible()

        doc = widget.document()
        if doc.characterCount() > self.MAX_CONSOLE_CHARS:
            trim_cur = QTextCursor(doc)
            trim_cur.setPosition(0)
            trim_cur.setPosition(doc.characterCount() - self.MAX_CONSOLE_CHARS, QTextCursor.MoveMode.KeepAnchor)
            trim_cur.removeSelectedText()
