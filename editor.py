#!/usr/bin/env python3
"""
PythonPanel - Editor Component (Windows 11 / PySide6)
Provides a high-DPI (Retina) optimized code editor using QPlainTextEdit,
crisp dynamic font scaling, line numbers gutter, syntax highlighting,
translucent SVG watermark, and power editing tools.
"""

import os
import re
import stat
import tempfile
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QKeyEvent,
    QPainter,
    QPixmap,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextOption,
    QWheelEvent,
)
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QVBoxLayout, QWidget

try:
    from PySide6.QtSvg import QSvgRenderer
    HAS_QSVG = True
except ImportError:
    HAS_QSVG = False


def resource_path(rel_path: str) -> str:
    """Resolve resource path both in source tree and PyInstaller frozen bundle."""
    base = getattr(sys_module := __import__("sys"), "_MEIPASS", None)
    if base:
        cand = os.path.join(base, rel_path)
        if os.path.exists(cand):
            return cand
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), rel_path)


THEMES: Dict[str, Dict[str, str]] = {
    "pythonpanel-neon": {
        "name": "Neon Blue & White",
        "bg": "#0a0e1a",
        "fg": "#ffffff",
        "gutter_bg": "#070a14",
        "gutter_fg": "#38bdf8",
        "gutter_border": "#11324d",
        "current_line": "#0f1d36",
        "selection_bg": "#034b75",
        "selection_fg": "#ffffff",
        "search_bg": "#083344",
        "comment": "#64748b",
        "keyword": "#00f0ff",
        "builtin": "#00d4ff",
        "string": "#e0f2fe",
        "number": "#7dd3fc",
        "function": "#38bdf8",
        "decorator": "#22d3ee",
        "class_name": "#67e8f9",
        "error": "#f43f5e",
    },
    "oblivion": {
        "name": "Oblivion",
        "bg": "#2e3436",
        "fg": "#d3d7cf",
        "gutter_bg": "#24292b",
        "gutter_fg": "#888a85",
        "gutter_border": "#3c4245",
        "current_line": "#3a4144",
        "selection_bg": "#4e5659",
        "selection_fg": "#ffffff",
        "search_bg": "#5c3566",
        "comment": "#888a85",
        "keyword": "#ffffff",
        "builtin": "#729fcf",
        "string": "#edd400",
        "number": "#fce94f",
        "function": "#8ae234",
        "decorator": "#ad7fa8",
        "class_name": "#8ae234",
        "error": "#ef2929",
    },
    "cobalt": {
        "name": "Cobalt",
        "bg": "#001b33",
        "fg": "#ffffff",
        "gutter_bg": "#001426",
        "gutter_fg": "#5588aa",
        "gutter_border": "#003355",
        "current_line": "#002b4d",
        "selection_bg": "#005599",
        "selection_fg": "#ffffff",
        "search_bg": "#004477",
        "comment": "#0088ff",
        "keyword": "#ff9d00",
        "builtin": "#80ffbb",
        "string": "#3ad900",
        "number": "#ff628c",
        "function": "#ffee80",
        "decorator": "#ff9d00",
        "class_name": "#80ffbb",
        "error": "#ff0044",
    },
    "solarized-dark": {
        "name": "Solarized Dark",
        "bg": "#002b36",
        "fg": "#839496",
        "gutter_bg": "#073642",
        "gutter_fg": "#586e75",
        "gutter_border": "#0e4352",
        "current_line": "#073642",
        "selection_bg": "#0e4b5a",
        "selection_fg": "#eee8d5",
        "search_bg": "#155a6a",
        "comment": "#586e75",
        "keyword": "#859900",
        "builtin": "#268bd2",
        "string": "#2aa198",
        "number": "#d33682",
        "function": "#268bd2",
        "decorator": "#cb4b16",
        "class_name": "#b58900",
        "error": "#dc322f",
    },
    "solarized-light": {
        "name": "Solarized Light",
        "bg": "#fdf6e3",
        "fg": "#657b83",
        "gutter_bg": "#eee8d5",
        "gutter_fg": "#93a1a1",
        "gutter_border": "#ddd6c1",
        "current_line": "#eee8d5",
        "selection_bg": "#d3cbb7",
        "selection_fg": "#073642",
        "search_bg": "#e4dcc5",
        "comment": "#93a1a1",
        "keyword": "#859900",
        "builtin": "#268bd2",
        "string": "#2aa198",
        "number": "#d33682",
        "function": "#268bd2",
        "decorator": "#cb4b16",
        "class_name": "#b58900",
        "error": "#dc322f",
    },
    "classic": {
        "name": "Classic Light",
        "bg": "#ffffff",
        "fg": "#1e293b",
        "gutter_bg": "#f1f5f9",
        "gutter_fg": "#64748b",
        "gutter_border": "#cbd5e1",
        "current_line": "#f8fafc",
        "selection_bg": "#bfdbfe",
        "selection_fg": "#0f172a",
        "search_bg": "#fde68a",
        "comment": "#64748b",
        "keyword": "#0284c7",
        "builtin": "#7c3aed",
        "string": "#059669",
        "number": "#d97706",
        "function": "#2563eb",
        "decorator": "#db2777",
        "class_name": "#0891b2",
        "error": "#dc2626",
    },
    "tango": {
        "name": "Tango",
        "bg": "#ffffff",
        "fg": "#2e3436",
        "gutter_bg": "#eeeeec",
        "gutter_fg": "#888a85",
        "gutter_border": "#d3d7cf",
        "current_line": "#f3f3f1",
        "selection_bg": "#c4d7eb",
        "selection_fg": "#2e3436",
        "search_bg": "#fce94f",
        "comment": "#8f5902",
        "keyword": "#204a87",
        "builtin": "#4e9a06",
        "string": "#ad7fa8",
        "number": "#ce5c00",
        "function": "#000000",
        "decorator": "#a40000",
        "class_name": "#204a87",
        "error": "#cc0000",
    },
}


