import csv
import datetime
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import customtkinter as ctk

import config
import database
from views.settings_view import SettingsView
from views.stats_view import StatsView
from views.tasks_view import TasksView
from views.timer_view import TimerView


class TestTimerAndViews(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = ctk.CTk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.orig_db_path = database.DB_PATH
        self.orig_data_dir = database.DATA_DIR
        self.orig_session_file = database.SESSION_FILE
        self.orig_cfg_data_dir = config.DATA_DIR
        self.orig_settings_path = config.SETTINGS_PATH
        self.orig_lang = config.CURRENT_LANGUAGE
        self.orig_font = config.FONT_SIZE

        database.DATA_DIR = self.tmp_dir.name
        database.DB_PATH = os.path.join(self.tmp_dir.name, "test_views.db")
        database.SESSION_FILE = os.path.join(self.tmp_dir.name, "session.json")
        config.DATA_DIR = self.tmp_dir.name
        config.SETTINGS_PATH = os.path.join(self.tmp_dir.name, "settings.json")

        database.init_db()
        database.create_user("tester", "pass123")
        self.user = database.verify_user("tester", "pass123")

        config.save_settings_data({
            "work_time": 25,
            "short_break": 5,
            "long_break": 15,
            "cycles_before_long_break": 2,
            "sound": False,
            "auto_start_break": False,
            "play_lofi": False,
            "blocked_sites": "",
            "language": "en",
            "font_size": 14,
            "custom_music_path": "",
        })
        config.CURRENT_LANGUAGE = "en"
        config.FONT_SIZE = 14

    def tearDown(self):
        for child in self.root.winfo_children():
            try:
                child.destroy()
            except Exception:
                pass
        database.DB_PATH = self.orig_db_path
        database.DATA_DIR = self.orig_data_dir
        database.SESSION_FILE = self.orig_session_file
        config.DATA_DIR = self.orig_cfg_data_dir
        config.SETTINGS_PATH = self.orig_settings_path
        config.CURRENT_LANGUAGE = self.orig_lang
        config.FONT_SIZE = self.orig_font
        self.tmp_dir.cleanup()

    def _make_timer(self, on_complete=None, on_pause=None):
        on_complete = on_complete or MagicMock()
        on_pause = on_pause or MagicMock()
        tv = TimerView(self.root, self.user, on_complete, on_pause)
        # Cancel delayed check_saved_state callback in unit tests
        for after_id in self.root.tk.call("after", "info"):
            try:
                self.root.after_cancel(after_id)
            except Exception:
                pass
        return tv

    def test_timer_set_mode_long_and_reset(self):
        tv = self._make_timer()
        tv.set_mode("long", True)
        self.assertEqual(tv.current_mode, "long")
        self.assertTrue(tv.is_break)
        self.assertEqual(tv.time_left, 15 * 60)

        # Simulate elapsed time, then reset in 'long' mode -> must restore 15m, not 5m
        tv.time_left = 123
        tv.reset_timer()
        self.assertEqual(tv.time_left, 15 * 60)
        self.assertEqual(tv.time_display.cget("text"), "15:00")

        saved_state = database.get_timer_state(self.user["id"])
        self.assertEqual(saved_state["mode"], "long")

    def test_timer_completion_auto_start_and_long_break_rollover(self):
        config.save_settings_data({"auto_start_break": True, "cycles_before_long_break": 2})
        completed_calls = []

        def on_complete(dur, task, is_focus, started_at):
            completed_calls.append((dur, task, is_focus, started_at))

        tv = self._make_timer(on_complete=on_complete)

        with patch.object(tv, "_enforce_focus_mode"), \
             patch.object(tv, "_show_notification"), \
             patch("views.timer_view.msgbox.askyesno") as mock_ask, \
             patch("views.timer_view.audio.play_lofi"), \
             patch("views.timer_view.audio.stop_lofi"):
            # Cycle 1 complete -> auto-starts short break without asking
            tv.is_running = True
            tv.session_start_time = datetime.datetime(2026, 3, 1, 10, 0, 0)
            tv.time_left = 0
            tv.run_timer()

            mock_ask.assert_not_called()
            self.assertEqual(len(completed_calls), 1)
            self.assertEqual(completed_calls[0][0], 25)
            self.assertTrue(completed_calls[0][2])
            self.assertEqual(completed_calls[0][3], datetime.datetime(2026, 3, 1, 10, 0, 0))
            self.assertEqual(tv.pomodoro_cycle_count, 1)
            self.assertEqual(tv.current_mode, "short")
            self.assertTrue(tv.is_running)

            # Reset back to work for Cycle 2 -> should trigger long break and reset cycle count to 0
            tv.set_mode("work", False)
            tv.is_running = True
            tv.session_start_time = datetime.datetime(2026, 3, 1, 10, 35, 0)
            tv.time_left = 0
            tv.run_timer()

            self.assertEqual(tv.pomodoro_cycle_count, 0)
            self.assertEqual(tv.current_mode, "long")
            self.assertTrue(tv.is_break)
            self.assertTrue(tv.is_running)

    def test_timer_completion_manual_prompt_no_keeps_paused(self):
        config.save_settings_data({"sound": True})
        events = []

        def on_complete(dur, task, is_focus, started_at):
            events.append(("complete", is_focus))

        tv = self._make_timer(on_complete=on_complete)
        with patch.object(tv, "_show_notification"), \
             patch("views.timer_view.msgbox.askyesno", return_value=False) as mock_ask, \
             patch("views.timer_view.audio.play_alarm", side_effect=lambda *a, **kw: events.append(("play_alarm",))) as mock_play_alarm, \
             patch("views.timer_view.audio.stop_alarm", side_effect=lambda: events.append(("stop_alarm",))) as mock_stop_alarm, \
             patch("views.timer_view.audio.stop_lofi"):
            tv.is_running = True
            tv.time_left = 0
            tv.run_timer()

            mock_ask.assert_called_once()
            mock_play_alarm.assert_called_once()
            self.assertGreaterEqual(mock_stop_alarm.call_count, 1)
            # Alarm starts before completion dialog, and stops right after user dismisses dialog
            self.assertEqual(events[:3], [("play_alarm",), ("complete", True), ("stop_alarm",)])
            self.assertEqual(tv.current_mode, "short")
            self.assertFalse(tv.is_running)
            self.assertEqual(tv.time_left, 5 * 60)

    def test_toggle_timer_does_not_fullscreen_or_topmost_flicker(self):
        tv = self._make_timer()
        self.assertFalse(bool(self.root.attributes("-fullscreen")))
        self.assertFalse(bool(self.root.attributes("-topmost")))

        with patch.object(tv, "_enforce_focus_mode"), \
             patch("views.timer_view.audio.stop_alarm"), \
             patch("views.timer_view.audio.stop_lofi"):
            tv.toggle_timer()
            self.assertTrue(tv.is_running)
            self.assertFalse(bool(self.root.attributes("-fullscreen")))
            self.assertFalse(bool(self.root.attributes("-topmost")))

            tv.toggle_timer()
            self.assertFalse(tv.is_running)
            self.assertFalse(bool(self.root.attributes("-fullscreen")))
            self.assertFalse(bool(self.root.attributes("-topmost")))

    def test_timer_reload_settings_respects_running_state(self):
        tv = self._make_timer()
        config.save_settings_data({"work_time": 40})
        tv.reload_settings()
        self.assertEqual(tv.time_left, 40 * 60)

        # While running, reload_settings must not overwrite remaining seconds
        tv.is_running = True
        tv.time_left = 500
        config.save_settings_data({"work_time": 50})
        tv.reload_settings()
        self.assertEqual(tv.time_left, 500)

    def test_tasks_view_select_done_and_delete(self):
        database.add_task(self.user["id"], "Task A", "High", "Work")
        selected = []
        tasks_view = TasksView(self.root, self.user, lambda t: selected.append(t))
        self.assertEqual(len(tasks_view.tasks), 1)
        task = tasks_view.tasks[0]

        tasks_view._select_task(task)
        self.assertEqual(selected[-1]["id"], task["id"])

        tasks_view.mark_done(task["id"])
        self.assertIsNone(selected[-1])
        self.assertEqual(database.get_tasks(self.user["id"])[0]["status"], "Done")

        with patch("views.tasks_view.messagebox.askyesno", return_value=True):
            tasks_view.confirm_delete(task)
        self.assertEqual(database.get_tasks(self.user["id"]), [])

    def test_stats_view_export_csv_and_refresh(self):
        stats_view = StatsView(self.root, self.user)
        csv_path = os.path.join(self.tmp_dir.name, "report.csv")

        # Empty sessions -> shows info, does not write file
        with patch("views.stats_view.messagebox.showinfo") as mock_info:
            stats_view.export_csv()
            mock_info.assert_called_once()
            self.assertFalse(os.path.exists(csv_path))

        # Add session and export
        database.add_task(self.user["id"], "Deep Work", "High", "Work")
        task_id = database.get_tasks(self.user["id"])[0]["id"]
        dt = datetime.datetime.now()
        database.add_session(self.user["id"], task_id, 25, 100.0, start_time=dt - datetime.timedelta(minutes=25), end_time=dt)

        stats_view.refresh_stats()
        with patch("views.stats_view.filedialog.asksaveasfilename", return_value=csv_path), \
             patch("views.stats_view.messagebox.showinfo") as mock_info:
            stats_view.export_csv()
            mock_info.assert_called_once()

        self.assertTrue(os.path.exists(csv_path))
        with open(csv_path, "r", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][0], "date")
        self.assertEqual(rows[1][3], "25")
        self.assertEqual(rows[1][4], "Deep Work")

    def test_settings_view_rejects_invalid_and_saves_valid(self):
        sv = SettingsView(self.root)
        sv.work_time_var.set("0")
        with patch("views.settings_view.messagebox.showerror") as mock_err:
            sv.save_settings()
            mock_err.assert_called_once()
        self.assertEqual(config.load_settings()["work_time"], 25)

        sv.work_time_var.set("30")
        sv.auto_break_var.set(True)
        sv.tray_var.set(False)
        sv.alarm_path_var.set("C:/fake/custom_alarm.wav")
        with patch("views.settings_view.messagebox.showinfo") as mock_ok:
            sv.save_settings()
            mock_ok.assert_called_once()
        saved = config.load_settings()
        self.assertEqual(saved["work_time"], 30)
        self.assertTrue(saved["auto_start_break"])
        self.assertFalse(saved["minimize_to_tray"])
        self.assertEqual(saved["custom_alarm_path"], "C:/fake/custom_alarm.wav")

    def test_timer_state_and_analytics_queries(self):
        database.add_task(self.user["id"], "Read", "Medium", "Study")
        task_id = database.get_tasks(self.user["id"])[0]["id"]
        database.save_timer_state(self.user["id"], task_id, 3, "work")
        state = database.get_timer_state(self.user["id"])
        self.assertEqual(state["task_id"], task_id)
        self.assertEqual(state["cycle_count"], 3)

        now = datetime.datetime.now()
        database.add_session(self.user["id"], task_id, 25, 100.0, start_time=now - datetime.timedelta(minutes=25), end_time=now)
        self.assertEqual(database.get_tag_distribution(self.user["id"]), {"Study": 25})
        self.assertEqual(len(database.get_weekly_stats(self.user["id"])), 1)

        # Deleting task sets timer_state.task_id to NULL via ON DELETE SET NULL
        database.delete_task(task_id)
        self.assertIsNone(database.get_timer_state(self.user["id"])["task_id"])


if __name__ == "__main__":
    unittest.main()
