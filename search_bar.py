#!/usr/bin/env python3
"""
PythonPanel - Search & Replace Component (Windows 11 / PySide6)
Provides an integrated search and replace bar with live match counting,
regex/case/whole-word options, and match highlighting.
"""

import re
from typing import List, Optional, Tuple

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QToolButton,
    QWidget,
)

from ui_icons import make_icon


class SearchBar(QFrame):
    """Search and Replace toolbar that connects to the active RetinaEditor."""

    closed = Signal()

    def __init__(self, editor=None, parent=None):
        super().__init__(parent)
        self.setObjectName("SearchBar")
        self.editor = None
        self._matches: List[Tuple[int, int]] = []
        self._build_ui()
        self._setup_events()
        self.setVisible(False)

        if editor:
            self.set_editor(editor)

    def _build_ui(self):
        grid = QGridLayout(self)
        grid.setContentsMargins(14, 8, 12, 8)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(1, 1)

        # Row 0: Find
        self._lbl_find = QLabel("Find")
        self._lbl_find.setObjectName("SearchFieldLabel")
        self._lbl_find.setFixedWidth(54)
        self._lbl_find.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self._lbl_find, 0, 0)

        self.find_entry = QLineEdit()
        self.find_entry.setFixedHeight(28)
        self.find_entry.setPlaceholderText("Search in document...")
        grid.addWidget(self.find_entry, 0, 1)

        find_actions = QWidget()
        fa_layout = QHBoxLayout(find_actions)
        fa_layout.setContentsMargins(0, 0, 0, 0)
        fa_layout.setSpacing(4)

        self.btn_prev = QPushButton()
        self.btn_prev.setObjectName("SearchNavBtn")
        self.btn_prev.setIcon(make_icon("chevron_up", color="#cbd5e1", size=14, active_color="#00f0ff"))
        self.btn_prev.setIconSize(QSize(13, 13))
        self.btn_prev.setFixedSize(28, 28)
        self.btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prev.setToolTip("Previous Match (Shift+Enter)")
        fa_layout.addWidget(self.btn_prev)

        self.btn_next = QPushButton()
        self.btn_next.setObjectName("SearchNavBtn")
        self.btn_next.setIcon(make_icon("chevron_down", color="#cbd5e1", size=14, active_color="#00f0ff"))
        self.btn_next.setIconSize(QSize(13, 13))
        self.btn_next.setFixedSize(28, 28)
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next.setToolTip("Next Match (Enter)")
        fa_layout.addWidget(self.btn_next)

        fa_layout.addSpacing(4)

        self.btn_case = QToolButton()
        self.btn_case.setObjectName("SearchOptionBtn")
        self.btn_case.setText("Aa")
        self.btn_case.setCheckable(True)
        self.btn_case.setFixedSize(30, 28)
        self.btn_case.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_case.setToolTip("Match Case")
        fa_layout.addWidget(self.btn_case)

        self.btn_regex = QToolButton()
        self.btn_regex.setObjectName("SearchOptionBtn")
        self.btn_regex.setText(".*")
        self.btn_regex.setCheckable(True)
        self.btn_regex.setFixedSize(30, 28)
        self.btn_regex.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_regex.setToolTip("Regular Expression")
        fa_layout.addWidget(self.btn_regex)

        self.btn_word = QToolButton()
        self.btn_word.setObjectName("SearchOptionBtn")
        self.btn_word.setText(r"\b")
        self.btn_word.setCheckable(True)
        self.btn_word.setFixedSize(30, 28)
        self.btn_word.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_word.setToolTip("Whole Word Only")
        fa_layout.addWidget(self.btn_word)

        fa_layout.addSpacing(4)

        self.lbl_status = QLabel("")
        self.lbl_status.setObjectName("SearchStatusLabel")
        self.lbl_status.setMinimumWidth(96)
        self.lbl_status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        fa_layout.addWidget(self.lbl_status)

        self.btn_close = QPushButton()
        self.btn_close.setObjectName("FlatIconBtn")
        self.btn_close.setIcon(make_icon("close_sm", color="#94a3b8", size=14, active_color="#00f0ff"))
        self.btn_close.setIconSize(QSize(13, 13))
        self.btn_close.setFixedSize(26, 26)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.setToolTip("Close Search (Escape)")
        fa_layout.addWidget(self.btn_close)

        grid.addWidget(find_actions, 0, 2)

        # Row 1: Replace (aligned identically with Row 0)
        self._lbl_replace = QLabel("Replace")
        self._lbl_replace.setObjectName("SearchFieldLabel")
        self._lbl_replace.setFixedWidth(54)
        self._lbl_replace.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self._lbl_replace, 1, 0)

        self.replace_entry = QLineEdit()
        self.replace_entry.setFixedHeight(28)
        self.replace_entry.setPlaceholderText("Replace with...")
        grid.addWidget(self.replace_entry, 1, 1)

        self.replace_widget = QWidget()
        rep_row = QHBoxLayout(self.replace_widget)
        rep_row.setContentsMargins(0, 0, 0, 0)
        rep_row.setSpacing(6)

        self.btn_replace = QPushButton("Replace")
        self.btn_replace.setFixedHeight(28)
        self.btn_replace.setMinimumWidth(78)
        self.btn_replace.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_replace.setToolTip("Replace current match")
        rep_row.addWidget(self.btn_replace)

        self.btn_replace_all = QPushButton("Replace All")
        self.btn_replace_all.setFixedHeight(28)
        self.btn_replace_all.setMinimumWidth(92)
        self.btn_replace_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_replace_all.setToolTip("Replace all occurrences")
        rep_row.addWidget(self.btn_replace_all)

        rep_row.addStretch(1)
        grid.addWidget(self.replace_widget, 1, 2)

        self._set_replace_visible(False)

    def _set_replace_visible(self, visible: bool):
        self._lbl_replace.setVisible(visible)
        self.replace_entry.setVisible(visible)
        self.replace_widget.setVisible(visible)

    def _setup_events(self):
        self.find_entry.textChanged.connect(self._on_search_changed)
        self.find_entry.returnPressed.connect(lambda: self.find_next(advance=True))
        self.replace_entry.returnPressed.connect(self.replace_current)

        self.btn_prev.clicked.connect(self.find_previous)
        self.btn_next.clicked.connect(lambda: self.find_next(advance=True))
        self.btn_case.toggled.connect(self._on_option_toggled)
        self.btn_regex.toggled.connect(self._on_option_toggled)
        self.btn_word.toggled.connect(self._on_option_toggled)
        self.btn_replace.clicked.connect(self.replace_current)
        self.btn_replace_all.clicked.connect(self.replace_all)
        self.btn_close.clicked.connect(self.close)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and (
            event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            self.find_previous()
            event.accept()
            return
        super().keyPressEvent(event)

    def set_editor(self, editor):
        if self.editor is not None and self.editor is not editor:
            try:
                self.editor.source_view.set_search_selections([])
            except Exception:
                pass
        self.editor = editor
        if self.isVisible():
            self.update_match_count()
        else:
            self.lbl_status.setText("")

    def _compile_pattern(self) -> Optional[re.Pattern]:
        query = self.find_entry.text()
        if not query:
            return None
        flags = 0 if self.btn_case.isChecked() else re.IGNORECASE
        pattern_str = query if self.btn_regex.isChecked() else re.escape(query)
        if self.btn_word.isChecked():
            pattern_str = rf"\b{pattern_str}\b"
        return re.compile(pattern_str, flags)

    def _on_search_changed(self, _text: str):
        self.update_match_count()
        if self.find_entry.text():
            self.find_next(advance=False)

    def _on_option_toggled(self, _checked: bool):
        self.update_match_count()
        if self.find_entry.text():
            self.find_next(advance=False)

    def update_match_count(self):
        self._matches = []
        query = self.find_entry.text()
        if not query or not self.editor:
            self.lbl_status.setText("")
            if self.editor:
                self.editor.source_view.set_search_selections([])
            return

        try:
            pattern = self._compile_pattern()
        except re.error:
            self._set_status("Invalid regex", state="error")
            self.editor.source_view.set_search_selections([])
            return

        text = self.editor.get_text()
        matches: List[Tuple[int, int]] = []
        for m in pattern.finditer(text):
            if m.start() == m.end():
                continue
            matches.append((m.start(), m.end()))
            if len(matches) >= 5000:
                break
        self._matches = matches

        if self.isVisible():
            selections: List[QTextEdit.ExtraSelection] = []
            doc = self.editor.source_view.document()
            theme_colors = getattr(self.editor.source_view, "theme_colors", {})
            bg = QColor(theme_colors.get("search_bg", "#083344"))
            fg = QColor("#0f172a" if bg.lightness() > 140 else "#00f0ff")
            for start, end in matches[:1000]:
                sel = QTextEdit.ExtraSelection()
                sel.format.setBackground(bg)
                sel.format.setForeground(fg)
                c = QTextCursor(doc)
                c.setPosition(start)
                c.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
                sel.cursor = c
                selections.append(sel)
            self.editor.source_view.set_search_selections(selections)
        else:
            self.editor.source_view.set_search_selections([])

        count = len(matches)
        if count == 0:
            self._set_status("No matches", state="error")
        elif count == 1:
            self._set_status("1 match", state="ok")
        else:
            self._set_status(f"{count} matches", state="ok")

    def _set_status(self, text: str, state: str = "normal"):
        self.lbl_status.setText(text)
        self.lbl_status.setProperty("state", state)
        self.lbl_status.style().unpolish(self.lbl_status)
        self.lbl_status.style().polish(self.lbl_status)

    def find_next(self, advance: bool = True):
        if not self.find_entry.text() or not self.editor:
            return
        self.update_match_count()
        if not self._matches:
            return

        cur = self.editor.source_view.textCursor()
        anchor = cur.selectionEnd() if (cur.hasSelection() and advance) else (
            cur.selectionStart() if cur.hasSelection() else cur.position()
        )

        target = None
        for start, end in self._matches:
            if start >= anchor:
                target = (start, end)
                break
        if target is None:
            target = self._matches[0]

        self._select_range(*target)

    def find_previous(self):
        if not self.find_entry.text() or not self.editor:
            return
        self.update_match_count()
        if not self._matches:
            return

        cur = self.editor.source_view.textCursor()
        anchor = cur.selectionStart() if cur.hasSelection() else cur.position()

        target = None
        for start, end in reversed(self._matches):
            if end <= anchor:
                target = (start, end)
                break
        if target is None:
            target = self._matches[-1]

        self._select_range(*target)

    def _select_range(self, start: int, end: int):
        doc = self.editor.source_view.document()
        c = QTextCursor(doc)
        c.setPosition(start)
        c.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        self.editor.source_view.setTextCursor(c)
        self.editor.source_view.centerCursor()

    def replace_current(self):
        if not self.editor or not self.find_entry.text():
            return
        cur = self.editor.source_view.textCursor()
        replacement = self.replace_entry.text()
        if cur.hasSelection():
            try:
                pattern = self._compile_pattern()
            except re.error as e:
                self.lbl_status.setText(f"Error: {e}")
                return
            sel_text = cur.selectedText().replace("\u2029", "\n")
            if pattern and pattern.fullmatch(sel_text):
                rep_val = pattern.sub(replacement, sel_text) if self.btn_regex.isChecked() else replacement
                cur.insertText(rep_val)
                self.update_match_count()
                self.find_next(advance=True)
                return
        self.find_next(advance=True)

    def replace_all(self):
        if not self.editor or not self.find_entry.text():
            return
        try:
            pattern = self._compile_pattern()
        except re.error as e:
            self.lbl_status.setText(f"Error: {e}")
            return
        if not pattern:
            return

        replacement = self.replace_entry.text()
        text = self.editor.get_text()
        if self.btn_regex.isChecked():
            new_text, count = pattern.subn(replacement, text)
        else:
            new_text, count = pattern.subn(lambda _m: replacement, text)

        if count > 0:
            cur = self.editor.source_view.textCursor()
            cur.beginEditBlock()
            try:
                cur.select(QTextCursor.SelectionType.Document)
                cur.insertText(new_text)
            finally:
                cur.endEditBlock()
        self.update_match_count()
        self.lbl_status.setText(f"Replaced {count} occurrences")

    def _populate_from_selection(self):
        if self.editor:
            cur = self.editor.source_view.textCursor()
            if cur.hasSelection():
                sel_text = cur.selectedText().replace("\u2029", "\n")
                if sel_text and "\n" not in sel_text:
                    self.find_entry.setText(sel_text)
                    self.find_entry.selectAll()

    def show_find(self):
        self._set_replace_visible(False)
        self.setVisible(True)
        self._populate_from_selection()
        self.find_entry.setFocus()
        self.update_match_count()

    def show_replace(self):
        self._set_replace_visible(True)
        self.setVisible(True)
        self._populate_from_selection()
        self.find_entry.setFocus()
        self.update_match_count()

    def close(self):
        self.setVisible(False)
        if self.editor:
            self.editor.source_view.set_search_selections([])
            self.editor.source_view.setFocus()
        self.closed.emit()
