#!/usr/bin/env python3
"""
PythonPanel - Project File Structure Tree & Sidebar (Windows 11 / PySide6)
Provides hierarchical directory browsing, folder expand/collapse, file activation,
context actions (New File, New Folder, Rename, Delete, Reveal in File Explorer),
and toggleable sidebar state.
"""

import os
import shutil
import subprocess
import sys
from typing import Callable, Optional, Set

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui_icons import make_icon


class _ElidedTitleLabel(QLabel):
    """Single-line label that elides with an ellipsis instead of chopping characters."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full_text = text
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)

    def setText(self, text: str):
        self._full_text = text or ""
        self.update()

    def text(self) -> str:
        return self._full_text

    def paintEvent(self, _event):
        painter = QPainter(self)
        rect = self.contentsRect()
        elided = self.fontMetrics().elidedText(
            self._full_text, Qt.TextElideMode.ElideRight, max(0, rect.width())
        )
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), elided)

IGNORED_DIRS = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".venv",
    "venv",
    "env",
    ".env",
    ".tox",
    ".idea",
    ".vscode",
    "node_modules",
    ".eggs",
}

IGNORED_EXTENSIONS = (".pyc", ".pyo", ".swp", ".swo", "~")


class ProjectSidebar(QWidget):
    """Project File Structure sidebar panel for PythonPanel."""

    file_activated = Signal(str)
    file_renamed = Signal(str, str)
    file_deleted = Signal(str)
    project_changed = Signal(str)
    close_requested = Signal()

    ROLE_PATH = Qt.ItemDataRole.UserRole
    ROLE_IS_DIR = Qt.ItemDataRole.UserRole + 1
    ROLE_LOADED = Qt.ItemDataRole.UserRole + 2

    def __init__(self, project_root: Optional[str] = None, parent=None):
        super().__init__(parent)
        self.setObjectName("ProjectSidebar")
        self.project_root: Optional[str] = None
        self.show_hidden = False
        self.get_active_file_callback: Optional[Callable[[], Optional[str]]] = None

        self._build_ui()

        if project_root and os.path.isdir(project_root):
            self.set_project_root(project_root)
        else:
            self._show_empty_state()

    def _build_ui(self):
        self.setMinimumWidth(210)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header (36px height matches the editor QTabBar height seamlessly)
        self.header_bar = QWidget()
        self.header_bar.setObjectName("SidebarHeader")
        self.header_bar.setFixedHeight(36)
        hb = QHBoxLayout(self.header_bar)
        hb.setContentsMargins(10, 0, 6, 0)
        hb.setSpacing(1)

        self.lbl_project = _ElidedTitleLabel("PROJECT")
        self.lbl_project.setObjectName("SidebarTitle")
        self.lbl_project.setToolTip("Click Open Folder to switch project")
        hb.addWidget(self.lbl_project, 1)

        def _make_btn(icon_name: str, tip: str, slot):
            b = QPushButton()
            b.setObjectName("SidebarIconBtn")
            b.setIcon(make_icon(icon_name, color="#94a3b8", size=14, active_color="#00f0ff"))
            b.setIconSize(QSize(13, 13))
            b.setFixedSize(22, 22)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            hb.addWidget(b)
            return b

        self.btn_open_folder = _make_btn("folder_open", "Open Project Folder...", self.on_open_folder_dialog)
        self.btn_new_file = _make_btn("new_file", "New File in Project", lambda: self.on_new_file())
        self.btn_new_folder = _make_btn("new_folder", "New Folder in Project", lambda: self.on_new_folder())
        self.btn_refresh = _make_btn("refresh", "Refresh Project Tree", self.refresh)
        self.btn_collapse = _make_btn("collapse_all", "Collapse All Folders", self.collapse_all)
        self.btn_close = _make_btn("chevron_left", "Hide Project Sidebar (Ctrl+B or F9)", self.close_requested.emit)

        layout.addWidget(self.header_bar)

        # Tree
        self.tree = QTreeWidget()
        self.tree.setObjectName("ProjectTree")
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(16)
        self.tree.setIconSize(QSize(15, 15))
        self.tree.setUniformRowHeights(True)
        self.tree.setAnimated(True)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.itemActivated.connect(self._on_item_activated)
        self.tree.itemClicked.connect(self._on_item_clicked)
        self.tree.itemExpanded.connect(self._on_item_expanded)
        self.tree.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self.tree, 1)

    def set_project_root(self, root_path: str):
        if not root_path or not os.path.isdir(root_path):
            self._show_empty_state()
            return
        abs_root = os.path.abspath(root_path)
        self.project_root = abs_root
        base_name = os.path.basename(abs_root) or abs_root
        self.lbl_project.setText(base_name.upper())
        self.lbl_project.setToolTip(abs_root)
        self.refresh()
        self.project_changed.emit(abs_root)

    def get_project_root(self) -> Optional[str]:
        return self.project_root

    def _show_empty_state(self):
        self.project_root = None
        self.lbl_project.setText("NO PROJECT")
        self.lbl_project.setToolTip("Open a project folder")
        self.tree.clear()

        item_open = QTreeWidgetItem(["Open Project Folder..."])
        item_open.setData(0, self.ROLE_PATH, "__ACTION_OPEN_FOLDER__")
        item_open.setData(0, self.ROLE_IS_DIR, False)
        item_open.setData(0, self.ROLE_LOADED, True)
        item_open.setIcon(0, make_icon("folder_open", color="#00f0ff", size=15))
        self.tree.addTopLevelItem(item_open)

        if self.get_active_file_callback:
            active_f = self.get_active_file_callback()
            if active_f and os.path.exists(active_f):
                parent_dir = os.path.dirname(os.path.abspath(active_f))
                base_p = os.path.basename(parent_dir) or parent_dir
                item_p = QTreeWidgetItem([f"Open Current File Folder ({base_p})"])
                item_p.setData(0, self.ROLE_PATH, f"__ACTION_OPEN_PARENT__{parent_dir}")
                item_p.setData(0, self.ROLE_IS_DIR, False)
                item_p.setData(0, self.ROLE_LOADED, True)
                item_p.setIcon(0, make_icon("tree_folder", color="#38bdf8", size=15))
                self.tree.addTopLevelItem(item_p)

    def refresh(self):
        if not self.project_root or not os.path.isdir(self.project_root):
            self._show_empty_state()
            return
        expanded = self._get_expanded_paths()
        self.tree.clear()
        self._populate_directory(None, self.project_root)
        if expanded:
            self._restore_expanded_paths(expanded)

    def collapse_all(self):
        self.tree.collapseAll()

    def _populate_directory(self, parent_item: Optional[QTreeWidgetItem], dir_path: str):
        try:
            entries = list(os.scandir(dir_path))
        except (PermissionError, FileNotFoundError, OSError):
            return

        dirs = []
        files = []
        for e in entries:
            name = e.name
            if not self.show_hidden and name.startswith("."):
                continue
            if not self.show_hidden and name in IGNORED_DIRS:
                continue
            if not self.show_hidden and any(name.endswith(ext) for ext in IGNORED_EXTENSIONS):
                continue
            try:
                is_dir = e.is_dir(follow_symlinks=False)
            except OSError:
                is_dir = False
            (dirs if is_dir else files).append(e)

        dirs.sort(key=lambda x: x.name.lower())
        files.sort(key=lambda x: x.name.lower())

        dir_icon = make_icon("tree_folder", color="#38bdf8", size=15)
        py_icon = make_icon("tree_python", color="#00f0ff", size=15)
        cfg_icon = make_icon("tree_doc", color="#7dd3fc", size=15)
        doc_icon = make_icon("tree_doc", color="#94a3b8", size=15)
        file_icon = make_icon("tree_file", color="#cbd5e1", size=15)

        def _icon_for_file(fname: str):
            low = fname.lower()
            if low.endswith((".py", ".pyw", ".pyi")):
                return py_icon
            if low.endswith((".json", ".yaml", ".yml", ".toml", ".xml", ".ini", ".cfg", ".spec")):
                return cfg_icon
            if low.endswith((".md", ".txt", ".rst", ".sh", ".desktop")):
                return doc_icon
            return file_icon

        for d in dirs:
            node = QTreeWidgetItem([d.name])
            node.setData(0, self.ROLE_PATH, d.path)
            node.setData(0, self.ROLE_IS_DIR, True)
            node.setData(0, self.ROLE_LOADED, False)
            node.setIcon(0, dir_icon)
            node.setToolTip(0, d.path)
            if parent_item is None:
                self.tree.addTopLevelItem(node)
            else:
                parent_item.addChild(node)
            if self._dir_has_entries(d.path):
                placeholder = QTreeWidgetItem(["Loading..."])
                placeholder.setData(0, self.ROLE_PATH, "")
                placeholder.setData(0, self.ROLE_IS_DIR, False)
                placeholder.setData(0, self.ROLE_LOADED, False)
                node.addChild(placeholder)

        for f in files:
            node = QTreeWidgetItem([f.name])
            node.setData(0, self.ROLE_PATH, f.path)
            node.setData(0, self.ROLE_IS_DIR, False)
            node.setData(0, self.ROLE_LOADED, True)
            node.setIcon(0, _icon_for_file(f.name))
            node.setToolTip(0, f.path)
            if parent_item is None:
                self.tree.addTopLevelItem(node)
            else:
                parent_item.addChild(node)

    def _dir_has_entries(self, dir_path: str) -> bool:
        try:
            with os.scandir(dir_path) as it:
                for e in it:
                    name = e.name
                    if not self.show_hidden and name.startswith("."):
                        continue
                    if not self.show_hidden and name in IGNORED_DIRS:
                        continue
                    if not self.show_hidden and any(name.endswith(ext) for ext in IGNORED_EXTENSIONS):
                        continue
                    return True
        except OSError:
            pass
        return False

    def _ensure_dir_loaded(self, item: QTreeWidgetItem):
        if item.data(0, self.ROLE_IS_DIR) and not item.data(0, self.ROLE_LOADED):
            dir_path = item.data(0, self.ROLE_PATH)
            item.takeChildren()
            if dir_path and os.path.isdir(dir_path):
                self._populate_directory(item, dir_path)
            item.setData(0, self.ROLE_LOADED, True)

    def _on_item_expanded(self, item: QTreeWidgetItem):
        self._ensure_dir_loaded(item)

    def _on_item_clicked(self, item: QTreeWidgetItem, _col: int):
        full_path = item.data(0, self.ROLE_PATH)
        if full_path == "__ACTION_OPEN_FOLDER__":
            self.on_open_folder_dialog()
        elif full_path and str(full_path).startswith("__ACTION_OPEN_PARENT__"):
            target = str(full_path).replace("__ACTION_OPEN_PARENT__", "", 1)
            if os.path.isdir(target):
                self.set_project_root(target)

    def _on_item_activated(self, item: QTreeWidgetItem, _col: int):
        full_path = item.data(0, self.ROLE_PATH)
        is_dir = item.data(0, self.ROLE_IS_DIR)
        if not full_path or str(full_path).startswith("__ACTION_"):
            return
        if is_dir:
            item.setExpanded(not item.isExpanded())
        elif os.path.isfile(full_path):
            self.file_activated.emit(full_path)

    def _get_expanded_paths(self) -> Set[str]:
        expanded: Set[str] = set()

        def _walk(item: QTreeWidgetItem):
            if item.isExpanded():
                p = item.data(0, self.ROLE_PATH)
                if p:
                    expanded.add(p)
                for i in range(item.childCount()):
                    _walk(item.child(i))

        for i in range(self.tree.topLevelItemCount()):
            _walk(self.tree.topLevelItem(i))
        return expanded

    def _restore_expanded_paths(self, expanded: Set[str]):
        def _walk(item: QTreeWidgetItem):
            p = item.data(0, self.ROLE_PATH)
            if p in expanded:
                self._ensure_dir_loaded(item)
                item.setExpanded(True)
                for i in range(item.childCount()):
                    _walk(item.child(i))

        for i in range(self.tree.topLevelItemCount()):
            _walk(self.tree.topLevelItem(i))

    def highlight_file(self, file_path: str):
        if not self.project_root or not file_path:
            return
        abs_target = os.path.abspath(file_path)
        try:
            rel = os.path.relpath(abs_target, self.project_root)
        except ValueError:
            return
        if rel.startswith("..") or os.path.isabs(rel):
            return

        parts = [p for p in rel.split(os.sep) if p and p != "."]
        if not parts:
            return

        parent_item: Optional[QTreeWidgetItem] = None
        for idx, part in enumerate(parts):
            found = None
            count = parent_item.childCount() if parent_item else self.tree.topLevelItemCount()
            for i in range(count):
                cand = parent_item.child(i) if parent_item else self.tree.topLevelItem(i)
                if cand.text(0) == part:
                    found = cand
                    break
            if not found:
                return
            if idx < len(parts) - 1:
                self._ensure_dir_loaded(found)
                found.setExpanded(True)
                parent_item = found
            else:
                self.tree.setCurrentItem(found)
                self.tree.scrollToItem(found)

    # --------------------------------------------------------------------------
    # Context Menu & File Actions
    # --------------------------------------------------------------------------
    def _selected_target_dir(self) -> Optional[str]:
        item = self.tree.currentItem()
        if item:
            p = item.data(0, self.ROLE_PATH)
            is_dir = item.data(0, self.ROLE_IS_DIR)
            if p and not str(p).startswith("__ACTION_"):
                return p if is_dir else os.path.dirname(p)
        return self.project_root

    def _on_context_menu(self, pos):
        item = self.tree.itemAt(pos)
        menu = QMenu(self)

        target_path = item.data(0, self.ROLE_PATH) if item else self.project_root
        is_dir = item.data(0, self.ROLE_IS_DIR) if item else True
        if target_path and str(target_path).startswith("__ACTION_"):
            target_path = self.project_root
            is_dir = True

        target_dir = target_path if is_dir else (os.path.dirname(target_path) if target_path else self.project_root)

        act_new_file = menu.addAction("New File...")
        act_new_file.triggered.connect(lambda: self.on_new_file(target_dir))

        act_new_folder = menu.addAction("New Folder...")
        act_new_folder.triggered.connect(lambda: self.on_new_folder(target_dir))

        if item and target_path and not str(target_path).startswith("__ACTION_"):
            menu.addSeparator()
            if not is_dir:
                act_open = menu.addAction("Open File")
                act_open.triggered.connect(lambda: self.file_activated.emit(target_path))

            act_rename = menu.addAction("Rename...")
            act_rename.triggered.connect(lambda: self._rename_item(target_path))

            act_delete = menu.addAction("Delete...")
            act_delete.triggered.connect(lambda: self._delete_item(target_path))

            menu.addSeparator()
            act_copy = menu.addAction("Copy Full Path")
            act_copy.triggered.connect(lambda: QApplication.clipboard().setText(target_path))

            act_reveal = menu.addAction("Reveal in File Explorer")
            act_reveal.triggered.connect(lambda: self._reveal_in_explorer(target_path))

        menu.addSeparator()
        act_hidden = menu.addAction("Show Hidden Files")
        act_hidden.setCheckable(True)
        act_hidden.setChecked(self.show_hidden)
        act_hidden.triggered.connect(self._toggle_hidden)

        act_refresh = menu.addAction("Refresh")
        act_refresh.triggered.connect(self.refresh)

        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _toggle_hidden(self, checked: bool):
        self.show_hidden = checked
        self.refresh()

    def on_open_folder_dialog(self):
        start_dir = self.project_root or os.path.expanduser("~")
        folder = QFileDialog.getExistingDirectory(self, "Open Project Folder", start_dir)
        if folder:
            self.set_project_root(folder)

    def on_new_file(self, target_dir: Optional[str] = None):
        base_dir = target_dir or self._selected_target_dir()
        if not base_dir or not os.path.isdir(base_dir):
            return
        name, ok = QInputDialog.getText(self, "New File", "File name:", text="untitled.py")
        if not ok or not name.strip():
            return
        new_path = os.path.join(base_dir, name.strip())
        if os.path.exists(new_path):
            QMessageBox.warning(self, "Exists", f"'{name.strip()}' already exists.")
            return
        try:
            with open(new_path, "w", encoding="utf-8"):
                pass
            self.refresh()
            self.file_activated.emit(new_path)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not create file:\n{e}")

    def on_new_folder(self, target_dir: Optional[str] = None):
        base_dir = target_dir or self._selected_target_dir()
        if not base_dir or not os.path.isdir(base_dir):
            return
        name, ok = QInputDialog.getText(self, "New Folder", "Folder name:")
        if not ok or not name.strip():
            return
        new_path = os.path.join(base_dir, name.strip())
        try:
            os.makedirs(new_path, exist_ok=False)
            self.refresh()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not create folder:\n{e}")

    def _rename_item(self, old_path: str):
        old_name = os.path.basename(old_path)
        new_name, ok = QInputDialog.getText(self, "Rename", "New name:", text=old_name)
        if not ok or not new_name.strip() or new_name.strip() == old_name:
            return
        new_path = os.path.join(os.path.dirname(old_path), new_name.strip())
        if os.path.exists(new_path):
            QMessageBox.warning(self, "Exists", f"'{new_name.strip()}' already exists.")
            return
        try:
            os.rename(old_path, new_path)
            self.refresh()
            self.file_renamed.emit(old_path, new_path)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not rename:\n{e}")

    def _delete_item(self, target_path: str):
        name = os.path.basename(target_path)
        reply = QMessageBox.question(
            self,
            "Delete",
            f"Permanently delete '{name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            if os.path.isdir(target_path):
                shutil.rmtree(target_path)
            elif os.path.exists(target_path):
                os.remove(target_path)
            self.refresh()
            self.file_deleted.emit(target_path)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not delete:\n{e}")

    @staticmethod
    def _reveal_in_explorer(target_path: str):
        norm = os.path.normpath(target_path)
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", norm])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(norm)])