class CodeHighlighter(QSyntaxHighlighter):
    """Syntax highlighter for Python and common text/config formats."""

    PYTHON_KEYWORDS = (
        "False", "None", "True", "and", "as", "assert", "async", "await",
        "break", "class", "continue", "def", "del", "elif", "else", "except",
        "finally", "for", "from", "global", "if", "import", "in", "is",
        "lambda", "nonlocal", "not", "or", "pass", "raise", "return", "try",
        "while", "with", "yield", "match", "case",
    )

    PYTHON_BUILTINS = (
        "abs", "all", "any", "ascii", "bin", "bool", "breakpoint", "bytearray",
        "bytes", "callable", "chr", "classmethod", "compile", "complex",
        "delattr", "dict", "dir", "divmod", "enumerate", "eval", "exec",
        "filter", "float", "format", "frozenset", "getattr", "globals",
        "hasattr", "hash", "help", "hex", "id", "input", "int", "isinstance",
        "issubclass", "iter", "len", "list", "locals", "map", "max",
        "memoryview", "min", "next", "object", "oct", "open", "ord", "pow",
        "print", "property", "range", "repr", "reversed", "round", "set",
        "setattr", "slice", "sorted", "staticmethod", "str", "sum", "super",
        "tuple", "type", "vars", "zip", "__import__", "self", "cls",
        "Exception", "ValueError", "TypeError", "KeyError", "OSError",
    )

    def __init__(self, document: QTextDocument, theme_id: str = "pythonpanel-neon"):
        super().__init__(document)
        self.language = "python"
        self.theme_id = theme_id
        self.rules: List[Tuple[re.Pattern, QTextCharFormat]] = []
        self.tri_single_re = re.compile(r"'''")
        self.tri_double_re = re.compile(r'"""')
        self.fmt_string = QTextCharFormat()
        self._rebuild_rules()

    def set_language(self, lang: Optional[str]):
        self.language = (lang or "text").lower()
        self._rebuild_rules()
        self.rehighlight()

    def set_theme(self, theme_id: str):
        self.theme_id = theme_id if theme_id in THEMES else "pythonpanel-neon"
        self._rebuild_rules()
        self.rehighlight()

    def _fmt(self, color_hex: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
        f = QTextCharFormat()
        f.setForeground(QColor(color_hex))
        if bold:
            f.setFontWeight(QFont.Weight.Bold)
        if italic:
            f.setFontItalic(True)
        return f

    def _rebuild_rules(self):
        t = THEMES.get(self.theme_id, THEMES["pythonpanel-neon"])
        self.rules = []
        self.fmt_string = self._fmt(t["string"])

        if self.language == "python":
            kw_fmt = self._fmt(t["keyword"], bold=True)
            bi_fmt = self._fmt(t["builtin"], bold=True)
            num_fmt = self._fmt(t["number"])
            fn_fmt = self._fmt(t["function"], bold=True)
            cls_fmt = self._fmt(t["class_name"], bold=True)
            dec_fmt = self._fmt(t["decorator"])
            cmt_fmt = self._fmt(t["comment"], italic=True)

            kw_pattern = r"\b(" + "|".join(self.PYTHON_KEYWORDS) + r")\b"
            bi_pattern = r"\b(" + "|".join(self.PYTHON_BUILTINS) + r")\b"

            self.rules.append((re.compile(kw_pattern), kw_fmt))
            self.rules.append((re.compile(bi_pattern), bi_fmt))
            self.rules.append((re.compile(r"\bdef\s+([A-Za-z_][A-Za-z0-9_]*)"), fn_fmt))
            self.rules.append((re.compile(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)"), cls_fmt))
            self.rules.append((re.compile(r"^\s*@[A-Za-z_][A-Za-z0-9_.]*"), dec_fmt))
            self.rules.append((re.compile(r"\b0[xXoObB][0-9A-Fa-f_]+\b|\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?j?\b"), num_fmt))
            self.rules.append((re.compile(r'[fFrRbBuU]*"[^"\\]*(?:\\.[^"\\]*)*"'), self.fmt_string))
            self.rules.append((re.compile(r"[fFrRbBuU]*'[^'\\]*(?:\\.[^'\\]*)*'"), self.fmt_string))
            self.rules.append((re.compile(r"#[^\n]*"), cmt_fmt))
        elif self.language in ("json", "yaml", "ini", "toml"):
            self.rules.append((re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"\s*(?=:)'), self._fmt(t["keyword"], bold=True)))
            self.rules.append((re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"'), self.fmt_string))
            self.rules.append((re.compile(r"\b(true|false|null|True|False|None)\b"), self._fmt(t["builtin"], bold=True)))
            self.rules.append((re.compile(r"\b-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b"), self._fmt(t["number"])))
            self.rules.append((re.compile(r"#[^\n]*"), self._fmt(t["comment"], italic=True)))
        elif self.language in ("markdown", "md"):
            self.rules.append((re.compile(r"^#{1,6}\s+.*$"), self._fmt(t["keyword"], bold=True)))
            self.rules.append((re.compile(r"`[^`]+`"), self._fmt(t["function"])))
            self.rules.append((re.compile(r"\*\*[^*]+\*\*"), self._fmt(t["builtin"], bold=True)))
        elif self.language in ("xml", "html"):
            self.rules.append((re.compile(r"</?[A-Za-z0-9_:-]+|/?>"), self._fmt(t["keyword"], bold=True)))
            self.rules.append((re.compile(r'"[^"]*"'), self.fmt_string))
            self.rules.append((re.compile(r"<!--.*?-->"), self._fmt(t["comment"], italic=True)))

    def highlightBlock(self, text: str):
        for pattern, fmt in self.rules:
            for m in pattern.finditer(text):
                if m.lastindex and pattern.pattern.startswith((r"\bdef", r"\bclass")):
                    start, end = m.span(1)
                else:
                    start, end = m.span()
                self.setFormat(start, end - start, fmt)

        if self.language != "python":
            self.setCurrentBlockState(0)
            return

        self.setCurrentBlockState(0)
        in_multiline = self._match_multiline(text, self.tri_single_re, 1)
        if not in_multiline:
            self._match_multiline(text, self.tri_double_re, 2)

    def _match_multiline(self, text: str, delimiter: re.Pattern, in_state: int) -> bool:
        if self.previousBlockState() == in_state:
            start = 0
            add = 0
        else:
            m = delimiter.search(text)
            if not m:
                return False
            start = m.start()
            add = m.end() - m.start()

        while start >= 0:
            m_end = delimiter.search(text, start + add)
            if m_end:
                end = m_end.end()
                length = end - start
                self.setFormat(start, length, self.fmt_string)
                m_next = delimiter.search(text, end)
                if not m_next:
                    self.setCurrentBlockState(0)
                    return False
                start = m_next.start()
                add = m_next.end() - m_next.start()
            else:
                self.setCurrentBlockState(in_state)
                self.setFormat(start, len(text) - start, self.fmt_string)
                return True
        return False


class LineNumberArea(QWidget):
    """Left-hand line number gutter widget."""

    def __init__(self, editor_view: "CodeTextEdit"):
        super().__init__(editor_view)
        self.code_editor = editor_view

    def sizeHint(self) -> QSize:
        return QSize(self.code_editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self.code_editor.line_number_area_paint_event(event)


class CodeTextEdit(QPlainTextEdit):
    """QPlainTextEdit with line numbers, current-line highlight, watermark, and Ctrl+Wheel zoom."""

    zoom_requested = Signal(int)  # +1 for in, -1 for out

    _watermark_pixmap: Optional[QPixmap] = None
    _watermark_loaded = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.show_line_numbers = True
        self.highlight_current_line_enabled = True
        self.theme_colors = THEMES["pythonpanel-neon"]
        self._search_selections: List[QTextEdit.ExtraSelection] = []

        self.line_number_area = LineNumberArea(self)
        self.blockCountChanged.connect(self._update_line_number_area_width)
        self.updateRequest.connect(self._update_line_number_area)
        self.cursorPositionChanged.connect(self._update_extra_selections)

        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.document().setDocumentMargin(8)
        self._update_line_number_area_width(0)

    @classmethod
    def _get_watermark_pixmap(cls) -> Optional[QPixmap]:
        if not cls._watermark_loaded:
            cls._watermark_loaded = True
            svg_path = resource_path("pythonpanel.svg")
            if os.path.isfile(svg_path):
                try:
                    if HAS_QSVG:
                        renderer = QSvgRenderer(svg_path)
                        if renderer.isValid():
                            pm = QPixmap(320, 320)
                            pm.fill(Qt.GlobalColor.transparent)
                            p = QPainter(pm)
                            renderer.render(p)
                            p.end()
                            cls._watermark_pixmap = pm
                    if cls._watermark_pixmap is None:
                        pm = QPixmap(svg_path)
                        if not pm.isNull():
                            cls._watermark_pixmap = pm.scaled(
                                320, 320,
                                Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation,
                            )
                except Exception:
                    cls._watermark_pixmap = None
        return cls._watermark_pixmap

    def line_number_area_width(self) -> int:
        if not self.show_line_numbers:
            return 0
        digits = max(3, len(str(max(1, self.blockCount()))))
        space = 22 + self.fontMetrics().horizontalAdvance("9") * digits
        return space

    def _update_line_number_area_width(self, _new_block_count=0):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_number_area(self, rect: QRect, dy: int):
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(0, rect.y(), self.line_number_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_number_area_width(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.line_number_area.setGeometry(
            QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height())
        )

    def set_search_selections(self, selections: List[QTextEdit.ExtraSelection]):
        self._search_selections = selections
        self._update_extra_selections()

    def _update_extra_selections(self):
        extra: List[QTextEdit.ExtraSelection] = []
        if self.highlight_current_line_enabled and not self.isReadOnly():
            sel = QTextEdit.ExtraSelection()
            sel.format.setBackground(QColor(self.theme_colors["current_line"]))
            sel.format.setProperty(QTextCharFormat.Property.FullWidthSelection, True)
            sel.cursor = self.textCursor()
            sel.cursor.clearSelection()
            extra.append(sel)
        if self._search_selections:
            extra.extend(self._search_selections)
        self.setExtraSelections(extra)
        self.line_number_area.update()

    def line_number_area_paint_event(self, event):
        if not self.show_line_numbers:
            return
        painter = QPainter(self.line_number_area)
        painter.fillRect(event.rect(), QColor(self.theme_colors["gutter_bg"]))

        # Neon border on right edge of gutter
        painter.setPen(QColor(self.theme_colors["gutter_border"]))
        painter.drawLine(
            self.line_number_area.width() - 1,
            event.rect().top(),
            self.line_number_area.width() - 1,
            event.rect().bottom(),
        )

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        cur_line = self.textCursor().blockNumber()

        base_font = self.font()
        bold_font = QFont(base_font)
        bold_font.setWeight(QFont.Weight.DemiBold)
        gutter_w = self.line_number_area.width()

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)
                if block_number == cur_line:
                    if self.highlight_current_line_enabled:
                        painter.fillRect(
                            0,
                            top,
                            gutter_w - 1,
                            bottom - top,
                            QColor(self.theme_colors["current_line"]),
                        )
                    painter.setFont(bold_font)
                    painter.setPen(QColor(self.theme_colors["keyword"]))
                else:
                    painter.setFont(base_font)
                    painter.setPen(QColor(self.theme_colors["gutter_fg"]))
                painter.drawText(
                    0,
                    top,
                    gutter_w - 11,
                    self.fontMetrics().height(),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    number,
                )
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            block_number += 1

    def paintEvent(self, event):
        # Draw subtle translucent watermark behind text
        pm = self._get_watermark_pixmap()
        if pm is not None and self.viewport().width() > 220 and self.viewport().height() > 220:
            painter = QPainter(self.viewport())
            bg_color = QColor(self.theme_colors.get("bg", "#0a0e1a"))
            is_light = bg_color.lightness() > 140
            painter.setOpacity(0.06 if is_light else 0.11)
            x = int((self.viewport().width() - pm.width()) * 0.72)
            y = int((self.viewport().height() - pm.height()) * 0.68)
            painter.drawPixmap(max(24, x), max(24, y), pm)
            painter.end()
        super().paintEvent(event)

    def wheelEvent(self, event: QWheelEvent):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta > 0:
                self.zoom_requested.emit(1)
                event.accept()
                return
            elif delta < 0:
                self.zoom_requested.emit(-1)
                event.accept()
                return
        super().wheelEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        # Insert 4 spaces on Tab and auto-indent on Return
        if event.key() == Qt.Key.Key_Tab and not (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.insertPlainText("    ")
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            cur = self.textCursor()
            line_text = cur.block().text()
            indent = len(line_text) - len(line_text.lstrip(" "))
            extra_indent = "    " if line_text.rstrip().endswith(":") else ""
            super().keyPressEvent(event)
            self.insertPlainText((" " * indent) + extra_indent)
            event.accept()
            return
        super().keyPressEvent(event)


class RetinaEditor(QWidget):
    """
    Retina-optimized text editor widget with line numbers,
    crisp dynamic font scaling (Retina Vision), and full source view capabilities.
    """

    cursor_moved = Signal(int, int)
    content_modified = Signal(bool)
    zoom_changed = Signal(int)
    file_saved = Signal(str)

    ZOOM_STEPS = [
        0.50, 0.60, 0.70, 0.80, 0.90,
        1.00,
        1.10, 1.25, 1.40, 1.55, 1.75, 2.00, 2.25, 2.50, 3.00,
    ]
    DEFAULT_ZOOM_INDEX = 5  # 1.00 (100%)
    MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB memory protection cap
    _FONT_SANITIZE_RE = re.compile(r"[^A-Za-z0-9 _.,+-]")

    def __init__(self, file_path: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.file_path: Optional[str] = None
        self.file_encoding = "UTF-8"
        self.line_ending = "CRLF" if os.name == "nt" else "LF"
        self._is_modified = False
        self._suppress_modified = False
        self._stats_dirty = True
        self._cached_word_count = 0
        self.current_theme = "pythonpanel-neon"

        # Default Windows 11 crisp monospace font
        self.base_font_family = "Cascadia Mono" if self._font_exists("Cascadia Mono") else "Consolas"
        self.base_font_size = 11
        self.zoom_index = self.DEFAULT_ZOOM_INDEX

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.source_view = CodeTextEdit(self)
        self.highlighter = CodeHighlighter(self.source_view.document(), self.current_theme)
        layout.addWidget(self.source_view)

        self._setup_signals()
        self.apply_retina_font()
        self.set_theme(self.current_theme)

        if file_path:
            expanded = os.path.abspath(os.path.expanduser(file_path))
            if os.path.isfile(expanded):
                self.load_file(expanded)
            elif not os.path.exists(expanded):
                self.file_path = expanded
                self.set_syntax_from_filename(self.file_path)

    @staticmethod
    def _font_exists(family: str) -> bool:
        try:
            return family in QFontDatabase.families()
        except Exception:
            return False

    def _setup_signals(self):
        self.source_view.document().contentsChange.connect(self._on_contents_change)
        self.source_view.cursorPositionChanged.connect(self._on_cursor_moved)
        self.source_view.zoom_requested.connect(self._on_zoom_requested)

    def _on_zoom_requested(self, direction: int):
        if direction > 0:
            self.zoom_in()
        elif direction < 0:
            self.zoom_out()

    def _on_contents_change(self, _pos: int, chars_removed: int, chars_added: int):
        if self._suppress_modified or (chars_removed == 0 and chars_added == 0):
            return
        self._on_buffer_changed()

    def _on_buffer_changed(self):
        self._stats_dirty = True
        if not self._is_modified:
            self._is_modified = True
        self.content_modified.emit(self._is_modified)

    def _on_cursor_moved(self):
        line, col = self.get_cursor_position()
        self.cursor_moved.emit(line, col)

    # --------------------------------------------------------------------------
    # Retina Vision & Font Scaling
    # --------------------------------------------------------------------------
    def get_zoom_percent(self) -> int:
        return int(round(self.ZOOM_STEPS[self.zoom_index] * 100))

    def zoom_in(self):
        if self.zoom_index < len(self.ZOOM_STEPS) - 1:
            self.zoom_index += 1
            self.apply_retina_font()
            self.zoom_changed.emit(self.get_zoom_percent())

    def zoom_out(self):
        if self.zoom_index > 0:
            self.zoom_index -= 1
            self.apply_retina_font()
            self.zoom_changed.emit(self.get_zoom_percent())

    def reset_zoom(self):
        if self.zoom_index != self.DEFAULT_ZOOM_INDEX:
            self.zoom_index = self.DEFAULT_ZOOM_INDEX
            self.apply_retina_font()
            self.zoom_changed.emit(self.get_zoom_percent())

    @classmethod
    def _sanitize_font_family(cls, family: str) -> str:
        cleaned = cls._FONT_SANITIZE_RE.sub("", str(family or "Consolas")).strip()
        if not cleaned or cleaned.lower() == "monospace":
            return "Cascadia Mono" if cls._font_exists("Cascadia Mono") else "Consolas"
        return cleaned

    def apply_retina_font(self):
        self.base_font_family = self._sanitize_font_family(self.base_font_family)
        scale = self.ZOOM_STEPS[self.zoom_index]
        scaled_size = max(6, min(288, int(round(self.base_font_size * scale))))
        font = QFont(self.base_font_family, scaled_size)
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
        self.source_view.setFont(font)
        self.source_view.setTabStopDistance(self.source_view.fontMetrics().horizontalAdvance(" ") * 4)
        self.source_view._update_line_number_area_width(0)
        self.source_view.line_number_area.update()

    def set_font_family_and_size(self, family: str, size: int):
        self.base_font_family = self._sanitize_font_family(family)
        try:
            parsed_size = int(size)
        except (ValueError, TypeError):
            parsed_size = 11
        self.base_font_size = max(6, min(96, parsed_size))
        self.apply_retina_font()

    # --------------------------------------------------------------------------
    # Visual Themes & Syntax Highlighting
    # --------------------------------------------------------------------------
    @staticmethod
    def get_available_themes() -> List[Tuple[str, str]]:
        return [(k, v["name"]) for k, v in THEMES.items()]

    def set_theme(self, scheme_id: str):
        if scheme_id not in THEMES:
            scheme_id = "pythonpanel-neon"
        self.current_theme = scheme_id
        t = THEMES[scheme_id]
        self.source_view.theme_colors = t
        self.source_view.setStyleSheet(
            f"QPlainTextEdit {{ "
            f"background-color: {t['bg']}; "
            f"color: {t['fg']}; "
            f"selection-background-color: {t['selection_bg']}; "
            f"selection-color: {t['selection_fg']}; "
            f"border: none; "
            f"}}"
        )
        self.highlighter.set_theme(scheme_id)
        self.source_view._update_extra_selections()
        self.source_view.line_number_area.update()

    def set_syntax_from_filename(self, filename: str):
        lower = (filename or "").lower()
        if lower.endswith((".py", ".pyw", ".pyi")):
            self.highlighter.set_language("python")
        elif lower.endswith((".json", ".yaml", ".yml", ".toml", ".ini", ".cfg")):
            self.highlighter.set_language("json")
        elif lower.endswith((".md", ".markdown")):
            self.highlighter.set_language("markdown")
        elif lower.endswith((".xml", ".html", ".htm", ".svg")):
            self.highlighter.set_language("xml")
        else:
            self.highlighter.set_language("text")

    # --------------------------------------------------------------------------
    # Line Numbers & Editor Settings
    # --------------------------------------------------------------------------
    def set_show_line_numbers(self, show: bool):
        self.source_view.show_line_numbers = bool(show)
        self.source_view.line_number_area.setVisible(bool(show))
        self.source_view._update_line_number_area_width(0)
        self.source_view.line_number_area.update()

    def get_show_line_numbers(self) -> bool:
        return self.source_view.show_line_numbers

    def set_word_wrap(self, wrap: bool):
        mode = QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere if wrap else QTextOption.WrapMode.NoWrap
        self.source_view.setWordWrapMode(mode)

    def get_word_wrap(self) -> bool:
        return self.source_view.wordWrapMode() != QTextOption.WrapMode.NoWrap

    def set_highlight_current_line(self, highlight: bool):
        self.source_view.highlight_current_line_enabled = bool(highlight)
        self.source_view._update_extra_selections()

    def goto_line(self, line_number: int):
        self.goto_line_col(line_number, 1)

    def goto_line_col(self, line_number: int, column: int = 1):
        doc = self.source_view.document()
        total = max(1, doc.blockCount())
        target_line = max(0, min(int(line_number) - 1, total - 1))
        block = doc.findBlockByNumber(target_line)
        if not block.isValid():
            return
        col_offset = max(0, min(int(column) - 1, max(0, len(block.text()))))
        cursor = QTextCursor(block)
        cursor.setPosition(block.position() + col_offset)
        self.source_view.setTextCursor(cursor)
        self.source_view.centerCursor()
        self.source_view.setFocus()

    # --------------------------------------------------------------------------
    # Advanced Code Editing Operations
    # --------------------------------------------------------------------------
    def _selected_line_range(self) -> Tuple[int, int]:
        cur = self.source_view.textCursor()
        if cur.hasSelection():
            start_pos = cur.selectionStart()
            end_pos = cur.selectionEnd()
            doc = self.source_view.document()
            start_block = doc.findBlock(start_pos)
            end_block = doc.findBlock(end_pos)
            start_l = start_block.blockNumber()
            end_l = end_block.blockNumber()
            if end_pos == end_block.position() and end_l > start_l:
                end_l -= 1
            return start_l, end_l
        ln = cur.blockNumber()
        return ln, ln

    def toggle_comment(self):
        doc = self.source_view.document()
        start_l, end_l = self._selected_line_range()
        lines = list(range(start_l, end_l + 1))

        non_empty = 0
        all_commented = True
        for ln in lines:
            txt = doc.findBlockByNumber(ln).text().strip()
            if txt:
                non_empty += 1
                if not txt.startswith("#"):
                    all_commented = False
        if non_empty == 0:
            all_commented = False

        cur = self.source_view.textCursor()
        cur.beginEditBlock()
        try:
            for ln in lines:
                block = doc.findBlockByNumber(ln)
                line_text = block.text()
                if all_commented:
                    idx = line_text.find("#")
                    if idx != -1:
                        remove_len = 2 if idx + 1 < len(line_text) and line_text[idx + 1] == " " else 1
                        c = QTextCursor(block)
                        c.setPosition(block.position() + idx)
                        c.setPosition(block.position() + idx + remove_len, QTextCursor.MoveMode.KeepAnchor)
                        c.removeSelectedText()
                else:
                    if line_text.strip() or len(lines) == 1:
                        leading = len(line_text) - len(line_text.lstrip(" \t"))
                        c = QTextCursor(block)
                        c.setPosition(block.position() + leading)
                        c.insertText("# ")
        finally:
            cur.endEditBlock()

    def duplicate_line(self):
        cur = self.source_view.textCursor()
        cur.beginEditBlock()
        try:
            if cur.hasSelection():
                text = cur.selectedText().replace("\u2029", "\n")
                end_pos = cur.selectionEnd()
                cur.setPosition(end_pos)
                cur.insertText(text)
            else:
                block = cur.block()
                line_text = block.text()
                c = QTextCursor(block)
                c.movePosition(QTextCursor.MoveOperation.EndOfBlock)
                c.insertText("\n" + line_text)
        finally:
            cur.endEditBlock()

    def delete_line(self):
        cur = self.source_view.textCursor()
        doc = self.source_view.document()
        start_l, end_l = self._selected_line_range()
        start_block = doc.findBlockByNumber(start_l)
        end_block = doc.findBlockByNumber(end_l)

        cur.beginEditBlock()
        try:
            c = QTextCursor(start_block)
            if end_block.next().isValid():
                c.setPosition(start_block.position())
                c.setPosition(end_block.next().position(), QTextCursor.MoveMode.KeepAnchor)
            elif start_block.previous().isValid():
                c.setPosition(start_block.previous().position() + len(start_block.previous().text()))
                c.setPosition(end_block.position() + len(end_block.text()), QTextCursor.MoveMode.KeepAnchor)
            else:
                c.setPosition(start_block.position())
                c.setPosition(end_block.position() + len(end_block.text()), QTextCursor.MoveMode.KeepAnchor)
            c.removeSelectedText()
        finally:
            cur.endEditBlock()

    def move_line_up(self):
        doc = self.source_view.document()
        start_l, end_l = self._selected_line_range()
        if start_l <= 0:
            return
        cur = self.source_view.textCursor()
        cur.beginEditBlock()
        try:
            above_block = doc.findBlockByNumber(start_l - 1)
            above_text = above_block.text()
            # Remove above_block + newline
            c = QTextCursor(above_block)
            c.setPosition(above_block.position())
            c.setPosition(above_block.next().position(), QTextCursor.MoveMode.KeepAnchor)
            c.removeSelectedText()

            # Insert after end_l (now shifted up by 1)
            target_block = doc.findBlockByNumber(end_l - 1)
            ins = QTextCursor(target_block)
            ins.movePosition(QTextCursor.MoveOperation.EndOfBlock)
            ins.insertText("\n" + above_text)
        finally:
            cur.endEditBlock()
        self.goto_line(start_l)

    def move_line_down(self):
        doc = self.source_view.document()
        start_l, end_l = self._selected_line_range()
        if end_l >= doc.blockCount() - 1:
            return
        cur = self.source_view.textCursor()
        cur.beginEditBlock()
        try:
            below_block = doc.findBlockByNumber(end_l + 1)
            below_text = below_block.text()
            prev_block = below_block.previous()

            c = QTextCursor(below_block)
            c.setPosition(prev_block.position() + len(prev_block.text()))
            c.setPosition(below_block.position() + len(below_block.text()), QTextCursor.MoveMode.KeepAnchor)
            c.removeSelectedText()

            top_block = doc.findBlockByNumber(start_l)
            ins = QTextCursor(top_block)
            ins.setPosition(top_block.position())
            ins.insertText(below_text + "\n")
        finally:
            cur.endEditBlock()
        self.goto_line(start_l + 2)

    def join_lines(self):
        doc = self.source_view.document()
        cur = self.source_view.textCursor()
        block = cur.block()
        if not block.next().isValid():
            return
        next_block = block.next()
        next_stripped = next_block.text().lstrip()
        cur.beginEditBlock()
        try:
            c = QTextCursor(block)
            c.setPosition(block.position() + len(block.text()))
            c.setPosition(next_block.position() + len(next_block.text()), QTextCursor.MoveMode.KeepAnchor)
            c.insertText((" " + next_stripped) if next_stripped else "")
        finally:
            cur.endEditBlock()

    def convert_case(self, to_upper: bool = True):
        cur = self.source_view.textCursor()
        if not cur.hasSelection():
            return
        text = cur.selectedText().replace("\u2029", "\n")
        converted = text.upper() if to_upper else text.lower()
        cur.beginEditBlock()
        try:
            cur.insertText(converted)
        finally:
            cur.endEditBlock()

    def indent_block(self):
        doc = self.source_view.document()
        start_l, end_l = self._selected_line_range()
        cur = self.source_view.textCursor()
        cur.beginEditBlock()
        try:
            for ln in range(start_l, end_l + 1):
                b = doc.findBlockByNumber(ln)
                c = QTextCursor(b)
                c.setPosition(b.position())
                c.insertText("    ")
        finally:
            cur.endEditBlock()

    def unindent_block(self):
        doc = self.source_view.document()
        start_l, end_l = self._selected_line_range()
        cur = self.source_view.textCursor()
        cur.beginEditBlock()
        try:
            for ln in range(start_l, end_l + 1):
                b = doc.findBlockByNumber(ln)
                txt = b.text()
                spaces = 0
                while spaces < 4 and spaces < len(txt) and txt[spaces] == " ":
                    spaces += 1
                if spaces > 0:
                    c = QTextCursor(b)
                    c.setPosition(b.position())
                    c.setPosition(b.position() + spaces, QTextCursor.MoveMode.KeepAnchor)
                    c.removeSelectedText()
        finally:
            cur.endEditBlock()

    # --------------------------------------------------------------------------
    # File I/O & Document State
    # --------------------------------------------------------------------------
    def load_file(self, path: str):
        abs_path = os.path.abspath(os.path.expanduser(path))
        st = os.stat(abs_path)
        if not stat.S_ISREG(st.st_mode):
            raise OSError(f"Not a regular file: {abs_path}")
        if st.st_size > self.MAX_FILE_SIZE_BYTES:
            raise ValueError(f"File exceeds maximum size limit ({self.MAX_FILE_SIZE_BYTES // (1024*1024)} MB).")

        with open(abs_path, "rb") as f:
            raw = f.read(self.MAX_FILE_SIZE_BYTES + 1)
        if len(raw) > self.MAX_FILE_SIZE_BYTES:
            raise ValueError("File exceeds maximum editor size limit.")

        self.line_ending = "CRLF" if b"\r\n" in raw else "LF"

        decoded = None
        for enc, label in (("utf-8-sig", "UTF-8"), ("utf-8", "UTF-8"), ("cp1252", "CP1252"), ("latin-1", "LATIN-1")):
            try:
                decoded = raw.decode(enc)
                self.file_encoding = label
                break
            except UnicodeDecodeError:
                continue
        if decoded is None:
            decoded = raw.decode("utf-8", errors="replace")
            self.file_encoding = "UTF-8"

        decoded = decoded.replace("\x00", "\ufffd").replace("\r\n", "\n").replace("\r", "\n")

        self.file_path = abs_path
        self.set_syntax_from_filename(abs_path)

        self._suppress_modified = True
        self.source_view.blockSignals(True)
        try:
            self.source_view.setPlainText(decoded)
            self.source_view.document().setModified(False)
        finally:
            self.source_view.blockSignals(False)
            self._suppress_modified = False
        self._stats_dirty = True
        self._is_modified = False
        self.content_modified.emit(False)

    def save_file(self, path: Optional[str] = None):
        target = os.path.abspath(os.path.expanduser(path)) if path else self.file_path
        if not target:
            raise ValueError("No file path specified for saving.")

        text = self.get_text()
        if self.line_ending == "CRLF":
            text = text.replace("\n", "\r\n")

        try:
            encoded = text.encode(self.file_encoding.lower())
        except (UnicodeEncodeError, LookupError):
            self.file_encoding = "UTF-8"
            encoded = text.encode("utf-8")

        parent_dir = os.path.dirname(target) or "."
        os.makedirs(parent_dir, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=".tmp_pypanel_", dir=parent_dir)
        fd_closed = False
        try:
            with os.fdopen(fd, "wb") as f:
                fd_closed = True
                f.write(encoded)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, target)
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

        self.file_path = target
        self.set_syntax_from_filename(target)
        self.source_view.document().setModified(False)
        self._is_modified = False
        self.content_modified.emit(False)
        self.file_saved.emit(target)

    def apply_unsaved_draft(self, text: str):
        cleaned = (text or "").replace("\x00", "\ufffd")
        self._suppress_modified = True
        self.source_view.blockSignals(True)
        try:
            self.source_view.setPlainText(cleaned)
        finally:
            self.source_view.blockSignals(False)
            self._suppress_modified = False
        self._stats_dirty = True
        self._is_modified = True
        self.content_modified.emit(True)

    def set_text(self, text: str):
        cleaned = (text or "").replace("\x00", "\ufffd")
        self.source_view.setPlainText(cleaned)
        self._stats_dirty = True

    def get_text(self) -> str:
        return self.source_view.toPlainText().replace("\x00", "\ufffd")

    def is_modified(self) -> bool:
        return self._is_modified

    def set_modified(self, modified: bool):
        self._is_modified = bool(modified)
        self.content_modified.emit(self._is_modified)

    def get_cursor_position(self) -> Tuple[int, int]:
        cur = self.source_view.textCursor()
        return cur.blockNumber() + 1, cur.positionInBlock() + 1

    def get_line_count(self) -> int:
        return max(1, self.source_view.document().blockCount())

    def get_char_count(self) -> int:
        return len(self.get_text())

    def get_word_count(self) -> int:
        if self._stats_dirty:
            self._cached_word_count = len(self.get_text().split())
            self._stats_dirty = False
        return self._cached_word_count
