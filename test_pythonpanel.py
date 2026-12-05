#!/usr/bin/env python3
"""
Unit and Integration Tests for PythonPanel (Windows 11 / PySide6)
Tests interactive REPL, base 3.12.8 interpreter execution, advanced editing operations,
retina zoom scaling, search/replace, and GUI integration.
"""

import atexit
import os
import shutil
import sys
import tempfile
import threading
import unittest

sys.dont_write_bytecode = True

_TEST_CONFIG_DIR = tempfile.mkdtemp(prefix="pythonpanel_test_cfg_")
os.environ["PYTHONPANEL_CONFIG_DIR"] = _TEST_CONFIG_DIR
atexit.register(lambda: shutil.rmtree(_TEST_CONFIG_DIR, ignore_errors=True))

from PySide6.QtWidgets import QApplication

from editor import RetinaEditor, THEMES
from python_tools import (
    InteractiveShellSession,
    InterpreterManager,
    PythonLinter,
    PythonRunner,
)
from pythonpanel import PythonPanelWindow


def _ensure_qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


class TestInteractiveShellFeatures(unittest.TestCase):
    """Test persistent interactive shell and interpreter detection."""

    def test_system_base_interpreter(self):
        interp = InterpreterManager.get_active_interpreter()
        self.assertTrue(os.path.isfile(interp), f"Base interpreter {interp} not found")
        ver = InterpreterManager.get_interpreter_version(interp)
        self.assertIn("3.12.8", ver)

    def test_interactive_shell_persistence(self):
        session = InteractiveShellSession()
        out, more = session.push_line("x = 100 * 2")
        self.assertFalse(more)

        out, more = session.push_line("print('val:', x)")
        self.assertFalse(more)
        self.assertIn("val: 200", out)

    def test_interactive_shell_restart(self):
        session = InteractiveShellSession()
        session.push_line("secret_var = 'stored'")
        msg = session.restart()
        self.assertIn("Clean", msg)
        out, _more = session.push_line("print(secret_var)")
        self.assertIn("NameError", out)

    def test_interactive_shell_exit_and_interrupt_isolation(self):
        session = InteractiveShellSession()
        for cmd in ["exit()", "quit()", "import sys; sys.exit(42)", "raise KeyboardInterrupt"]:
            out, more = session.push_line(cmd)
            self.assertFalse(more)
            self.assertTrue(len(out) > 0)
        out, _more = session.push_line("print(21 * 2)")
        self.assertIn("42", out)

    def test_interactive_shell_input_bridging(self):
        session = InteractiveShellSession(input_handler=lambda prompt: "mock_user_input")
        out, more = session.push_line("ans = input('Enter: '); print('Got:', ans)")
        self.assertFalse(more)
        self.assertIn("Got: mock_user_input", out)


class TestPythonLinterAndRunner(unittest.TestCase):
    """Test AST syntax analysis and script runner."""

    def test_valid_python_lint(self):
        code = '"""Module docstring."""\n\n\ndef add(a, b):\n    """Add two numbers."""\n    return a + b\n'
        diags, summary, _used = PythonLinter.lint(content=code)
        self.assertEqual(len(diags), 0)
        self.assertTrue("Clean" in summary or "OK" in summary)

    def test_syntax_error_detection(self):
        bad_code = "def broken(\n    print('unclosed')\n"
        diags, _summary, _used = PythonLinter.lint(content=bad_code)
        self.assertGreater(len(diags), 0)
        self.assertEqual(diags[0].severity, "error")
        self.assertEqual(diags[0].line, 1)

    def test_runner_init_and_execution(self):
        runner = PythonRunner()
        self.assertFalse(runner.is_running)

        done_event = threading.Event()
        outputs = []
        exit_codes = []

        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
            tf.write("import sys\nline = input('prompt>')\nprint('Result:', line)\n")
            script_path = tf.name

        try:
            def on_out(text, _is_err):
                outputs.append(text)
                if "prompt>" in "".join(outputs):
                    runner.send_input("hello_world")

            def on_done(rc):
                exit_codes.append(rc)
                done_event.set()

            runner.run(script_path, on_output=on_out, on_finished=on_done)
            self.assertTrue(done_event.wait(timeout=8.0), "Script execution timed out")
            self.assertEqual(exit_codes, [0])
            self.assertIn("Result: hello_world", "".join(outputs))
        finally:
            if os.path.exists(script_path):
                os.unlink(script_path)


class TestEditorLogicAndGUI(unittest.TestCase):
    """Test Retina font scaling, themes, editing operations, and PySide6 main window."""

    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_qapp()

    def test_zoom_steps_and_themes(self):
        steps = RetinaEditor.ZOOM_STEPS
        self.assertIn(1.0, steps)
        self.assertEqual(steps[RetinaEditor.DEFAULT_ZOOM_INDEX], 1.00)
        self.assertTrue(all(steps[i] < steps[i + 1] for i in range(len(steps) - 1)))
        self.assertIn("pythonpanel-neon", THEMES)
        self.assertEqual(THEMES["pythonpanel-neon"]["name"], "Neon Blue & White")

    def test_editor_null_byte_sanitization_and_atomic_save(self):
        ed = RetinaEditor()
        ed.set_text("a = 'hello\x00world'\nb = '# test'\n")
        self.assertNotIn("\x00", ed.get_text())

        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
            temp_path = tf.name
        try:
            ed.file_encoding = "LATIN-1"
            ed.set_text("print('Unicode \u2605 symbol')")
            ed.save_file(temp_path)
            self.assertEqual(ed.file_encoding, "UTF-8")
            with open(temp_path, "r", encoding="utf-8") as f:
                saved = f.read()
            self.assertIn("Unicode \u2605 symbol", saved)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_power_editing_operations(self):
        ed = RetinaEditor()
        ed.set_text("alpha\nbeta")
        ed.goto_line(1)
        ed.toggle_comment()
        self.assertTrue(ed.get_text().startswith("# alpha"))
        ed.toggle_comment()
        self.assertTrue(ed.get_text().startswith("alpha"))
        ed.duplicate_line()
        self.assertEqual(ed.get_line_count(), 3)

    def test_gui_window_shell_and_search(self):
        win = PythonPanelWindow()
        win.show()
        try:
            win.toggle_bottom_panel(force_show=True, tab_index=0)
            self.assertTrue(win.panel.isVisible())
            win.panel.shell_entry.setText("shell_check = 21 * 2; print('SHELL_OK:', shell_check)")
            win.panel._on_shell_submit()
            self.assertIn("SHELL_OK: 42", win.panel.shell_view.toPlainText())

            ed = win.get_current_editor()
            ed.set_text("hello pythonpanel\nhello world\n")
            win.on_show_find()
            win.search_bar.find_entry.setText("hello")
            self.assertEqual(win.search_bar.lbl_status.text(), "2 matches")

            # Verify aligned sidebar header and tab bar heights
            self.assertEqual(win.project_sidebar.header_bar.height(), win.tabs.tabBar().height())

            # Verify Find and Replace inputs align cleanly on left and right edges
            win.on_show_replace()
            self.app.processEvents()
            self.assertEqual(
                win.search_bar.find_entry.geometry().left(),
                win.search_bar.replace_entry.geometry().left(),
            )
            self.assertEqual(
                win.search_bar.find_entry.geometry().right(),
                win.search_bar.replace_entry.geometry().right(),
            )

            # Verify status bar does not duplicate "Python: Python"
            self.assertNotIn("Python: Python", win.lbl_interp.text())
        finally:
            win.panel.runner.stop()
            for i in range(win.tabs.count()):
                tab_ed = win.tabs.widget(i)
                if hasattr(tab_ed, "set_modified"):
                    tab_ed.set_modified(False)
            win.close()

    def test_open_clean_file_is_not_marked_modified(self):
        prev_cfg = os.environ.get("PYTHONPANEL_CONFIG_DIR")
        iso_cfg = tempfile.mkdtemp(prefix="pythonpanel_clean_cfg_")
        os.environ["PYTHONPANEL_CONFIG_DIR"] = iso_cfg
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
            tf.write("def greet(name):\n    return f'Hello, {name}'\n")
            sample_path = tf.name
        try:
            win = PythonPanelWindow(initial_files=[sample_path])
            try:
                ed = win.get_current_editor()
                self.assertIsNotNone(ed)
                self.assertFalse(ed.is_modified(), "Freshly opened file should not be marked modified")
                self.assertFalse(win.lbl_app_title.text().startswith("* "))
            finally:
                win.panel.runner.stop()
                for i in range(win.tabs.count()):
                    tab_ed = win.tabs.widget(i)
                    if hasattr(tab_ed, "set_modified"):
                        tab_ed.set_modified(False)
                win.close()
        finally:
            if prev_cfg is not None:
                os.environ["PYTHONPANEL_CONFIG_DIR"] = prev_cfg
            shutil.rmtree(iso_cfg, ignore_errors=True)
            if os.path.exists(sample_path):
                os.unlink(sample_path)

    def test_win32_snap_styles_hittest_and_compact_toolbar(self):
        if sys.platform != "win32":
            self.skipTest("Win32 snapping test only runs on Windows")
        import ctypes
        from ctypes import wintypes

        prev_cfg = os.environ.get("PYTHONPANEL_CONFIG_DIR")
        iso_cfg = tempfile.mkdtemp(prefix="pythonpanel_snap_cfg_")
        os.environ["PYTHONPANEL_CONFIG_DIR"] = iso_cfg
        try:
            win = PythonPanelWindow()
            win.resize(1240, 800)
            win.show()
            self.app.processEvents()
            try:
                hwnd = int(win.winId())
                user32 = ctypes.windll.user32
                get_long = user32.GetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else user32.GetWindowLongW
                get_long.argtypes = [wintypes.HWND, ctypes.c_int]
                get_long.restype = ctypes.c_longlong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_long

                style = get_long(hwnd, -16)
                # Must expose WS_THICKFRAME | WS_CAPTION | WS_MAXIMIZEBOX | WS_MINIMIZEBOX | WS_SYSMENU for Aero Snap
                required_style = 0x00040000 | 0x00C00000 | 0x00010000 | 0x00020000 | 0x00080000
                self.assertEqual(style & required_style, required_style)

                # Verify WM_NCHITTEST returns HTCAPTION (2) on draggable title bar stretch
                win_rect = wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(win_rect))
                dpr = win.devicePixelRatioF() or 1.0
                # Center-left drag zone inside title_bar (between Save button and Zoom control)
                drag_x = win_rect.left + int(round((win.btn_save.geometry().right() + 40) * dpr))
                drag_y = win_rect.top + int(round(24 * dpr))
                lparam_drag = ((drag_y & 0xFFFF) << 16) | (drag_x & 0xFFFF)
                ht_drag = user32.SendMessageW(hwnd, 0x0084, 0, lparam_drag)
                self.assertEqual(ht_drag, 2, f"Expected HTCAPTION (2) on title bar drag zone, got {ht_drag}")

                # Verify WM_NCHITTEST returns HTMAXBUTTON (9) on Maximize button for Win11 Snap Layouts
                max_center = win.btn_max.mapTo(win, win.btn_max.rect().center())
                max_x = win_rect.left + int(round(max_center.x() * dpr))
                max_y = win_rect.top + int(round(max_center.y() * dpr))
                lparam_max = ((max_y & 0xFFFF) << 16) | (max_x & 0xFFFF)
                ht_max = user32.SendMessageW(hwnd, 0x0084, 0, lparam_max)
                self.assertEqual(ht_max, 9, f"Expected HTMAXBUTTON (9) on maximize button, got {ht_max}")

                # Verify WM_NCHITTEST returns HTLEFT (10) on left resize edge
                edge_x = win_rect.left + 2
                edge_y = win_rect.top + int(round(200 * dpr))
                lparam_edge = ((edge_y & 0xFFFF) << 16) | (edge_x & 0xFFFF)
                ht_edge = user32.SendMessageW(hwnd, 0x0084, 0, lparam_edge)
                self.assertEqual(ht_edge, 10, f"Expected HTLEFT (10) on left edge, got {ht_edge}")

                # Verify half-screen snap width (768px) activates compact icon toolbar cleanly
                self.assertFalse(win._compact_toolbar)
                win.resize(768, 720)
                self.app.processEvents()
                self.assertTrue(win._compact_toolbar)
                self.assertEqual(win.btn_save.text(), "")
                self.assertGreater(win.btn_zoom_out.parentWidget().geometry().left(), win.btn_save.geometry().right() + 20)
            finally:
                win.panel.runner.stop()
                for i in range(win.tabs.count()):
                    tab_ed = win.tabs.widget(i)
                    if hasattr(tab_ed, "set_modified"):
                        tab_ed.set_modified(False)
                win.close()
        finally:
            if prev_cfg is not None:
                os.environ["PYTHONPANEL_CONFIG_DIR"] = prev_cfg
            shutil.rmtree(iso_cfg, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
